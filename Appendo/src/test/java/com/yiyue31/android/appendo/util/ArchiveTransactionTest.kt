package com.yiyue31.android.appendo.util

import android.content.Context
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.mockito.kotlin.mock
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/**
 * 归档事务（架构评审批次一，TD-067②）：「归档失败绝不清空」此前只有决策映射被测试，生产编排没有。
 * 纯 JVM：真实 FileBasedMarkdownFile＋真实全局锁；失败分支以包装实现注入。
 */
class ArchiveTransactionTest {

    @get:Rule
    val tmp = TemporaryFolder()

    private val context: Context = mock()

    private val a = "2026-07-20 09:00:00.000" to "甲"
    private val b = "2026-07-20 10:00:00" to "乙" // 秒级旧条目

    private fun sourceWith(vararg entries: Pair<String, String>): Pair<FileBasedMarkdownFile, File> {
        val file = File(tmp.root, "source.md")
        val md = FileBasedMarkdownFile(context, file)
        assertTrue(md.initHeader())
        entries.forEach { (ts, content) -> assertTrue(md.appendEntry(ts, content)) }
        return md to file
    }

    private fun newTarget(): File = File(tmp.root, "Appendo_20261126_090000.md")

    /** 给真实句柄叠加故障的源文档。 */
    private class FailingSource(
        private val real: FileBasedMarkdownFile,
        private val readThrows: Boolean = false,
        private val clearFails: Boolean = false
    ) : MarkdownFileOperations by real {
        override fun readAllWithStatus(): ReadResult {
            if (readThrows) throw IllegalStateException("injected read failure")
            return real.readAllWithStatus()
        }

        override fun clear(): Boolean = if (clearFails) false else real.clear()
    }

    // ---------- 两路径成功 ----------

    @Test
    fun archiveOnly_writesArchiveFile_sourceUntouched() {
        val (source, file) = sourceWith(a, b)
        val before = file.readText()
        val target = newTarget()

        val result = ArchiveTransaction.run(context, source, target, clearSource = false)

        assertEquals(ArchiveTxResult.Archived(target, cleared = false), result)
        assertEquals(before, target.readText())
        assertEquals("只归档：源逐字节不变", before, file.readText())
    }

    @Test
    fun archiveAndClear_writesArchiveFile_thenClearsSource() {
        val (source, file) = sourceWith(a, b)
        val before = file.readText()
        val target = newTarget()

        val result = ArchiveTransaction.run(context, source, target, clearSource = true)

        assertEquals(ArchiveTxResult.Archived(target, cleared = true), result)
        val archived = EntryParser.parse(target.readText())
        assertEquals(listOf("甲", "乙"), archived.map { it.content })
        assertEquals("原时间戳原样（秒级不补毫秒）", listOf(a.first, b.first), archived.map { it.rawTimestamp })
        assertEquals(before, target.readText())
        assertEquals(MarkdownFormatter.FILE_HEADER, file.readText())
    }

    // ---------- 失败态：归档失败绝不清空 ----------

    @Test
    fun sourceReadFailed_neverArchivesNorClears() {
        // 读失败注入：路径占为目录（Windows 先例）
        val occupied = File(tmp.root, "occupied").apply { mkdirs() }
        val source = FileBasedMarkdownFile(context, occupied)
        val target = newTarget()

        val result = ArchiveTransaction.run(context, source, target, clearSource = true)

        assertEquals("读不到 ≠ 没内容：不报「无可归档」", ArchiveTxResult.SourceReadFailed, result)
        assertFalse("不产归档件", target.exists())
    }

    @Test
    fun sourceReadThrows_treatedAsReadFailure() {
        val throwing = FailingSource(sourceWith(a).first, readThrows = true)
        assertEquals(ArchiveTxResult.SourceReadFailed, ArchiveTransaction.run(context, throwing, newTarget(), clearSource = true))
    }

    @Test
    fun archiveWriteFails_sourceUntouched() {
        val (source, file) = sourceWith(a)
        val before = file.readText()
        // 归档件目录建不出来：父路径是个普通文件
        val blocker = File(tmp.root, "blocker").apply { writeText("not a directory") }

        val result = ArchiveTransaction.run(context, source, File(blocker, "Appendo_x.md"), clearSource = true)

        assertEquals(ArchiveTxResult.ArchiveFailed, result)
        assertEquals("归档失败绝不清空（TD-017）", before, file.readText())
    }

    @Test
    fun targetUnavailable_reportsArchiveFailed_sourceUntouched() {
        val (source, file) = sourceWith(a)
        val before = file.readText()
        assertEquals(ArchiveTxResult.ArchiveFailed, ArchiveTransaction.run(context, source, null, clearSource = true))
        assertEquals(before, file.readText())
    }

    @Test
    fun clearFails_afterArchiveIsWritten() {
        val (real, file) = sourceWith(a, b)
        val before = file.readText()
        val target = newTarget()

        val result = ArchiveTransaction.run(context, FailingSource(real, clearFails = true), target, clearSource = true)

        assertEquals(ArchiveTxResult.ClearFailed, result)
        assertTrue("归档件已写成——数据有去处", target.exists())
        assertEquals(before, target.readText())
        assertEquals("源原样", before, file.readText())
    }

    @Test
    fun nothingToArchive_headerOnlyOrBlank_noArchiveNoClear() {
        val (headerOnly, _) = sourceWith()
        assertEquals(ArchiveTxResult.NothingToArchive, ArchiveTransaction.run(context, headerOnly, newTarget(), clearSource = true))
        assertEquals(MarkdownFormatter.FILE_HEADER, headerOnly.readAll())

        val blank = File(tmp.root, "blank.md").apply { writeText("") }
        assertEquals(ArchiveTxResult.NothingToArchive, ArchiveTransaction.run(context, FileBasedMarkdownFile(context, blank), newTarget(), clearSource = true))
        assertEquals(listOf("blank.md", "source.md"), tmp.root.listFiles()!!.map { it.name }.sorted())
    }

    // ---------- 并发：事务期间插入的条目不丢 ----------

    @Test
    fun appendArrivingDuringTransaction_isNeverLost() {
        val (real, file) = sourceWith(a)
        val appended = CountDownLatch(1)
        val appendWasBlocked = AtomicBoolean(false)
        // 事务读到源的那一刻，另一线程（模拟分享接收）发起追加：它必须等到事务结束
        val source = object : MarkdownFileOperations by real {
            override fun readAllWithStatus(): ReadResult {
                val snapshot = real.readAllWithStatus()
                Thread {
                    try {
                        real.append("分享来的")
                    } finally {
                        appended.countDown()
                    }
                }.start()
                appendWasBlocked.set(!appended.await(400, TimeUnit.MILLISECONDS))
                return snapshot
            }

            override fun clear(): Boolean = real.clear()
        }
        val target = newTarget()

        val result = ArchiveTransaction.run(context, source, target, clearSource = true)

        assertEquals(ArchiveTxResult.Archived(target, cleared = true), result)
        assertTrue("并发追加被全局锁挡到事务结束", appendWasBlocked.get())
        assertTrue(appended.await(5, TimeUnit.SECONDS))
        assertEquals("归档件里是事务读到的内容", listOf("甲"), EntryParser.parse(target.readText()).map { it.content })
        assertEquals("事务之后落进来的条目留在源里——不在归档件里就被清空的事不再发生", listOf("分享来的"),
            EntryParser.parse(file.readText()).map { it.content })
    }

    // ---------- 自定义目录（SAF）源 ----------

    @Test
    fun safSource_archiveAndClear_clearsThroughSoftRecovery() {
        var text = ""
        val io = object : SafDocumentIo {
            override fun read(): String? = text
            override fun write(content: String): Boolean = run { text = content; true }
            override fun exists(): Boolean = true
        }
        val source = SafMarkdownFile(io, tmp.root, 99) {}
        assertTrue(source.initHeader())
        assertTrue(source.appendEntry(a.first, a.second))
        val target = newTarget()

        val result = ArchiveTransaction.run(context, source, target, clearSource = true)

        assertEquals(ArchiveTxResult.Archived(target, cleared = true), result)
        assertEquals(MarkdownFormatter.FILE_HEADER, text)
        assertEquals(listOf("甲"), EntryParser.parse(target.readText()).map { it.content })
    }
}

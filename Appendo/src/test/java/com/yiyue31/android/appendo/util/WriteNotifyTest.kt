package com.yiyue31.android.appendo.util

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/**
 * 写后通知矩阵（批次二 S7，TD-063 余项／TD-064；TC-056 的 JVM 辅助腿）：
 * 基类 7 个共享写方法＋`writeAll`／`clear` 在**写盘成功之后**各通知一次；读失败中止、写失败、
 * 免写、`initHeader` 两种落盘、SAF 读路径回滚均不通知；`onWritten` 回调抛异常不逆转写成功返回值
 * （Δ6）；不带回调的句柄一切照常。两后端各跑一遍同一矩阵（经 [BaseMarkdownFile] 的模板收口，
 * 断言在两后端上等价成立）。
 *
 * 纯 JVM：FileBased 走真实临时文件＋[FlakyFileIo] 注入写失败；SAF 走 [FakeSafIo]＋真恢复件。
 */
class WriteNotifyTest {

    @get:Rule
    val tmp = TemporaryFolder()

    // ---------- FileBased 后端 ----------

    private class Counting {
        var count = 0
        fun bump() { count++ }
    }

    private fun fileMd(notified: Counting): FileBasedMarkdownFile {
        val file = File(tmp.root, "notes.md")
        return FileBasedMarkdownFile(file, onWritten = { notified.bump() })
    }

    private fun flakyFileMd(notified: Counting, io: FlakyFileIo): FileBasedMarkdownFile {
        val file = File(tmp.root, "notes.md")
        return FileBasedMarkdownFile(file, io, onWritten = { notified.bump() })
    }

    @Test
    fun fileBased_writeSuccess_notifiesOnce_perOperation() {
        val n = Counting()
        val md = fileMd(n)
        assertTrue(md.initHeader()) // 建文件落盘——initHeader 不通知（D3）
        assertEquals("initHeader 建文件不通知", 0, n.count)

        assertTrue(md.append("a")); assertEquals("append 写成功通知一次", 1, n.count)
        assertTrue(md.appendEntry("2026-01-01 00:00:00.000", "b")); assertEquals(2, n.count)
        assertTrue(md.appendReturningTimestamp("c") != null); assertEquals(3, n.count)
        assertTrue(md.appendMissingEntries(listOf(ParsedEntry("2026-01-02 00:00:00.000", "d"))) != null); assertEquals(4, n.count)
        assertTrue(md.deleteEntries(setOf(EntryKey("2026-01-01 00:00:00.000", "b"))) == 1); assertEquals(5, n.count)
        assertTrue(md.updateEntry(EntryKey("2026-01-02 00:00:00.000", "d"), "d2")); assertEquals(6, n.count)
        assertTrue(md.writeAll("# Appendo\n")); assertEquals("writeAll 写成功通知一次", 7, n.count)
        assertTrue(md.clear()); assertEquals("clear 写成功通知一次", 8, n.count)
    }

    @Test
    fun fileBased_freeWritesAndFailures_doNotNotify() {
        val n = Counting()
        val io = FlakyFileIo()
        val md = flakyFileMd(n, io)
        assertTrue(md.initHeader())
        md.appendEntry("2026-01-01 00:00:00.000", "a")
        n.count = 0 // setup 的追加成功已通知一次——下面从零数

        // 免写：无命中／未命中／全部已存在——不通知（Δ1）
        assertEquals(0, md.deleteEntries(setOf(EntryKey("2026-01-01 00:00:00.000", "不存在"))))
        assertFalse(md.updateEntry(EntryKey("2026-01-01 00:00:00.000", "不存在"), "x"))
        assertEquals(
            AppendBatchResult(added = 0, skipped = 1),
            md.appendMissingEntries(listOf(ParsedEntry("2026-01-01 00:00:00.000", "a")))
        )
        assertEquals("免写三情形零通知", 0, n.count)

        // 写失败（拒 rename＋拒覆写）：不通知
        io.failRename = true
        io.failOverwrite = true
        try {
            assertFalse(md.append("b"))
            assertFalse(md.clear())
            assertEquals("写失败零通知", 0, n.count)
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }

        // 恢复后写成功：照常通知
        assertTrue(md.append("b"))
        assertEquals(1, n.count)
    }

    @Test
    fun fileBased_initHeaderOnBlankFile_writesButDoesNotNotify() {
        val n = Counting()
        val md = fileMd(n)
        assertTrue(md.initHeader()) // 建文件
        assertEquals(0, n.count)
        assertTrue(md.initHeader()) // 已有文件头：不写
        assertEquals(0, n.count)
        md.writeAll("") // 清成空白
        assertEquals("writeAll 成功通知（本次写的是空串）", 1, n.count)
        n.count = 0
        assertTrue(md.initHeader()) // 空白→补文件头（第二种落盘）——D3：不通知
        assertEquals("initHeader 补文件头不通知", 0, n.count)
    }

    @Test
    fun fileBased_callbackThrowing_doesNotFlipWriteResult() {
        val md = FileBasedMarkdownFile(File(tmp.root, "notes.md"), onWritten = { error("callback boom") })
        assertTrue(md.initHeader())
        // 回调抛异常：写已成功，返回值不得被逆转（runCatching 隔离，Δ6）
        assertTrue(md.append("a"))
        assertEquals(listOf("a"), EntryParser.parse(md.readAll()).map { it.content })
        assertTrue(md.writeAll("# Appendo\n"))
        assertTrue(md.clear())
    }

    @Test
    fun fileBased_noCallback_behavesAsBefore() {
        val md = FileBasedMarkdownFile(File(tmp.root, "notes.md"))
        assertTrue(md.initHeader())
        assertTrue(md.append("a"))
        assertEquals(listOf("a"), EntryParser.parse(md.readAll()).map { it.content })
    }

    // ---------- SAF 后端 ----------

    private class FakeSafIo(var text: String? = "") : SafDocumentIo {
        var writable = true
        var failNextWrites = 0
        var writes = mutableListOf<String>()
        override fun read(): String? = text
        override fun write(content: String): Boolean {
            if (!writable) return false
            if (failNextWrites > 0) { failNextWrites--; return false }
            writes += content
            text = content
            return true
        }
        override fun exists(): Boolean = true
    }

    private fun safMd(notified: Counting, io: FakeSafIo): SafMarkdownFile =
        SafMarkdownFile(
            io, tmp.root, SafRecoveryFiles.prefixFor("content://notify-test"),
            legacyRecoveryPrefix = SafRecoveryFiles.legacyPrefixFor(123),
            onWritten = { notified.bump() },
            syncDirectory = {}
        )

    @Test
    fun saf_writeSuccess_notifiesOnce_perOperation() {
        val n = Counting()
        val io = FakeSafIo("# Appendo\n")
        val md = safMd(n, io)

        assertTrue(md.append("a")); assertEquals(1, n.count)
        assertTrue(md.appendEntry("2026-01-01 00:00:00.000", "b")); assertEquals(2, n.count)
        assertTrue(md.appendReturningTimestamp("c") != null); assertEquals(3, n.count)
        assertTrue(md.appendMissingEntries(listOf(ParsedEntry("2026-01-02 00:00:00.000", "d"))) != null); assertEquals(4, n.count)
        assertTrue(md.deleteEntries(setOf(EntryKey("2026-01-01 00:00:00.000", "b"))) == 1); assertEquals(5, n.count)
        assertTrue(md.updateEntry(EntryKey("2026-01-02 00:00:00.000", "d"), "d2")); assertEquals(6, n.count)
        assertTrue(md.writeAll("# Appendo\n")); assertEquals(7, n.count)
        assertTrue(md.clear()); assertEquals(8, n.count)
    }

    @Test
    fun saf_readFailureAbortsWrite_noNotification() {
        val n = Counting()
        val io = FakeSafIo(null) // 读失败＝写入中止
        val md = safMd(n, io)

        assertFalse(md.append("a"))
        assertEquals(null, md.appendReturningTimestamp("x"))
        assertFalse(md.appendEntry("2026-01-01 00:00:00.000", "x"))
        assertEquals(null, md.appendMissingEntries(listOf(ParsedEntry("2026-01-01 00:00:00.000", "x"))))
        assertEquals(null, md.deleteEntries(setOf(EntryKey("x", "x"))))
        assertFalse(md.updateEntry(EntryKey("x", "x"), "y"))
        assertFalse(md.writeAll("z"))
        assertFalse(md.clear())
        assertTrue("SAF 读失败早退：全矩阵零写入", io.writes.isEmpty())
        assertEquals("SAF 读失败早退：全矩阵零通知", 0, n.count)
    }

    @Test
    fun saf_clearWriteFailure_doesNotNotify() {
        val n = Counting()
        val io = FakeSafIo("# Appendo\n")
        val md = safMd(n, io)
        io.writable = false

        assertFalse(md.clear())
        assertEquals("clear 写失败不通知", 0, n.count)
    }

    @Test
    fun saf_recoveryRollbackOnRead_doesNotNotify() {
        val n = Counting()
        val io = FakeSafIo("半写内容")
        val md = safMd(n, io)
        // 摆一个待回滚对：读时先回滚再读——回滚不是「写盘成功」，不通知（D3）
        val bak = SafRecoveryFiles.backup(tmp.root, SafRecoveryFiles.prefixFor("content://notify-test"))
        val pending = SafRecoveryFiles.pending(tmp.root, SafRecoveryFiles.prefixFor("content://notify-test"))
        bak.writeText("# Appendo\n完整内容")
        pending.writeText(bak.length().toString())

        val result = md.readAllWithStatus()

        assertTrue("回滚已发生", result.recovered)
        assertEquals("读路径回滚不通知", 0, n.count)
    }
}

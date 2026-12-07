package com.yiyue31.android.appendo.util

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/**
 * 双后端经 [BaseMarkdownFile] 的等价契约（批次二 S4/S8，TD-066 ①；TC-117 的 JVM 辅助腿）：
 * 同一组输入下，FileBased 与 SAF 在共享算法上的**返回值与主文档字节相同**（算法在基类只写
 * 一遍的正面验收）；免写三情形两后端都零写入；`appendReturningTimestamp` 两后端都严格单调
 * （SAF 侧此前无此族用例）；读失败与写失败的返回语义相同。
 *
 * 等价性比对只含**确定性**操作（显式时间戳／固定输入）——`append` 的 now 时间戳跨后端比对会
 * 被毫秒边界打断，只测其单调性。SAF 侧主文档是内存实现 [FakeSafIo]；FileBased 走真实临时目录
 * ＋[FlakyFileIo] 计数。
 */
class BaseMarkdownFileTest {

    @get:Rule
    val tmp = TemporaryFolder()

    /** 内存 SAF 文档（与 SafMarkdownFileTest 同款；免写断言用 writes 计数）。 */
    private class FakeSafIo(var text: String? = "") : SafDocumentIo {
        var writable = true
        val writes = mutableListOf<String>()
        override fun read(): String? = text
        override fun write(content: String): Boolean {
            if (!writable) return false
            writes += content
            text = content
            return true
        }
        override fun exists(): Boolean = true
    }

    private val header = MarkdownFormatter.FILE_HEADER
    private val tsA = "2026-07-20 09:00:00.000"
    private val tsB = "2026-07-20 10:00:00.000"
    private val entryA = EntryParser.format(tsA, "甲")

    private class Backend(
        val md: BaseMarkdownFile,
        val mainContent: () -> String,
        val tempWrites: () -> Int,
        val mainWrites: () -> Int
    )

    /** FileBased 后端：真实临时目录＋FlakyFileIo 计数（免写格断言零临时件写入）。 */
    private fun fileBackend(): Backend {
        val io = FlakyFileIo()
        val file = File(tmp.root, "fb.md")
        val md = FileBasedMarkdownFile(file, io)
        return Backend(
            md,
            mainContent = { if (file.exists()) file.readText() else "" },
            tempWrites = { io.tempWrites },
            mainWrites = { io.overwrites }
        )
    }

    /** SAF 后端：内存主文档＋真恢复件目录。 */
    private fun safBackend(text: String = header): Pair<Backend, FakeSafIo> {
        val io = FakeSafIo(text)
        val md = SafMarkdownFile(io, tmp.root, SafRecoveryFiles.prefixFor("content://contract-test"), syncDirectory = {})
        return Backend(
            md,
            mainContent = { io.text ?: "" },
            tempWrites = { io.writes.size },
            mainWrites = { io.writes.size }
        ) to io
    }

    // ---------- 共享算法等价（返回值＋主文档字节） ----------

    @Test
    fun sharedAlgorithms_sameInputs_sameReturnValues_sameMainBytes() {
        val fb = fileBackend()
        val (saf, _) = safBackend()
        assertTrue(fb.md.initHeader())
        assertTrue(saf.md.initHeader())

        // appendEntry（显式时间戳）
        assertEquals("appendEntry 返回值", saf.md.appendEntry(tsA, "甲"), fb.md.appendEntry(tsA, "甲"))
        assertEquals("appendEntry 后主文档字节", saf.mainContent(), fb.mainContent())

        // updateEntry
        assertEquals("updateEntry 返回值", saf.md.updateEntry(EntryKey(tsA, "甲"), "甲改"), fb.md.updateEntry(EntryKey(tsA, "甲"), "甲改"))
        assertEquals("updateEntry 后主文档字节", saf.mainContent(), fb.mainContent())

        // appendMissingEntries
        val batch = listOf(ParsedEntry(tsB, "乙"), ParsedEntry(tsB, "乙"))
        assertEquals("appendMissingEntries 返回值", saf.md.appendMissingEntries(batch), fb.md.appendMissingEntries(batch))
        assertEquals("appendMissingEntries 后主文档字节", saf.mainContent(), fb.mainContent())

        // deleteEntries
        val keys = setOf(EntryKey(tsA, "甲改"))
        assertEquals("deleteEntries 返回值", saf.md.deleteEntries(keys), fb.md.deleteEntries(keys))
        assertEquals("deleteEntries 后主文档字节", saf.mainContent(), fb.mainContent())

        // writeAll / clear
        val probe = header + entryA
        assertEquals("writeAll 返回值", saf.md.writeAll(probe), fb.md.writeAll(probe))
        assertEquals("writeAll 后主文档字节", saf.mainContent(), fb.mainContent())
        assertEquals("clear 返回值", saf.md.clear(), fb.md.clear())
        assertEquals("clear 后主文档字节", saf.mainContent(), fb.mainContent())
    }

    // ---------- 免写三情形：两后端都零写入（Δ1 的正面钉法） ----------

    @Test
    fun freeWrites_zeroWrites_onBothBackends() {
        val fb = fileBackend()
        val (saf, safIo) = safBackend()
        assertTrue(fb.md.initHeader())
        assertTrue(saf.md.initHeader())
        fb.md.appendEntry(tsA, "甲")
        saf.md.appendEntry(tsA, "甲")
        val fbWritesBefore = fb.tempWrites()
        val safWritesBefore = safIo.writes.size

        // 无命中删除
        assertEquals(0, fb.md.deleteEntries(setOf(EntryKey(tsA, "不存在"))))
        assertEquals(0, saf.md.deleteEntries(setOf(EntryKey(tsA, "不存在"))))
        // 未命中编辑
        assertFalse(fb.md.updateEntry(EntryKey(tsA, "不存在"), "x"))
        assertFalse(saf.md.updateEntry(EntryKey(tsA, "不存在"), "x"))
        // 全部已存在
        assertEquals(
            AppendBatchResult(0, 1),
            fb.md.appendMissingEntries(listOf(ParsedEntry(tsA, "甲")))
        )
        assertEquals(
            AppendBatchResult(0, 1),
            saf.md.appendMissingEntries(listOf(ParsedEntry(tsA, "甲")))
        )

        assertEquals("FileBased 免写零临时件写入", fbWritesBefore, fb.tempWrites())
        assertEquals("SAF 免写零主文档写入", safWritesBefore, safIo.writes.size)
    }

    // ---------- 时间戳单调（SAF 侧此前缺这一族） ----------

    @Test
    fun appendReturningTimestamp_strictlyMonotonic_onBothBackends() {
        val fb = fileBackend()
        val (saf, _) = safBackend()
        fb.md.initHeader()
        saf.md.initHeader()

        // 时间戳经 Instant 比较（字符串序在跨日边界会错序；时区每次读取，TD-034 同口径）
        val fb1 = EntryParser.parseTimestampToInstant(fb.md.appendReturningTimestamp("a")!!)!!
        val fb2 = EntryParser.parseTimestampToInstant(fb.md.appendReturningTimestamp("b")!!)!!
        assertTrue("FileBased 连续追加严格递增", fb2.isAfter(fb1))
        val fb3 = EntryParser.parseTimestampToInstant(fb.md.appendReturningTimestamp("c")!!)!!
        assertTrue(fb3.isAfter(fb2))

        val s1 = EntryParser.parseTimestampToInstant(saf.md.appendReturningTimestamp("a")!!)!!
        val s2 = EntryParser.parseTimestampToInstant(saf.md.appendReturningTimestamp("b")!!)!!
        assertTrue("SAF 连续追加严格递增（本族首个用例）", s2.isAfter(s1))
    }

    // ---------- 读失败／写失败：返回语义相同 ----------

    @Test
    fun readFailure_sameFailedSemantics_onBothBackends() {
        val fbIo = FlakyFileIo()
        val dirAsFile = File(tmp.root, "occupied") // 路径占为目录＝读失败（Windows 适配先例）
        dirAsFile.mkdirs()
        val fb = FileBasedMarkdownFile(dirAsFile, fbIo)
        val (saf, safIo) = safBackend()
        safIo.text = null // SAF 读不到 ≠ 空文档（TD-012）

        assertTrue(fb.readAllWithStatus().failed)
        assertTrue(saf.md.readAllWithStatus().failed)
        assertEquals("", fb.readAllWithStatus().content)
        assertEquals("", saf.md.readAllWithStatus().content)

        // 读失败中止写入（null/false）、不产生任何写痕迹
        assertNull(fb.appendReturningTimestamp("x"))
        assertNull(saf.md.appendReturningTimestamp("x"))
        assertFalse(fb.appendEntry(tsA, "x"))
        assertFalse(saf.md.appendEntry(tsA, "x"))
        assertEquals(0, fbIo.tempWrites)
        assertTrue(safIo.writes.isEmpty())
    }

    @Test
    fun writeFailure_sameFailureSemantics_onBothBackends() {
        // 先在可写状态下铺好内容，再打开写失败——删除须有命中才走到写入段
        val fbIo = FlakyFileIo()
        val fb = FileBasedMarkdownFile(File(tmp.root, "fb.md"), fbIo)
        assertTrue(fb.initHeader())
        assertTrue(fb.appendEntry(tsA, "甲"))
        fbIo.failRename = true
        fbIo.failOverwrite = true

        val (saf, safIo) = safBackend()
        assertTrue(saf.md.initHeader())
        assertTrue(saf.md.appendEntry(tsA, "甲"))
        safIo.writable = false

        assertEquals("append 写失败同为 false", saf.md.append("x"), fb.append("x"))
        assertNull("命中删除的写失败同为 null（≠ 0）", fb.deleteEntries(setOf(EntryKey(tsA, "甲"))))
        assertNull(saf.md.deleteEntries(setOf(EntryKey(tsA, "甲"))))
        assertFalse("clear 写失败同为 false", fb.clear())
        assertFalse(saf.md.clear())
    }
}

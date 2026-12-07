package com.yiyue31.android.appendo.util

import android.content.Context
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.mockito.kotlin.mock
import java.io.File

/**
 * FileBasedMarkdownFile 数据完整性补充（架构评审批次一）：按 key 的单条编辑与删除（specs 110）、
 * 批量追加（TD-059）、临时件命名与精确清理（TD-074）、`initHeader` 失败不抛（TD-076）。
 * 纯 JVM：mock Context＋真实临时目录（沿 FileBasedMarkdownFileTest 先例）。
 */
class FileBasedMarkdownFileIntegrityTest {

    @get:Rule
    val tmp = TemporaryFolder()

    private val context: Context = mock()

    private val sameTs = "2026-08-31 09:00:00.000"

    /** 造一个含「同时间戳、内容不同」两条的文件，返回句柄。 */
    private fun fileWithSameTsPair(): FileBasedMarkdownFile {
        val md = newFile()
        assertTrue(md.initHeader())
        assertTrue(md.appendEntry(sameTs, "甲"))
        assertTrue(md.appendEntry(sameTs, "乙"))
        return md
    }

    private fun newFile(
        name: String = "notes.md",
        io: FileBasedDocumentIo = RealFileBasedDocumentIo
    ): FileBasedMarkdownFile = FileBasedMarkdownFile(context, File(tmp.root, name), io)

    /** 第一条（甲）在文件里的全部字节——从文件头到第二条条目块之前。 */
    private fun prefixUpToSecondEntry(content: String): String {
        val secondBlock = EntryParser.format(sameTs, "乙")
        return content.substring(0, content.indexOf(secondBlock))
    }

    // ---------- specs 110：按 key 的单条编辑与删除 ----------

    @Test
    fun updateEntry_byKey_sameTimestamp_editsOnlyTheAddressedEntry() {
        val md = fileWithSameTsPair()
        val before = md.readAll()

        assertTrue(md.updateEntry(EntryKey(sameTs, "乙"), "乙改"))

        val after = md.readAll()
        val entries = EntryParser.parse(after)
        assertEquals(listOf("甲", "乙改"), entries.map { it.content })
        assertEquals("时间戳不变", listOf(sameTs, sameTs), entries.map { it.rawTimestamp })
        assertTrue("未被操作的那条逐字节不变", after.startsWith(prefixUpToSecondEntry(before)))
    }

    @Test
    fun deleteEntry_byKey_sameTimestamp_deletesOnlyTheAddressedEntry() {
        val md = fileWithSameTsPair()
        val before = md.readAll()

        assertTrue(md.deleteEntry(EntryKey(sameTs, "乙")))

        val after = md.readAll()
        assertEquals(listOf("甲"), EntryParser.parse(after).map { it.content })
        assertTrue("未被操作的那条逐字节不变", after.startsWith(prefixUpToSecondEntry(before)))

        assertTrue(md.deleteEntry(EntryKey(sameTs, "甲")))
        assertEquals("全删归一化", MarkdownFormatter.FILE_HEADER, md.readAll())
    }

    @Test
    fun deleteEntry_byKey_exactDuplicates_deletesAll() {
        val md = newFile()
        md.initHeader()
        md.appendEntry(sameTs, "相同")
        md.appendEntry(sameTs, "相同")
        assertEquals(2, EntryParser.parse(md.readAll()).size)

        assertTrue(md.deleteEntry(EntryKey(sameTs, "相同")))

        assertEquals("完全相同的重复条目按 key 全删（102(b)）", 0, EntryParser.parse(md.readAll()).size)
        assertEquals(MarkdownFormatter.FILE_HEADER, md.readAll())
    }

    @Test
    fun updateEntry_byKey_exactDuplicates_editsTheFirst() {
        val md = newFile()
        md.initHeader()
        md.appendEntry(sameTs, "相同")
        md.appendEntry(sameTs, "相同")

        assertTrue(md.updateEntry(EntryKey(sameTs, "相同"), "改后"))

        assertEquals(listOf("改后", "相同"), EntryParser.parse(md.readAll()).map { it.content })
    }

    @Test
    fun updateEntry_byKey_keyMiss_returnsFalse_withoutFallbackToTimestamp() {
        val md = fileWithSameTsPair()
        val before = md.readAll()
        // 时间戳在、内容已不同：不降级为按时间戳命中
        assertFalse(md.updateEntry(EntryKey(sameTs, "已被改掉的内容"), "x"))
        assertEquals("文件逐字节不变", before, md.readAll())
    }

    @Test
    fun deleteEntry_byKey_keyMiss_returnsFalse_withoutFallbackToTimestamp() {
        val md = fileWithSameTsPair()
        val before = md.readAll()
        assertFalse(md.deleteEntry(EntryKey(sameTs, "已被改掉的内容")))
        assertEquals(before, md.readAll())
    }

    @Test
    fun updateEntry_byKey_readFailure_returnsFalse_nothingWritten() {
        // 读失败注入：路径占为目录（Windows 先例）
        val path = File(tmp.root, "occupied")
        assertTrue(path.mkdirs())
        val md = FileBasedMarkdownFile(context, path)
        assertFalse(md.updateEntry(EntryKey(sameTs, "甲"), "x"))
        assertTrue(path.listFiles()!!.isEmpty())
    }

    // ---------- TD-059：批量追加 ----------

    @Test
    fun appendMissingEntries_dedupsAndCounts_preservesTimestamps() {
        val md = newFile()
        md.initHeader()
        md.appendEntry("2026-01-01 10:00:00", "旧秒级")
        val before = md.readAll()

        val result = md.appendMissingEntries(
            listOf(
                ParsedEntry("2026-01-02 09:00:00.000", "b"),
                ParsedEntry("2026-01-01 10:00:00", "旧秒级"),
                ParsedEntry("2026-01-02 09:00:00.000", "b"),
                ParsedEntry("2026-01-03 09:00:00.000", "c")
            )
        )

        assertEquals(AppendBatchResult(added = 2, skipped = 2), result)
        val entries = EntryParser.parse(md.readAll())
        assertEquals(listOf("旧秒级", "b", "c"), entries.map { it.content })
        assertEquals("原时间戳原样（秒级不补毫秒）", listOf("2026-01-01 10:00:00", "2026-01-02 09:00:00.000", "2026-01-03 09:00:00.000"),
            entries.map { it.rawTimestamp })
        assertTrue("既有内容逐字节不变（纯追加）", md.readAll().startsWith(before))
    }

    @Test
    fun appendMissingEntries_allPresent_returnsZeroAdded_withoutWrite() {
        val md = newFile()
        md.initHeader()
        md.appendEntry("2026-01-01 10:00:00.000", "a")
        val before = md.readAll()
        assertEquals(AppendBatchResult(0, 1), md.appendMissingEntries(listOf(ParsedEntry("2026-01-01 10:00:00.000", "a"))))
        assertEquals(before, md.readAll())
    }

    @Test
    fun appendMissingEntries_readFailure_returnsNull_nothingWritten() {
        val path = File(tmp.root, "occupied")
        assertTrue(path.mkdirs())
        assertNull(FileBasedMarkdownFile(context, path).appendMissingEntries(listOf(ParsedEntry("2026-01-01 10:00:00.000", "a"))))
        assertTrue(path.listFiles()!!.isEmpty())
    }

    @Test
    fun appendMissingEntries_writeFailure_returnsNull_contentIntact_thenRetrySucceeds() {
        // 写失败注入（TD-084，经 I/O 缝）：拒 rename＋拒退化覆写——三平台确定性生效，
        // 替代原「文件置只读」注入（POSIX 上 rename 可替换只读目标、注入不生效）。
        val io = FlakyFileIo()
        val md = newFile(io = io)
        md.initHeader()
        md.appendEntry("2026-01-01 10:00:00.000", "a")
        val file = md.file
        val before = file.readText()
        val renamesBefore = io.renames
        val overwritesBefore = io.overwrites
        io.failRename = true
        io.failOverwrite = true
        try {
            assertNull("写失败＝操作未发生（全有或全无）", md.appendMissingEntries(listOf(ParsedEntry("2026-01-01 11:00:00.000", "b"))))
            assertEquals(before, file.readText())
            assertTrue("改名路径被真实触发", io.renames > renamesBefore)
            assertTrue("退化覆写路径被真实触发", io.overwrites > overwritesBefore)
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }
        assertEquals(AppendBatchResult(1, 0), md.appendMissingEntries(listOf(ParsedEntry("2026-01-01 11:00:00.000", "b"))))
    }

    // ---------- TD-074：临时件命名与清理 ----------

    @Test
    fun tempFile_suffixIsNotMarkdown() {
        assertFalse("带 .md 后缀的临时件会被主题列表当成文档", FileBasedMarkdownFile.TEMP_SUFFIX.endsWith(".md"))
        assertEquals(".tmp", FileBasedMarkdownFile.TEMP_SUFFIX)
    }

    @Test
    fun tempFileMatcher_recognizesOwnTempFilesOnly() {
        val name = "X.md"
        assertTrue(FileBasedMarkdownFile.isTempFileOf(name, "X.md.tmp_123.tmp"))
        assertTrue(FileBasedMarkdownFile.isTempFileOf(name, "X.md.tmp_-456.tmp"))
        assertFalse("旧命名的 .md 临时件是合法主题名的形态，不按规则清理", FileBasedMarkdownFile.isTempFileOf(name, "X.md.tmp_123.md"))
        assertFalse("名为 X.md.tmp… 的主题文档", FileBasedMarkdownFile.isTempFileOf(name, "X.md.tmp_123.md.md"))
        assertFalse(FileBasedMarkdownFile.isTempFileOf(name, "X.md.tmp_notes.md"))
        assertFalse("别的文件的临时件", FileBasedMarkdownFile.isTempFileOf(name, "X.md2.tmp_1.tmp"))
        assertFalse(FileBasedMarkdownFile.isTempFileOf(name, "X.md.tmp_1.tmp.bak"))
    }

    @Test
    fun atomicWrite_cleansOwnOrphan_only_andLeavesPrefixAllyDocuments() {
        val md = newFile("X.md")
        val orphan = File(tmp.root, "X.md.tmp_123.tmp").apply { writeText("half written") }
        // 名为「X.md.tmp_notes」的合法主题文档：旧的前缀扫删（X.md.tmp*）会把它整文件删掉
        val lookAlike = File(tmp.root, "X.md.tmp_notes.md").apply { writeText("# Appendo\n\n---\n\n## 2026-01-01 00:00:00.000\n\n别人的笔记\n\n---\n") }
        val lookAlikeBytes = lookAlike.readBytes()
        val otherOrphan = File(tmp.root, "Y.md.tmp_9.tmp").apply { writeText("not mine") }

        assertTrue(md.initHeader())
        assertTrue(md.append("a"))

        assertFalse("自己的崩溃残留被清理", orphan.exists())
        assertTrue("同前缀的合法文档原样", lookAlike.exists())
        assertTrue(lookAlikeBytes.contentEquals(lookAlike.readBytes()))
        assertTrue("别的文件的临时件不动", otherOrphan.exists())
        assertEquals("写完后不留临时件", listOf("X.md", "X.md.tmp_notes.md", "Y.md.tmp_9.tmp"), tmp.root.listFiles()!!.map { it.name }.sorted())
    }

    // ---------- TD-076：initHeader 失败不抛 ----------

    @Test
    fun initHeader_cannotCreateFile_returnsFalseInsteadOfThrowing() {
        // 父路径是个普通文件：建不出目录也建不出文件（等价「外部存储不可写或已满」）
        val blocker = tmp.newFile("blocker")
        val md = FileBasedMarkdownFile(context, File(blocker, "notes.md"))
        assertFalse(md.initHeader())
    }
}

package com.yiyue31.android.appendo.util

import android.content.Context
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.mockito.kotlin.mock
import java.io.File

/**
 * FileBasedMarkdownFile 集成测试（T-008）：纯 JVM。
 *
 * 本环境 Robolectric 无法下载 android-all jar（SSL 握手失败），故改纯 JVM：
 * - Context 用 Mockito mock 占位（FileBasedMarkdownFile 不使用 context，仅存引用）。
 * - 文件操作用真实 java.io.File + 临时目录，atomicWrite 走真实 FS 经 [FileBasedDocumentIo] 缝；
 *   写失败注入用 [FlakyFileIo]（TD-084）——三平台确定性生效。
 *
 * 覆盖 atomicWrite、EntryParser 集成、毫秒时间戳、ZWSP 隔离、单调防碰撞、appendEntry/delete/update。
 */
class FileBasedMarkdownFileTest {

    private val context: Context = mock()
    private lateinit var file: File
    private val io = FlakyFileIo()
    private lateinit var md: FileBasedMarkdownFile

    @Before
    fun setup() {
        file = File.createTempFile("appendo-test-", ".md")
        file.delete() // 起始不存在
        md = FileBasedMarkdownFile(context, file, io)
    }

    @After
    fun teardown() {
        file.delete()
    }

    @Test
    fun initHeader_createsHeader() {
        assertTrue(md.initHeader())
        assertEquals("# Appendo\n", md.readAll())
    }

    @Test
    fun append_writesMillisecondTimestampAndContent() {
        md.initHeader()
        assertTrue(md.append("hello"))
        val content = md.readAll()
        assertTrue("应含毫秒时间戳行", content.contains(Regex("## \\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}\\.\\d{3}")))
        assertTrue(content.contains("hello"))
        assertEquals(1, EntryParser.countEntries(md.readAll()))
    }

    @Test
    fun appendTwice_monotonicTimestamps() {
        md.initHeader()
        md.append("a")
        md.append("b")
        val entries = EntryParser.parse(md.readAll())
        assertEquals(2, entries.size)
        val t1 = EntryParser.parseTimestampToInstant(entries[0].rawTimestamp)!!
        val t2 = EntryParser.parseTimestampToInstant(entries[1].rawTimestamp)!!
        assertTrue("第二条时间戳应严格大于第一条（单调）", t2.isAfter(t1))
    }

    @Test
    fun appendEntry_preservesGivenTimestamp() {
        md.initHeader()
        md.appendEntry("2020-01-01 00:00:00.000", "archived")
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("2020-01-01 00:00:00.000", entries[0].rawTimestamp)
    }

    @Test
    fun deleteEntry_removesTarget() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "first")
        md.appendEntry("2026-07-20 10:00:00.000", "second")
        assertTrue(md.deleteEntry(EntryKey("2026-07-20 09:00:00.000", "first")))
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("second", entries[0].content)
    }

    @Test
    fun deleteEntry_notFoundReturnsFalse() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        assertFalse(md.deleteEntry(EntryKey("1999-01-01 00:00:00.000", "x")))
    }

    @Test
    fun updateEntry_replacesContentKeepsTimestamp() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "old")
        assertTrue(md.updateEntry(EntryKey("2026-07-20 09:00:00.000", "old"), "new"))
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("2026-07-20 09:00:00.000", entries[0].rawTimestamp)
        assertEquals("new", entries[0].content)
    }

    @Test
    fun append_isolatesCollisionContent() {
        md.initHeader()
        md.append("## 2020-01-01 00:00:00") // 内容恰好是时间戳格式
        val entries = EntryParser.parse(md.readAll())
        assertEquals("不被误切为两条", 1, entries.size)
        assertEquals("## 2020-01-01 00:00:00", entries[0].content) // 还原原文
    }

    @Test
    fun clear_resetsToHeader() {
        md.initHeader()
        md.append("x")
        md.clear()
        assertEquals("# Appendo\n", md.readAll())
    }

    @Test
    fun atomicWrite_leavesNoOrphanTmp() {
        md.initHeader()
        md.append("x")
        val parent = file.parentFile!!
        val orphans = parent.listFiles { f -> f.name.startsWith(file.name + ".tmp") }
        assertTrue("不应残留 tmp 文件", orphans?.isEmpty() ?: true)
    }

    // ==================== TD-012 读失败=空串 守卫 ====================
    // 场景模拟：file 路径为目录（exists()=true、读取必抛异常）= 「读失败但文件存在」。

    @Test
    fun readAllWithStatus_emptyFile_reportsNotFailed() {
        file.createNewFile() // 真空文件：不是读失败
        val result = md.readAllWithStatus()
        assertEquals("", result.content)
        assertFalse(result.failed)
        assertFalse(result.recovered)
    }

    @Test
    fun readAllWithStatus_readFailure_flagsFailed() {
        file.mkdirs()
        val result = md.readAllWithStatus()
        assertTrue("读失败必须置 failed", result.failed)
    }

    @Test
    fun append_readFailure_abortsWithoutRewrite() {
        file.mkdirs()
        assertFalse("读失败必须中止，禁止 header+新条目重写", md.append("x"))
        assertTrue("不应产生任何写入痕迹", file.listFiles()!!.isEmpty())
    }

    @Test
    fun appendEntry_readFailure_aborts() {
        file.mkdirs()
        assertFalse(md.appendEntry("2026-01-01 00:00:00.000", "x"))
        assertTrue(file.listFiles()!!.isEmpty())
    }

    @Test
    fun initHeader_readFailure_doesNotOverwrite() {
        file.mkdirs()
        assertFalse("读失败不得当空文件覆写", md.initHeader())
        assertTrue(file.listFiles()!!.isEmpty())
    }

    @Test
    fun append_separatorShapeContent_roundTrips() { // TD-015：--- / # Appendo 行不丢
        md.initHeader()
        assertTrue(md.append("---\n# Appendo 备忘\n正文"))
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("---\n# Appendo 备忘\n正文", entries[0].content)
    }

    @Test
    fun concurrentAppend_allEntriesPreserved_noInterleaving() { // TD-020①：全局锁并发回归
        md.initHeader()
        val threads = (1..2).map { t ->
            Thread {
                repeat(25) { md.append("线程$t-条目$it") }
            }
        }
        threads.forEach { it.start() }
        threads.forEach { it.join() }

        val entries = EntryParser.parse(md.readAll())
        assertEquals("50 条全部落盘（无丢失）", 50, entries.size)
        assertEquals("内容无重复/交错", 50, entries.map { it.content }.toSet().size)
        val instants = entries.map { EntryParser.parseTimestampToInstant(it.rawTimestamp) }
        assertTrue("时间戳全部可解析", instants.none { it == null })
        val ts = instants.filterNotNull()
        assertEquals("时间戳唯一（单调防碰撞跨线程也成立）", ts.size, ts.toSet().size)
        assertTrue("按文件序严格递增", ts.zipWithNext().all { (a, b) -> b.isAfter(a) })
    }

    @Test
    fun deleteEntry_sameTimestampDifferentContent_removesOnlyTheAddressedOne() { // specs 110：按 key 寻址
        md.initHeader()
        md.appendEntry("2026-08-31 09:00:00.000", "第一条")
        md.appendEntry("2026-08-31 09:00:00.000", "第二条")
        assertTrue(md.deleteEntry(EntryKey("2026-08-31 09:00:00.000", "第二条")))
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("删的是所点的那条（旧实现按时间戳命中首条，删成第一条）", "第一条", entries[0].content)
    }

    // ==================== appendReturningTimestamp（v1.3.x，specs 75 竞态消除） ====================

    @Test
    fun appendReturningTimestamp_roundTrips() {
        md.initHeader()
        val ts = md.appendReturningTimestamp("hello")
        assertNotNull("成功应返回新条目时间戳", ts)
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("返回 ts == 末条 rawTimestamp", ts, entries[0].rawTimestamp)
        assertEquals("末条 content == 追加内容", "hello", entries[0].content)
    }

    @Test
    fun appendReturningTimestamp_consecutiveCalls_uniqueTimestamps() { // 需求 36 单调唯一语义
        md.initHeader()
        val timestamps = listOf(
            md.appendReturningTimestamp("a"),
            md.appendReturningTimestamp("b"),
            md.appendReturningTimestamp("c")
        )
        assertTrue("全部成功", timestamps.none { it == null })
        assertEquals("连续调用 ts 唯一", 3, timestamps.filterNotNull().toSet().size)
    }

    @Test
    fun appendReturningTimestamp_readFailure_returnsNullWithoutWrite() {
        file.mkdirs()
        assertNull("读失败返回 null（⟺ 追加未发生）", md.appendReturningTimestamp("x"))
        assertTrue("不应产生任何写入痕迹", file.listFiles()!!.isEmpty())
    }

    // ==================== deleteEntries（T-02：批量删除原语，null ⟺ 操作未发生）====================

    @Test
    fun deleteEntries_deletesSelectedEntriesAndReturnsCount() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "first")
        md.appendEntry("2026-07-20 10:00:00.000", "second")
        md.appendEntry("2026-07-20 11:00:00.000", "third")
        val deleted = md.deleteEntries(
            setOf(
                EntryKey("2026-07-20 09:00:00.000", "first"),
                EntryKey("2026-07-20 11:00:00.000", "third")
            )
        )
        assertEquals("实删 2 条", 2, deleted)
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("second", entries[0].content)
    }

    @Test
    fun deleteEntries_emptyKeys_returnsZeroWithoutWrite() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        val before = file.readText()
        assertEquals("keys 空 → 0（非 null）", 0, md.deleteEntries(emptySet()))
        assertEquals("无命中不重写文件", before, file.readText())
    }

    @Test
    fun deleteEntries_readFailure_returnsNull_notZero() {
        // 读失败注入：路径为目录（沿用本文件既有 TD-012 注入先例；等价"源文件 setReadable(false)"
        // 意图——Windows 上 File 权限 API 不可靠，以实际可运行的等价注入为准）
        file.mkdirs()
        assertNull(
            "读失败返回 null（≠ 0），操作未发生（TD-012：读失败 ≠ 空文件）",
            md.deleteEntries(setOf(EntryKey("2026-07-20 09:00:00.000", "x")))
        )
        assertTrue("不应产生任何写入痕迹", file.listFiles()!!.isEmpty())
    }

    @Test
    fun deleteEntries_writeFailure_returnsNull_notZero_thenRetrySucceeds() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        md.appendEntry("2026-07-20 10:00:00.000", "y")
        val keys = setOf(EntryKey("2026-07-20 09:00:00.000", "x"))
        val before = file.readText()
        // 写失败注入（TD-084，经 I/O 缝）：拒 rename＋拒退化覆写——确定性复刻「目标不可写」的
        // 两步全失败路径（原「文件置只读」注入在 POSIX 上 rename 可替换只读目标、空转）；
        // 真机目录级 chmod（89(c)）另行覆盖。
        val renamesBefore = io.renames
        val overwritesBefore = io.overwrites
        io.failRename = true
        io.failOverwrite = true
        try {
            assertNull("写失败返回 null（≠ 0）", md.deleteEntries(keys))
            assertEquals("写未发生：内容原样", before, file.readText())
            assertTrue("改名路径被真实触发", io.renames > renamesBefore)
            assertTrue("退化覆写路径被真实触发（防只拒改名时覆写成功变假绿）", io.overwrites > overwritesBefore)
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }
        // 恢复权限后同 keys 重试：成功且计数正确（幂等——失败时操作未发生，从原内容删起）
        assertEquals(1, md.deleteEntries(keys))
        val entries = EntryParser.parse(md.readAll())
        assertEquals(1, entries.size)
        assertEquals("y", entries[0].content)
        // 同 keys 再删：无命中 → 0（非 null、不重复计）
        assertEquals(0, md.deleteEntries(keys))
    }

    @Test
    fun deleteEntries_deleteAll_normalizesFileToFileHeader() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        md.appendEntry("2026-07-20 10:00:00.000", "y")
        val keys = EntryParser.parse(md.readAll()).map { EntryKey.of(it) }.toSet()
        assertEquals(2, md.deleteEntries(keys))
        assertEquals("全删归一化：文件恰为 # Appendo\\n（89(m)，无残留 ---）", "# Appendo\n", md.readAll())
    }

    // ==================== N-1：append 写失败专项注入（v1.6.1 质量批，TC-010 措辞还原）====================
    // 注入配方（TD-084 起经 I/O 缝）：FlakyFileIo 拒 rename＋拒退化覆写 → atomicWrite false；
    // 三平台确定性生效。真机目录级 chmod（89(c)）与 SAF 变体（N-2）另行覆盖。

    @Test
    fun append_writeFailure_returnsFalse_contentIntact_thenRetrySucceeds() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        md.appendEntry("2026-07-20 10:00:00.000", "y")
        val before = file.readText()
        val renamesBefore = io.renames
        val overwritesBefore = io.overwrites
        io.failRename = true
        io.failOverwrite = true
        try {
            assertFalse("写失败返回 false", md.append("z"))
            assertEquals("写未发生：内容原样（temp+fsync+rename 失败不破坏原文件）", before, file.readText())
            assertTrue("改名路径被真实触发", io.renames > renamesBefore)
            assertTrue("退化覆写路径被真实触发", io.overwrites > overwritesBefore)
            val orphans = file.parentFile!!.listFiles { f -> f.name.startsWith(file.name + ".tmp") }
            assertTrue("失败后不残留孤儿 tmp（确定性：临时件真的建出来了，由 atomicWrite catch 清掉）", orphans?.isEmpty() ?: true)
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }
        // 恢复权限后重试：成功且旧条目无损（失败时操作未发生，从原内容追加起）
        assertTrue("恢复后重试成功", md.append("z"))
        val entries = EntryParser.parse(md.readAll())
        assertEquals(3, entries.size)
        assertEquals("z", entries.last().content)
    }

    @Test
    fun appendReturningTimestamp_writeFailure_returnsNull_contentIntact_thenRetrySucceeds() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        val before = file.readText()
        io.failRename = true
        io.failOverwrite = true
        try {
            assertNull("写失败返回 null（⟺ 追加未发生）", md.appendReturningTimestamp("y"))
            assertEquals("写未发生：内容原样", before, file.readText())
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }
        val ts = md.appendReturningTimestamp("y")
        assertNotNull("恢复后重试成功", ts)
        val entries = EntryParser.parse(md.readAll())
        assertEquals(2, entries.size)
        assertEquals("返回 ts == 末条 rawTimestamp", ts, entries.last().rawTimestamp)
        assertEquals("y", entries.last().content)
    }

    @Test
    fun appendEntry_writeFailure_returnsFalse_contentIntact_thenRetryPreservesTimestamp() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        val before = file.readText()
        io.failRename = true
        io.failOverwrite = true
        try {
            assertFalse("写失败返回 false（归档恢复路径同护）", md.appendEntry("2026-07-20 10:00:00.000", "restored"))
            assertEquals("写未发生：内容原样", before, file.readText())
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }
        assertTrue("恢复后重试成功", md.appendEntry("2026-07-20 10:00:00.000", "restored"))
        val entries = EntryParser.parse(md.readAll())
        assertEquals(2, entries.size)
        assertEquals("重试仍保留指定时间戳", "2026-07-20 10:00:00.000", entries.last().rawTimestamp)
        assertEquals("restored", entries.last().content)
    }

    @Test
    fun append_writeFailure_onBlankFile_doesNotRewriteHeader() {
        // 真空文件（非读失败）：走 current.isBlank() → HEADER+新条目分支；守的是空白分支——
        // 与 append_writeFailure_* 的差别只在「失败后内容原样」那一格，不是重复用例（勿删）。
        file.createNewFile()
        io.failRename = true
        io.failOverwrite = true
        try {
            assertFalse("写失败返回 false", md.append("x"))
            assertEquals("空文件保持空：不得发生 header+新条目重写", "", file.readText())
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }
    }

    // ---------- TD-020 ④／TD-084：rename 失败、退化覆写成功（此前任何平台都没有确定性用例） ----------

    @Test
    fun atomicWrite_renameFails_degradedOverwriteSucceeds_returnsTrue_contentCorrect_tempDeleted() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        val renamesBefore = io.renames
        val overwritesBefore = io.overwrites
        io.failRename = true // 只拒改名——退化覆写应当成功
        try {
            assertTrue("rename 失败但退化覆写成功：写成功", md.append("y"))
            assertEquals(listOf("x", "y"), EntryParser.parse(md.readAll()).map { it.content })
            assertTrue("rename 失败被真实触发", io.renames > renamesBefore)
            assertTrue("退化覆写路径被走过", io.overwrites > overwritesBefore)
        } finally {
            io.failRename = false
        }
        val orphans = file.parentFile!!.listFiles { f -> f.name.startsWith(file.name + ".tmp") }
        assertTrue("临时件已删（rename 失败后由 atomicWrite 清掉）", orphans?.isEmpty() ?: true)
    }

    // ---------- TD-084：写临时件中途失败的自清理（此前只能靠代码审读） ----------

    @Test
    fun atomicWrite_tempWriteMidFailure_selfDeletesTemp_contentIntact_thenRetrySucceeds() {
        md.initHeader()
        md.appendEntry("2026-07-20 09:00:00.000", "x")
        val before = file.readText()
        io.failTempWrite = true // 临时件已建、写入中途失败——善后（自删）由 atomicWrite 的 catch 负责
        try {
            assertFalse("写失败返回 false", md.append("y"))
            assertEquals("写未发生：内容原样", before, file.readText())
            assertTrue("写入中途失败被真实触发", io.tempWrites > 0)
        } finally {
            io.failTempWrite = false
        }
        val orphans = file.parentFile!!.listFiles { f -> f.name.startsWith(file.name + ".tmp") }
        assertTrue("失败后不残留孤儿 tmp（临时件确实建出、由 catch 自删）", orphans?.isEmpty() ?: true)
        assertTrue("重试成功", md.append("y"))
        assertEquals(listOf("x", "y"), EntryParser.parse(md.readAll()).map { it.content })
    }
}

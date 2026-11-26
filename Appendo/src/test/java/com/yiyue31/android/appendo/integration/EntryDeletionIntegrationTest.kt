package com.yiyue31.android.appendo.integration

import android.content.Context
import com.yiyue31.android.appendo.ui.entryKey
import com.yiyue31.android.appendo.ui.parseMarkdownEntries
import com.yiyue31.android.appendo.util.EntryKey
import com.yiyue31.android.appendo.util.EntryParser
import com.yiyue31.android.appendo.util.FileBasedMarkdownFile
import com.yiyue31.android.appendo.util.MarkdownFormatter
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.mockito.kotlin.mock
import java.io.File

/**
 * 条目删除端到端（TC-007 的 JVM 主通道）：文件内容 → 界面列表（解析＋按时间戳倒序，同
 * `EntryListScreen`）→ 右滑屏幕上某一条 → **生产 `deleteEntry`** → 文件级断言。
 *
 * 架构评审批次一（TD-070）重写：此前三个用例自己模拟「找时间戳行」而不调用任何生产删除逻辑，
 * 却被登记为 TC-007 的主通道。纯 JVM：mock Context＋真实临时文件。
 */
class EntryDeletionIntegrationTest {

    @get:Rule
    val tmp = TemporaryFolder()

    private val context: Context = mock()
    private lateinit var file: File
    private lateinit var md: FileBasedMarkdownFile

    private val first = "2026-04-17 10:00:00" to "Entry 1"   // 秒级旧条目
    private val middle = "2026-04-17 11:00:00.250" to "Entry 2"
    private val last = "2026-04-17 12:00:00.500" to "Entry 3"

    @Before
    fun setUp() {
        file = File(tmp.root, "Appendo.md")
        md = FileBasedMarkdownFile(context, file)
        assertTrue(md.initHeader())
        assertTrue(md.appendEntry(first.first, first.second))
        assertTrue(md.appendEntry(middle.first, middle.second))
        assertTrue(md.appendEntry(last.first, last.second))
    }

    /** 界面看到的顺序（EntryListScreen：按时间戳降序）。 */
    private fun displayed() = parseMarkdownEntries(md.readAll()).sortedByDescending { it.timestamp }

    private fun fileContents() = EntryParser.parse(md.readAll()).map { it.content }

    private fun assertUntouched(vararg entries: Pair<String, String>) {
        val after = md.readAll()
        for ((ts, content) in entries) {
            assertTrue("未被操作的条目逐字节不变：$content", after.contains(EntryParser.format(ts, content)))
        }
    }

    @Test
    fun swipeTopEntry_deletesOnlyIt() {
        val shown = displayed()
        assertEquals("界面顺序：最新在顶", listOf("Entry 3", "Entry 2", "Entry 1"), shown.map { it.content })

        val swiped = shown[0]
        assertTrue(md.deleteEntry(swiped.entryKey))

        assertEquals(listOf("Entry 1", "Entry 2"), fileContents())
        assertUntouched(first, middle)
        assertTrue("文件头与时间戳毫秒形态原样", md.readAll().startsWith(MarkdownFormatter.FILE_HEADER))
        assertTrue(md.readAll().contains("## ${middle.first}"))
    }

    @Test
    fun swipeOldestEntry_deletesOnlyIt() {
        val swiped = displayed()[2] // 屏幕最下面那条（文件里的第一条）

        assertTrue(md.deleteEntry(swiped.entryKey))

        assertEquals(listOf("Entry 2", "Entry 3"), fileContents())
        assertUntouched(middle, last)
    }

    @Test
    fun sameTimestampTwoEntries_deletesTheSwipedOne_notTheFirstMatch() {
        // specs 110：只归档 → 编辑其中一条 → 恢复该归档，文件里出现同时间戳的两条
        val sameTs = "2026-04-17 11:00:00.250"
        assertTrue(md.appendEntry(sameTs, "Entry 2")) // 与 middle 同时间戳、同内容的另一份
        assertTrue(md.updateEntry(EntryKey(sameTs, "Entry 2"), "改过的版本"))
        assertEquals(listOf("改过的版本", "Entry 2"), displayed().filter { it.timestamp == sameTs }.map { it.content })

        val swiped = displayed().first { it.content == "Entry 2" }
        assertTrue(md.deleteEntry(swiped.entryKey))

        assertEquals("删的是被滑的那条；同时间戳的另一条不受影响", listOf("Entry 1", "改过的版本", "Entry 3"), fileContents())
    }

    @Test
    fun deleteLastRemainingEntry_leavesHeaderOnlyFile() {
        for (entry in displayed()) assertTrue(md.deleteEntry(entry.entryKey))

        assertEquals("全删归一化为纯文件头", MarkdownFormatter.FILE_HEADER, md.readAll())
    }

    @Test
    fun entryChangedElsewhere_deleteReportsFailure_andTouchesNothing() {
        val staleKey = EntryKey(middle.first, "界面还以为它是这个内容")
        assertFalse("按 key 未命中＝失败，不降级为按时间戳删掉另一条", md.deleteEntry(staleKey))
        assertEquals(listOf("Entry 1", "Entry 2", "Entry 3"), fileContents())
    }

    @Test
    fun timestampAndParseFormats_stayConsistent() {
        for (entry in displayed()) {
            assertTrue("文件里有对应的时间戳行", md.readAll().contains("## ${entry.timestamp}"))
        }
        assertTrue(first.first.endsWith(":00") && !first.first.contains('.'))
    }
}

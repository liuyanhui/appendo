package com.yiyue31.android.appendo.util

import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test
import java.time.Instant
import java.time.ZoneId
import java.util.TimeZone

/**
 * EntryParser 数据完整性补充（架构评审批次一）：隔离标记字面（TD-088①）、时区每次读取（TD-077）、
 * 毫秒截断（TD-034）、按 key 定位条目区间（specs 110）、批量追加规划（TD-059）。纯 JVM。
 */
class EntryParserIntegrityTest {

    private val originalTimeZone = TimeZone.getDefault()

    @After
    fun restoreTimeZone() {
        TimeZone.setDefault(originalTimeZone)
    }

    // ---------- ISOLATION_MARKER（TD-88①）----------

    @Test
    fun isolationMarker_isExactlyOneZeroWidthSpace() {
        assertEquals(1, EntryParser.ISOLATION_MARKER.length)
        assertEquals(0x200B, EntryParser.ISOLATION_MARKER.codePointAt(0))
    }

    // ---------- 时区每次读取（TD-077）----------

    @Test
    fun timestampZone_followsSystemDefaultChangeWithinProcess() {
        val instant = Instant.parse("2026-01-01T00:00:00Z")
        TimeZone.setDefault(TimeZone.getTimeZone("Asia/Shanghai"))
        assertEquals("2026-01-01 08:00:00.000", EntryParser.formatTimestamp(instant))

        // 进程存活期间换时区（向西旅行）：写入与解析都按新时区，不必重启应用
        TimeZone.setDefault(TimeZone.getTimeZone("Asia/Tokyo"))
        assertEquals(ZoneId.of("Asia/Tokyo"), EntryParser.currentZone())
        assertEquals("2026-01-01 09:00:00.000", EntryParser.formatTimestamp(instant))
        assertEquals(instant, EntryParser.parseTimestampToInstant("2026-01-01 09:00:00.000"))
    }

    // ---------- 毫秒截断（TD-034）与单调策略（specs 112）----------

    @Test
    fun nextTimestamp_nowWithinSameMillisAfterLast_advancesByOneMillis() {
        val content = EntryParser.format("2026-07-20 09:30:00.500", "x")
        val last = EntryParser.parseTimestampToInstant("2026-07-20 09:30:00.500")!!
        // 全精度 now 落在末条之后半毫秒：输出按毫秒截断会与末条相同（TD-034 缺陷）
        val now = last.plusNanos(500_000)
        assertEquals("2026-07-20 09:30:00.501", EntryParser.nextTimestamp(content, now))
    }

    @Test
    fun nextTimestamp_consecutiveAppendsWithinSameMillis_areUnique() {
        val now = EntryParser.parseTimestampToInstant("2026-07-20 09:30:00.500")!!.plusNanos(200_000)
        val first = EntryParser.nextTimestamp(EntryParser.format("2026-07-20 09:30:00.500", "x"), now)
        val second = EntryParser.nextTimestamp(EntryParser.format("2026-07-20 09:30:00.500", "x") + EntryParser.format(first, "a"), now)
        assertNotEquals(first, second)
    }

    @Test
    fun nextTimestamp_clockRolledBack_continuesFromLastEntry() {
        // specs 112 已知约束：时钟回拨后接续末条递增，直到真实时间追上
        val content = EntryParser.format("2026-07-20 09:30:00.500", "x")
        val rolledBack = EntryParser.parseTimestampToInstant("2026-07-19 00:00:00.000")!!
        assertEquals("2026-07-20 09:30:00.501", EntryParser.nextTimestamp(content, rolledBack))
    }

    @Test
    fun nextTimestamp_lastMeansLastByFilePosition_notMaxValue() {
        // 末条（文件位置）早于前一条（恢复的旧条目）：now 晚于末条即取 now，不被全文件最大值带偏
        val content = EntryParser.format("2026-07-20 09:30:00.500", "a") +
            EntryParser.format("2026-07-20 08:00:00.000", "b")
        val now = EntryParser.parseTimestampToInstant("2026-07-20 09:00:00.000")!!
        assertEquals("2026-07-20 09:00:00.000", EntryParser.nextTimestamp(content, now))
    }

    // ---------- 按 key 定位条目区间（specs 110）----------

    private val sameTs = "2026-08-31 09:00:00.000"
    private val twoEntriesSameTs = MarkdownFormatter.FILE_HEADER +
        EntryParser.format(sameTs, "第一条") + EntryParser.format(sameTs, "第二条")

    @Test
    fun findEntrySpan_sameTimestampDifferentContent_addressesEachEntry() {
        val lines = twoEntriesSameTs.lines()
        val firstTs = lines.indexOfFirst { it == "## $sameTs" }
        val secondTs = lines.indexOfLast { it == "## $sameTs" }

        val second = EntryParser.findEntrySpan(twoEntriesSameTs, EntryKey(sameTs, "第二条"))!!
        assertEquals(secondTs, second.first)
        assertEquals(lines.size - 1, second.last)

        val first = EntryParser.findEntrySpan(twoEntriesSameTs, EntryKey(sameTs, "第一条"))!!
        assertEquals(firstTs, first.first)
        assertEquals("区间止于下一时间戳行前一行", secondTs - 1, first.last)
    }

    @Test
    fun findEntrySpan_keyMiss_returnsNull_withoutFallingBackToTimestamp() {
        // 时间戳存在但内容不同：不降级为按时间戳命中
        assertNull(EntryParser.findEntrySpan(twoEntriesSameTs, EntryKey(sameTs, "已被改掉的内容")))
        assertNull(EntryParser.findEntrySpan(twoEntriesSameTs, EntryKey("1999-01-01 00:00:00.000", "第一条")))
    }

    @Test
    fun findEntrySpan_exactDuplicates_hitsFirst() {
        val duplicated = MarkdownFormatter.FILE_HEADER +
            EntryParser.format(sameTs, "相同") + EntryParser.format(sameTs, "相同")
        val lines = duplicated.lines()
        val firstTs = lines.indexOfFirst { it == "## $sameTs" }
        val span = EntryParser.findEntrySpan(duplicated, EntryKey(sameTs, "相同"))!!
        assertEquals(firstTs, span.first)
    }

    @Test
    fun buildUpdatedLines_withSpan_editsOnlyTheAddressedEntry() {
        val lines = twoEntriesSameTs.lines()
        val span = EntryParser.findEntrySpan(twoEntriesSameTs, EntryKey(sameTs, "第二条"))!!
        val updated = EntryParser.buildUpdatedLines(lines, span, "改后").joinToString("\n")
        val entries = EntryParser.parse(updated)
        assertEquals(2, entries.size)
        assertEquals("第一条", entries[0].content)
        assertEquals("改后", entries[1].content)
        assertEquals("时间戳不变", listOf(sameTs, sameTs), entries.map { it.rawTimestamp })
    }

    // ---------- 批量追加规划（TD-059）----------

    private fun entry(ts: String, content: String) = ParsedEntry(ts, content)

    @Test
    fun buildContentWithAppendedMissing_skipsExistingAndDedupsWithinBatch() {
        val current = MarkdownFormatter.FILE_HEADER + EntryParser.format("2026-01-01 10:00:00.000", "a")
        val (content, result) = EntryParser.buildContentWithAppendedMissing(
            current,
            listOf(entry("2026-01-02 09:00:00.000", "b"), entry("2026-01-01 10:00:00.000", "a"),
                entry("2026-01-02 09:00:00.000", "c"), entry("2026-01-02 09:00:00.000", "b"))
        )
        assertEquals(AppendBatchResult(added = 2, skipped = 2), result)
        assertEquals(
            listOf("a", "b", "c"),
            EntryParser.parse(content).map { it.content }
        )
        assertEquals("原时间戳保留、按传入顺序追加", listOf("2026-01-01 10:00:00.000", "2026-01-02 09:00:00.000", "2026-01-02 09:00:00.000"),
            EntryParser.parse(content).map { it.rawTimestamp })
    }

    @Test
    fun buildContentWithAppendedMissing_nothingToAdd_returnsOriginalVerbatim() {
        val current = MarkdownFormatter.FILE_HEADER + EntryParser.format("2026-01-01 10:00:00.000", "a")
        val (content, result) = EntryParser.buildContentWithAppendedMissing(current, listOf(entry("2026-01-01 10:00:00.000", "a")))
        assertEquals(AppendBatchResult(0, 1), result)
        assertEquals("无需写：原文逐字节不变", current, content)

        val (empty, emptyResult) = EntryParser.buildContentWithAppendedMissing(current, emptyList())
        assertEquals(AppendBatchResult(0, 0), emptyResult)
        assertEquals(current, empty)
    }

    @Test
    fun buildContentWithAppendedMissing_blankDocument_startsFromFileHeader() {
        val (content, result) = EntryParser.buildContentWithAppendedMissing("", listOf(entry("2026-01-01 10:00:00.000", "a")))
        assertEquals(AppendBatchResult(1, 0), result)
        assertEquals(MarkdownFormatter.FILE_HEADER + EntryParser.format("2026-01-01 10:00:00.000", "a"), content)
    }
}

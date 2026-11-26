package com.yiyue31.android.appendo.util

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.mockito.kotlin.mock
import java.io.File

/**
 * 出口格式化（v1.3，specs 68~70）：formatForExport 的格式契约。
 * 秒级时间戳、无结构标记、内容 trim、隔离行还原、用户 ZWSP 保留、CRLF 归一；
 * 出口干净度字符级检查（架构评审批次一，TD-068）。
 */
class ExportFormatTest {

    private val zwsp = '\u200B'  // Kotlin 转义：零宽空格 U+200B

    @Test
    fun mixedTimestamps_exportedAtSecondPrecision() {
        val md = "# Appendo\n\n---\n\n## 2026-08-12 14:30:00.123\n\n毫秒条目\n\n---\n\n---\n\n## 2026-08-12 15:00:01\n\n秒级条目\n\n---\n"
        val out = EntryParser.formatForExport(EntryParser.parse(md))
        assertEquals("2026-08-12 14:30:00\n\n毫秒条目\n\n2026-08-12 15:00:01\n\n秒级条目", out)
    }

    @Test
    fun noStructuralMarkers() {
        val md = "# Appendo\n\n---\n\n## 2026-08-12 14:30:00\n\n内容行\n\n---\n"
        val out = EntryParser.formatForExport(EntryParser.parse(md))
        assertFalse("不应含 ## 标记", out.contains("##"))
        assertFalse("不应含 --- 分隔线", out.contains("---"))
        assertFalse("不应含文件头", out.contains("# Appendo"))
    }

    @Test
    fun contentTrimmed_innerLineBreaksKept() {
        val md = "## 2026-08-12 14:30:00\n\n\n\n第一行\n第二行\n\n\n\n"
        val out = EntryParser.formatForExport(EntryParser.parse(md))
        assertEquals("2026-08-12 14:30:00\n\n第一行\n第二行", out)
    }

    @Test
    fun isolatedLineRestoredAsContent_userZwspKept() {
        val md = "## 2026-08-12 14:30:00\n\n${zwsp}## 2026-01-01 09:00:00\nabc${zwsp}def\n\n"
        val out = EntryParser.formatForExport(EntryParser.parse(md))
        // 隔离行还原为原文（无 ZWSP 前缀）；用户自有 ZWSP 是原文的一部分，保留
        assertEquals("2026-08-12 14:30:00\n\n## 2026-01-01 09:00:00\nabc${zwsp}def", out)
    }

    @Test
    fun crlfFile_normalizedToLf() {
        val md = "## 2026-08-12 14:30:00\r\n\r\nA\r\nB\r\n"
        val out = EntryParser.formatForExport(EntryParser.parse(md))
        assertEquals("2026-08-12 14:30:00\n\nA\nB", out)
    }

    @Test
    fun emptyContentEntries_droppedByParse() {
        val md = "## 2026-08-12 14:30:00\n\n## 2026-08-12 15:00:00\n\n有内容\n\n"
        val entries = EntryParser.parse(md)
        assertEquals(1, entries.size)
        assertEquals("2026-08-12 15:00:00\n\n有内容", EntryParser.formatForExport(entries))
    }

    // ---- 出口干净度字符级检查（架构评审批次一，TD-068；specs 68、70、71、73(e)；TC-121）----
    // 此前只有「不含 ##」这类对普通内容的断言，内容本身长得像结构标记时没有核对过。
    // 这里经生产写盘路径（FileBasedMarkdownFile.appendEntry，会加隔离标记）落一份文件，再走生产读路径
    // （parse → formatForExport），与用户原文逐字符比对。

    @get:Rule
    val tmp = TemporaryFolder()

    /**
     * 应用写入时必须加隔离标记的行形态及其组合。都故意不含任何零宽字符——导出里出现一个都算泄漏。
     * 导出时内容做 trim、CRLF 归一（specs 70）。
     */
    private val lookalikeContents = listOf(
        "## 2026-01-01 00:00:00",
        "## 2026-01-01 00:00:00.500",
        "# Appendo",
        "# Appendo备份说明",
        "---",
        "--- --- ---",
        "---\n## 2026-01-01 00:00:00\n# Appendo\n---",
        "第一行\n---\n## 第二行像个时间戳 2026-01-01 00:00:00\n---\n第三行",
        "\n\n---\n\n正文\n\n---\n\n",
        "  ---  ",
        "代码块：\n```\n## 2026-01-01 00:00:00\n---\n# Appendo\n```",
        "A\r\n---\r\nB"
    )

    private fun timestampOf(index: Int) = "2026-08-12 14:30:${"%02d".format(index)}"

    /** 经生产写盘路径落成的文件（纯 JVM：mock Context＋真实临时文件）。 */
    private fun fileWrittenByApp(contents: List<String>): FileBasedMarkdownFile {
        val md = FileBasedMarkdownFile(mock(), File(tmp.root, "Appendo.md"))
        assertTrue(md.initHeader())
        contents.forEachIndexed { index, content -> assertTrue(md.appendEntry(timestampOf(index) + ".000", content)) }
        return md
    }

    private fun exportWrittenByApp(contents: List<String> = lookalikeContents): String {
        val parsed = EntryParser.parse(fileWrittenByApp(contents).readAll())
        assertEquals("每条都解析得到", contents.size, parsed.size)
        return EntryParser.formatForExport(parsed)
    }

    @Test
    fun lookalikeContent_exportEqualsTimestampPlusUserText_characterByCharacter() {
        val expected = lookalikeContents
            .mapIndexed { index, content -> timestampOf(index) + "\n\n" + content.replace("\r\n", "\n").trim() }
            .joinToString("\n\n")

        assertEquals("导出＝秒级时间戳＋空行＋用户原文，条目间空行；多一个字符都是泄漏", expected, exportWrittenByApp())
    }

    @Test
    fun export_hasNoInvisibleCharacters_characterLevelScan() {
        val out = exportWrittenByApp()

        out.forEachIndexed { index, ch ->
            val type = Character.getType(ch)
            assertFalse("位置 $index 的 U+${Integer.toHexString(ch.code)} 是格式字符（零宽空格等）",
                type == Character.FORMAT.toInt())
            assertFalse("位置 $index 的 U+${Integer.toHexString(ch.code)} 是控制字符（换行除外）",
                type == Character.CONTROL.toInt() && ch != '\n')
        }
    }

    @Test
    fun lookalikeContent_isActuallyIsolatedInTheFile() {
        // 前提核对：这些行在文件里确实带着隔离标记——导出干净不是因为没有可泄漏的东西
        val isolated = fileWrittenByApp(lookalikeContents).readAll().lines().filter { it.startsWith(zwsp.toString()) }

        assertEquals(
            lookalikeContents.sumOf { content ->
                content.lines().count { EntryParser.isTimestampLine(it) || EntryParser.isSkippableLine(it) }
            },
            isolated.size
        )
        isolated.forEach {
            assertTrue(EntryParser.isTimestampLine(it.drop(1)) || EntryParser.isSkippableLine(it.drop(1)))
        }
    }

    @Test
    fun singleEntryCopy_isUserTextOnly_noTimestampLineNoMarker() {
        // specs 71：长按复制单条＝仅条目内容。内容即 parse 产物，导出无标记则它也无标记
        val parsed = EntryParser.parse(fileWrittenByApp(lookalikeContents).readAll())

        assertEquals(
            lookalikeContents.map { it.replace("\r\n", "\n").trim() },
            parsed.map { it.content }
        )
        parsed.forEach { assertFalse(it.content.contains(zwsp)) }
    }

    @Test
    fun userOwnZwsp_isTheOnlyZeroWidthCharacterThatSurvives() {
        // 用户原文里的零宽字符是内容的一部分，保留；应用只保证自己加的隔离标记不外溢（specs 70）
        val parsed = EntryParser.parse(fileWrittenByApp(listOf("abc${zwsp}def")).readAll())

        assertEquals("abc${zwsp}def", parsed.single().content)
        assertEquals(timestampOf(0) + "\n\nabc${zwsp}def", EntryParser.formatForExport(parsed))
    }
}

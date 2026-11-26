package com.yiyue31.android.appendo.util

import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeFormatterBuilder
import java.time.temporal.ChronoField
import java.time.temporal.ChronoUnit
import java.util.Locale

/**
 * 条目知识的唯一收敛点（v1.1 数据完整性增强）。
 *
 * 职责：时间戳行判定、解析（含 ZWSP 还原）、格式化（含 ZWSP 隔离）、单调时间戳、
 * 出口剥离、边界算法、SAF 恢复判定。
 *
 * 设计要点：
 * - **纯函数、不碰 I/O**，全部可在纯 JVM 单测中覆盖。
 * - **宽松时间戳正则**：同时匹配旧秒级与新毫秒级（specs 37）。
 * - **内容隔离**：用户内容中恰好匹配时间戳标记格式**或分隔形态（`---` / `# Appendo` 开头，
 *   [isSkippableLine]）**的行，写入时（[format]）加 [ISOLATION_MARKER] 前缀；读取时（[parse]）
 *   该行因前缀不匹配边界、被当作内容，并在收集时剥离前缀还原原文。用户自有的、非此类行的
 *   ZWSP 不受影响（specs 38；TD-015 扩展）。
 * - **单调防碰撞**：[nextTimestamp] 保证文件内时间戳严格递增唯一（仅 append() now 路径）；
 *   取「当前时间」与「文件内末条＋1 毫秒」的较大者，「末条」指文件位置上最后一条（specs 112）。
 * - **同源扫描（T-01）**：[scanEntriesWithSpans] 一次遍历产出条目＋行区间，[parse] 是其薄包装；
 *   批量删除（T-02）与单条编辑（[findEntrySpan]）消费同一区间——读/删/改边界单一权威定义。
 * - **条目按 key 寻址**（specs 110）：单条编辑与删除以 `timestamp|content`（[EntryKey]）定位用户所操作的
 *   那条，同一时间戳、内容不同的两条互不干扰；完全相同的重复条目共享 key（编辑取首个，删除全删）。
 *
 * 时间戳时区沿用原 SimpleDateFormat 的系统默认时区（[currentZone]，每次写入时读取），保证新旧条目格式一致。
 */
object EntryParser {

    /** 内容隔离标记（零宽空格 U+200B）：仅加在"恰好匹配时间戳标记格式"的内容行首。 */
    const val ISOLATION_MARKER = "\u200B"

    private const val TIMESTAMP_LINE_PREFIX = "## "

    // 单行宽松正则：同时匹配秒级（无毫秒）与毫秒级（.S / .SS / .SSS）。
    private val TIMESTAMP_LINE_REGEX =
        Regex("^## \\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}(\\.\\d{1,3})?$")

    /**
     * 时间戳时区（系统默认，与原 SimpleDateFormat 行为一致）。**每次调用重新读取**而不是在类加载时
     * 冻结：进程存活期间换时区后，写入立即按新时区（TD-077）。
     */
    internal fun currentZone(): ZoneId = ZoneId.systemDefault()

    /** 写入用，固定 3 位毫秒。internal 供测试构造期望值。 */
    internal val timestampFormatter: DateTimeFormatter =
        DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss.SSS", Locale.US)

    /** 读取用，兼容 0-3 位毫秒（旧秒级 + 新毫秒级 + 外部 1/2 位）。 */
    private val timestampReadFormatter: DateTimeFormatter = DateTimeFormatterBuilder()
        .appendPattern("yyyy-MM-dd HH:mm:ss")
        .appendFraction(ChronoField.MILLI_OF_SECOND, 0, 3, true)
        .toFormatter(Locale.US)

    /** 多行内容上使用的时间戳正则（MULTILINE），供 count() 等 findAll 场景。 */
    fun getTimestampRegex(): Regex =
        Regex("^## \\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2}(\\.\\d{1,3})?$", RegexOption.MULTILINE)

    /**
     * 宽松正则计数（TD-010 防复发）：秒级（无毫秒）与毫秒级（.S/.SS/.SSS）时间戳行
     * 都计入，不得收窄为单形态。纯函数、不碰 I/O。
     * 消费方：MainActivity / ArchiveRepository 的 File 包装（读失败各自返回 0，T-01 消重）
     * 与主题列表（TopicRepository，T-04）。
     */
    fun countEntries(content: String): Int = getTimestampRegex().findAll(content).count()

    /** 单行是否为时间戳标题行 `## YYYY-MM-DD HH:mm:ss[.SSS]`。带 [ISOLATION_MARKER] 前缀返回 false（视为内容）。 */
    fun isTimestampLine(line: String): Boolean = TIMESTAMP_LINE_REGEX.matches(line)

    /**
     * parse 会跳过的"分隔形态"内容行：恰为 `---` 或以 `# Appendo` 开头。
     * **写侧隔离（isolateLine）与读侧跳过（parse）共用本谓词（TD-015）**——
     * 保护范围与丢失范围必须由同一函数定义，否则两者会分叉。
     */
    fun isSkippableLine(line: String): Boolean =
        line == MarkdownFormatter.SEPARATOR_LINE || line.startsWith(MarkdownFormatter.FILE_HEADER_PREFIX)

    // ==================== 读侧：共享扫描 + parse（T-01 同源重构）====================

    /**
     * 共享扫描产物（设计 §6.3 路径 1）：条目 + 行区间。
     *
     * - [startLine] = 该条目时间戳行号；
     * - [endLineInclusive] = 下一时间戳行前一行或文件末行——区间内含该条目内容行与
     *   遗留分隔形态行（TD-015 修复前旧数据的未隔离 `---` / `# Appendo` 行）。
     *
     * 行区间是批量删除算法（buildContentWithoutEntries，T-02）的精确输入：
     * 「匹配看 key（parse 语义）、删除看区间」均由共享扫描 [scanEntriesWithSpans] 定义。
     */
    internal data class ScannedEntry(val entry: ParsedEntry, val startLine: Int, val endLineInclusive: Int)

    /**
     * 共享扫描（parse-with-spans，设计 §6.3 路径 1）：一次遍历同时产出条目列表与
     * 每条目的行区间。[parse] 与批量删除算法都消费本函数产物——条目边界只有这一份
     * 权威定义，读侧与删除侧零分叉（TD-015 根因原则：保护范围与丢失范围由同一函数定义）。
     *
     * 行为与重构前 parse 逐行等价：仅当 timestamp 与 content 均非空才产出条目
     * （无内容条目不产出、无区间），content 做 trim()。
     */
    internal fun scanEntriesWithSpans(content: String): List<ScannedEntry> {
        val lines = content.lines()
        val scanned = mutableListOf<ScannedEntry>()
        var currentTimestamp = ""
        var currentStartLine = -1
        var currentContent = StringBuilder()

        fun flush(endLineInclusive: Int) {
            if (currentTimestamp.isNotEmpty() && currentContent.isNotEmpty()) {
                scanned.add(
                    ScannedEntry(
                        ParsedEntry(currentTimestamp, currentContent.toString().trim()),
                        currentStartLine,
                        endLineInclusive
                    )
                )
            }
        }

        for (i in lines.indices) {
            val line = lines[i]
            when {
                isTimestampLine(line) -> {
                    // 冲刷上一条目：区间止于本时间戳行前一行——不论本行最终是否产出条目
                    flush(i - 1)
                    currentTimestamp = line.removePrefix(TIMESTAMP_LINE_PREFIX).trim()
                    currentStartLine = i
                    currentContent = StringBuilder()
                }
                isSkippableLine(line) -> {
                    // 跳过未隔离的历史遗留行（文件头与分隔线）；带隔离标记的行走 else 分支被还原为内容（TD-015）
                }
                else -> {
                    if (currentContent.isNotEmpty()) currentContent.append("\n")
                    currentContent.append(restoreLine(line))
                }
            }
        }
        flush(lines.size - 1) // EOF 冲刷：末条目区间到文件末行
        return scanned
    }

    /**
     * 解析 Markdown 内容为条目列表。
     *
     * - 跳过文件头 `# Appendo` 与分隔线 `---`。
     * - 以时间戳行作为条目边界。
     * - 带 [ISOLATION_MARKER] 前缀的行不当边界（视为内容）；收集时若去掉所有前导
     *   [ISOLATION_MARKER] 后恰为时间戳行，则剥离前缀还原原文；用户自有的非时间戳行 ZWSP 保留。
     *
     * 实现为 [scanEntriesWithSpans] 的薄包装（丢弃行区间，T-01）：公共签名与语义不变，
     * 既有调用方零改动。
     */
    fun parse(content: String): List<ParsedEntry> = scanEntriesWithSpans(content).map { it.entry }

    /** 还原被隔离的内容行：去所有前导 [ISOLATION_MARKER] 后若为时间戳行或分隔形态则剥离；否则原样保留用户 ZWSP。 */
    private fun restoreLine(line: String): String {
        if (!line.startsWith(ISOLATION_MARKER)) return line
        val stripped = line.dropWhile { it == ISOLATION_MARKER.first() }
        return if (isTimestampLine(stripped) || isSkippableLine(stripped)) stripped else line
    }

    // ==================== 批量删除（T-02，消费共享扫描区间）====================

    /**
     * 返回删除 [keys] 命中条目后的全文与实删条数（纯函数，设计 §6.3）。
     *
     * 同源规约：行分类与条目区间全部来自 [scanEntriesWithSpans]——**匹配看 key**（parse 语义：
     * key 的 content 不含遗留分隔形态行）、**删除看扫描行区间**（命中条目整个区间含遗留行一并
     * 消失），不另写平行边界算法（TD-015 根因原则：保护范围与丢失范围由同一函数定义）。
     *
     * 语义（设计 §6.3 定稿）：
     * - 空 keys / 无命中 → 返回原文（逐字节不变）与 0，早退不做任何重排/换行归一；
     * - 命中区间整体删除；区间前一行恰为 [MarkdownFormatter.SEPARATOR_LINE] 时连带删除（引用常量）；
     * - 空内容区域不产出 ScannedEntry（无 key）→ 不可被删、原样保留；
     * - 全删归一化：删除后剩余内容 parse 得 0 条条目 → 输出恰为 [MarkdownFormatter.FILE_HEADER]
     *   （89(m)：主文件恰为 `# Appendo\n`，常量含尾换行）。归一化只发生在删空分支，非全删不重排；
     * - 同 key 多条完全重复条目全部删除，实删计数含每一条；
     * - 按 content.lines() → 删区间 → join("\n")：CRLF 归一为 LF、尾换行随 lines() 语义（末空行元素）。
     */
    fun buildContentWithoutEntries(content: String, keys: Set<EntryKey>): Pair<String, Int> {
        if (keys.isEmpty()) return content to 0
        val hits = scanEntriesWithSpans(content).filter { EntryKey.of(it.entry) in keys }
        if (hits.isEmpty()) return content to 0

        val lines = content.lines()
        val keep = BooleanArray(lines.size) { true }
        for (hit in hits) {
            val deleteFrom =
                if (hit.startLine > 0 && lines[hit.startLine - 1] == MarkdownFormatter.SEPARATOR_LINE) {
                    hit.startLine - 1 // 前导分隔线连带
                } else {
                    hit.startLine
                }
            for (i in deleteFrom..hit.endLineInclusive) keep[i] = false
        }
        val remaining = lines.filterIndexed { index, _ -> keep[index] }.joinToString("\n")
        return if (parse(remaining).isEmpty()) {
            MarkdownFormatter.FILE_HEADER to hits.size // 全删归一化：恰为文件头（89(m)）
        } else {
            remaining to hits.size
        }
    }

    // ==================== 批量追加规划（TD-059：恢复路径一次读、去重、一次写）====================

    /**
     * 规划把 [entries] 中目标里**尚不存在**的条目接到 [current] 之后的全文与计数（纯函数）。
     *
     * - 去重按 [EntryKey]（parse 产物语义）：目标已有的与本批内重复的都计入 `skipped`，各只算一次；
     * - 追加保持传入顺序与原时间戳（与 `appendEntry` 同），空白文档以 [MarkdownFormatter.FILE_HEADER] 起步；
     * - `added == 0` 时返回原文（逐字节不变），调用方据此免写。
     *
     * 调用方（存储层）须在同一次持锁内读取 [current] 并写回，去重才对并发写入成立。
     */
    fun buildContentWithAppendedMissing(
        current: String,
        entries: List<ParsedEntry>
    ): Pair<String, AppendBatchResult> {
        val present = scanEntriesWithSpans(current).mapTo(mutableSetOf()) { EntryKey.of(it.entry) }
        var added = 0
        var skipped = 0
        val appended = StringBuilder()
        for (entry in entries) {
            if (!present.add(EntryKey.of(entry))) {
                skipped++
                continue
            }
            added++
            appended.append(format(entry.rawTimestamp, entry.content))
        }
        if (added == 0) return current to AppendBatchResult(added = 0, skipped = skipped)
        val full = if (current.isBlank()) MarkdownFormatter.FILE_HEADER + appended else current + appended
        return full to AppendBatchResult(added = added, skipped = skipped)
    }

    // ==================== 写侧：format / nextTimestamp / strip（T-003）====================

    /** 把 [Instant] 格式化为时间戳字符串（当前系统时区，固定 3 位毫秒）。 */
    internal fun formatTimestamp(instant: Instant): String =
        timestampFormatter.format(LocalDateTime.ofInstant(instant, currentZone()))

    /** 把时间戳字符串解析为 [Instant]；不匹配返回 null。 */
    internal fun parseTimestampToInstant(ts: String): Instant? =
        runCatching {
            LocalDateTime.parse(ts, timestampReadFormatter).atZone(currentZone()).toInstant()
        }.getOrNull()

    /** 把 raw 时间戳转为显示用（剥离毫秒段）：`yyyy-MM-dd HH:mm:ss`。秒级原样返回。 */
    fun displayTimestamp(rawTimestamp: String): String {
        val dot = rawTimestamp.indexOf('.')
        return if (dot >= 0) rawTimestamp.substring(0, dot) else rawTimestamp
    }

    /**
     * 出口格式化（v1.3，需求 68~70）：复制全部/分享全部的导出内容。
     * 每条 = 秒级时间戳行 + 空行 + 内容（[ParsedEntry.content] 已 trim）；
     * 条目间空行分隔；无 `##`/`---`/文件头等结构标记（部分接收端会对 Markdown
     * 结构做智能解析导致丢内容，见 specs.md 第 14 章背景）。
     */
    fun formatForExport(entries: List<ParsedEntry>): String =
        entries.joinToString("\n\n") { e ->
            displayTimestamp(e.rawTimestamp) + "\n\n" + e.content
        }

    /**
     * 构造一条 Markdown 条目块（写侧）。对内容做 ZWSP 隔离（仅冲突行），保留原格式。
     * [timestamp] 由调用方提供（append 传 [nextTimestamp]，appendEntry 传归档原时间戳）。
     */
    fun format(timestamp: String, content: String): String {
        val isolated = isolateContent(content)
        return "\n---\n\n## $timestamp\n\n$isolated\n\n---\n"
    }

    private fun isolateContent(content: String): String =
        content.lines().joinToString("\n") { isolateLine(it) }

    private fun isolateLine(line: String): String {
        // 幂等：已以 ZWSP 开头则不再加（防 read-modify-write 重复隔离）
        if (line.startsWith(ISOLATION_MARKER)) return line
        return if (isTimestampLine(line) || isSkippableLine(line)) ISOLATION_MARKER + line else line
    }

    /**
     * 计算下一条目的时间戳，保证文件内严格递增唯一（单调防碰撞，仅 append() now 路径）。
     * 反向扫描文件位置上最后一条时间戳；新 = max(now, last+1ms)；parse 失败/无时间戳则 fallback 为 now。
     *
     * [now] **先截断到毫秒再比较**：输出只有毫秒精度，用全精度比较时，落在末条之后不足一毫秒的 now
     * 会被判为「晚于末条」，截断输出后却与末条相同（TD-034）。
     *
     * 已知约束（specs 112）：系统时钟回拨或向西换时区后，新条目接续末条递增直到真实时间追上。
     */
    fun nextTimestamp(content: String, now: Instant = Instant.now()): String {
        val lastTs = content.lines().asReversed()
            .firstOrNull { isTimestampLine(it) }
            ?.removePrefix(TIMESTAMP_LINE_PREFIX)
            ?.trim()
        val nowMs = now.truncatedTo(ChronoUnit.MILLIS)
        val base: Instant = lastTs?.let { parseTimestampToInstant(it) } ?: nowMs.minusMillis(1)
        val next = if (nowMs.isAfter(base)) nowMs else base.plusMillis(1)
        return formatTimestamp(next)
    }

    /**
     * 剥离内容隔离标记，供"离开应用"的出口（复制/分享）使用。
     * 仅剥离"行首 ZWSP + 紧跟时间戳或分隔形态"的行；用户自有非此类行的 ZWSP 与正常内容保留。
     */
    fun stripIsolationMarkers(content: String): String =
        content.lines().joinToString("\n") { restoreLine(it) }

    // ==================== 旧数据一次性迁移（2026-09-01 决策③）====================

    /**
     * 为 v1.2.1 之前写入、未经隔离的"边界形态内容行"补 ZWSP 前缀，使旧条目在视图/编辑中不再丢行。
     *
     * 保守规则——**误判方向必须是"漏迁"而非"误迁"**（结构分隔线被误加 ZWSP 会把分隔线变成内容、破坏格式）：
     * - 恰为 `---` 的行：仅当前一个非空行不是结构位（分隔线 / 时间戳行 / `# Appendo` 头）
     *   且后一个非空行不是结构位（时间戳行 / 分隔线 / EOF）——即被内容"夹住"——才判为内容行；
     * - 以 `# Appendo` 开头的行：文件首个非空行（文件头）之外即内容行；
     * - 已带 ZWSP 前缀的行（新格式）不动；CRLF 行（带 \r）不迁移（保守）。
     *
     * 残余不可恢复（已知边界）：已被旧格式当作边界拆分的**时间戳形态**内容行（迁移时它们就是条目边界，
     * 无法事后区分）；条目末尾紧贴收尾分隔线的 `---`（与分隔线不可区分）。
     *
     * @return 迁移后的全文；无需迁移返回 null。幂等：迁移产物再跑返回 null。
     */
    fun migrateLegacyIsolation(content: String): String? {
        val lines = content.lines().toMutableList()
        if (lines.isEmpty()) return null

        fun prevNonBlank(i: Int): String? =
            ((i - 1) downTo 0).firstOrNull { j -> lines[j].isNotBlank() }?.let { lines[it] }
        fun nextNonBlank(i: Int): String? =
            ((i + 1) until lines.size).firstOrNull { j -> lines[j].isNotBlank() }?.let { lines[it] }

        val headerLineIdx = lines.indexOfFirst { it.isNotBlank() }
        var changed = false
        for (i in lines.indices) {
            val line = lines[i]
            if (line.startsWith(ISOLATION_MARKER)) continue // 新格式已隔离
            val victim = when {
                isTimestampLine(line) -> false // 旧时间戳形态内容行已不可恢复（见 KDoc）
                isSkippableLine(line) && line.startsWith(MarkdownFormatter.FILE_HEADER_PREFIX) ->
                    i != headerLineIdx // 文件头之外的本形态行 = 内容
                line == MarkdownFormatter.SEPARATOR_LINE -> {
                    val prev = prevNonBlank(i)
                    val next = nextNonBlank(i)
                    val prevStructural = prev == null ||
                        prev == MarkdownFormatter.SEPARATOR_LINE ||
                        isTimestampLine(prev) ||
                        prev.startsWith(MarkdownFormatter.FILE_HEADER_PREFIX)
                    val nextStructural = next == null ||
                        next == MarkdownFormatter.SEPARATOR_LINE ||
                        isTimestampLine(next)
                    !prevStructural && !nextStructural
                }
                else -> false
            }
            if (victim) {
                lines[i] = ISOLATION_MARKER + line
                changed = true
            }
        }
        if (!changed) return null
        val endsWithNewline = content.endsWith("\n")
        return lines.joinToString("\n") + if (endsWithNewline) "\n" else ""
    }

    // ==================== 边界算法 + 恢复判定（T-004）====================

    // —— 过渡期遗留（架构评审批次一）：按时间戳寻址的两个函数，只供接口上尚未删除的时间戳版
    //    deleteEntry/updateEntry 使用；调用点切到 key 版后随之一并删除（设计 §3.3）。新代码勿用。 ——

    /**
     * 定位匹配 [timestamp] 的条目在 [lines] 中的行范围（**按时间戳命中首条**——同时间戳多条时会命中错的
     * 那条，specs 110 起由 [findEntrySpan] 取代）。返回 [IntRange]，exclusive end = last + 1。
     */
    fun findEntryBounds(lines: List<String>, timestamp: String): IntRange? {
        var startIndex = -1
        for (i in lines.indices) {
            val line = lines[i]
            if (isTimestampLine(line)) {
                if (startIndex >= 0) {
                    return startIndex until i // 下一时间戳行 = 当前条目结束
                }
                if (line.removePrefix(TIMESTAMP_LINE_PREFIX).trim() == timestamp) {
                    startIndex = i
                }
            }
        }
        return if (startIndex >= 0) startIndex until lines.size else null
    }

    /** 删除 [bounds] 指定条目后的新行列表（过渡期遗留，见 [findEntryBounds]）。 */
    fun buildDeletedLines(lines: List<String>, bounds: IntRange): List<String> {
        val endIndex = bounds.last + 1 // exclusive
        val deleteFrom =
            if (bounds.first > 0 && lines[bounds.first - 1] == MarkdownFormatter.SEPARATOR_LINE) bounds.first - 1 else bounds.first
        return lines.toMutableList().also { it.subList(deleteFrom, endIndex).clear() }
    }

    /**
     * 定位 [key] 相等的**首个**条目在 [content] 中的行区间（specs 110，单条编辑用）。
     * 返回闭区间 [IntRange]（[first, last]），可直接交给 [buildUpdatedLines]；未命中返回 null。
     *
     * - 同一时间戳、内容不同的两条互不干扰：按 key（时间戳＋解析后内容）各定位各的；
     * - 完全相同的重复条目共享 key，取文件中靠前的那条（specs 110 裁定）；
     * - **未命中不降级**为按时间戳命中——时间戳在而内容已变，说明用户看到的条目已不存在。
     */
    fun findEntrySpan(content: String, key: EntryKey): IntRange? =
        scanEntriesWithSpans(content)
            .firstOrNull { EntryKey.of(it.entry) == key }
            ?.let { it.startLine..it.endLineInclusive }

    /**
     * 替换 [bounds] 指定条目的内容为 [newContent]（自动做 ZWSP 隔离，与 [format] 对称），保留原时间戳行。
     * [bounds] 由 [findEntrySpan] 给出（闭区间，行号基于 [content].lines()）。
     */
    fun buildUpdatedLines(lines: List<String>, bounds: IntRange, newContent: String): List<String> {
        val endIndex = bounds.last + 1 // exclusive
        val isolatedLines = isolateContent(newContent).lines()
        val result = mutableListOf<String>()
        result.addAll(lines.subList(0, bounds.first))
        result.add(lines[bounds.first]) // 时间戳行不变
        result.add("")
        result.addAll(isolatedLines)
        if (endIndex < lines.size) {
            result.add("")
            result.addAll(lines.subList(endIndex, lines.size))
        }
        return result
    }

    /** SAF 恢复判定结果。 */
    data class RecoveryAction(
        val useBackup: Boolean,
        val reason: String
    )

    /**
     * SAF 软恢复判定（纯函数）：.pending 存在表示上次写入未确认、主文件可能脏 → 用 .bak 恢复。
     * - 无 .pending：正常，不恢复。
     * - 有 .pending + 有 .bak：从 .bak 恢复（上层 readAllWithStatus 返回 recovered=true 提示）。
     * - 有 .pending + 无 .bak：无可恢复内容，仅清 .pending、不提示（TD-018 移除了无消费方的提示标志）。
     *
     * 「有 .bak」是否可信（备份是否完整落盘）由 SafMarkdownFile 在回写前另行核对，不在本函数内。
     */
    fun decideRecovery(pendingExists: Boolean, bakExists: Boolean): RecoveryAction = when {
        !pendingExists -> RecoveryAction(useBackup = false, reason = "正常")
        bakExists -> RecoveryAction(useBackup = true, reason = "上次写入未完成，从备份恢复")
        else -> RecoveryAction(useBackup = false, reason = "上次写入未完成，但无备份可用")
    }
}

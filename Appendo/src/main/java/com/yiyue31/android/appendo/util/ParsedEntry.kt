package com.yiyue31.android.appendo.util

/**
 * 纯数据：一条解析后的条目，由 [EntryParser.parse] 产出。
 *
 * - [rawTimestamp]：完整时间戳字符串（新条目毫秒级 `yyyy-MM-dd HH:mm:ss.SSS`，
 *   旧条目秒级 `yyyy-MM-dd HH:mm:ss`）。
 * - [content]：还原后的用户原文（内容隔离标记 ZWSP 已剥离）。
 *
 * 条目的寻址与去重一律用 [EntryKey]（`rawTimestamp|content` 组合键，specs 110）——时间戳单独不够：
 * 归档恢复等路径会产生同时间戳的条目。属于 util 层纯数据，不依赖 UI；UI 层
 * [com.yiyue31.android.appendo.ui.LinkEntry] 由本类映射而来（见 T-005）。
 */
data class ParsedEntry(
    val rawTimestamp: String,
    val content: String
)

/**
 * [com.yiyue31.android.appendo.util.MarkdownFileOperations.appendMissingEntries] 的结果：
 * 实追加条数与因目标已有同 key 条目而跳过的条数。
 */
data class AppendBatchResult(
    val added: Int,
    val skipped: Int
)

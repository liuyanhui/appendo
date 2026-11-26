package com.yiyue31.android.appendo.util

/**
 * 条目标识（specs 110）：`timestamp|content` 组合键。凡是「用户对哪一条做了操作」都按它寻址——
 * 单条编辑、单条删除、批量删除、多选勾选、移入/移出/转移、归档恢复去重。
 *
 * - content 取 [EntryParser.parse] 产物的内容（trim、ZWSP 还原后），内存与文件层同一口径；
 * - 时间戳不保证唯一（归档恢复保留原时间戳，同时间戳、内容不同的两条并存是合法的），所以不能单独作标识；
 * - 完全相同的重复条目共享同一个 key：单条删除时全删，编辑作用于文件中靠前的那条（specs 110 裁定）；
 * - 未命中就是失败，调用方不得降级为「按时间戳找一条」。
 *
 * 不提供字符串形态——UI 与事务一律类型化传递。
 */
data class EntryKey(val timestamp: String, val content: String) {
    companion object {
        fun of(entry: ParsedEntry): EntryKey = EntryKey(entry.rawTimestamp, entry.content)
    }
}

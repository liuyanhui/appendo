package com.yiyue31.android.appendo.util

import android.content.Intent

/** 分享正文的长度上限（字符）；超出按 [ShareContent.TooLong] 明确告知，不笼统报「追加失败」。 */
internal const val SHARE_MAX_CONTENT_LENGTH = 10000

/** 分享内容的判定结果（specs 109；需求 1、74、76）。 */
internal sealed interface ShareContent {
    data class Valid(val text: String) : ShareContent

    /** 没有可写入的正文。 */
    object Invalid : ShareContent

    object TooLong : ShareContent

    /** 分享的是文件（只带了 `EXTRA_STREAM`）：不接收，调用方不得触碰任何数据文件。 */
    object FileOnly : ShareContent
}

/**
 * 判定一份分享里有没有可写入的正文（specs 109、TD-081）。纯函数，不读 Intent——
 * 取值与兜异常归调用方（畸形 Intent 按 [ShareContent.Invalid] 处置，TD-079）。
 *
 * 判定顺序固定：
 * 1. action 不是 `ACTION_SEND` → [ShareContent.Invalid]；
 * 2. [text] 非空白 → 按长度给 [ShareContent.Valid]／[ShareContent.TooLong]。以正文为准，
 *    不论是否同时带文件；
 * 3. 没有正文而带文件（[hasStream]）→ [ShareContent.FileOnly]；
 * 4. 否则 [ShareContent.Invalid]。
 *
 * 输入侧不做 trim：用户首尾空白原样写入文件（保真优先，2026-09-01 决策①）。
 */
internal fun resolveShareContent(action: String?, text: String?, hasStream: Boolean): ShareContent = when {
    action != Intent.ACTION_SEND -> ShareContent.Invalid
    !text.isNullOrBlank() ->
        if (text.length <= SHARE_MAX_CONTENT_LENGTH) ShareContent.Valid(text) else ShareContent.TooLong
    hasStream -> ShareContent.FileOnly
    else -> ShareContent.Invalid
}

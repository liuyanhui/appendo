package com.yiyue31.android.appendo.util

import android.content.Intent
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * 分享内容判定（specs 109、TC-116）：文本／空白／超长边界／仅文件／文本＋流以文本为准／非 SEND。
 * 读 Intent 的 Activity 侧兜异常不可在 JVM 上测。
 */
class ShareIntakeTest {

    private val send = Intent.ACTION_SEND

    @Test
    fun text_isAppended_verbatim() {
        assertEquals(ShareContent.Valid("https://example.com/a?b=1"), resolveShareContent(send, "https://example.com/a?b=1", false))
        assertEquals("首尾空白原样保留", ShareContent.Valid("  首尾空白  "), resolveShareContent(send, "  首尾空白  ", false))
    }

    @Test
    fun blankOrNullText_withoutStream_isInvalid() {
        assertEquals(ShareContent.Invalid, resolveShareContent(send, null, false))
        assertEquals(ShareContent.Invalid, resolveShareContent(send, "", false))
        assertEquals(ShareContent.Invalid, resolveShareContent(send, " \n\t", false))
    }

    @Test
    fun lengthLimit_boundary() {
        val limit = SHARE_MAX_CONTENT_LENGTH
        assertEquals("上限恰好", ShareContent.Valid("a".repeat(limit)), resolveShareContent(send, "a".repeat(limit), false))
        assertEquals("多一个字符即超长", ShareContent.TooLong, resolveShareContent(send, "a".repeat(limit + 1), false))
    }

    @Test
    fun streamOnly_isFileOnly_notAUriToWrite() {
        // 此前把 URI 字符串当内容写进数据文件（TD-081）
        assertEquals(ShareContent.FileOnly, resolveShareContent(send, null, true))
        assertEquals(ShareContent.FileOnly, resolveShareContent(send, "  ", true))
    }

    @Test
    fun textWithStream_textWins() {
        val verdict = resolveShareContent(send, "链接", true)
        assertEquals(ShareContent.Valid("链接"), verdict)
        assertEquals("正文可读时带不带文件结果相同", verdict, resolveShareContent(send, "链接", false))
    }

    @Test
    fun nonSendAction_isInvalid_evenWithText() {
        assertEquals(ShareContent.Invalid, resolveShareContent(Intent.ACTION_VIEW, "文字", false))
        assertEquals(ShareContent.Invalid, resolveShareContent(null, "文字", false))
        assertEquals(ShareContent.Invalid, resolveShareContent("android.intent.action.SEND_MULTIPLE", "文字", true))
    }

    @Test
    fun everyCombination() {
        val texts = listOf(null, " ", "正文", "a".repeat(SHARE_MAX_CONTENT_LENGTH + 1))
        val actions = listOf(send, Intent.ACTION_VIEW)
        for (action in actions) for (text in texts) for (hasStream in listOf(false, true)) {
            val expected = when {
                action != send -> ShareContent.Invalid
                text == null || text.isBlank() -> if (hasStream) ShareContent.FileOnly else ShareContent.Invalid
                text.length > SHARE_MAX_CONTENT_LENGTH -> ShareContent.TooLong
                else -> ShareContent.Valid(text!!)
            }
            assertEquals("action=$action text=${text?.length} hasStream=$hasStream",
                expected, resolveShareContent(action, text, hasStream))
        }
    }
}

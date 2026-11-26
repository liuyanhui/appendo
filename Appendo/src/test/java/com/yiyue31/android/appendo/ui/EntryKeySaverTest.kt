package com.yiyue31.android.appendo.ui

import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.SaverScope
import com.yiyue31.android.appendo.util.EntryKey
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Test

private fun <S, R : Any> Saver<S, R>.saveInTest(value: S): R =
    with(object : SaverScope {
        override fun canBeSaved(value: Any): Boolean = true
    }) {
        @Suppress("UNCHECKED_CAST")
        save(value) as R
    }

private fun <S, R : Any> Saver<S, R>.restoreInTest(value: R): S? =
    with(object : SaverScope {
        override fun canBeSaved(value: Any): Boolean = true
    }) {
        restore(value)
    }

/**
 * `NullableEntryKeySaver`（specs 110）：编辑草稿的归属条目与待删除条目按 key 过重建保全——
 * 同时间戳、内容不同的两条是两个不同的 key，恢复后不会串到另一条上。纯 JVM。
 */
class EntryKeySaverTest {

    private val ts = "2026-08-31 09:00:00.000"

    @Test
    fun key_roundTrip_arbitraryContent() {
        val key = EntryKey(ts, "多行\n含---与「引号」\n## 2026-01-01 00:00:00")
        assertEquals(key, NullableEntryKeySaver.restoreInTest(NullableEntryKeySaver.saveInTest(key)))
    }

    @Test
    fun null_roundTrip() {
        assertNull(NullableEntryKeySaver.restoreInTest(NullableEntryKeySaver.saveInTest(null)))
    }

    @Test
    fun sameTimestampDifferentContent_restoreAsDistinctKeys() {
        val first = NullableEntryKeySaver.restoreInTest(NullableEntryKeySaver.saveInTest(EntryKey(ts, "第一条")))!!
        val second = NullableEntryKeySaver.restoreInTest(NullableEntryKeySaver.saveInTest(EntryKey(ts, "第二条")))!!
        assertNotEquals(first, second)
        assertEquals(EntryKey(ts, "第二条"), second)
    }

    @Test
    fun corruptedSnapshot_restoresNull() {
        assertNull("空", NullableEntryKeySaver.restoreInTest(arrayListOf()))
        assertNull("版本不符", NullableEntryKeySaver.restoreInTest(arrayListOf("v9", "3", "abc", "1", "x")))
        assertNull("截断", NullableEntryKeySaver.restoreInTest(arrayListOf("v1", "3", "abc")))
        assertNull("字段为 null（半截）", NullableEntryKeySaver.restoreInTest(arrayListOf("v1", "N", "", "3", "abc")))
    }
}

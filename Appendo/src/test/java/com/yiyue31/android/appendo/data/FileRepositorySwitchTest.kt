package com.yiyue31.android.appendo.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * `switchFileGuarded`：「先校验后切换」的编排（specs 108(a)、TD-080）。网关以 lambda 注入，纯 JVM。
 */
class FileRepositorySwitchTest {

    private class Calls {
        val order = mutableListOf<String>()
    }

    @Test
    fun writableAndPersistable_switchesOnce() {
        val calls = Calls()
        val switched = switchFileGuarded(
            target = "uri",
            probeWritable = { calls.order += "probe" },
            persistPermission = { calls.order += "persist" },
            commit = { calls.order += "commit" },
            releasePermission = { calls.order += "release" }
        )
        assertTrue(switched)
        assertEquals(listOf("probe", "persist", "commit"), calls.order)
    }

    @Test
    fun readOnlyDocument_probeFails_configUntouched() {
        // 选到只读文件：提示「该文件不可写，未切换」，不崩溃，配置不变
        val calls = Calls()
        val switched = switchFileGuarded(
            target = "uri",
            probeWritable = { calls.order += "probe"; throw SecurityException("no write grant") },
            persistPermission = { calls.order += "persist" },
            commit = { calls.order += "commit" },
            releasePermission = { calls.order += "release" }
        )
        assertFalse(switched)
        assertEquals("未取授权即不提交", listOf("probe", "release"), calls.order)
    }

    @Test
    fun notPersistable_persistFails_configUntouched_permissionReleased() {
        val calls = Calls()
        val switched = switchFileGuarded(
            target = "uri",
            probeWritable = { calls.order += "probe" },
            persistPermission = { calls.order += "persist"; throw SecurityException("no persistable grant") },
            commit = { calls.order += "commit" },
            releasePermission = { calls.order += "release" }
        )
        assertFalse(switched)
        assertEquals(listOf("probe", "persist", "release"), calls.order)
    }

    @Test
    fun commitFails_switchReportedFalse_permissionReleased() {
        val calls = Calls()
        val switched = switchFileGuarded(
            target = "uri",
            probeWritable = { calls.order += "probe" },
            persistPermission = { calls.order += "persist" },
            commit = { calls.order += "commit"; throw IllegalStateException("prefs unavailable") },
            releasePermission = { calls.order += "release" }
        )
        assertFalse(switched)
        assertEquals(listOf("probe", "persist", "commit", "release"), calls.order)
    }

    @Test
    fun releaseItselfFailing_doesNotEscape() {
        val switched = switchFileGuarded(
            target = "uri",
            probeWritable = { throw SecurityException() },
            persistPermission = { },
            commit = { throw AssertionError("must not commit") },
            releasePermission = { throw SecurityException("nothing to release") }
        )
        assertFalse(switched)
    }
}

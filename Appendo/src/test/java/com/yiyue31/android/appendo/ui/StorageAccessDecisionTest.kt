package com.yiyue31.android.appendo.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 数据文件访问判定（specs 108(c)、TC-110；设计 `data-integrity-design.md` §3.8 决策表逐行）。
 * 主界面的处置 wiring（面板、退出多选、关移入流程）不可在 JVM 上测，这里钉住它唯一依赖的判定。
 */
class StorageAccessDecisionTest {

    private val saf = true
    private val default = false

    @Test
    fun decisionTable_everyRow() {
        // (持久化配置, 本次读失败, 此前已失效) → 判定
        val table = listOf(
            Triple(default, false, false) to StorageAccess.Readable(default),
            Triple(default, false, true) to StorageAccess.Readable(default),
            Triple(saf, false, false) to StorageAccess.Readable(saf),
            Triple(saf, false, true) to StorageAccess.Readable(saf),
            Triple(default, true, false) to StorageAccess.DefaultUnreadable,
            Triple(default, true, true) to StorageAccess.DefaultUnreadable,
            Triple(saf, true, false) to StorageAccess.SafUnreadable(showDialog = true),
            Triple(saf, true, true) to StorageAccess.SafUnreadable(showDialog = false)
        )

        for ((input, expected) in table) {
            val (useSaf, readFailed, failedBefore) = input
            assertEquals("useSaf=$useSaf readFailed=$readFailed failedBefore=$failedBefore",
                expected, evaluateStorageAccess(useSaf, readFailed, failedBefore))
        }
    }

    @Test
    fun readSucceeds_isReadable_evenIfItFailedBefore() {
        // 读成功即解除失效态，无论此前是否失效
        for (useSaf in listOf(default, saf)) {
            val verdict = evaluateStorageAccess(useSaf, readFailed = false, failedBefore = true)
            assertTrue(verdict is StorageAccess.Readable)
        }
    }

    @Test
    fun shareFellBackToDefault_mainReadSucceeds_clearsFailureWithoutDialog() {
        // TD-072：分享先于主界面发生并回退默认后，配置已是默认；主界面下次读成功即恢复正常
        val verdict = evaluateStorageAccess(useSaf = default, readFailed = false, failedBefore = true)

        assertTrue(verdict is StorageAccess.Readable)
        assertFalse((verdict as StorageAccess.Readable).useSaf)
    }

    @Test
    fun safUnreadable_dialogOnlyOnFirstDiscovery() {
        val (first, again) = listOf(false, true).map {
            (evaluateStorageAccess(saf, readFailed = true, failedBefore = it) as StorageAccess.SafUnreadable).showDialog
        }

        assertTrue("首次发现才弹框", first)
        assertFalse("已在失效态时不重复弹框", again)
    }

    @Test
    fun defaultUnreadable_neverCarriesADialog() {
        // 默认模式读不到只有面板与重试，判定里没有弹框这一维
        for (failedBefore in listOf(false, true)) {
            assertEquals(StorageAccess.DefaultUnreadable,
                evaluateStorageAccess(default, readFailed = true, failedBefore = failedBefore))
        }
    }
}

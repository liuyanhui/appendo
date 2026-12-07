package com.yiyue31.android.appendo.ui

import com.yiyue31.android.appendo.util.EntryKey
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * 重载后对账纯函数（批次二 S8，TD-065 ③；TC-105 的 JVM 腿）：选中集过滤、编辑目标陈旧、
 * 删除目标陈旧、执行中恢复后的关流程判定——四者全组合。含 KEEP_RETRY 格：
 * restored=true 且选中集非空 → closeFlowAndExitSelection=false（保持重试，不是「恢复一律关流程」）。
 */
class ReloadReconcileTest {

    private val k1 = EntryKey("2026-07-20 09:00:00.000", "甲")
    private val k2 = EntryKey("2026-07-20 10:00:00.000", "乙")
    private val k3 = EntryKey("2026-07-20 11:00:00.000", "丙")

    private fun entry(key: EntryKey) = LinkEntry(key.timestamp, key.content)

    // ---------- 选中集过滤（§7.3／§22.4） ----------

    @Test
    fun retainedSelection_dropsDeletedKeepsSurviving() {
        val r = reconcileAfterReload(
            previousSelection = setOf(k1, k2, k3),
            current = listOf(entry(k1), entry(k3)), // k2 已不在
            editingKey = null, deleteKey = null, restoredFromExecuting = false
        )
        assertEquals(setOf(k1, k3), r.selectedKeys)
    }

    @Test
    fun retainedSelection_emptyWhenNothingSurvives() {
        val r = reconcileAfterReload(
            previousSelection = setOf(k1, k2),
            current = emptyList(),
            editingKey = null, deleteKey = null, restoredFromExecuting = false
        )
        assertTrue(r.selectedKeys.isEmpty())
    }

    // ---------- 编辑／删除目标陈旧校验（TD-051 §3.4，按 key） ----------

    @Test
    fun staleTargets_flaggedOnlyWhenAbsent() {
        val r = reconcileAfterReload(
            previousSelection = emptySet(),
            current = listOf(entry(k1), entry(k2)),
            editingKey = k1,   // 仍在——不陈旧
            deleteKey = k3,    // 已不在——陈旧
            restoredFromExecuting = false
        )
        assertFalse(r.editingTargetStale)
        assertTrue(r.deleteTargetStale)
    }

    @Test
    fun sameTimestampDifferentContent_isNotTheAddressedEntry() {
        // 按 key 校验（specs 110）：同时间戳、内容不同的另一条不算「仍存在」
        val sameTsOtherContent = EntryKey(k1.timestamp, "另一条")
        val r = reconcileAfterReload(
            previousSelection = emptySet(),
            current = listOf(entry(sameTsOtherContent)),
            editingKey = k1,
            deleteKey = null,
            restoredFromExecuting = false
        )
        assertTrue("同时间戳另一条不算仍存在", r.editingTargetStale)
    }

    @Test
    fun nullTargets_neverStale() {
        val r = reconcileAfterReload(
            previousSelection = emptySet(),
            current = emptyList(),
            editingKey = null, deleteKey = null, restoredFromExecuting = false
        )
        assertFalse(r.editingTargetStale)
        assertFalse(r.deleteTargetStale)
    }

    // ---------- 执行中恢复的关流程判定（TD-051 §3.3）——全组合 ----------

    @Test
    fun restored_true_retainedEmpty_closeFlow() {
        val r = reconcileAfterReload(
            previousSelection = setOf(k1),
            current = emptyList(), // 事务实际已完成——选中集被清空
            editingKey = null, deleteKey = null,
            restoredFromExecuting = true
        )
        assertTrue("选中集空＝条目已移走＝事务已完成→关流程退多选", r.closeFlowAndExitSelection)
    }

    @Test
    fun restored_true_retainedNonEmpty_keepRetry_notCloseFlow() {
        // KEEP_RETRY 格：恢复执行中但选中集非空＝未发生/部分完成——保持重试，不关流程
        val r = reconcileAfterReload(
            previousSelection = setOf(k1, k2),
            current = listOf(entry(k1)), // 仍有一条在源
            editingKey = null, deleteKey = null,
            restoredFromExecuting = true
        )
        assertFalse("选中集非空→KEEP_RETRY：不得关流程", r.closeFlowAndExitSelection)
    }

    @Test
    fun restored_false_skipsDecision_evenIfRetainedEmpty() {
        val r = reconcileAfterReload(
            previousSelection = setOf(k1),
            current = emptyList(),
            editingKey = null, deleteKey = null,
            restoredFromExecuting = false // 正常重载（非执行中恢复）
        )
        assertFalse("restored=false 跳过第 4 步——空选中集只是外部删除所致", r.closeFlowAndExitSelection)
    }
}

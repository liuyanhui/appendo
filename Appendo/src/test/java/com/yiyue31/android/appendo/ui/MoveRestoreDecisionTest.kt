package com.yiyue31.android.appendo.ui

import com.yiyue31.android.appendo.data.TopicDocument
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * [MoveRestoreDecision] 2×2 全组合（N-4/TD-051 设计 §3.3；真机在途窗口不可靠命中——JVM 钉死，
 * TC-102 主判据）。另有 [MoveFlowRestore]：流程步恢复后补「不保存」的主题列表与同名对象（TD-094）。
 */
class MoveRestoreDecisionTest {

    @Test
    fun notRestoredExecuting_none() {
        assertEquals(MoveRestoreDecision.Action.NONE, MoveRestoreDecision.decide(false, true))
        assertEquals(MoveRestoreDecision.Action.NONE, MoveRestoreDecision.decide(false, false))
    }

    @Test
    fun executing_keysEmpty_closeFlow() {
        // 事务实际已完成（条目已不在源）——静默关流程，不发假失败信号
        assertEquals(MoveRestoreDecision.Action.CLOSE_FLOW, MoveRestoreDecision.decide(true, true))
    }

    @Test
    fun executing_keysRemain_keepRetry() {
        // 未发生/部分完成（84(d) 软中间态）——保持重试，幂等收敛
        assertEquals(MoveRestoreDecision.Action.KEEP_RETRY, MoveRestoreDecision.decide(true, false))
    }

    // ==================== TD-094：流程步恢复后补「不保存」的两样数据 ====================

    private fun topic(name: String, count: Int = 3) = TopicDocument(
        file = File("files/topics/$name.md"),
        displayName = name,
        createdAt = 1795057663684L,
        entryCount = count
    )

    @Test
    fun restored_toTargetStep_stepSurvivesButNeedsTopicList() {
        // 真机缺陷（TD-094）：流程步随快照保存，目标列表不保存——恢复后对话框在、列表里只剩「新建主题…」
        val h = MoveFlowHolder()
        h.start(MoveVerb.MOVE_IN, MoveFlowStep.SELECT_TARGET)
        val restored = MoveFlowHolder.restored(MoveFlowSnapshotCodec.decode(MoveFlowSnapshotCodec.encode(h.snapshot())))

        assertEquals(MoveFlowStep.SELECT_TARGET, restored.step)
        assertTrue("目标选择步要主题列表", MoveFlowRestore.needsTopics(restored.step))
    }

    @Test
    fun restored_toSameNameStep_needsTopicListToRederiveExisting() {
        val h = MoveFlowHolder()
        h.start(MoveVerb.MOVE_IN, MoveFlowStep.SAME_NAME)
        h.newTopicInput = "QA%Topic"
        val restored = MoveFlowHolder.restored(MoveFlowSnapshotCodec.decode(MoveFlowSnapshotCodec.encode(h.snapshot())))

        assertEquals(MoveFlowStep.SAME_NAME, restored.step)
        assertEquals("命名草稿随快照保存", "QA%Topic", restored.newTopicInput)
        assertTrue("同名对象不保存，要靠列表重推导", MoveFlowRestore.needsTopics(restored.step))
    }

    @Test
    fun stepsNotUsingTopicList_doNotReload() {
        assertFalse(MoveFlowRestore.needsTopics(MoveFlowStep.NEW_TOPIC))
        assertFalse(MoveFlowRestore.needsTopics(MoveFlowStep.CONFIRM))
        assertFalse(MoveFlowRestore.needsTopics(null))
    }

    @Test
    fun sameNameTopic_followsCreateRule_trimAndIgnoreCase() {
        val topics = listOf(topic("QA%Topic", 5), topic("Other", 2))

        assertEquals("QA%Topic", MoveFlowRestore.sameNameTopic(topics, "QA%Topic")?.displayName)
        assertEquals("与创建时的同名检测同口径：去首尾空白", "QA%Topic", MoveFlowRestore.sameNameTopic(topics, "  QA%Topic ")?.displayName)
        assertEquals("与创建时的同名检测同口径：忽略大小写", 2, MoveFlowRestore.sameNameTopic(topics, "other")?.entryCount)
        assertNull("已不存在（或并非同名）→ null", MoveFlowRestore.sameNameTopic(topics, "Nothing"))
        assertNull(MoveFlowRestore.sameNameTopic(emptyList(), "QA%Topic"))
    }

    @Test
    fun settle_sameNameStepRestored_rederivesExistingAndStays() {
        // 真机缺陷（TD-094）：恢复到同名指路步，同名对象是空的——「已存在同名主题“”，是否移入该主题？」
        val r = MoveFlowRestore.settle(
            MoveFlowStep.SAME_NAME, "qa%topic", listOf(topic("QA%Topic", 5), topic("Other")), null
        )

        assertEquals("按命名草稿重推导出同名对象", "QA%Topic", r.sameName?.displayName)
        assertEquals(MoveFlowStep.SAME_NAME, r.step)
    }

    @Test
    fun settle_sameNameGone_backToNameStep() {
        // 重推导不出同名对象（主题已不在／列表取不到）——不留空名字的指路框，回命名步（草稿在 holder 里没动）
        val gone = MoveFlowRestore.settle(MoveFlowStep.SAME_NAME, "Nothing", listOf(topic("QA%Topic")), null)
        assertNull(gone.sameName)
        assertEquals(MoveFlowStep.NEW_TOPIC, gone.step)

        val unreadable = MoveFlowRestore.settle(MoveFlowStep.SAME_NAME, "QA%Topic", emptyList(), null)
        assertNull(unreadable.sameName)
        assertEquals(MoveFlowStep.NEW_TOPIC, unreadable.step)
    }

    @Test
    fun settle_sameNameHeldByHost_untouched() {
        // 正常流程：宿主自己设好了同名对象——原样带回，不换实例、不动步骤
        val existing = topic("QA%Topic")
        val r = MoveFlowRestore.settle(MoveFlowStep.SAME_NAME, "QA%Topic", listOf(existing), existing)

        assertSame(existing, r.sameName)
        assertEquals(MoveFlowStep.SAME_NAME, r.step)
    }

    @Test
    fun settle_targetStep_onlyHandsBackTheList() {
        val list = listOf(topic("QA%Topic"))
        val r = MoveFlowRestore.settle(MoveFlowStep.SELECT_TARGET, "QA%Topic", list, null)

        assertSame(list, r.topics)
        assertNull(r.sameName)
        assertEquals(MoveFlowStep.SELECT_TARGET, r.step)
    }
}
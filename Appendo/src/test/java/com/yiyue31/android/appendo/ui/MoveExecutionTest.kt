package com.yiyue31.android.appendo.ui

import com.yiyue31.android.appendo.util.AppendBatchResult
import com.yiyue31.android.appendo.util.EntryKey
import com.yiyue31.android.appendo.util.EntryParser
import com.yiyue31.android.appendo.util.MarkdownFileOperations
import com.yiyue31.android.appendo.util.MarkdownFormatter
import com.yiyue31.android.appendo.util.MoveResult
import com.yiyue31.android.appendo.util.ParsedEntry
import com.yiyue31.android.appendo.util.ReadResult
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.yield
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.coroutines.CoroutineContext

/**
 * 共享执行编排（批次二 S8，TD-065 ②；TC-102／TC-050 的 JVM 腿）：三动词的 executeMove
 * 收口纯 JVM 直测——防重入、动词校验、executing 置位/复位语义、成功/失败/SameDocument 的
 * 宿主回调、指路旗标消费边界与异常隔离、**取消不复位 executing**（TD-051）。
 *
 * 事务句柄用假实现（[FakeDoc]）；`executing` 的「事务期间为 true」由 source 读回调在事务内采集
 * （`Dispatchers.Unconfined` 下事务与断言同线程——事务返回后再读必迟到，设计 §9.1 的既定手法）。
 * 不引入 kotlinx-coroutines-test；取消腿用手动派发器控制事务块的执行时机。
 */
class MoveExecutionTest {

    /** 假文档：内容读写直通内存；deleteEntries 视作全删成功（keys.size）。 */
    private class FakeDoc(
        var content: String,
        var writeFails: Boolean = false,
        private val onRead: (() -> Unit)? = null
    ) : MarkdownFileOperations {
        override fun append(content: String) = true
        override fun appendReturningTimestamp(content: String): String? = null
        override fun readAll(): String = content
        override fun readAllWithStatus(): ReadResult {
            onRead?.invoke()
            return ReadResult(content, recovered = false, failed = false)
        }
        override fun clear() = true
        override fun exists() = true
        override fun initHeader() = true
        override fun deleteEntries(keys: Set<EntryKey>): Int? = keys.size
        override fun updateEntry(key: EntryKey, newContent: String) = false
        override fun appendMissingEntries(entries: List<ParsedEntry>): AppendBatchResult? = null
        override fun writeAll(content: String): Boolean {
            if (writeFails) return false
            this.content = content
            return true
        }
        override fun appendEntry(timestamp: String, content: String) = true
    }

    /** 手动派发器：把事务块排队而不立即执行——取消腿用它控制执行时机。 */
    private class QueueDispatcher : CoroutineDispatcher() {
        val queue = ArrayDeque<Runnable>()
        override fun dispatch(context: CoroutineContext, block: Runnable) {
            queue.add(block)
        }
    }

    private val header = MarkdownFormatter.FILE_HEADER
    private val entryA = EntryParser.format("2026-07-20 09:00:00.000", "甲")
    private val keys = setOf(EntryKey("2026-07-20 09:00:00.000", "甲"))

    private fun startedFlow(verb: MoveVerb): MoveFlowHolder =
        MoveFlowHolder().apply { start(verb, MoveFlowStep.CONFIRM) }

    private fun request(
        source: MarkdownFileOperations,
        target: MarkdownFileOperations,
        firstMoveGuide: () -> String? = { null }
    ) = MoveRequest(
        source = source, target = target, keys = keys,
        useSaf = false, sourceName = "主列表", targetName = "T",
        firstMoveGuide = firstMoveGuide
    )

    // ---------- 成功 ----------

    @Test
    fun success_onSuccessExactlyOnce_executingResets_refreshMainTrue() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_IN)
        val executingDuring = AtomicBoolean(false)
        val source = FakeDoc(header + entryA, onRead = { executingDuring.set(flow.executing) })
        val target = FakeDoc(header)
        val onSuccess = AtomicInteger(0)
        val settled = mutableListOf<MoveOutcome>()

        val job = executeMove(
            flow, request(source, target),
            io = Dispatchers.Unconfined,
            onSuccess = { onSuccess.incrementAndGet() },
            onSettled = { settled += it }
        )
        assertNotNull(job)
        job!!.join()

        assertTrue("事务执行期间 executing 为 true（事务内采集）", executingDuring.get())
        assertFalse("落定后 executing 复位", flow.executing)
        assertEquals("onSuccess 恰好一次", 1, onSuccess.get())
        assertTrue("MOVE_IN 成功 refreshMain=true（主文件＝源已删改）", settled.single().refreshMain)
        assertNull("成功不置 failed", if (flow.failed) "failed" else null)
    }

    // ---------- 失败 ----------

    @Test
    fun targetWriteFails_markFailed_noOnSuccess_retryFace() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_IN)
        val source = FakeDoc(header + entryA)
        val target = FakeDoc(header, writeFails = true)
        val onSuccess = AtomicInteger(0)
        val settled = mutableListOf<MoveOutcome>()

        val job = executeMove(
            flow, request(source, target),
            io = Dispatchers.Unconfined,
            onSuccess = { onSuccess.incrementAndGet() },
            onSettled = { settled += it }
        )
        job!!.join()

        assertFalse(flow.executing)
        assertEquals("失败不调 onSuccess", 0, onSuccess.get())
        assertTrue("对话框保持变「重试」（84(b)）", flow.failed)
        assertTrue("失败态 keepRetryState=true", settled.single().keepRetryState)
        assertEquals(Microcopy.toastMoveFailedTargetWrite(), settled.single().toast)
    }

    // ---------- SameDocument ----------

    @Test
    fun sameDocument_contextUntouched_noCallbacksAdvanceFlow() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_IN)
        val doc = FakeDoc(header + entryA)
        val onSuccess = AtomicInteger(0)
        val settled = mutableListOf<MoveOutcome>()

        val job = executeMove(
            flow, request(doc, doc), // 引用相等 → SameDocument
            io = Dispatchers.Unconfined,
            onSuccess = { onSuccess.incrementAndGet() },
            onSettled = { settled += it }
        )
        job!!.join()

        assertEquals(0, onSuccess.get())
        assertFalse("SameDocument 不置 failed", flow.failed)
        assertSame("流程步不动", MoveFlowStep.CONFIRM, flow.step)
        assertEquals(MoveVerb.MOVE_IN, flow.verb)
    }

    // ---------- 防重入与动词校验 ----------

    @Test
    fun reentry_executingAlreadyTrue_returnsNull_noCoroutine() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_IN)
        flow.markExecuting(true) // 模拟上一次执行尚未落定（双击）

        val job = executeMove(
            flow, request(FakeDoc(header + entryA), FakeDoc(header)),
            io = Dispatchers.Unconfined, onSuccess = {}, onSettled = {}
        )

        assertNull("防重入：不发起协程", job)
        assertTrue(flow.executing)
    }

    @Test
    fun verbNull_returnsNull_flowUntouched() = runBlocking {
        val flow = MoveFlowHolder() // 未 start——verb=null

        val job = executeMove(
            flow, request(FakeDoc(header + entryA), FakeDoc(header)),
            io = Dispatchers.Unconfined, onSuccess = {}, onSettled = {}
        )

        assertNull("动词为 null：不发起", job)
        assertFalse(flow.executing)
    }

    // ---------- 指路旗标（§15.4 U1） ----------

    @Test
    fun firstMoveGuide_consumedOnlyForMoveInMovedPositive_appendsSuffix() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_IN)
        val guideCalls = AtomicInteger(0)
        val source = FakeDoc(header + entryA)
        val settled = mutableListOf<MoveOutcome>()

        val job = executeMove(
            flow, request(source, FakeDoc(header), firstMoveGuide = { guideCalls.incrementAndGet(); "｜首次指路" }),
            io = Dispatchers.Unconfined, onSuccess = {}, onSettled = { settled += it }
        )
        job!!.join()

        assertEquals("仅移入且 moved>0 消费一次", 1, guideCalls.get())
        assertEquals("指路后缀拼进成功 toast", Microcopy.toastMovedCount(1) + "｜首次指路", settled.single().toast)
    }

    @Test
    fun firstMoveGuide_notConsumedForMoveOut() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_OUT)
        val guideCalls = AtomicInteger(0)
        val source = FakeDoc(header + entryA)
        val target = FakeDoc(header)
        val request = MoveRequest(
            source = source, target = target, keys = keys,
            useSaf = false, sourceName = "T", targetName = "主列表",
            firstMoveGuide = { guideCalls.incrementAndGet(); "｜首次指路" }
        )

        val job = executeMove(flow, request, io = Dispatchers.Unconfined, onSuccess = {}, onSettled = {})
        job!!.join()

        assertEquals("移出不消费旗标", 0, guideCalls.get())
    }

    @Test
    fun firstMoveGuideThrowing_isolated_onSuccessStillRuns() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_IN)
        val source = FakeDoc(header + entryA)
        val onSuccess = AtomicInteger(0)
        val settled = mutableListOf<MoveOutcome>()

        val job = executeMove(
            flow, request(source, FakeDoc(header), firstMoveGuide = { error("旗标存储炸了") }),
            io = Dispatchers.Unconfined,
            onSuccess = { onSuccess.incrementAndGet() },
            onSettled = { settled += it }
        )
        job!!.join()

        assertEquals("旗标异常不中断收尾（runCatching 隔离，Δ6）", 1, onSuccess.get())
        assertFalse(flow.executing)
        assertEquals("无后缀＝照常映射", Microcopy.toastMovedCount(1), settled.single().toast)
    }

    // ---------- 取消语义（TD-051） ----------

    @Test
    fun cancellation_doesNotResetExecuting() = runBlocking {
        val flow = startedFlow(MoveVerb.MOVE_OUT)
        val io = QueueDispatcher()
        val source = FakeDoc(header + entryA)
        val target = FakeDoc(header)
        val onSuccess = AtomicInteger(0)

        val job = executeMove(
            flow, request(source, target),
            io = io,
            onSuccess = { onSuccess.incrementAndGet() },
            onSettled = {}
        )
        assertNotNull(job)
        assertTrue("launch 前同步置位", flow.executing)
        yield() // 让协程跑到 withContext(io) 挂起——事务块已排队、尚未执行
        assertTrue("事务块已派发排队", io.queue.isNotEmpty())

        job!!.cancel()
        // 手动排空派发队列：真实派发器上事务块总会被线程执行完，随后 withContext 在已取消的
        // 语境下以 CancellationException 收尾（结果被丢弃）——手动队列须自己跑完这一步，
        // 挂起方的恢复等的就是它。跑完前 join() 会永远等不到（这正是死锁陷阱所在）。
        while (io.queue.isNotEmpty()) io.queue.removeFirst().run()
        job.join()

        assertTrue("取消不复位 executing——配置变更重建的快照须捕获 true 触发重推导（TD-051）", flow.executing)
        assertEquals("取消不调 onSuccess", 0, onSuccess.get())
    }
}

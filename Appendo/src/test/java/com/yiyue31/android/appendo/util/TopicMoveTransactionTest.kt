package com.yiyue31.android.appendo.util

import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.io.File
import java.util.concurrent.ConcurrentLinkedQueue

/**
 * TopicMoveTransaction 组合事务测试（T-03，设计 §10.2 第一行 ①~⑬）：纯 JVM。
 *
 * 构造沿 FileBasedMarkdownFileTest 先例：真实临时目录文件，atomicWrite / deleteEntries / move 全走真实 FS 与真实全局锁。
 *
 * 注入适配：
 * - 读失败注入＝把路径占为目录（`file.mkdirs()`）而非 `setReadable(false)`——Windows 上
 *   File 权限 API 对 JDK 读取拦截不可靠，路径为目录时 FileInputStream 必抛异常；
 * - 写失败注入＝经 [FlakyFileIo]（I/O 缝，TD-084）拒 rename＋拒退化覆写——三平台确定性
 *   生效（原「文件置只读」注入在 POSIX 上 rename 可替换只读目标、空转）；真机目录级
 *   chmod（89(c)）另行覆盖。
 */
class TopicMoveTransactionTest {

    private lateinit var sourceFile: File
    private lateinit var targetFile: File
    private lateinit var source: FileBasedMarkdownFile
    private lateinit var target: FileBasedMarkdownFile

    @Before
    fun setup() {
        sourceFile = File.createTempFile("appendo-move-src-", ".md")
        sourceFile.delete() // 起始不存在
        source = FileBasedMarkdownFile(sourceFile)
        targetFile = File.createTempFile("appendo-move-tgt-", ".md")
        targetFile.delete() // 起始不存在
        target = FileBasedMarkdownFile(targetFile)
    }

    @After
    fun teardown() {
        sourceFile.delete() // 路径被占为目录的用例：删空目录
        targetFile.delete()
    }

    /** 造源文件：initHeader 后按给定 (ts, content) 追加，返回 parse 产物（权威条目集）。 */
    private fun buildSource(vararg entries: Pair<String, String>): List<ParsedEntry> {
        assertTrue(source.initHeader())
        entries.forEach { (ts, c) -> assertTrue(source.appendEntry(ts, c)) }
        return EntryParser.parse(source.readAll())
    }

    private fun keysOf(entries: List<ParsedEntry>): Set<EntryKey> =
        entries.map { EntryKey.of(it) }.toSet()

    // ==================== ① 成功：升序、时间戳与内容原样 ====================

    @Test
    fun move_success_targetAscending_originalTimestampsAndContentPreserved() {
        val sourceEntries = buildSource(
            "2026-07-20 10:00:00.000" to "later",
            "2020-01-01 00:00:00" to "seconds-level", // 秒级历史条目
            "2026-07-20 09:00:00.000" to "earlier"
        )
        assertTrue(target.initHeader())
        assertTrue(target.appendEntry("2019-01-01 00:00:00.000", "existing"))

        val result = TopicMoveTransaction.move(source, target, keysOf(sourceEntries))

        assertEquals(MoveResult.Success(moved = 3, skippedExisting = 0, missingFromSource = 0), result)
        val targetEntries = EntryParser.parse(target.readAll())
        assertEquals("原有 1 + 移入 3", 4, targetEntries.size)
        // 目标按时间戳升序含所选（字符串升序 = 时间升序）
        assertEquals(
            listOf(
                "2019-01-01 00:00:00.000",
                "2020-01-01 00:00:00",
                "2026-07-20 09:00:00.000",
                "2026-07-20 10:00:00.000"
            ),
            targetEntries.map { it.rawTimestamp }
        )
        // 时间戳与内容原样（秒级条目原样——不补 .000）
        val secondsEntry = targetEntries.first { it.rawTimestamp == "2020-01-01 00:00:00" }
        assertEquals("seconds-level", secondsEntry.content)
        assertEquals("源中所选全删（归一化为文件头）", 0, EntryParser.parse(source.readAll()).size)
    }

    // ==================== ② 目标部分已存在：不重复写、源全删、计数正确 ====================

    @Test
    fun move_targetPartiallyExists_noDuplicateWrite_sourceFullyDeleted() {
        val sourceEntries = buildSource(
            "2026-07-20 09:00:00.000" to "a",
            "2026-07-20 10:00:00.000" to "b",
            "2026-07-20 11:00:00.000" to "c"
        )
        assertTrue(target.initHeader())
        assertTrue(target.appendEntry("2026-07-20 09:00:00.000", "a")) // 已存在 2 条之一
        assertTrue(target.appendEntry("2026-07-20 10:00:00.000", "b")) // 之二

        val result = TopicMoveTransaction.move(source, target, keysOf(sourceEntries))

        assertEquals(MoveResult.Success(moved = 1, skippedExisting = 2, missingFromSource = 0), result)
        val targetEntries = EntryParser.parse(target.readAll())
        assertEquals("不重复写入：3 键各一条", 3, targetEntries.size)
        assertEquals("目标 key 无重复", 3, targetEntries.map { EntryKey.of(it) }.toSet().size)
        assertEquals("源全删", 0, EntryParser.parse(source.readAll()).size)
    }

    // ==================== ③ N=0：全部 skipped、源全删 ====================

    @Test
    fun move_allAlreadyInTarget_successNZero_sourceFullyDeleted() {
        val sourceEntries = buildSource(
            "2026-07-20 09:00:00.000" to "a",
            "2026-07-20 10:00:00.000" to "b"
        )
        assertTrue(target.initHeader())
        sourceEntries.forEach { assertTrue(target.appendEntry(it.rawTimestamp, it.content)) }
        val targetBefore = targetFile.readText()

        val result = TopicMoveTransaction.move(source, target, keysOf(sourceEntries))

        assertEquals("N=0 全 skipped 是 Success 语义（87：无失败读感）", MoveResult.Success(0, 2, 0), result)
        assertEquals("目标逐字节不变（toAdd 空＝免写）", targetBefore, targetFile.readText())
        assertEquals("源全删", 0, EntryParser.parse(source.readAll()).size)
    }

    // ==================== ④ 写入段注入失败：源逐字节原样 ====================

    @Test
    fun move_injectedTargetWriteFailure_sourceAndTargetByteIdentical() {
        buildSource("2026-07-20 09:00:00.000" to "a")
        assertTrue(target.initHeader())
        val sourceBefore = sourceFile.readBytes()
        val targetBefore = targetFile.readBytes()

        val result = TopicMoveTransaction.move(
            source, target,
            setOf(EntryKey("2026-07-20 09:00:00.000", "a")),
            MoveFaults.FAIL_TARGET_WRITE
        )

        assertEquals(MoveResult.TargetWriteFailed, result)
        assertArrayEquals("源原样（逐字节对比）", sourceBefore, sourceFile.readBytes())
        assertArrayEquals("目标不写", targetBefore, targetFile.readBytes())
    }

    // ==================== ⑤ 删除段注入失败：目标已写全（"两边都有"） ====================

    @Test
    fun move_injectedSourceDeleteFailure_targetFullyWritten_bothHaveEntries() {
        val sourceEntries = buildSource("2026-07-20 09:00:00.000" to "a")
        assertTrue(target.initHeader())

        val result = TopicMoveTransaction.move(source, target, keysOf(sourceEntries), MoveFaults.FAIL_SOURCE_DELETE)

        assertEquals(MoveResult.SourceDeleteFailed(moved = 1, skippedExisting = 0, missingFromSource = 0), result)
        assertEquals("目标已写全（两边都有）", 1, EntryParser.parse(target.readAll()).size)
        assertEquals("源未删（两边都有）", 1, EntryParser.parse(source.readAll()).size)
    }

    // ==================== ⑥ 幂等收敛：⑤ 态后重跑同 keys ====================

    @Test
    fun move_retryAfterSourceDeleteFailure_convergesIdempotently() {
        val sourceEntries = buildSource(
            "2026-07-20 09:00:00.000" to "a",
            "2026-07-20 10:00:00.000" to "b"
        )
        assertTrue(target.initHeader())
        val keys = keysOf(sourceEntries)
        assertEquals(
            MoveResult.SourceDeleteFailed(2, 0, 0),
            TopicMoveTransaction.move(source, target, keys, MoveFaults.FAIL_SOURCE_DELETE)
        )

        // ⑤ 态（两边都有）后重跑同 keys（无注入）→ 幂等收敛
        val retry = TopicMoveTransaction.move(source, target, keys)

        assertEquals(MoveResult.Success(0, 2, 0), retry)
        assertEquals("源清空", 0, EntryParser.parse(source.readAll()).size)
        val targetEntries = EntryParser.parse(target.readAll())
        assertEquals("目标无重复（2 键各一条）", 2, targetEntries.size)
        assertEquals(2, targetEntries.map { EntryKey.of(it) }.toSet().size)
    }

    // ==================== ⑦ 并发终态判据：move＋append 双线程多轮 ====================

    @Test
    fun move_concurrentWithAppend_finalStateConsistent() {
        val sourceEntries = buildSource(
            "2026-07-20 09:00:00.000" to "初始-1",
            "2026-07-20 10:00:00.000" to "初始-2",
            "2026-07-20 11:00:00.000" to "初始-3"
        )
        assertTrue(target.initHeader())
        val keys = keysOf(sourceEntries)
        val appendCount = 25
        val moveRounds = 8
        val errors = ConcurrentLinkedQueue<String>()

        val moveThread = Thread {
            repeat(moveRounds) {
                val r = TopicMoveTransaction.move(source, target, keys)
                // 每轮事务原子成立（84(a) 互斥）；轮内是 Success(3,0,0)/Success(0,·,·) 取决于交错
                // ——弃时序断言（锁公平性/调度顺序非契约），只记录失败
                if (r !is MoveResult.Success) errors.add("move 轮次失败: $r")
            }
        }
        val appendThread = Thread {
            repeat(appendCount) { i ->
                if (!source.append("并发条目$i")) errors.add("append $i 失败")
            }
        }
        moveThread.start()
        appendThread.start()
        moveThread.join()
        appendThread.join()

        assertTrue("并发期间无失败轮次：$errors", errors.isEmpty())

        // 终态一致（弃时序断言）：源条目集 = 期望（初始 3 条已移走、并发 append 的条目全部在源）
        val srcEntries = EntryParser.parse(source.readAll())
        assertEquals("并发 append 的条目全部在源", appendCount, srcEntries.size)
        assertEquals(
            "源条目集恰为 append 集（无丢失/无重复/初始条目已移走）",
            (0 until appendCount).map { "并发条目$it" }.toSet(),
            srcEntries.map { it.content }.toSet()
        )
        // 目标无重复无丢失：恰含初始 3 键
        val tgtEntries = EntryParser.parse(target.readAll())
        assertEquals("目标无重复", 3, tgtEntries.size)
        assertEquals("目标无丢失（恰含初始 3 键）", keys, tgtEntries.map { EntryKey.of(it) }.toSet())
    }

    // ==================== ⑧ 源读失败 → SourceReadFailed 零副作用 ====================

    @Test
    fun move_sourceReadFailure_cleanFailureZeroSideEffect() {
        buildSource("2026-07-20 09:00:00.000" to "a")
        assertTrue(target.initHeader())
        assertTrue(target.appendEntry("2019-01-01 00:00:00.000", "existing"))
        val targetBefore = targetFile.readBytes()
        // 读失败注入（Windows 适配，T-02 先例）：路径占为目录——读取必抛异常
        // （等价"源文件 setReadable(false)"意图；POSIX 差异见文件头注释）
        sourceFile.delete()
        assertTrue("读失败注入：源路径占为目录", sourceFile.mkdirs())

        val result = TopicMoveTransaction.move(source, target, setOf(EntryKey("2026-07-20 09:00:00.000", "a")))

        assertEquals(MoveResult.SourceReadFailed, result)
        assertArrayEquals("零副作用：目标逐字节不变", targetBefore, targetFile.readBytes())
        assertTrue("源（目录）无写入痕迹", sourceFile.listFiles()!!.isEmpty())
    }

    // ==================== ⑨ 目标不存在（懒创建兜底）→ FILE_HEADER 起步 ====================

    @Test
    fun move_targetNotExists_lazyCreateStartingFromFileHeader() {
        val sourceEntries = buildSource("2026-07-20 09:00:00.000" to "a")
        // target 不 initHeader——保持不存在，验懒创建兜底

        val result = TopicMoveTransaction.move(source, target, keysOf(sourceEntries))

        assertEquals(MoveResult.Success(1, 0, 0), result)
        val targetContent = target.readAll()
        assertTrue(
            "以 FILE_HEADER 起步",
            targetContent.startsWith(MarkdownFormatter.FILE_HEADER)
        )
        val targetEntries = EntryParser.parse(targetContent)
        assertEquals(1, targetEntries.size)
        assertEquals("2026-07-20 09:00:00.000", targetEntries[0].rawTimestamp)
        assertEquals("a", targetEntries[0].content)
    }

    // ==================== ⑩ 目标读失败 → TargetReadFailed 源未动 ====================

    @Test
    fun move_targetReadFailure_sourceUntouched() {
        buildSource("2026-07-20 09:00:00.000" to "a")
        val sourceBefore = sourceFile.readBytes()
        // 目标读失败注入（Windows 适配，同 ⑧ mkdirs 法；等价 chmod 000 / setReadable(false)）
        assertTrue("目标路径占为目录", targetFile.mkdirs())

        val result = TopicMoveTransaction.move(source, target, setOf(EntryKey("2026-07-20 09:00:00.000", "a")))

        assertEquals(MoveResult.TargetReadFailed, result)
        assertArrayEquals("源未动（逐字节对比）", sourceBefore, sourceFile.readBytes())
        assertTrue("目标（目录）无写入痕迹", targetFile.listFiles()!!.isEmpty())
    }

    // ==================== ⑪ IO 失败打在 deleteEntries 实现上（非 faults 枚举注入） ====================

    @Test
    fun move_ioFailureOnSourceDeleteEntries_mapsSourceDeleteFailed() {
        val sourceEntries = buildSource(
            "2026-07-20 09:00:00.000" to "a",
            "2026-07-20 10:00:00.000" to "b"
        )
        assertTrue(target.initHeader())
        val keys = keysOf(sourceEntries)
        // IO 失败（非 faults 枚举注入，TD-084 经 I/O 缝确定性注入）：源句柄另建一个带 FlakyFileIo
        // 的实例（同一底层文件，buildSource 已用生产句柄写好内容）——deleteEntries 内 atomicWrite
        // 拒 rename＋拒退化覆写返 null；目标句柄仍用生产实现。三平台一致。
        val io = FlakyFileIo()
        val flakySource = FileBasedMarkdownFile(sourceFile, io)
        io.failRename = true
        io.failOverwrite = true
        try {
            // 直接打在实现上复核：deleteEntries 返回 null（失败）而非 0
            assertNull("deleteEntries 实现返 null（操作未发生）", flakySource.deleteEntries(keys))
            assertTrue("改名路径被真实触发", io.renames > 0)
            assertTrue("退化覆写路径被真实触发", io.overwrites > 0)
            // move 捕获该 null 并映射 SourceDeleteFailed
            val result = TopicMoveTransaction.move(flakySource, target, keys)
            assertEquals(MoveResult.SourceDeleteFailed(moved = 2, skippedExisting = 0, missingFromSource = 0), result)
            assertEquals("两边都有：目标已写全", 2, EntryParser.parse(target.readAll()).size)
            assertEquals("源未删（写失败注入下删除未发生）", 2, EntryParser.parse(source.readAll()).size)
        } finally {
            io.failRename = false
            io.failOverwrite = false
        }
    }

    // ==================== ⑫ missing>0：N = moved + skipped + missing 口径钉死 ====================

    @Test
    fun move_keysIncludeMissingFromSource_countFormulaHolds() {
        val sourceEntries = buildSource(
            "2026-07-20 09:00:00.000" to "a",
            "2026-07-20 10:00:00.000" to "b"
        )
        assertTrue(target.initHeader())
        val ghost = EntryKey("1999-01-01 00:00:00.000", "ghost") // 源中不存在项
        val keys = keysOf(sourceEntries) + ghost

        val result = TopicMoveTransaction.move(source, target, keys)

        assertEquals(MoveResult.Success(moved = 2, skippedExisting = 0, missingFromSource = 1), result)
        val r = result as MoveResult.Success
        assertEquals(
            "N = moved + skipped + missing 口径钉死（88）",
            keys.size,
            r.moved + r.skippedExisting + r.missingFromSource
        )
        assertEquals("源实有条目全删（ghost 无从删）", 0, EntryParser.parse(source.readAll()).size)
        assertEquals("目标只收实有条目", 2, EntryParser.parse(target.readAll()).size)
    }

    // ==================== ⑬ 秒级/毫秒级混合时间戳的 toAdd 拼接序 ====================

    @Test
    fun move_mixedSecondMillisecondTimestamps_toAddConcatenatedInStringAscendingOrder() {
        val sourceEntries = buildSource(
            "2020-01-01 00:00:05.500" to "毫秒-五百",
            "2020-01-01 00:00:05" to "秒级-同秒",
            "2020-01-01 00:00:01" to "秒级-更早",
            "2020-01-01 00:00:05.000" to "毫秒-同秒零"
        )
        assertTrue(target.initHeader())

        val result = TopicMoveTransaction.move(source, target, keysOf(sourceEntries))

        assertEquals(MoveResult.Success(4, 0, 0), result)
        val targetEntries = EntryParser.parse(target.readAll())
        // 字符串升序 = 时间升序；同秒的秒级条目排在其 .000 毫秒形态之前（前缀更短者小）
        assertEquals(
            listOf(
                "2020-01-01 00:00:01",
                "2020-01-01 00:00:05",
                "2020-01-01 00:00:05.000",
                "2020-01-01 00:00:05.500"
            ),
            targetEntries.map { it.rawTimestamp }
        )
        assertEquals(
            listOf("秒级-更早", "秒级-同秒", "毫秒-同秒零", "毫秒-五百"),
            targetEntries.map { it.content }
        )
    }

    // ==================== T-20→批次二 D6：SameDocument 护栏＋中性契约（documentIdentity／readExistingOrNull） ====================

    /**
     * SAF 语义假目标：内容操作委托真实 FileBased；[SafLikeTarget.documentIdentity] 缺省 null
     * （D6：无法判定＝不触发同文档护栏），显式传入可覆盖「非空相等→触发」的接口层契约；
     * exists() 一旦被调用即抛——证明目标走 readExistingOrNull 缺省实现（直接读）、不咨询 exists。
     */
    private class SafLikeTarget(
        private val delegate: FileBasedMarkdownFile,
        override val documentIdentity: String? = null
    ) : MarkdownFileOperations {
        override fun exists(): Boolean = throw IllegalStateException("SAF-like target must not consult exists()")
        override fun append(content: String) = delegate.append(content)
        override fun appendReturningTimestamp(content: String) = delegate.appendReturningTimestamp(content)
        override fun readAll() = delegate.readAll()
        override fun readAllWithStatus(): ReadResult = delegate.readAllWithStatus()
        override fun clear() = delegate.clear()
        override fun initHeader() = delegate.initHeader()
        override fun deleteEntries(keys: Set<EntryKey>) = delegate.deleteEntries(keys)
        override fun deleteEntry(key: EntryKey) = delegate.deleteEntry(key)
        override fun updateEntry(key: EntryKey, newContent: String) = delegate.updateEntry(key, newContent)
        override fun appendMissingEntries(entries: List<ParsedEntry>) = delegate.appendMissingEntries(entries)
        override fun writeAll(content: String) = delegate.writeAll(content)
        override fun appendEntry(timestamp: String, content: String) = delegate.appendEntry(timestamp, content)
    }

    @Test
    fun move_sameDocument_sameInstance_zeroSideEffects() {
        val entries = buildSource("2026-07-20 10:00:00.000" to "a")
        val before = source.readAll()

        val result = TopicMoveTransaction.move(source, source, keysOf(entries))

        assertEquals(MoveResult.SameDocument, result)
        assertEquals("源文件逐字节不变（零副作用）", before, source.readAll())
    }

    @Test
    fun move_sameDocument_sameCanonicalPath_zeroSideEffects() {
        val entries = buildSource("2026-07-20 10:00:00.000" to "a")
        val samePathTarget = FileBasedMarkdownFile(sourceFile)

        val result = TopicMoveTransaction.move(source, samePathTarget, keysOf(entries))

        assertEquals(MoveResult.SameDocument, result)
        assertEquals("条目未被删（护栏先于一切读写）", 1, EntryParser.parse(source.readAll()).size)
    }

    // ---------- D6 增例：身份契约的三态（两个 SAF 同 URI／null 不触发／非空相等触发） ----------

    @Test
    fun move_sameDocument_twoSafHandlesSameUri_zeroSideEffects() {
        val entries = buildSource("2026-07-20 10:00:00.000" to "a")
        val before = source.readAll()
        var writes = 0
        val io = object : SafDocumentIo {
            override fun read(): String? = "# Appendo\n"
            override fun write(content: String): Boolean { writes++; return true }
            override fun exists(): Boolean = true
        }
        val dir = sourceFile.parentFile!!
        val a = SafMarkdownFile(io, dir, SafRecoveryFiles.prefixFor("content://same/uri"), documentIdentity = "saf:same-uri", syncDirectory = {})
        val b = SafMarkdownFile(io, dir, SafRecoveryFiles.prefixFor("content://same/uri"), documentIdentity = "saf:same-uri", syncDirectory = {})

        val result = TopicMoveTransaction.move(a, b, keysOf(entries))

        assertEquals("两个 SAF 句柄同 URI → SameDocument（此前 existsCheckDefinitive 分支判不出）", MoveResult.SameDocument, result)
        assertEquals("零副作用：未写任何文件", 0, writes)
        assertEquals("旁观文件未动", before, source.readAll())
    }

    @Test
    fun move_documentIdentityNull_fakeTarget_guardNotTriggered() {
        val entries = buildSource("2026-07-20 10:00:00.000" to "a")
        // 身份缺省 null 的假目标即便委托的是源文件本身，护栏也无法判定＝按不同文档处理（D6 保守取值）
        val safLikeOverSource = SafLikeTarget(source)

        val result = TopicMoveTransaction.move(source, safLikeOverSource, keysOf(entries))

        assertEquals("null 身份不触发护栏：正常走完事务", MoveResult.Success(moved = 0, skippedExisting = 1, missingFromSource = 0), result)
        assertEquals("条目已从底层文件删除（move 全语义执行，与护栏无关）", 0, EntryParser.parse(source.readAll()).size)
    }

    @Test
    fun move_sameDocument_matchingIdentityFake_guardTriggers() {
        val entries = buildSource("2026-07-20 10:00:00.000" to "a")
        val before = source.readAll()
        // 假实现覆写 documentIdentity 与源相等（file: 命名空间）——接口层契约：非空相等即触发
        val fake = SafLikeTarget(target, documentIdentity = "file:" + sourceFile.canonicalPath)

        val result = TopicMoveTransaction.move(source, fake, keysOf(entries))

        assertEquals("非空且相等的 documentIdentity → SameDocument（不依赖具体类判断）", MoveResult.SameDocument, result)
        assertEquals("源未动（护栏零副作用）", before, source.readAll())
    }

    @Test
    fun move_safLikeTarget_skipsExists_directRead_succeeds() {
        val entries = buildSource("2026-07-20 10:00:00.000" to "a")
        val safLike = SafLikeTarget(target)
        assertTrue(target.initHeader())

        val result = TopicMoveTransaction.move(source, safLike, keysOf(entries))

        // exists() 被调用会直接抛 IllegalStateException → 测试失败——即「跳过 exists」断言本体
        assertEquals(MoveResult.Success(moved = 1, skippedExisting = 0, missingFromSource = 0), result)
        assertEquals("目标经直接读起步并写入", 1, EntryParser.parse(target.readAll()).size)
        assertEquals("源删除段正常执行（完整事务语义）", 0, EntryParser.parse(source.readAll()).size)
    }

    @Test
    fun move_safLikeTarget_readFailed_returnsTargetReadFailed_sourceUntouched() {
        val entries = buildSource("2026-07-20 10:00:00.000" to "a")
        // 读失败注入（Windows 适配先例）：路径占为目录——readAllWithStatus.failed=true
        targetFile.delete()
        assertTrue(targetFile.mkdirs())
        val safLike = SafLikeTarget(FileBasedMarkdownFile(targetFile))

        val result = TopicMoveTransaction.move(source, safLike, keysOf(entries))

        assertEquals(MoveResult.TargetReadFailed, result)
        assertEquals("干净失败：源未动", 1, EntryParser.parse(source.readAll()).size)
    }
}

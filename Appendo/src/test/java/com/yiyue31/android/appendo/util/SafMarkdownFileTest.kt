package com.yiyue31.android.appendo.util

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

/**
 * SafMarkdownFile 软恢复（架构评审批次一，TD-057/058）。
 *
 * 经 I/O 缝在纯 JVM 上跑真实的恢复逻辑：主文档是内存实现 [FakeSafIo]，恢复件是临时目录里的真文件。
 * 每次操作都新建句柄（与生产一致）——恢复状态只存在于磁盘上的恢复件里。
 */
class SafMarkdownFileTest {

    @get:Rule
    val tmp = TemporaryFolder()

    /** 内存 SAF 文档：模拟 provider 的可读／可写／读写失败。 */
    private class FakeSafIo(var text: String? = "") : SafDocumentIo {
        var readable = true
        var writable = true

        /** 接下来 N 次主文档写入失败（不改动内容）。 */
        var failNextWrites = 0

        /** 记录写进主文档的内容（恢复回写与正常写入都在内）。 */
        val writes = mutableListOf<String>()

        override fun read(): String? = if (readable) text else null

        override fun write(content: String): Boolean {
            if (!writable) return false
            if (failNextWrites > 0) {
                failNextWrites--
                return false
            }
            writes += content
            text = content
            return true
        }

        override fun exists(): Boolean = readable
    }

    private class NoopSafIo : SafDocumentIo {
        override fun read(): String? = null
        override fun write(content: String): Boolean = false
        override fun exists(): Boolean = false
    }

    private val io = FakeSafIo()
    private val dir: File get() = tmp.root
    private val syncs = mutableListOf<File>()

    // 批次二起恢复件按 URI 摘要命名（TD-090）；旧名仅兼容。单前缀句柄＝只看新名（JVM 常规场景），
    // dualMd()＝带旧名兼容前缀（模拟从旧版本升级）。
    private val uriString = "content://fake/uri"
    private val prefix = SafRecoveryFiles.prefixFor(uriString)
    private val legacyPrefix = SafRecoveryFiles.legacyPrefixFor(424242)

    private fun md() = SafMarkdownFile(io, dir, prefix, syncDirectory = { syncs += it })
    private fun dualMd() = SafMarkdownFile(io, dir, prefix, legacyRecoveryPrefix = legacyPrefix, syncDirectory = { syncs += it })

    private val bakFile get() = SafRecoveryFiles.backup(dir, prefix)
    private val pendingFile get() = SafRecoveryFiles.pending(dir, prefix)
    private val legacyBakFile get() = SafRecoveryFiles.backup(dir, legacyPrefix)
    private val legacyPendingFile get() = SafRecoveryFiles.pending(dir, legacyPrefix)
    private val header = MarkdownFormatter.FILE_HEADER
    private val tsA = "2026-07-20 09:00:00.000"
    private val tsB = "2026-07-20 10:00:00.000"
    private val entryA = EntryParser.format(tsA, "甲")
    private val entryB = EntryParser.format(tsB, "乙")
    private val goodContent = header + entryA + entryB
    private val partialContent = goodContent.substring(0, goodContent.length / 2)

    /** 模拟「写主文档时被杀或断电」：备份与标记已落盘，主文档停在半写内容。 */
    private fun simulateInterruptedWrite() {
        bakFile.writeText(goodContent)
        pendingFile.writeText(goodContent.toByteArray(Charsets.UTF_8).size.toString())
        io.text = partialContent
        io.writes.clear()
    }

    // ==================== 写入协议 ====================

    @Test
    fun append_backupHoldsPreWriteContent_markerClearedAfterSuccess() {
        io.text = header + entryA

        assertTrue(md().append("乙"))

        assertEquals(listOf("甲", "乙"), EntryParser.parse(io.text!!).map { it.content })
        assertFalse("成功后标记已删", pendingFile.exists())
        assertEquals("备份＝写前内容", header + entryA, bakFile.readText())
        assertTrue("备份落盘后、删标记后各同步一次目录", syncs.size >= 2)
    }

    @Test
    fun append_mainWriteFails_returnsFalse_markerRecordsBackupBytes_nextReadRollsBack() {
        io.text = header + entryA
        io.writable = false

        assertFalse(md().append("乙"))

        assertTrue(pendingFile.exists())
        assertEquals("标记记下备份的字节数", bakFile.length().toString(), pendingFile.readText())
        assertEquals(header + entryA, bakFile.readText())

        io.writable = true
        val result = md().readAllWithStatus()
        assertFalse(result.failed)
        assertTrue(result.recovered)
        assertEquals(header + entryA, result.content)
        assertFalse(pendingFile.exists())
    }

    // ==================== 恢复判定 ====================

    @Test
    fun readAfterInterruptedWrite_rollsBackAndReportsRecovered() {
        simulateInterruptedWrite()

        val result = md().readAllWithStatus()

        assertEquals(goodContent, result.content)
        assertTrue(result.recovered)
        assertFalse(result.failed)
        assertEquals("主文档已回到写前状态", goodContent, io.text)
        assertFalse(pendingFile.exists())
    }

    @Test
    fun recoveryWriteFails_reportsFailed_keepsMarker_backupUntouched() {
        // TD-057：回写失败此前被当成「已恢复」——标记照删、recovered=true
        simulateInterruptedWrite()
        io.writable = false

        val result = md().readAllWithStatus()

        assertTrue("回写失败按读失败上报", result.failed)
        assertFalse("不得报「已恢复」", result.recovered)
        assertEquals("", result.content)
        assertTrue("标记必须留着", pendingFile.exists())
        assertEquals(goodContent, bakFile.readText())
        assertEquals("主文档未被触碰", partialContent, io.text)
    }

    @Test
    fun afterFailedRecovery_nextWriteRestoresFirst_backupNeverContainsPartialContent() {
        // TD-057 核心：半写的主文档不能经下一次写入固化进 .bak（唯一好副本会就此丢失）
        simulateInterruptedWrite()
        io.failNextWrites = 1
        assertTrue(md().readAllWithStatus().failed)

        assertTrue("下一次写路径先完成回滚，再在完好的内容上追加", md().append("新条目"))

        assertEquals(listOf("甲", "乙", "新条目"), EntryParser.parse(io.text!!).map { it.content })
        assertEquals(".bak 基于回滚后的完好内容", goodContent, bakFile.readText())
    }

    @Test
    fun afterFailedRecovery_recoversOnceWritableAgain() {
        simulateInterruptedWrite()
        io.writable = false
        assertTrue(md().readAllWithStatus().failed)

        io.writable = true
        val result = md().readAllWithStatus()

        assertTrue(result.recovered)
        assertEquals(goodContent, result.content)
    }

    @Test
    fun whileRecoveryIsImpossible_allWritesAreRefused_backupUntouched() {
        simulateInterruptedWrite()
        io.writable = false

        val handle = md()
        assertTrue(handle.readAllWithStatus().failed)
        assertNull(handle.appendReturningTimestamp("x"))
        assertFalse(handle.appendEntry(tsA, "x"))
        assertFalse(handle.updateEntry(EntryKey(tsA, "甲"), "y"))
        assertNull(handle.deleteEntries(setOf(EntryKey(tsA, "甲"))))
        assertNull(handle.appendMissingEntries(listOf(ParsedEntry("2026-07-21 00:00:00.000", "x"))))
        assertFalse(handle.clear())
        assertFalse(handle.writeAll("z"))
        assertEquals("备份仍是完好的写前内容", goodContent, bakFile.readText())
        assertTrue(pendingFile.exists())
    }

    @Test
    fun markerWithoutBackup_clearsMarker_noRecovery() {
        pendingFile.writeText("123")
        io.text = header + entryA

        val result = md().readAllWithStatus()

        assertFalse(result.failed)
        assertFalse(result.recovered)
        assertEquals(header + entryA, result.content)
        assertFalse(pendingFile.exists())
    }

    // ==================== 写入协议的断电分支 ====================

    @Test
    fun truncatedBackup_reportsFailed_keepsMainAndRecoveryFiles() {
        // 标记在、备份没落盘（或日后被截短）：回写等于把残缺的备份盖到主文档上
        simulateInterruptedWrite()
        bakFile.writeText(goodContent.substring(0, 10))

        val result = md().readAllWithStatus()

        assertTrue(result.failed)
        assertFalse(result.recovered)
        assertEquals("主文档未被触碰", partialContent, io.text)
        assertTrue(pendingFile.exists())
        assertTrue(bakFile.exists())
        assertFalse("恢复件不释放", md().releaseRecoveryFiles())
    }

    @Test
    fun legacyMarker_withoutRecordedLength_withFullBackup_rollsBack() {
        // 旧版本留下的标记：内容为空、没有字节数记录
        bakFile.writeText(goodContent)
        pendingFile.writeText("")
        io.text = partialContent

        val result = md().readAllWithStatus()

        assertTrue(result.recovered)
        assertEquals(goodContent, result.content)
    }

    @Test
    fun legacyMarker_withoutRecordedLength_withEmptyBackup_keepsMain() {
        // 旧版本写 .bak 不落盘：空备份不可信。而它对应的写前状态本就是空文档——主文档至少不比它差
        bakFile.writeText("")
        pendingFile.writeText("")
        io.text = header + entryA

        val result = md().readAllWithStatus()

        assertFalse(result.recovered)
        assertFalse(result.failed)
        assertEquals(header + entryA, result.content)
        assertFalse(pendingFile.exists())
    }

    @Test
    fun verifiedEmptyBackup_rollsBackToBlank() {
        // 新协议下字节数核对通过的空备份是可信的：写前文档本就为空
        bakFile.writeText("")
        pendingFile.writeText("0")
        io.text = header + entryA

        val result = md().readAllWithStatus()

        assertTrue(result.recovered)
        assertEquals("", result.content)
    }

    // ==================== 清空 ====================

    @Test
    fun clear_afterInterruptedWrite_doesNotResurrectClearedContent() {
        // 旧实现的 clear 不消费标记：清空后的下次读会把已清空的内容恢复回来
        simulateInterruptedWrite()

        assertTrue(md().clear())

        assertEquals(header, io.text)
        assertFalse(pendingFile.exists())
        val result = md().readAllWithStatus()
        assertFalse(result.recovered)
        assertEquals("下次读仍是清空后的状态", header, result.content)
    }

    // ==================== 释放恢复件（TD-058） ====================

    @Test
    fun releaseRecoveryFiles_consumesPendingThenDeletes() {
        simulateInterruptedWrite()

        assertTrue(md().releaseRecoveryFiles())

        assertEquals("先恢复到一致状态", goodContent, io.text)
        assertFalse(bakFile.exists())
        assertFalse(pendingFile.exists())
    }

    @Test
    fun releaseRecoveryFiles_noPending_deletesStaleBackup() {
        bakFile.writeText("stale")
        io.text = header

        assertTrue(md().releaseRecoveryFiles())

        assertFalse(bakFile.exists())
        assertEquals(header, io.text)
    }

    @Test
    fun releaseRecoveryFiles_whenRecoveryImpossible_keepsBothFiles_thenSelfHeals() {
        // TD-058：旧实现无条件删除恢复件——尚未回滚的半写状态就此失去恢复入口
        simulateInterruptedWrite()
        io.writable = false

        assertFalse(md().releaseRecoveryFiles())

        assertTrue(bakFile.exists())
        assertTrue(pendingFile.exists())
        assertEquals(goodContent, bakFile.readText())

        // 日后重新选回该文件、访问恢复：下次读自愈
        io.writable = true
        val result = md().readAllWithStatus()
        assertTrue(result.recovered)
        assertEquals(goodContent, result.content)
        assertFalse(pendingFile.exists())
    }

    // ==================== 读失败 ====================

    @Test
    fun readFailure_reportsFailed_andCreatesNoRecoveryFiles() {
        io.readable = false
        val handle = md()

        val result = handle.readAllWithStatus()
        assertTrue(result.failed)
        assertEquals("", result.content)
        assertNull(handle.appendReturningTimestamp("x"))
        assertFalse(handle.appendEntry(tsA, "x"))
        assertFalse(handle.updateEntry(EntryKey(tsA, "甲"), "y"))
        assertFalse(handle.writeAll("z"))
        assertFalse("读失败不得留下备份与标记", bakFile.exists())
        assertFalse(pendingFile.exists())
        assertTrue(io.writes.isEmpty())
    }

    @Test
    fun unreadableDocument_exists_isFalse() {
        io.readable = false
        assertFalse(md().exists())
        io.readable = true
        assertTrue(md().exists())
    }

    // ==================== 按 key 寻址（specs 110）与批量追加（TD-059） ====================

    @Test
    fun keyAddressing_sameTimestamp_deleteAndEditOnlyTheAddressedEntry() {
        val md = md()
        md.writeAll(header + entryA)
        md.appendEntry(tsA, "乙") // 与「甲」同时间戳

        assertTrue(md.updateEntry(EntryKey(tsA, "乙"), "乙改"))
        assertEquals(listOf("甲", "乙改"), EntryParser.parse(io.text!!).map { it.content })
        assertFalse("内容已变＝未命中，不降级为按时间戳命中", md.updateEntry(EntryKey(tsA, "乙"), "x"))

        assertTrue(md.deleteEntry(EntryKey(tsA, "乙改")))
        assertEquals(listOf("甲"), EntryParser.parse(io.text!!).map { it.content })
        assertFalse(md.deleteEntry(EntryKey(tsA, "不存在")))
    }

    @Test
    fun appendMissingEntries_singleWrite_dedupsAndCounts() {
        io.text = header + entryA

        val result = md().appendMissingEntries(
            listOf(
                ParsedEntry(tsA, "甲"),
                ParsedEntry(tsB, "乙"),
                ParsedEntry(tsB, "乙")
            )
        )

        assertEquals(AppendBatchResult(added = 1, skipped = 2), result)
        assertEquals("主文档只写一次", 1, io.writes.size)
        assertEquals(listOf("甲", "乙"), EntryParser.parse(io.text!!).map { it.content })
        assertFalse(pendingFile.exists())
    }

    @Test
    fun appendMissingEntries_allPresent_returnsZeroAdded_withoutWrite() {
        io.text = header + entryA

        assertEquals(AppendBatchResult(0, 1), md().appendMissingEntries(listOf(ParsedEntry(tsA, "甲"))))

        assertTrue(io.writes.isEmpty())
        assertFalse("无需写：不留备份与标记", bakFile.exists())
    }

    @Test
    fun appendMissingEntries_mainWriteFails_returnsNull_markerLeftForRollback() {
        io.text = header + entryA
        io.writable = false

        assertNull(md().appendMissingEntries(listOf(ParsedEntry(tsB, "乙"))))

        assertEquals("全有或全无：主文档未变", header + entryA, io.text)
        assertTrue(pendingFile.exists())
    }

    @Test
    fun recoveryFileNames_newPrefixIsSha256Hex_legacyPrefixKeepsIntForm() {
        val p = SafRecoveryFiles.prefixFor("content://fake/uri")
        assertTrue(p.startsWith("appendo_saf_") && p.endsWith("_"))
        val body = p.removePrefix(SafRecoveryFiles.PREFIX).removeSuffix("_")
        assertEquals("新名：SHA-256 前 8 字节＝16 位定长小写 hex", 16, body.length)
        assertTrue("hex 只含 0-9a-f", body.matches(Regex("[0-9a-f]{16}")))
        assertEquals("确定性：同 URI 同名", p, SafRecoveryFiles.prefixFor("content://fake/uri"))
        assertNotEquals("不同 URI 不同名", p, SafRecoveryFiles.prefixFor("content://fake/uri2"))

        assertEquals("旧名保持整数形态（升级前落盘的文件靠它找到）", "appendo_saf_424242_", SafRecoveryFiles.legacyPrefixFor(424242))
        assertEquals("负数哈希旧名亦合法", "appendo_saf_-7_", SafRecoveryFiles.legacyPrefixFor(-7))
        assertFalse(
            "新旧形态不撞：旧名是带符号整数（≤11 字符、无 a-f），不是 16 位 hex",
            SafRecoveryFiles.legacyPrefixFor(424242)
                .removePrefix(SafRecoveryFiles.PREFIX).removeSuffix("_").matches(Regex("[0-9a-f]{16}"))
        )
    }

    @Test
    fun noopDocument_everyOperationReportsFailure() {
        val handle = SafMarkdownFile(NoopSafIo(), dir, prefix, syncDirectory = {})
        assertTrue(handle.readAllWithStatus().failed)
        assertFalse(handle.initHeader())
        assertFalse(handle.exists())
    }

    // ==================== TD-090：两阶段双前缀合成（设计 §6.2）＋旧名清理 ====================

    @Test
    fun dual_cleanClean_noRecovery() {
        io.text = goodContent

        val r = dualMd().readAllWithStatus()

        assertFalse(r.recovered)
        assertFalse(r.failed)
        assertEquals(goodContent, r.content)
    }

    @Test
    fun dual_newClean_legacyNeedsReplay_replaysLegacyOnce_cleansLegacyPair() {
        // 升级时的典型情形：旧版本写到一半被杀，升级后首次访问——新名无恢复件，旧名有待回滚对
        bakFile.writeText("新名孤立备份（与本套无关，读路径不清扫）")
        legacyBakFile.writeText(goodContent)
        legacyPendingFile.writeText(goodContent.toByteArray(Charsets.UTF_8).size.toString())
        io.text = partialContent
        io.writes.clear()

        val r = dualMd().readAllWithStatus()

        assertTrue(r.recovered)
        assertEquals(goodContent, r.content)
        assertEquals("主文档只回写一次（用旧名 .bak）", listOf(goodContent), io.writes)
        assertFalse("旧标记已删", legacyPendingFile.exists())
        assertFalse("旧 .bak 已删", legacyBakFile.exists())
        assertTrue("新名孤立 .bak 读路径不清扫（留到写成功时清）", bakFile.exists())
    }

    @Test
    fun dual_newNeedsReplay_legacyClean_replaysNew_legacyUntouched() {
        simulateInterruptedWrite() // 新名套：待回滚对
        legacyBakFile.writeText("旧名孤立备份") // 无旧名标记 → CLEAN
        io.writes.clear()

        val r = dualMd().readAllWithStatus()

        assertTrue(r.recovered)
        assertEquals("用新名 .bak 回写", listOf(goodContent), io.writes)
        assertFalse(pendingFile.exists())
        assertTrue("旧名孤立 .bak 读路径不动", legacyBakFile.exists())
    }

    @Test
    fun dual_bothNeedReplay_replaysNewOnce_consumesLegacyPair() {
        // 降级再升级后才会出现的双待回滚对：两套同源（同一写前状态），只用新名 .bak 回写一次
        simulateInterruptedWrite()
        legacyBakFile.writeText(goodContent)
        legacyPendingFile.writeText(goodContent.toByteArray(Charsets.UTF_8).size.toString())
        io.writes.clear()

        val r = dualMd().readAllWithStatus()

        assertEquals("至多一次主文件回写——杜绝先新后旧串联回写覆写成旧版", 1, io.writes.size)
        assertEquals("用新名 .bak", goodContent, io.writes.single())
        assertTrue(r.recovered)
        assertFalse(pendingFile.exists())
        assertFalse("旧名整套已清理（先 .pending 后 .bak）", legacyPendingFile.exists())
        assertFalse(legacyBakFile.exists())
    }

    @Test
    fun dual_legacyCorrupt_overallFailed_zeroSideEffects() {
        // 任一套 CORRUPT：整体失败、零副作用——不碰主文件、不删任何标记、不记提示
        simulateInterruptedWrite() // 新名套完好（待回滚）
        legacyBakFile.writeText("x") // 旧名套：标记记 5 字节、备份 1 字节——不可信
        legacyPendingFile.writeText("5")
        io.writes.clear()
        clearNotice()

        val r = dualMd().readAllWithStatus()

        assertTrue(r.failed)
        assertFalse(r.recovered)
        assertEquals("主文件未被触碰", partialContent, io.text)
        assertTrue("一次回写都没发生", io.writes.isEmpty())
        assertTrue("新名套原样保留（含可回写的好备份）", pendingFile.exists())
        assertTrue(bakFile.exists())
        assertTrue("旧名套原样保留", legacyPendingFile.exists())
        assertTrue(legacyBakFile.exists())
        assertFalse("拒绝恢复不记提示", ReadResult("", recovered = false).takeRecoveryNotice())
    }

    @Test
    fun dual_writeSuccess_cleansLegacyIsolatedBak() {
        legacyBakFile.writeText("旧名孤立备份")
        io.text = header

        assertTrue(dualMd().append("甲"))

        assertEquals(listOf("甲"), EntryParser.parse(io.text!!).map { it.content })
        assertFalse("旧名孤立 .bak 在写成功后被清", legacyBakFile.exists())
        assertFalse(pendingFile.exists())
    }

    @Test
    fun dual_writeSuccess_legacyBakUndeletable_writeStillSucceeds() {
        // 旧名 .bak 删不掉（非目录项形态/权限）：以 runCatching 隔离，不影响本次写返回值
        legacyBakFile.mkdirs()
        File(legacyBakFile, "child").writeText("非空目录：delete() 返 false")
        io.text = header

        assertTrue("清理失败不逆转写成功", dualMd().append("甲"))
        assertEquals(listOf("甲"), EntryParser.parse(io.text!!).map { it.content })
        assertTrue("残留留待下次写成功或释放时再试", legacyBakFile.isDirectory)
    }

    @Test
    fun dual_release_consumesNewPair_deletesBothBaks() {
        simulateInterruptedWrite() // 新名：待回滚对
        legacyBakFile.writeText("旧名孤立备份")
        io.writes.clear()

        assertTrue(dualMd().releaseRecoveryFiles())

        assertEquals("先消费新名 .pending（回写）", listOf(goodContent), io.writes)
        assertFalse(bakFile.exists())
        assertFalse(pendingFile.exists())
        assertFalse("旧名 .bak 一并删", legacyBakFile.exists())
    }

    @Test
    fun dual_release_legacyUnrecoverable_returnsFalse_keepsEverything() {
        legacyBakFile.writeText(goodContent)
        legacyPendingFile.writeText(goodContent.toByteArray(Charsets.UTF_8).size.toString())
        io.text = partialContent
        io.writable = false // 回写失败

        assertFalse(dualMd().releaseRecoveryFiles())

        assertTrue("旧名套原样保留", legacyPendingFile.exists())
        assertTrue(legacyBakFile.exists())
    }

    // ==================== TD-095：回滚提示不依赖「哪次读完成了回滚」 ====================

    /** 进程内标志跨用例共享：每个用例从干净状态开始、结束也清掉。 */
    private fun clearNotice() {
        ReadResult("", recovered = false).takeRecoveryNotice()
    }

    @Test
    fun notice_rollbackDoneByThisRead_reportsOnce() {
        clearNotice()
        simulateInterruptedWrite()

        assertTrue("本次读完成了回滚", md().readAllWithStatus().takeRecoveryNotice())
        assertFalse("一次回滚只提示一次", md().readAllWithStatus().takeRecoveryNotice())
    }

    @Test
    fun notice_rollbackDoneByAnotherRead_nextRefreshStillReportsIt() {
        // 真机缺陷（TD-095）：启动期列表刷新与旧数据迁移并发读数据文件，迁移先持锁完成了回滚——它不看这个标志，
        // 之后的列表刷新读到的 recovered=false，提示就此丢失（真机 18 次里丢了 14 次）
        clearNotice()
        simulateInterruptedWrite()

        val otherRead = md().readAllWithStatus() // 另一次读：完成回滚，结果没人拿去提示
        assertTrue(otherRead.recovered)

        val refresh = md().readAllWithStatus()
        assertFalse("回滚不是这次读做的", refresh.recovered)
        assertTrue("提示仍在，由这次刷新带走", refresh.takeRecoveryNotice())
        assertFalse(md().readAllWithStatus().takeRecoveryNotice())
    }

    @Test
    fun notice_rollbackOnWritePath_nextRefreshReportsIt() {
        // 写路径读前也会回滚（readMainForWrite）：这次写没人提示，下一次刷新同样要提示
        clearNotice()
        simulateInterruptedWrite()

        assertTrue(md().append("丙"))

        val refresh = md().readAllWithStatus()
        assertFalse(refresh.recovered)
        assertTrue(refresh.takeRecoveryNotice())
        assertFalse(md().readAllWithStatus().takeRecoveryNotice())
    }

    @Test
    fun notice_noRollback_noNotice() {
        clearNotice()
        io.text = goodContent

        assertFalse(md().readAllWithStatus().takeRecoveryNotice())
        assertFalse(md().append("丙").let { md().readAllWithStatus().takeRecoveryNotice() })
    }

    @Test
    fun notice_refusedOrFailedRollback_notReportedAsRecovered() {
        // 恢复不了（备份与标记所记字节数不符／回写失败）：读按失败上报，不得留下「已回滚」的提示
        clearNotice()
        simulateInterruptedWrite()
        pendingFile.writeText("1")
        assertTrue(md().readAllWithStatus().failed)
        assertFalse("拒绝回滚不记提示", ReadResult("", recovered = false).takeRecoveryNotice())

        clearNotice()
        simulateInterruptedWrite()
        io.writable = false
        assertTrue(md().readAllWithStatus().failed)
        io.writable = true
        assertFalse("回写失败不记提示", ReadResult("", recovered = false).takeRecoveryNotice())
        assertTrue("这次才真的回滚", md().readAllWithStatus().takeRecoveryNotice())
    }
}

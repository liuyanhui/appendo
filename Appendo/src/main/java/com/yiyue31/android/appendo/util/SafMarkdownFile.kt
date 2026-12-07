package com.yiyue31.android.appendo.util

import android.content.Context
import android.net.Uri
import android.util.Log
import java.io.File
import java.io.FileOutputStream
import java.util.concurrent.atomic.AtomicBoolean

/**
 * SAF 存储实现（v1.1 全面升级；架构评审批次一重写软恢复，TD-057/058）。批次二起继承 [BaseMarkdownFile]
 * （TD-066 ①）——读—改—写算法在基类只写一遍，本类只剩协议差异钩子与软恢复。
 *
 * - 读写经 EntryParser（毫秒时间戳、ZWSP 隔离、按 key 寻址），与 FileBasedMarkdownFile 同源。
 * - 写入用 `.pending` + `.bak` 软恢复（存应用私有目录）：备份落盘 → 标记落盘 → 写主文件 → 删标记。
 *   写中途被杀或断电会残留 `.pending`，下次读写先从 `.bak` 回滚——最近一次未确认的写入可能丢失，
 *   但文件不会停在半写状态（specs 39/46）。
 * - 算法骨架只依赖 [SafDocumentIo]（I/O 缝）与恢复件目录，不直接接触 Android，可在 JVM 上测试。
 * - 所有读写路径 synchronized(FileOperationLock)（锁已由基类模板方法收口）。
 *
 * SAF 路径的真机行为（provider 差异、授权失效）仍须真机验证。
 */
class SafMarkdownFile internal constructor(
    private val io: SafDocumentIo,
    private val recoveryDir: File,
    private val recoveryPrefix: String,
    /** 物理文档身份（D6）：主构造传 `"saf:$uri"`；internal 构造缺省 null（JVM 测试可显式传入构造同 URI 句柄）。 */
    override val documentIdentity: String? = null,
    /**
     * 旧名恢复件前缀（TD-090 兼容）：主构造传 `SafRecoveryFiles.legacyPrefixFor(uri.hashCode())`；
     * null＝不参与旧名判定（JVM 测试单前缀场景）。
     */
    private val legacyRecoveryPrefix: String? = null,
    /** 目录项落盘钩子：生产实现见 [AndroidFs.syncDirectory]，JVM 测试注入空操作或记录器。 */
    private val syncDirectory: (File) -> Unit,
    /** 写盘成功后的回调：只在「当前文档」句柄上注入（S7），其余构造点缺省空实现。 */
    onWritten: () -> Unit = {}
) : BaseMarkdownFile(onWritten) {

    constructor(context: Context, uri: Uri, onWritten: () -> Unit = {}) : this(
        io = AndroidSafDocumentIo(context, uri),
        recoveryDir = context.filesDir,
        recoveryPrefix = SafRecoveryFiles.prefixFor(uri.toString()),
        documentIdentity = "saf:$uri",
        legacyRecoveryPrefix = SafRecoveryFiles.legacyPrefixFor(uri.hashCode()),
        syncDirectory = AndroidFs::syncDirectory,
        onWritten = onWritten
    )

    private companion object {
        private const val TAG = "SafMarkdownFile"
    }

    private val bakFile: File get() = SafRecoveryFiles.backup(recoveryDir, recoveryPrefix)
    private val pendingFile: File get() = SafRecoveryFiles.pending(recoveryDir, recoveryPrefix)
    private val legacyBakFile: File? get() = legacyRecoveryPrefix?.let { SafRecoveryFiles.backup(recoveryDir, it) }
    private val legacyPendingFile: File? get() = legacyRecoveryPrefix?.let { SafRecoveryFiles.pending(recoveryDir, it) }

    /** 恢复判定的三种结局：无需恢复／已从备份回滚／恢复不了（标记保留，主文件不可信）。 */
    private enum class Recovery { NONE, RECOVERED, FAILED }

    /** 单前缀预检分类（第一阶段，只读——不碰任何文件）。 */
    private enum class Preflight { CLEAN, STALE_MARKER, CORRUPT, NEEDS_REPLAY }

    // ==================== 协议差异钩子（锁已由基类收口；设计 D4） ====================

    /**
     * 读前先让主文件回到一致状态。恢复不了时**不读主文件**，直接按读失败上报：此刻它的内容不可信
     * （TD-057）。recovered＝本次读发生了回滚。
     */
    override fun readAllWithStatusLocked(): ReadResult {
        val recovery = ensureConsistent()
        if (recovery == Recovery.FAILED) {
            return ReadResult(content = "", recovered = false, failed = true)
        }
        val (content, readFailed) = readMainForStatus()
        return ReadResult(content, recovered = recovery == Recovery.RECOVERED, failed = readFailed)
    }

    /** SAF 的 exists() 吞 SecurityException——false 可能是授权失效误报。 */
    override fun existsLocked(): Boolean = io.exists()

    /** 先读；读失败不写、不污染 `.bak`（TD-012）——SAF 必须先有可信的备份。 */
    override fun writeAllLocked(content: String): Boolean {
        val (current, readFailed) = readMainForWrite()
        if (readFailed) return false
        return safAtomicWrite(content, current)
    }

    /**
     * 清空走与其它写入相同的软恢复协议。此前「不走 `.bak`」：`wt` 模式下 provider 先截断后写，
     * 写到一半被杀或断电会留下空文档且无从回滚；现在最坏结局是「已清空的内容回来」，而归档件已经写成。
     */
    override fun clearLocked(): Boolean {
        val (current, readFailed) = readMainForWrite()
        if (readFailed) return false
        return safAtomicWrite(MarkdownFormatter.FILE_HEADER, current)
    }

    /** 先让主文件一致；空白直接 `io.write` 写文件头（不经四步协议）；读失败中止（TD-012）。 */
    override fun initHeaderLocked(): Boolean {
        val (content, readFailed) = readMainForWrite()
        if (readFailed) return false
        return if (content.isBlank()) io.write(MarkdownFormatter.FILE_HEADER) else true
    }

    // ==================== 算法原语（供基类读—改—写算法调用） ====================

    /**
     * 写路径读（TD-013）：先让主文件回到一致状态，恢复不了直接短路返回 null（写入中止）——
     * 不再多调一次主文件读（与 [readAllWithStatusLocked]「恢复不了不读主文件」同口径）。
     */
    override fun readForWrite(): String? {
        if (ensureConsistent() == Recovery.FAILED) return null
        val (content, readFailed) = readMainForStatus()
        return if (readFailed) null else content
    }

    /** 全文落盘＝四步软恢复协议（[safAtomicWrite]）；[currentForBackup] 即写前内容（进 `.bak`）。 */
    override fun writeWhole(newContent: String, currentForBackup: String): Boolean =
        safAtomicWrite(newContent, currentForBackup)

    // ==================== 读与恢复（私有） ====================

    /** 读主文档并区分失败：Pair(内容, 是否读失败)。调用方持锁。 */
    private fun readMainForStatus(): Pair<String, Boolean> {
        val content = io.read() ?: return "" to true // 读不到 ≠ 空文档（TD-012）
        return content to false
    }

    /**
     * 写路径专用读（TD-013）：先让主文件回到一致状态再读，确保 `.bak` 始终基于上次确认良好的状态、
     * 半写内容不会经写路径固化。恢复不了时等同读失败——写入中止。调用方持锁。
     */
    private fun readMainForWrite(): Pair<String, Boolean> {
        val consistent = ensureConsistent() != Recovery.FAILED
        val (content, readFailed) = readMainForStatus()
        return content to (readFailed || !consistent)
    }

    /**
     * 让主文件回到一致状态（调用方持锁；批次二起两阶段双前缀判定，TD-090，设计 §6）：
     *
     * ```
     * 第一阶段（只读预检，新名/旧名各套用一次同一张判定表）：
     * 无 .pending                                → CLEAN
     * 有 .pending、无 .bak                        → STALE_MARKER（孤立/空旧标记，可删）
     * 标记记了备份字节数，且与 .bak 实际长度不符      → CORRUPT（备份不可信）
     * 旧版标记（无字节数记录）且 .bak 为空            → STALE_MARKER（可删）
     * 其余（.pending 与 .bak 匹配）                 → NEEDS_REPLAY
     *
     * 任一套 CORRUPT → 整体 FAILED：零副作用（不碰主文件、不删标记、不记提示，两套原样保留）
     *
     * 第二阶段（清理与单次回写）：
     * 删 STALE_MARKER 的 .pending；至多做一次主文件回写——
     * 仅旧名需回写 → 用旧名 .bak；其余（含双需回写）→ 只用新名 .bak 一次
     * 回写失败 → FAILED（标记保留）；成功 → 先删 .pending 后 runCatching 删旧 .bak、
     * 目录项落盘、记一笔待提示 → RECOVERED
     * ```
     *
     * 字节数核对挡住「标记在、备份没落盘」——此时回写等于把空或半截的备份盖到主文件上。旧版本写 `.bak`
     * 不落盘，留下的空备份同样不可信；而空备份对应的写前状态本就是空文档，主文件至少不比它差，不回滚。
     *
     * 双需回写时只用新名 `.bak`：两套的写前内容同源（双 `.pending` 并存只发生在「降级到旧版本、再升回」
     * 之后，README 已声明不建议降级），次序不影响结果；至多一次回写杜绝「先新后旧串联回写」把较新状态
     * 覆写成旧版。清理顺序固定先 `.pending` 后 `.bak`；旧名 `.bak` 删除失败 runCatching 隔离，不逆转结局。
     *
     * 回滚完成时另记一笔「有回滚没告知」（[unreportedRecovery]，TD-095）——两套同时消费也只记一次
     * （进程级单例）。回滚由哪次读完成不确定（启动期与旧数据迁移并发读，谁先持锁不确定），提示改由刷新
     * 经 [takeRecoveryNotice] 取走。
     */
    private fun ensureConsistent(): Recovery {
        // —— 第一阶段：只读预检（零副作用）——
        val newStatus = classify(recoveryPrefix)
        val legacyStatus = legacyRecoveryPrefix?.let { classify(it) }
        if (newStatus == Preflight.CORRUPT || legacyStatus == Preflight.CORRUPT) {
            Log.e(TAG, "Recovery refused: backup is untrustworthy (new=$newStatus, legacy=$legacyStatus)")
            return Recovery.FAILED
        }

        // —— 第二阶段：清理无效标记——
        if (newStatus == Preflight.STALE_MARKER) pendingFile.delete()
        if (legacyStatus == Preflight.STALE_MARKER) legacyPendingFile!!.delete()

        val needNewReplay = newStatus == Preflight.NEEDS_REPLAY
        val needLegacyReplay = legacyStatus == Preflight.NEEDS_REPLAY
        if (!needNewReplay && !needLegacyReplay) return Recovery.NONE

        // —— 回写合成（至多一次主文件回写；仅旧名需回写时用旧名 .bak）——
        val replayBak = if (needNewReplay) bakFile else legacyBakFile!!
        val restored = runCatching { io.write(replayBak.readText()) }.getOrDefault(false)
        if (!restored) {
            // 回写失败（典型：授权失效）。标记必须留着——删掉等于承认半写内容，下一次写入会把它固化进 .bak
            Log.e(TAG, "Recovery write failed; .pending kept")
            return Recovery.FAILED
        }
        if (needNewReplay) pendingFile.delete()
        if (needLegacyReplay) {
            legacyPendingFile!!.delete()
            runCatching { legacyBakFile!!.delete() }
                .onFailure { Log.w(TAG, "legacy .bak cleanup after recovery failed (kept until next write)", it) }
        }
        syncDirectory(recoveryDir)
        unreportedRecovery.set(true)
        return Recovery.RECOVERED
    }

    /** 对 [prefix] 一套恢复件做只读分类（调用方持锁；不碰任何文件）。 */
    private fun classify(prefix: String): Preflight {
        val pending = SafRecoveryFiles.pending(recoveryDir, prefix)
        val bak = SafRecoveryFiles.backup(recoveryDir, prefix)
        if (!pending.exists()) return Preflight.CLEAN
        if (!bak.exists()) return Preflight.STALE_MARKER
        val recordedBytes = runCatching { pending.readText().trim().toLongOrNull() }.getOrNull()
        if (recordedBytes != null && recordedBytes != bak.length()) return Preflight.CORRUPT
        if (recordedBytes == null && bak.length() == 0L) return Preflight.STALE_MARKER
        return Preflight.NEEDS_REPLAY
    }

    /**
     * 释放本文件的恢复件前先消费 `.pending`（TD-058）。切换数据文件或回退默认时由 FileRepository 调用。
     * 两套（新名/旧名）各自先经 [ensureConsistent]：任何一套消费不了就原样保留并返回 false；
     * 都消费得了才删两套的 `.bak`。
     * @return true＝有任一 `.bak` 被清掉；false＝恢复不了两套原样保留（文件名按 URI 派生，重新选回该文件时自愈）
     */
    fun releaseRecoveryFiles(): Boolean = synchronized(FileOperationLock) {
        if (ensureConsistent() == Recovery.FAILED) return false
        val removedNew = bakFile.delete()
        val removedLegacy = legacyBakFile?.delete() == true
        val removed = removedNew || removedLegacy
        if (removed) syncDirectory(recoveryDir)
        removed
    }

    // ==================== 写入协议（私有） ====================

    /**
     * 写入协议（调用方持锁；断电安全，设计 §3.5）：
     * 1. 把当前内容写进 `.bak` 并 fsync；
     * 2. 建 `.pending`（内容＝`.bak` 字节数）并 fsync，再让目录项落盘；
     * 3. 写主文档（尽力 fsync）；
     * 4. 删 `.pending`，再让目录项落盘。
     *
     * 任一时刻断电，磁盘上只会是三种状态之一：写前（无标记）、写中（有标记，且备份一定已完整落盘）、
     * 写后。第 3 步失败返回 false，标记留给下次读回滚；第 4 步删不掉标记也算失败——下次读会回滚这次写入，
     * 与返回值一致。
     */
    private fun safAtomicWrite(newContent: String, currentForBackup: String): Boolean {
        return try {
            writeDurably(bakFile, currentForBackup)
            writeDurably(pendingFile, bakFile.length().toString())
            syncDirectory(recoveryDir)
            if (!io.write(newContent)) return false
            if (!pendingFile.delete() && pendingFile.exists()) return false
            syncDirectory(recoveryDir)
            // 写成功后清掉旧名孤立 .bak（若在）：此时旧名 .pending 必已被消费——写路径先经
            // readMainForWrite→ensureConsistent，FAILED 即中止、到不了这里。删除失败只记日志，
            // 不影响本次写返回值（残留留待下次写成功或释放时再试）。
            runCatching { legacyBakFile?.delete() }
                .onFailure { Log.w(TAG, "legacy .bak cleanup after write failed (kept until next write)", it) }
            true
        } catch (e: Exception) {
            Log.e(TAG, "safAtomicWrite failed", e)
            false // 标记可能已建 → 下次读回滚
        }
    }

    /** 写入并 fsync：恢复件必须先于主文档持久化，「标记在则备份必完整」才成立。 */
    private fun writeDurably(target: File, content: String) {
        FileOutputStream(target).use { out ->
            out.write(content.toByteArray(Charsets.UTF_8))
            out.fd.sync()
        }
    }
}

/**
 * 进程内：「有一次回滚已经完成、还没被列表刷新带走提示」（TD-095）。
 *
 * 回滚由哪次读完成不确定——启动期列表刷新与旧数据隔离迁移并发读同一个数据文件，先持锁的那个做回滚，
 * 而只有列表刷新会提示。此前提示只挂在「这次读自己的 `recovered`」上，迁移先读到时就丢了
 * （真机 18 次回滚丢了 14 次提示）。所以回滚完成时只在这里记一笔，由之后读到它的刷新经
 * [takeRecoveryNotice] 取走。不落盘：冷启动的回滚会在那次启动的第一次刷新里被读到。
 *
 * 按进程记、不分数据文件：切换文件或回退默认时由 [SafMarkdownFile.releaseRecoveryFiles] 完成的回滚，
 * 提示落在切换后的那次刷新上——确有一次回滚没被带走，照提示（提示语本就不点名文件）。
 */
private val unreportedRecovery = AtomicBoolean(false)

/**
 * 列表刷新用：这次读要不要提示「检测到上次异常退出，已从备份恢复」（specs 46）。
 *
 * 本次读完成了回滚（[ReadResult.recovered]），或此前有一次回滚还没被任何刷新带走（[unreportedRecovery]，
 * TD-095）。取到即清——一次回滚只提示一次。默认文件模式恒为 false。
 */
internal fun ReadResult.takeRecoveryNotice(): Boolean {
    val pending = unreportedRecovery.getAndSet(false)
    return recovered || pending
}

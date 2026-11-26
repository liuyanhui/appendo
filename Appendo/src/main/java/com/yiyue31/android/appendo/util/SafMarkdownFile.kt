package com.yiyue31.android.appendo.util

import android.content.Context
import android.net.Uri
import android.util.Log
import java.io.File
import java.io.FileOutputStream

/**
 * SAF 存储实现（v1.1 全面升级；架构评审批次一重写软恢复，TD-057/058）。
 *
 * - 读写经 EntryParser（毫秒时间戳、ZWSP 隔离、按 key 寻址），与 FileBasedMarkdownFile 同源。
 * - 写入用 `.pending` + `.bak` 软恢复（存应用私有目录）：备份落盘 → 标记落盘 → 写主文件 → 删标记。
 *   写中途被杀或断电会残留 `.pending`，下次读写先从 `.bak` 回滚——最近一次未确认的写入可能丢失，
 *   但文件不会停在半写状态（specs 39/46）。
 * - 算法骨架只依赖 [SafDocumentIo]（I/O 缝）与恢复件目录，不直接接触 Android，可在 JVM 上测试。
 * - 所有读写路径 synchronized(FileOperationLock)。
 *
 * SAF 路径的真机行为（provider 差异、授权失效）仍须真机验证。
 */
class SafMarkdownFile internal constructor(
    private val io: SafDocumentIo,
    private val recoveryDir: File,
    private val uriHash: Int,
    /** 目录项落盘钩子：生产实现见 [AndroidFs.syncDirectory]，JVM 测试注入空操作或记录器。 */
    private val syncDirectory: (File) -> Unit
) : MarkdownFileOperations {

    constructor(context: Context, uri: Uri) : this(
        io = AndroidSafDocumentIo(context, uri),
        recoveryDir = context.filesDir,
        uriHash = uri.hashCode(),
        syncDirectory = AndroidFs::syncDirectory
    )

    /** SAF 的 exists() 吞 SecurityException 返 false（授权失效≠不存在）——事务目标须直接读而非查 exists。 */
    override val existsCheckDefinitive: Boolean = false

    private companion object {
        private const val TAG = "SafMarkdownFile"
    }

    private val bakFile: File get() = SafRecoveryFiles.backup(recoveryDir, uriHash)
    private val pendingFile: File get() = SafRecoveryFiles.pending(recoveryDir, uriHash)

    /** 恢复判定的三种结局：无需恢复／已从备份回滚／恢复不了（标记保留，主文件不可信）。 */
    private enum class Recovery { NONE, RECOVERED, FAILED }

    // ==================== 读 ====================

    override fun readAll(): String = readAllWithStatus().content

    /**
     * 读前先让主文件回到一致状态。恢复不了时**不读主文件**，直接按读失败上报：此刻它的内容不可信
     * （TD-057）。recovered＝本次读发生了回滚。
     */
    override fun readAllWithStatus(): ReadResult = synchronized(FileOperationLock) {
        val recovery = ensureConsistent()
        if (recovery == Recovery.FAILED) {
            return@synchronized ReadResult(content = "", recovered = false, failed = true)
        }
        val (content, readFailed) = readMainForStatus()
        ReadResult(content, recovered = recovery == Recovery.RECOVERED, failed = readFailed)
    }

    override fun exists(): Boolean = synchronized(FileOperationLock) { io.exists() }

    override fun count(): Int = synchronized(FileOperationLock) {
        EntryParser.countEntries(readAll())
    }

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

    // ==================== 恢复 ====================

    /**
     * 让主文件回到一致状态（调用方持锁）：
     *
     * ```
     * 无 .pending                              → NONE
     * 有 .pending、无 .bak                     → 删 .pending → NONE
     * 标记记了备份字节数，且与 .bak 实际长度不符    → FAILED（两件都保留，不碰主文件）
     * 旧版标记（无字节数记录）且 .bak 为空        → 删 .pending → NONE
     * 其余                                     → 用 .bak 回写主文件：成功删标记 → RECOVERED；失败 → FAILED
     * ```
     *
     * 字节数核对挡住「标记在、备份没落盘」——此时回写等于把空或半截的备份盖到主文件上。旧版本写 `.bak`
     * 不落盘，留下的空备份同样不可信；而空备份对应的写前状态本就是空文档，主文件至少不比它差，不回滚。
     */
    private fun ensureConsistent(): Recovery {
        if (!pendingFile.exists()) return Recovery.NONE
        if (!bakFile.exists()) {
            pendingFile.delete()
            return Recovery.NONE
        }
        val recordedBytes = runCatching { pendingFile.readText().trim().toLongOrNull() }.getOrNull()
        if (recordedBytes != null && recordedBytes != bakFile.length()) {
            Log.w(TAG, "Recovery refused: backup is ${bakFile.length()} bytes, marker recorded $recordedBytes")
            return Recovery.FAILED
        }
        if (recordedBytes == null && bakFile.length() == 0L) {
            pendingFile.delete()
            return Recovery.NONE
        }
        val restored = runCatching { io.write(bakFile.readText()) }.getOrDefault(false)
        if (!restored) {
            // 回写失败（典型：授权失效）。标记必须留着——删掉等于承认半写内容，下一次写入会把它固化进 .bak
            Log.e(TAG, "Recovery write failed; .pending kept")
            return Recovery.FAILED
        }
        pendingFile.delete()
        syncDirectory(recoveryDir)
        return Recovery.RECOVERED
    }

    /**
     * 释放本文件的恢复件前先消费 `.pending`（TD-058）。切换数据文件或回退默认时由 FileRepository 调用。
     * @return true＝恢复件已清理；false＝恢复不了，两件原样保留（文件名按 URI 派生，重新选回该文件时自愈）
     */
    fun releaseRecoveryFiles(): Boolean = synchronized(FileOperationLock) {
        if (ensureConsistent() == Recovery.FAILED) return false
        val removed = bakFile.delete()
        if (removed) syncDirectory(recoveryDir)
        removed
    }

    // ==================== 写 ====================

    override fun append(content: String): Boolean = appendReturningTimestamp(content) != null

    /** 时间戳生成与写入在同一持锁事务内（设计 §4.5），与默认实现同锁路径同构。 */
    override fun appendReturningTimestamp(content: String): String? = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readMainForWrite()
            if (readFailed) return@synchronized null // 读失败中止：禁止全量重写（TD-012）
            val timestamp = EntryParser.nextTimestamp(current)
            if (appendEntryInternal(timestamp, content, current)) timestamp else null
        } catch (e: Exception) {
            Log.e(TAG, "append failed", e)
            null
        }
    }

    /** 单条追加，真正保留传入时间戳（不去重）。 */
    override fun appendEntry(timestamp: String, content: String): Boolean = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readMainForWrite()
            if (readFailed) return@synchronized false // 读失败中止（TD-012）
            appendEntryInternal(timestamp, content, current)
        } catch (e: Exception) {
            Log.e(TAG, "appendEntry failed", e)
            false
        }
    }

    private fun appendEntryInternal(timestamp: String, content: String, current: String): Boolean {
        val entry = EntryParser.format(timestamp, content)
        val full = if (current.isBlank()) MarkdownFormatter.FILE_HEADER + entry else current + entry
        return safAtomicWrite(full, current)
    }

    /**
     * 批量追加（TD-059）：持锁 → 写前读 → 规划（按 key 去重）→ 一次 safAtomicWrite。null ⟺ 操作未发生。
     */
    override fun appendMissingEntries(entries: List<ParsedEntry>): AppendBatchResult? =
        synchronized(FileOperationLock) {
            try {
                val (current, readFailed) = readMainForWrite()
                if (readFailed) return@synchronized null // 读失败中止不写（TD-012）
                val (newContent, result) = EntryParser.buildContentWithAppendedMissing(current, entries)
                if (result.added == 0) return@synchronized result // 全部已存在：免写
                if (safAtomicWrite(newContent, current)) result else null
            } catch (e: Exception) {
                Log.e(TAG, "appendMissingEntries failed", e)
                null
            }
        }

    /** —— 过渡期遗留：按时间戳寻址，调用点切到 key 版后删除（设计 §3.3）。—— */
    override fun deleteEntry(timestamp: String): Boolean = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readMainForWrite()
            if (readFailed) return@synchronized false // 读失败中止（TD-012）
            val lines = current.lines()
            val bounds = EntryParser.findEntryBounds(lines, timestamp)
                ?: return@synchronized false
            val newLines = EntryParser.buildDeletedLines(lines, bounds)
            safAtomicWrite(newLines.joinToString("\n"), current)
        } catch (e: Exception) {
            Log.e(TAG, "deleteEntry failed", e)
            false
        }
    }

    /**
     * 批量删除（T-02）：持锁 → 写前读 → buildContentWithoutEntries → 一次 safAtomicWrite。
     * 读失败中止不写返回 null；写失败返回 null，标记残留走软恢复。null ⟺ 操作未发生。
     */
    override fun deleteEntries(keys: Set<EntryKey>): Int? = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readMainForWrite()
            if (readFailed) return@synchronized null // 读失败中止不写（TD-012）
            val (newContent, deleted) = EntryParser.buildContentWithoutEntries(current, keys)
            if (deleted == 0) return@synchronized 0 // 无命中：内容不变，免一次备份与标记
            if (safAtomicWrite(newContent, current)) deleted else null
        } catch (e: Exception) {
            Log.e(TAG, "deleteEntries failed", e)
            null
        }
    }

    /** —— 过渡期遗留：按时间戳寻址，调用点切到 key 版后删除（设计 §3.3）。—— */
    override fun updateEntry(timestamp: String, newContent: String): Boolean = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readMainForWrite()
            if (readFailed) return@synchronized false // 读失败中止（TD-012）
            val lines = current.lines()
            val bounds = EntryParser.findEntryBounds(lines, timestamp)
                ?: return@synchronized false
            val newLines = EntryParser.buildUpdatedLines(lines, bounds, newContent)
            safAtomicWrite(newLines.joinToString("\n"), current)
        } catch (e: Exception) {
            Log.e(TAG, "updateEntry failed", e)
            false
        }
    }

    /** 按 key 编辑（specs 110）：未命中＝失败，不降级；读失败中止；其余条目逐字节不动。 */
    override fun updateEntry(key: EntryKey, newContent: String): Boolean = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readMainForWrite()
            if (readFailed) return@synchronized false // 读失败中止（TD-012）
            val span = EntryParser.findEntrySpan(current, key) ?: return@synchronized false
            val newLines = EntryParser.buildUpdatedLines(current.lines(), span, newContent)
            safAtomicWrite(newLines.joinToString("\n"), current)
        } catch (e: Exception) {
            Log.e(TAG, "updateEntry failed", e)
            false
        }
    }

    /**
     * 清空走与其它写入相同的软恢复协议。此前「不走 `.bak`」：`wt` 模式下 provider 先截断后写，
     * 写到一半被杀或断电会留下空文档且无从回滚；现在最坏结局是「已清空的内容回来」，而归档件已经写成。
     */
    override fun clear(): Boolean = synchronized(FileOperationLock) {
        val (current, readFailed) = readMainForWrite()
        if (readFailed) return@synchronized false
        safAtomicWrite(MarkdownFormatter.FILE_HEADER, current)
    }

    override fun initHeader(): Boolean = synchronized(FileOperationLock) {
        val (content, readFailed) = readMainForWrite()
        if (readFailed) return@synchronized false // 读失败不得当空文件覆写（TD-012）
        if (content.isBlank()) io.write(MarkdownFormatter.FILE_HEADER) else true
    }

    override fun writeAll(content: String): Boolean = synchronized(FileOperationLock) {
        val (current, readFailed) = readMainForWrite()
        if (readFailed) return@synchronized false // 读失败不写、不污染 .bak（TD-012）
        safAtomicWrite(content, current)
    }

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

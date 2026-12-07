package com.yiyue31.android.appendo.util

import android.util.Log

/**
 * 存储实现的模板基类（TD-066 ①，批次二设计 D4）：
 * - 两个实现里逐行重复的 5 个读—改—写算法（[appendReturningTimestamp]／[appendEntry]／
 *   [appendMissingEntries]／[deleteEntries]／[updateEntry]）与 [append]／[readAll] 两个单行包装只写一遍；
 * - `writeAll`／`clear`／`initHeader`／`readAllWithStatus`／`exists` 是协议差异，留在子类的无锁钩子
 *   （`*Locked` 系列），加锁统一在本类收口成 final 模板方法——子类不再各自 `synchronized`；
 * - 子类经 [readForWrite]／[writeWhole] 提供算法所需的两个原语（写路径读、全文落盘）。
 *
 * 行为等价（Δ4）：失败日志由本类统一打，tag 仍取 `javaClass.simpleName`＝各实现类名（与现状一致）；
 * 文案统一为 FileBased 侧措辞——只影响 logcat 文案。本类不带写后回调（S4 纯搬运）；`onWritten` 在 S7 加入。
 */
abstract class BaseMarkdownFile : MarkdownFileOperations {

    // ==================== 子类钩子（调用方已持 FileOperationLock；实现里不得再加锁） ====================

    /** 读全部内容并附恢复/失败标志（协议差异：SAF 的读带软恢复副作用）。 */
    protected abstract fun readAllWithStatusLocked(): ReadResult

    /** 全文落盘（协议差异：默认模式直接原子写；SAF 先读、读失败不写、走软恢复协议）。 */
    protected abstract fun writeAllLocked(content: String): Boolean

    /** 清空为文件头（协议差异：默认模式直接原子写；SAF 先读再走写入协议）。 */
    protected abstract fun clearLocked(): Boolean

    /** 建文件或补文件头（协议差异：默认模式建目录建文件；SAF 文档由系统选择器创建）。 */
    protected abstract fun initHeaderLocked(): Boolean

    /** 文档存在性（原语不同：文件系统 vs provider）。 */
    protected abstract fun existsLocked(): Boolean

    /**
     * 事务目标读钩子（D6）：文档确定不存在返回 null，否则等同读。
     * 缺省＝直接读并把读失败如实报出——不会把「读不到」说成「不存在」，新后端不覆写也正确。
     */
    protected open fun readExistingOrNullLocked(): ReadResult? = readAllWithStatusLocked()

    /** 写路径用的读：读失败返回 null（写入中止，TD-012）。 */
    protected abstract fun readForWrite(): String?

    /** 把全文落盘（读—改—写算法的第 2 步）。[currentForBackup]＝本次写之前的内容——SAF 用它做 `.bak`。 */
    protected abstract fun writeWhole(newContent: String, currentForBackup: String): Boolean

    // ==================== 单行包装（final） ====================

    /** 委托 [appendReturningTimestamp]：null ⟺ 追加未发生。 */
    final override fun append(content: String): Boolean = appendReturningTimestamp(content) != null

    /**
     * 委托 [readAllWithStatus]：读失败 content=""。此前 FileBased 直读、SAF 经 readAllWithStatus——
     * 两者锁内读路径相同，I/O 等价（TD-075：需区分「空文件」与「读不到」的调用方用 readAllWithStatus）。
     */
    final override fun readAll(): String = readAllWithStatus().content

    // ==================== 锁收口的模板方法（final） ====================

    final override fun readAllWithStatus(): ReadResult =
        synchronized(FileOperationLock) { readAllWithStatusLocked() }

    final override fun writeAll(content: String): Boolean =
        synchronized(FileOperationLock) { writeAllLocked(content) }

    final override fun clear(): Boolean = synchronized(FileOperationLock) { clearLocked() }

    final override fun exists(): Boolean = synchronized(FileOperationLock) { existsLocked() }

    final override fun initHeader(): Boolean =
        synchronized(FileOperationLock) { initHeaderLocked() }

    final override fun readExistingOrNull(): ReadResult? =
        synchronized(FileOperationLock) { readExistingOrNullLocked() }

    // ==================== 读—改—写算法（两实现逐行同构，只写一遍） ====================

    /** 时间戳生成与写入在同一持锁事务内（设计 §4.5）：基于同一次持锁读取生成，杜绝 TOCTOU。 */
    final override fun appendReturningTimestamp(content: String): String? =
        synchronized(FileOperationLock) {
            try {
                val current = readForWrite() ?: return@synchronized null // 读失败中止：禁止 header+新条目全量重写（TD-012）
                val timestamp = EntryParser.nextTimestamp(current)
                if (appendEntryInternal(timestamp, content, current)) timestamp else null
            } catch (e: Exception) {
                Log.e(javaClass.simpleName, "Failed to append content", e)
                null
            }
        }

    /** 单条追加，真正保留传入时间戳（不去重）；单调性不在此强制（时间戳由调用方决定）。 */
    final override fun appendEntry(timestamp: String, content: String): Boolean =
        synchronized(FileOperationLock) {
            try {
                val current = readForWrite() ?: return@synchronized false // 读失败中止（TD-012）
                appendEntryInternal(timestamp, content, current)
            } catch (e: Exception) {
                Log.e(javaClass.simpleName, "Failed to appendEntry content", e)
                false
            }
        }

    /** 读当前内容 + 追加格式化条目 + 全文落盘。调用方持锁。 */
    private fun appendEntryInternal(timestamp: String, content: String, current: String): Boolean {
        val entry = EntryParser.format(timestamp, content)
        val full = if (current.isBlank()) MarkdownFormatter.FILE_HEADER + entry else current + entry
        return writeWhole(full, current)
    }

    /** 批量追加（TD-059）：持锁 → 读 → 规划（按 key 去重）→ 一次写；null ⟺ 操作未发生（全有或全无）。 */
    final override fun appendMissingEntries(entries: List<ParsedEntry>): AppendBatchResult? =
        synchronized(FileOperationLock) {
            try {
                val current = readForWrite() ?: return@synchronized null // 读失败中止不写（TD-012）
                val (newContent, result) = EntryParser.buildContentWithAppendedMissing(current, entries)
                if (result.added == 0) return@synchronized result // 全部已存在：免写
                if (writeWhole(newContent, current)) result else null
            } catch (e: Exception) {
                Log.e(javaClass.simpleName, "Failed to append entries", e)
                null
            }
        }

    /** 批量删除（T-02）：持锁 → 读 → buildContentWithoutEntries → 一次写；null ⟺ 操作未发生。 */
    final override fun deleteEntries(keys: Set<EntryKey>): Int? =
        synchronized(FileOperationLock) {
            try {
                val current = readForWrite() ?: return@synchronized null // 读失败中止不写（TD-012）
                val (newContent, deleted) = EntryParser.buildContentWithoutEntries(current, keys)
                if (deleted == 0) return@synchronized 0 // 无命中：内容不变，免一次写（幂等重试面）
                if (writeWhole(newContent, current)) deleted else null
            } catch (e: Exception) {
                Log.e(javaClass.simpleName, "Failed to deleteEntries", e)
                null
            }
        }

    /** 按 key 编辑（specs 110）：未命中＝失败，不降级；读失败中止；其余条目逐字节不动。 */
    final override fun updateEntry(key: EntryKey, newContent: String): Boolean =
        synchronized(FileOperationLock) {
            try {
                val current = readForWrite() ?: return@synchronized false
                val span = EntryParser.findEntrySpan(current, key) ?: return@synchronized false
                val newLines = EntryParser.buildUpdatedLines(current.lines(), span, newContent)
                writeWhole(newLines.joinToString("\n"), current)
            } catch (e: Exception) {
                Log.e(javaClass.simpleName, "Failed to update entry", e)
                false
            }
        }
}

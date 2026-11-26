package com.yiyue31.android.appendo.util

/**
 * Interface defining common operations for Markdown file implementations.
 * Eliminates code duplication and enables factory pattern usage.
 */
/**
 * Global lock for file operations to prevent concurrent access across instances.
 * MainScreen and ShareReceiverActivity create separate MarkdownFileOperations instances,
 * so instance-level locks don't protect against cross-instance concurrent writes.
 */
object FileOperationLock

interface MarkdownFileOperations {
    /**
     * Append content to the file with timestamp formatting.
     * @return true if successful, false otherwise
     *
     * 需得知新条目时间戳的调用方请改用 [appendReturningTimestamp]（消除"追加后另行
     * readAll 取末条"的并发插入竞态，v1.3.x specs 75 技术前提 2）。
     */
    fun append(content: String): Boolean

    /**
     * 追加内容并返回新条目时间戳（时间戳生成与写入在同一持锁事务内）；失败返回 null。
     *
     * null ⟺ 追加未发生（读失败中止 / 写失败），调用方据此统一走失败反馈。
     * 实现约束：方法体整体 synchronized(FileOperationLock)，时间戳基于同一次持锁读取的
     * 内容生成（EntryParser.nextTimestamp）——把"定位新条目"收敛进锁内（设计 §4.5）。
     */
    fun appendReturningTimestamp(content: String): String?

    /**
     * Read all content from the file.
     * @return Full file content as string, empty string if error
     */
    fun readAll(): String

    /**
     * Clear all content from the file (resets to header only).
     * @return true if successful, false otherwise
     */
    fun clear(): Boolean

    /**
     * Check if the file exists.
     * @return true if file exists, false otherwise
     */
    fun exists(): Boolean

    /**
     * [exists] 返回 false 的可信度（戊批次 T-20，设计 §21.1——事务步骤 3 目标读分派依据）：
     * - **true**＝exists()==false 可信表示「文件不存在」（FileBased——不存在→懒创建起步合法）；
     * - **false**＝exists()==false 可能是授权失效误报（SAF exists 吞 SecurityException 返 false）——
     *   作**事务目标**时须跳过 exists、直接 [readAllWithStatus]（读失败/授权失效→TargetReadFailed
     *   干净失败，防授权失效被误当「不存在」起步覆写）。
     *
     * 接口级判别（非 `is` 类型检查）使 JVM 测试假实现可控覆盖两分支（设计 §25.1）。
     */
    val existsCheckDefinitive: Boolean

    /**
     * Count the number of entries in the file.
     * @return Number of timestamp-based entries found
     */
    fun count(): Int

    /**
     * Initialize the file with header if it's empty or doesn't exist.
     * @return true if successful, false otherwise
     */
    fun initHeader(): Boolean

    /**
     * Delete a specific entry by its timestamp.
     *
     * **过渡期遗留（架构评审批次一）**：按时间戳命中文件中靠前的那条——同一时间戳有多条时会删错
     * （specs 110）。由 [deleteEntry]（按 [EntryKey]）取代；调用点切完后删除。
     *
     * @param timestamp The timestamp of the entry to delete (format: "YYYY-MM-DD HH:mm:ss")
     * @return true if successful, false otherwise
     */
    fun deleteEntry(timestamp: String): Boolean

    /**
     * 删除 [key] 相等的条目（specs 110：单条删除按「时间戳＋内容」定位用户所操作的那条）。
     * 委托 [deleteEntries]：**同 key 多条完全重复的条目全部删除**（102(b)）。
     *
     * @return 删除成功为 true；**未命中为 false**（不降级为按时间戳命中）
     */
    fun deleteEntry(key: EntryKey): Boolean = deleteEntries(setOf(key))?.let { it > 0 } == true

    /**
     * 批量删除指定条目（需求 84(e)：按 timestamp|content 寻址）。
     *
     * - 持 [FileOperationLock]；共享扫描（EntryParser.scanEntriesWithSpans）→ 一次原子写
     *   （不逐条写，200 条仅 1 次全文件写）。
     * - 同 key 多条完全重复条目全部删除（幂等彻底）。
     * - 读失败中止不写（TD-012 纪律：读失败 ≠ 空文件）。
     *
     * @return 实删条数；无命中返回 0。读失败或写失败返回 **null ⟺ 操作未发生**——
     *         对齐 [appendReturningTimestamp] 语义（弃 -1 哨兵：哨兵值是合法 Int，可能被
     *         下游当有效计数消费；null 类型上不可误用）。SAF 实现写失败时 .pending 残留，
     *         下次读回滚到 .bak（既有软恢复）。
     */
    fun deleteEntries(keys: Set<EntryKey>): Int?

    /**
     * Update the content of an existing entry identified by its timestamp.
     *
     * **过渡期遗留（架构评审批次一）**：按时间戳命中文件中靠前的那条（specs 110）。
     * 由 [updateEntry]（按 [EntryKey]）取代；调用点切完后删除。
     *
     * @param timestamp The timestamp identifying the entry (format: "YYYY-MM-DD HH:mm:ss")
     * @param newContent The new content to replace the old content
     * @return true if successful, false if entry not found or write failed
     */
    fun updateEntry(timestamp: String, newContent: String): Boolean

    /**
     * 把 [key] 相等的**首个**条目的内容替换为 [newContent]，时间戳不变（specs 110）。
     * 同一时间戳、内容不同的多条互不干扰；完全相同的重复条目编辑其中靠前的一条。
     *
     * @return 成功为 true；**未命中、读失败或写失败为 false**（不落盘、不降级为按时间戳命中）
     */
    fun updateEntry(key: EntryKey, newContent: String): Boolean

    /**
     * 批量追加（TD-059，归档／主题恢复路径）：单次持 [FileOperationLock]——一次读、按 [EntryKey] 去重
     * （目标已有的与本批内重复的跳过）、**一次写**。保留各条目的原时间戳，按传入顺序追加。
     *
     * @return 实追加数与跳过数；全部已存在时 `added == 0` 且不写文件。
     *         读失败或写失败返回 **null ⟺ 操作未发生**（全有或全无，没有「追加了一半」）。
     */
    fun appendMissingEntries(entries: List<ParsedEntry>): AppendBatchResult?

    /**
     * Write all content to the file, replacing existing content.
     * Unlike append(), this does NOT add a timestamp or format the content.
     * Used for operations that need to write raw markdown content directly.
     *
     * @param content The raw markdown content to write
     * @return true if successful, false otherwise
     */
    fun writeAll(content: String): Boolean

    /**
     * Append content with an EXPLICIT timestamp（v1.1）。
     * 用于需保留原时间戳的单条追加。**不去重**——恢复等需要去重的批量路径用 [appendMissingEntries]。
     *
     * 单调唯一性不在本方法强制（时间戳由调用方决定）；只有 [append]（now 路径）
     * 通过 EntryParser.nextTimestamp 保证文件内严格单调递增。
     *
     * 默认实现委托给 [append]（忽略时间戳，临时占位，由 FileBased/Saf 覆写为真正保留时间戳）。
     * @return true if successful, false otherwise
     */
    fun appendEntry(timestamp: String, content: String): Boolean = append(content)

    /**
     * 读取全部内容并附带恢复/失败标志（v1.1；failed 为 TD-012 新增）。SAF 软恢复发生时
     * recovered=true（已从 .bak 回滚）；默认文件模式恒为 false。读失败时 failed=true 且
     * content=""——**上层不得当空文件处理**（TD-012，architecture.md §4.4）。
     *
     * 默认实现无法感知失败（readAll 吞异常返回空串）；具体实现应覆写以准确上报 failed。
     */
    fun readAllWithStatus(): ReadResult = ReadResult(readAll(), recovered = false)
}

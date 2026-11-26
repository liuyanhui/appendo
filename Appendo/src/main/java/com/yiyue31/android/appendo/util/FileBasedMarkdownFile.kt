package com.yiyue31.android.appendo.util

import android.content.Context
import android.net.Uri
import android.util.Log
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream

class FileBasedMarkdownFile(
    private val context: Context,
    /** internal：TopicMoveTransaction SameDocument 护栏需按 canonicalPath 比对源/目标同一性（戊批次 T-20） */
    internal val file: File
) : MarkdownFileOperations {

    /** FileBased 的 exists() 直查文件系统，false 可信表示「不存在」（懒创建起步合法）。 */
    override val existsCheckDefinitive: Boolean = true

    companion object {
        private const val TAG = "FileBasedMarkdownFile"

        /**
         * 原子写临时件命名 `<文件名>.tmp_<随机数>.tmp`。后缀**不带 `.md`**：带 `.md` 时写中途被杀留下的
         * 临时件会被主题列表（按 `.md` 后缀识别）当成一个文档（TD-074）。
         */
        internal const val TEMP_PREFIX = ".tmp_"
        internal const val TEMP_SUFFIX = ".tmp"

        /** 临时件名是否属于文件 [fileName]（崩溃残留的清理判定）。 */
        internal fun isTempFileOf(fileName: String, candidate: String): Boolean =
            Regex("^" + Regex.escape(fileName + TEMP_PREFIX) + "-?[0-9]+" + Regex.escape(TEMP_SUFFIX) + "$")
                .matches(candidate)
    }

    // 本文件的崩溃残留临时件判定见 isTempFileOf（TD-074）：不按 `<文件名>.tmp` 前缀扫删——
    // 主题名允许含 `.`，名为 `X.md.tmp…` 的合法文档会落在该前缀下。

    override fun append(content: String): Boolean = appendReturningTimestamp(content) != null

    /** 时间戳生成与写入在同一持锁事务内（设计 §4.5）：基于同一次持锁读取生成，杜绝 TOCTOU。 */
    override fun appendReturningTimestamp(content: String): String? = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readForStatus()
            if (readFailed) return@synchronized null // 读失败中止：禁止 header+新条目全量重写（TD-012）
            val timestamp = EntryParser.nextTimestamp(current)
            if (appendEntryInternal(timestamp, content, current)) timestamp else null
        } catch (e: Exception) {
            Log.e(TAG, "Failed to append content", e)
            null
        }
    }

    /**
     * Append with explicit timestamp（v1.1，覆写接口默认实现以真正保留时间戳）。
     * 用于归档恢复等场景；单调性不在此强制（时间戳由调用方决定）。
     */
    override fun appendEntry(timestamp: String, content: String): Boolean = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readForStatus()
            if (readFailed) return@synchronized false // 读失败中止（TD-012）
            appendEntryInternal(timestamp, content, current)
        } catch (e: Exception) {
            Log.e(TAG, "Failed to appendEntry content", e)
            false
        }
    }

    /** 读当前内容 + 追加格式化条目 + 原子写全量。调用方持锁。 */
    private fun appendEntryInternal(timestamp: String, content: String, current: String): Boolean {
        val entry = EntryParser.format(timestamp, content)
        val full = if (current.isBlank()) MarkdownFormatter.FILE_HEADER + entry else current + entry
        return atomicWrite(full.toByteArray(Charsets.UTF_8))
    }

    override fun readAll(): String = synchronized(FileOperationLock) { readForStatus().first }

    /** 覆写以准确上报读失败（TD-012）：失败时 content="" 且 failed=true，不得当空文件处理。 */
    override fun readAllWithStatus(): ReadResult = synchronized(FileOperationLock) {
        val (content, readFailed) = readForStatus()
        ReadResult(content, recovered = false, failed = readFailed)
    }

    /** 读当前内容并区分失败（TD-012）：Pair(内容, 是否读失败)。调用方持锁。 */
    private fun readForStatus(): Pair<String, Boolean> = try {
        FileInputStream(file).use { input ->
            input.readBytes().toString(Charsets.UTF_8)
        } to false
    } catch (e: Exception) {
        Log.e(TAG, "Failed to read file", e)
        "" to true
    }

    override fun clear(): Boolean = synchronized(FileOperationLock) {
        // 不走 .bak（默认模式无 .bak；数据安全由清空前自动归档兜底）。直接原子写 FILE_HEADER。
        atomicWrite(MarkdownFormatter.FILE_HEADER.toByteArray(Charsets.UTF_8))
    }

    override fun exists(): Boolean = synchronized(FileOperationLock) {
        file.exists()
    }

    override fun count(): Int = synchronized(FileOperationLock) {
        // 用 EntryParser 宽松正则（v1.1）：同时数秒级与毫秒级条目，否则新毫秒条目数不到（P1-5）
        val content = readAll()
        EntryParser.getTimestampRegex().findAll(content).count()
    }

    override fun initHeader(): Boolean = synchronized(FileOperationLock) {
        try {
            if (!file.exists()) {
                file.parentFile?.mkdirs()
                file.createNewFile()
            }
        } catch (e: Exception) {
            // 外部存储不可写或已满：如实返回失败，由调用方按读失败处置（TD-076——此前异常会一路抛到启动路径）
            Log.e(TAG, "initHeader: cannot create file", e)
            return@synchronized false
        }
        val (content, readFailed) = readForStatus()
        if (readFailed) return@synchronized false // 读失败不得当空文件覆写既有内容（TD-012）
        if (content.isBlank()) {
            atomicWrite(MarkdownFormatter.FILE_HEADER.toByteArray(Charsets.UTF_8))
        } else {
            true
        }
    }

    override fun deleteEntry(timestamp: String): Boolean = synchronized(FileOperationLock) {
        try {
            val lines = readAll().lines()
            val bounds = EntryParser.findEntryBounds(lines, timestamp)
                ?: return@synchronized false
            val newLines = EntryParser.buildDeletedLines(lines, bounds)
            atomicWrite(newLines.joinToString("\n").toByteArray(Charsets.UTF_8))
        } catch (e: Exception) {
            Log.e(TAG, "Failed to delete entry", e)
            false
        }
    }

    /**
     * 批量删除（T-02）：持锁 → readForStatus 读 → buildContentWithoutEntries → 一次 atomicWrite。
     * 读失败用 [readForStatus] 区分（不得走吞异常返回 "" 的 [readAll]——读失败 ≠ 空文件，TD-012），
     * 中止不写返回 null；写失败返回 null（null ⟺ 操作未发生）。
     */
    override fun deleteEntries(keys: Set<EntryKey>): Int? = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readForStatus()
            if (readFailed) return@synchronized null // 读失败中止不写（TD-012）
            val (newContent, deleted) = EntryParser.buildContentWithoutEntries(current, keys)
            if (deleted == 0) return@synchronized 0 // 无命中：内容不变，免一次无谓写（幂等重试面）
            if (atomicWrite(newContent.toByteArray(Charsets.UTF_8))) deleted else null
        } catch (e: Exception) {
            Log.e(TAG, "Failed to deleteEntries", e)
            null
        }
    }

    override fun updateEntry(timestamp: String, newContent: String): Boolean = synchronized(FileOperationLock) {
        try {
            val lines = readAll().lines()
            val bounds = EntryParser.findEntryBounds(lines, timestamp)
                ?: return@synchronized false
            val newLines = EntryParser.buildUpdatedLines(lines, bounds, newContent)
            atomicWrite(newLines.joinToString("\n").toByteArray(Charsets.UTF_8))
        } catch (e: Exception) {
            Log.e(TAG, "Failed to update entry", e)
            false
        }
    }

    /** 按 key 编辑（specs 110）：未命中＝失败，不降级；读失败中止（TD-012）；其余条目逐字节不动。 */
    override fun updateEntry(key: EntryKey, newContent: String): Boolean = synchronized(FileOperationLock) {
        try {
            val (current, readFailed) = readForStatus()
            if (readFailed) return@synchronized false
            val span = EntryParser.findEntrySpan(current, key) ?: return@synchronized false
            val newLines = EntryParser.buildUpdatedLines(current.lines(), span, newContent)
            atomicWrite(newLines.joinToString("\n").toByteArray(Charsets.UTF_8))
        } catch (e: Exception) {
            Log.e(TAG, "Failed to update entry", e)
            false
        }
    }

    /** 批量追加（TD-059）：持锁 → 读 → 规划（按 key 去重）→ 一次 atomicWrite；null ⟺ 操作未发生。 */
    override fun appendMissingEntries(entries: List<ParsedEntry>): AppendBatchResult? =
        synchronized(FileOperationLock) {
            try {
                val (current, readFailed) = readForStatus()
                if (readFailed) return@synchronized null // 读失败中止不写（TD-012）
                val (newContent, result) = EntryParser.buildContentWithAppendedMissing(current, entries)
                if (result.added == 0) return@synchronized result // 全部已存在：免写
                if (atomicWrite(newContent.toByteArray(Charsets.UTF_8))) result else null
            } catch (e: Exception) {
                Log.e(TAG, "Failed to append entries", e)
                null
            }
        }

    override fun writeAll(content: String): Boolean = synchronized(FileOperationLock) {
        atomicWrite(content.toByteArray(Charsets.UTF_8))
    }

    /**
     * 原子写入（v1.1）：写同目录临时文件 → fsync → rename → 失败 fallback 覆写。
     * - 同目录临时件避免 rename 跨文件系统 EXDEV。
     * - 写前清理上次崩溃残留的孤儿临时件：只认本文件的临时件命名（精确匹配，TD-074）。
     * - 全程包异常：建临时文件失败（目录只读、空间满）同样返回 false，不向外抛（TD-076）。
     * - 调用方须已持 FileOperationLock（本方法不再加锁，避免重复；JVM 内置锁可重入）。
     */
    private fun atomicWrite(content: ByteArray): Boolean {
        val parent = file.parentFile ?: return false
        var tmp: File? = null
        return try {
            if (!parent.exists()) parent.mkdirs()
            parent.listFiles { f -> isTempFileOf(file.name, f.name) }?.forEach { it.delete() }
            val temp = File.createTempFile(file.name + TEMP_PREFIX, TEMP_SUFFIX, parent)
            tmp = temp
            FileOutputStream(temp).use { output ->
                output.write(content)
                output.fd.sync()
            }
            if (temp.renameTo(file)) {
                true
            } else {
                // rename 失败 fallback：直接覆写（非原子，但尽力保数据）
                FileOutputStream(file).use { it.write(content) }
                temp.delete()
                true
            }
        } catch (e: Exception) {
            Log.e(TAG, "atomicWrite failed", e)
            tmp?.delete()
            false
        }
    }
}

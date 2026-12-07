package com.yiyue31.android.appendo.util

import android.util.Log
import java.io.File
import java.io.IOException

/**
 * 默认文件存储（真原子写＋I/O 缝）。批次二起继承 [BaseMarkdownFile]（TD-066 ①）——
 * 读—改—写算法在基类只写一遍，本类只剩协议差异钩子与原子写。
 */
class FileBasedMarkdownFile(
    /** internal：文件路径；身份标识经 [documentIdentity]（规范路径）比对源/目标同一性（D6） */
    internal val file: File,
    /** I/O 缝（TD-066 ⑤／TD-084，批次二设计 D5）：生产＝真实 FS；JVM 测试注入确定性失败。缺省＝生产行为。 */
    private val io: FileBasedDocumentIo = RealFileBasedDocumentIo,
    /** 写盘成功后的回调：只在「当前文档」句柄上注入（S7），其余构造点缺省空实现。 */
    onWritten: () -> Unit = {}
) : BaseMarkdownFile(onWritten) {

    /** 物理文档身份（D6）：文件系统规范路径（取不到返回 null＝不可判定）。 */
    override val documentIdentity: String?
        get() = try {
            "file:" + file.canonicalPath
        } catch (e: IOException) {
            null
        }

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

    // ==================== 协议差异钩子（锁已由基类收口；设计 D4） ====================

    /** 直接读；读失败如实上报 failed（默认模式无恢复，recovered 恒 false）。 */
    override fun readAllWithStatusLocked(): ReadResult {
        val (content, readFailed) = readForStatus()
        return ReadResult(content, recovered = false, failed = readFailed)
    }

    /** 不先读，直接原子写全文（新建主题/归档件靠「目标不存在也能写」）。 */
    override fun writeAllLocked(content: String): Boolean =
        atomicWrite(content.toByteArray(Charsets.UTF_8))

    /** 不走 .bak（默认模式无 .bak；数据安全由清空前自动归档兜底）。直接原子写文件头。 */
    override fun clearLocked(): Boolean =
        atomicWrite(MarkdownFormatter.FILE_HEADER.toByteArray(Charsets.UTF_8))

    /** 不存在则建目录建文件（失败如实返 false，TD-076）；空白才写文件头；读失败中止（TD-012）。 */
    override fun initHeaderLocked(): Boolean {
        try {
            if (!io.exists(file)) {
                io.createNewFile(file)
            }
        } catch (e: Exception) {
            // 外部存储不可写或已满：如实返回失败，由调用方按读失败处置（TD-076——此前异常会一路抛到启动路径）
            Log.e(TAG, "initHeader: cannot create file", e)
            return false
        }
        val (content, readFailed) = readForStatus()
        if (readFailed) return false // 读失败不得当空文件覆写既有内容（TD-012）
        return if (content.isBlank()) {
            atomicWrite(MarkdownFormatter.FILE_HEADER.toByteArray(Charsets.UTF_8))
        } else {
            true
        }
    }

    override fun existsLocked(): Boolean = io.exists(file)

    /** 事务目标读（D6）：文件不存在返回 null（懒创建起步合法）；否则等同直接读。 */
    override fun readExistingOrNullLocked(): ReadResult? {
        if (!io.exists(file)) return null
        return readAllWithStatusLocked()
    }

    // ==================== 算法原语（供基类读—改—写算法调用） ====================

    /** 写路径读：读失败返回 null（写入中止，TD-012）。 */
    override fun readForWrite(): String? {
        val (content, readFailed) = readForStatus()
        return if (readFailed) null else content
    }

    /** 全文原子写（默认模式无 `.bak`，[currentForBackup] 不使用）。 */
    override fun writeWhole(newContent: String, currentForBackup: String): Boolean =
        atomicWrite(newContent.toByteArray(Charsets.UTF_8))

    // ==================== 私有原语 ====================

    /** 读当前内容并区分失败（TD-012）：Pair(内容, 是否读失败)。调用方持锁；失败判定在 [FileBasedDocumentIo.read]。 */
    private fun readForStatus(): Pair<String, Boolean> {
        val content = io.read(file) ?: return "" to true
        return content to false
    }

    /**
     * 原子写入（v1.1）：写同目录临时文件 → fsync → rename → 失败 fallback 覆写。
     * - 同目录临时件避免 rename 跨文件系统 EXDEV。
     * - 写前清理上次崩溃残留的孤儿临时件：只认本文件的临时件命名（精确匹配，TD-074）。
     * - 全程包异常：建临时文件失败（目录只读、空间满）同样返回 false，不向外抛（TD-076）。
     * - I/O 经 [FileBasedDocumentIo] 缝（TD-084）：JVM 测试注入确定性失败（拒 rename／拒覆写／
     *   写入中途抛），三平台一致；命名常量由本方法传入，缝不反向依赖本类。
     * - 调用方须已持 FileOperationLock（本方法不再加锁，避免重复；JVM 内置锁可重入）。
     */
    private fun atomicWrite(content: ByteArray): Boolean {
        val parent = file.parentFile ?: return false
        var tmp: File? = null
        return try {
            io.listSiblings(file).filter { isTempFileOf(file.name, it.name) }.forEach { io.delete(it) }
            val temp = io.createTemp(parent, file.name + TEMP_PREFIX, TEMP_SUFFIX)
            tmp = temp
            io.writeAndSync(temp, content)
            if (io.rename(temp, file)) {
                true
            } else {
                // rename 失败 fallback：直接覆写（非原子，但尽力保数据）
                io.overwrite(file, content)
                io.delete(temp)
                true
            }
        } catch (e: Exception) {
            Log.e(TAG, "atomicWrite failed", e)
            tmp?.let { io.delete(it) }
            false
        }
    }
}

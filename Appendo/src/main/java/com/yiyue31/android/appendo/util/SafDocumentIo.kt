package com.yiyue31.android.appendo.util

import android.content.Context
import android.net.Uri
import android.system.ErrnoException
import android.system.Os
import android.system.OsConstants
import android.util.Log
import androidx.documentfile.provider.DocumentFile
import java.io.BufferedReader
import java.io.File
import java.io.FileOutputStream
import java.io.InputStreamReader
import java.security.MessageDigest

/**
 * SAF 文档 I/O 缝（架构评审批次一，TD-057）：[SafMarkdownFile] 的算法骨架（软恢复、写入协议、按 key 寻址）
 * 只依赖本接口。生产实现 [AndroidSafDocumentIo] 走 ContentResolver；JVM 测试注入内存实现，
 * 软恢复的失败分支因此可以在 JVM 上验证（TD-003：Robolectric 不可用）。
 */
internal interface SafDocumentIo {

    /** 读主文档全文。失败（异常、流不可开）返回 null——**不得当空文档处理**。 */
    fun read(): String?

    /** 覆写主文档。返回是否写成功；实现内部吞异常。 */
    fun write(content: String): Boolean

    /** 主文档是否存在且可读。授权失效同样返回 false（≠ 文档不存在）。 */
    fun exists(): Boolean
}

/**
 * 生产实现（原 SafMarkdownFile 内的 ContentResolver 调用原样迁入）。
 * 写入优先 `openFileDescriptor("wt")`（可 fsync），不支持时回退 `openOutputStream`；fsync 尽力而为。
 */
internal class AndroidSafDocumentIo(
    private val context: Context,
    private val uri: Uri
) : SafDocumentIo {

    private val contentResolver = context.contentResolver

    override fun read(): String? = try {
        contentResolver.openInputStream(uri)?.use { input ->
            BufferedReader(InputStreamReader(input, Charsets.UTF_8)).use { it.readText() }
        }.also { if (it == null) Log.w(TAG, "openInputStream returned null") }
    } catch (e: Exception) {
        Log.e(TAG, "Failed to read file", e)
        null
    }

    override fun write(content: String): Boolean {
        return try {
            contentResolver.openFileDescriptor(uri, "wt")?.use { pfd ->
                FileOutputStream(pfd.fileDescriptor).use { out ->
                    out.write(content.toByteArray(Charsets.UTF_8))
                    try { pfd.fileDescriptor.sync() } catch (_: Exception) { /* best-effort */ }
                }
                true
            } ?: writeViaOutputStream(content)
        } catch (e: Exception) {
            // 某些 provider 不支持 openFileDescriptor → 回退
            writeViaOutputStream(content)
        }
    }

    private fun writeViaOutputStream(content: String): Boolean {
        return try {
            contentResolver.openOutputStream(uri, "wt")?.use { it.write(content.toByteArray(Charsets.UTF_8)) } != null
        } catch (e: Exception) {
            Log.e(TAG, "writeViaOutputStream failed", e)
            false
        }
    }

    override fun exists(): Boolean = try {
        DocumentFile.fromSingleUri(context, uri)?.exists() == true
    } catch (e: SecurityException) {
        // 授权失效：区别于真不存在，单独记录（调用方以读结果为准）
        Log.w(TAG, "exists: SecurityException (auth revoked?)", e)
        false
    } catch (e: Exception) {
        Log.e(TAG, "exists check failed", e)
        false
    }

    private companion object {
        private const val TAG = "SafDocumentIo"
    }
}

/**
 * SAF 软恢复件的命名（应用私有目录，按 URI 派生）：`appendo_saf_<前缀>_bak` 与 `…_pending`。
 * [SafMarkdownFile] 与测试造数共用这一处定义。
 *
 * 批次二（TD-090）：新名用 URI 字符串的 **SHA-256 前 8 字节（16 位小写十六进制）**——两个 URI 同
 * 32 位哈希且其一留有未消费恢复件时互串的问题就此消除；旧名（32 位带符号整数）**不再用于新建**，
 * 仅作为兼容前缀消费升级前已落盘的恢复件（[legacyPrefixFor]）。两种形态不会撞：hex 定长 16 位含 a-f，
 * 整数最多 11 个字符且不含字母。
 */
internal object SafRecoveryFiles {
    const val PREFIX = "appendo_saf_"
    private const val BACKUP_SUFFIX = "bak"
    private const val PENDING_SUFFIX = "pending"

    /** 新名（批次二起）：`SHA-256(uriString 的 UTF-8 字节)` 前 8 字节转 16 位小写十六进制。 */
    fun prefixFor(uriString: String): String =
        PREFIX + MessageDigest.getInstance("SHA-256")
            .digest(uriString.toByteArray(Charsets.UTF_8))
            .copyOfRange(0, 8)
            .joinToString("") { "%02x".format(it) } + "_"

    /** 旧名（兼容升级前落盘的恢复件；不再用于新建）：32 位带符号整数的十进制形态。 */
    fun legacyPrefixFor(uriHash: Int): String = PREFIX + uriHash + "_"

    fun backup(dir: File, prefix: String): File = File(dir, prefix + BACKUP_SUFFIX)
    fun pending(dir: File, prefix: String): File = File(dir, prefix + PENDING_SUFFIX)
}

/** 目录项落盘（Android 专有，经 I/O 缝注入 JVM 测试）：新建/删除文件的目录项须 fsync 目录才持久。 */
internal object AndroidFs {
    private const val TAG = "AndroidFs"

    fun syncDirectory(dir: File) {
        try {
            val fd = Os.open(dir.absolutePath, OsConstants.O_RDONLY, 0)
            try {
                Os.fsync(fd)
            } finally {
                Os.close(fd)
            }
        } catch (e: ErrnoException) {
            // 失败只影响断电后的窗口大小（少回滚一次或漏回滚一次），不影响进程存活期间的一致性
            Log.w(TAG, "syncDirectory failed: ${dir.name}", e)
        }
    }
}

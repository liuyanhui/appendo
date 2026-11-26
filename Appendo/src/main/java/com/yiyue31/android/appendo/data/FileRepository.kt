package com.yiyue31.android.appendo.data

import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.net.Uri
import androidx.documentfile.provider.DocumentFile
import com.yiyue31.android.appendo.util.MarkdownFormatter
import com.yiyue31.android.appendo.util.SafMarkdownFile
import java.io.File

class FileRepository(private val context: Context) {

    private val prefs: SharedPreferences =
        context.getSharedPreferences(APPENDO_PREFS, Context.MODE_PRIVATE)

    companion object {
        /** WB-1：同秒归档后缀上限（超限放弃不覆盖）。 */
        private const val ARCHIVE_SUFFIX_MAX = 100
        /** `appendo` SP 文件名（历史沿革，见 architecture.md §3.6）；ThemePreferences 等共享。 */
        const val APPENDO_PREFS = "appendo"
        private const val KEY_USE_SAF = "use_saf"
        private const val KEY_FILE_URI = "file_uri"
        private const val KEY_FILE_LAST_MODIFIED = "file_last_modified"
        private const val DEFAULT_FILENAME = "Appendo.md"
        /** 数据文件须可读写，授权须可持久化（minSdk 26，两常量均可用）。 */
        private val PERSISTED_URI_FLAGS: Int =
            Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
    }

    /**
     * Get the default file in app's private external storage directory
     */
    fun getDefaultFile(): File {
        val appDir = context.getExternalFilesDir(null)
        if (appDir == null) {
            // Fallback to internal storage if external is not available
            val internalDir = context.filesDir
            return File(internalDir, DEFAULT_FILENAME)
        }
        return File(appDir, DEFAULT_FILENAME)
    }

    /**
     * Check if currently using SAF mode
     */
    fun isUsingSAF(): Boolean {
        return prefs.getBoolean(KEY_USE_SAF, false)
    }

    /**
     * Check if a file URI is already selected
     */
    fun hasFileUri(): Boolean {
        return prefs.contains(KEY_FILE_URI)
    }

    /**
     * Get the saved file URI
     */
    fun getFileUri(): Uri? {
        if (!isUsingSAF()) return null
        val uriString = prefs.getString(KEY_FILE_URI, null) ?: return null
        return try {
            Uri.parse(uriString)
        } catch (e: Exception) {
            null
        }
    }

    /**
     * 切换数据文件到 [uri]（specs 108(a)）：**先校验后切换**——校验不过则配置与授权均不变。
     *
     * 1. 写探针：以不截断的写模式打开文档并立即关闭（不可写即失败）；
     * 2. 取得可持久化的读写授权（此前排在写配置之后且无异常处理，选到只读文档会崩溃并把配置留成
     *    自定义目录模式——TD-080）；
     * 3. 提交：旧 URI 的恢复件先消费（消费不了也不中止切换，恢复件原样保留），再写配置。
     *
     * 有 I/O，调用方须在后台线程调用。
     *
     * @return 是否已切换；false 时提示「该文件不可写，未切换」
     */
    fun saveFileUri(uri: Uri): Boolean {
        val resolver = context.contentResolver
        return switchFileGuarded(
            target = uri,
            probeWritable = { resolver.openFileDescriptor(it, "w")?.use { } ?: error("openFileDescriptor returned null") },
            persistPermission = { resolver.takePersistableUriPermission(it, PERSISTED_URI_FLAGS) },
            commit = { commitFileUri(uri) },
            releasePermission = { resolver.releasePersistableUriPermission(it, PERSISTED_URI_FLAGS) }
        )
    }

    private fun commitFileUri(newUri: Uri) {
        // 切换前处置旧文件的恢复件（TD-058）：消费不了就留着——文件名按 URI 派生，重新选回时自愈。
        // 这一步失败不得中止切换：否则失效态下改选别的文件会被永远挡住。
        val oldUri = if (isUsingSAF()) getFileUri() else null
        if (oldUri != null && oldUri != newUri) releaseSafRecoveryFiles(oldUri)

        prefs.edit()
            .putBoolean(KEY_USE_SAF, true)
            .putString(KEY_FILE_URI, newUri.toString())
            .apply()
    }

    /**
     * Clear the saved file URI, permissions, and switch back to default mode.
     *
     * IMPORTANT: Clears preferences BEFORE releasing permissions to prevent
     * race condition where app crash between operations causes permanent URI loss.
     *
     * 恢复件先消费再清理（TD-058）：此前无条件删除，尚未回滚的半写状态会就此失去恢复入口。
     * 有 I/O（可能回写主文件），主线程调用方须放到后台线程。
     */
    fun clearFileUri() {
        val uri = if (isUsingSAF()) getFileUri() else null

        if (uri != null) releaseSafRecoveryFiles(uri)

        // First clear preferences to switch mode - this prevents race condition
        prefs.edit()
            .remove(KEY_USE_SAF)
            .remove(KEY_FILE_URI)
            .apply()

        // Then release permission (failure is acceptable, prefs already cleared)
        if (uri != null) {
            try {
                context.contentResolver.releasePersistableUriPermission(uri, PERSISTED_URI_FLAGS)
            } catch (e: Exception) {
                // Permission may not be held, ignore - prefs already cleared
            }
        }
    }

    /**
     * 处置 [uri] 的恢复件（`.bak`／`.pending`）：先把该文件恢复到一致状态，成功才删。
     * 恢复不了（典型：授权已失效、回写失败）则两件原样保留，下次能访问该文件时由读写路径自愈。
     */
    private fun releaseSafRecoveryFiles(uri: Uri) {
        try {
            SafMarkdownFile(context, uri).releaseRecoveryFiles()
        } catch (e: Exception) {
            // 处置失败不影响切换或回退本身
        }
    }

    /**
     * Check if the saved file URI is still valid
     */
    fun isFileUriValid(): Boolean {
        val uri = getFileUri() ?: return false
        return try {
            val docFile = DocumentFile.fromSingleUri(context, uri)
            docFile?.exists() == true
        } catch (e: Exception) {
            false
        }
    }

    /**
     * Generate archive filename with timestamp（WB-1：主题归档件带主题名——
     * `Appendo_<主题名>_<ts>.md`；主界面 sourceTopic=null 沿旧式 `Appendo_<ts>.md`）。
     */
    fun generateArchiveFilename(sourceTopic: String? = null): String {
        val timestamp = java.text.SimpleDateFormat(MarkdownFormatter.ARCHIVE_TIMESTAMP_FORMAT, java.util.Locale.getDefault())
            .format(java.util.Date())
        return if (sourceTopic != null) "Appendo_${sourceTopic}_$timestamp.md" else "Appendo_$timestamp.md"
    }

    /**
     * Get archive file in default directory（WB-1：同秒冲突加 `_n` 递增后缀——存在性检查
     * 循环上限 [ARCHIVE_SUFFIX_MAX]，超限返 null＝放弃不覆盖，数据安全优先；主/题双消费方
     * 统一，消除两套归档命名行为）。
     */
    fun getArchiveFile(sourceTopic: String? = null): File? {
        val appDir = context.getExternalFilesDir(null) ?: context.filesDir
        val base = generateArchiveFilename(sourceTopic).removeSuffix(".md")
        var candidate = File(appDir, "$base.md")
        if (!candidate.exists()) return candidate
        for (n in 1..ARCHIVE_SUFFIX_MAX) {
            candidate = File(appDir, "${base}_$n.md")
            if (!candidate.exists()) return candidate
        }
        return null // 同秒 100 件已满——不覆盖，调用方按归档失败处置
    }

    fun getFileLastModified(): Long = prefs.getLong(KEY_FILE_LAST_MODIFIED, 0L)

    fun setFileLastModified(timestamp: Long) {
        prefs.edit().putLong(KEY_FILE_LAST_MODIFIED, timestamp).apply()
    }

    fun clearFileLastModified() {
        prefs.edit().remove(KEY_FILE_LAST_MODIFIED).apply()
    }

    /**
     * Check if this is a fresh install with no data.
     * Returns true when: no SAF configured AND default file doesn't exist (or is header-only).
     */
    fun isFirstLaunch(): Boolean {
        if (isUsingSAF() || hasFileUri()) return false
        return try {
            val defaultFile = getDefaultFile()
            if (!defaultFile.exists()) return true
            val content = defaultFile.readText()
            content.isBlank() || content.trim() == MarkdownFormatter.FILE_HEADER.trim()
        } catch (e: Exception) {
            true
        }
    }
}

/**
 * 「先校验后切换」的编排（specs 108(a)、TD-080）：三步任一失败即返回 false，配置不变，并释放可能已取得的授权。
 * 网关以 lambda 注入，JVM 可直测；[T] 是 URI 这类句柄类型。
 *
 * @param probeWritable 写探针：不可写时抛异常
 * @param persistPermission 取持久化授权：不可持久化时抛异常
 * @param commit 切换配置；只在两步校验都通过后调用一次
 * @param releasePermission 失败回滚：释放本函数执行过程中可能已取得的授权
 */
internal fun <T> switchFileGuarded(
    target: T,
    probeWritable: (T) -> Unit,
    persistPermission: (T) -> Unit,
    commit: () -> Unit,
    releasePermission: (T) -> Unit
): Boolean {
    return try {
        probeWritable(target)
        persistPermission(target)
        commit()
        true
    } catch (e: Exception) {
        runCatching { releasePermission(target) }
        false
    }
}

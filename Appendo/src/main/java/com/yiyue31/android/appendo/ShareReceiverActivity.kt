package com.yiyue31.android.appendo

import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.lifecycle.lifecycleScope
import com.yiyue31.android.appendo.data.FileRepository
import com.yiyue31.android.appendo.data.ThemePreferences
import com.yiyue31.android.appendo.data.openCurrentDocument
import com.yiyue31.android.appendo.data.StorageConfig
import com.yiyue31.android.appendo.data.storageConfig
import com.yiyue31.android.appendo.ui.Microcopy
import com.yiyue31.android.appendo.ui.showToast
import com.yiyue31.android.appendo.util.EntryParser
import com.yiyue31.android.appendo.util.FileBasedMarkdownFile
import com.yiyue31.android.appendo.util.SHARE_MAX_CONTENT_LENGTH
import com.yiyue31.android.appendo.util.ShareContent
import com.yiyue31.android.appendo.util.resolveShareContent
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

/**
 * 分享接收入口（需求 1）：把别处分享来的文本或链接追加到当前数据文件，回执 toast 后自动关闭。无界面。
 *
 * 自定义目录访问不了时，分享路径维持自动回退到默认文件并以 toast 明示（需求 34、specs 108）——
 * 与主界面「保留配置、进失效态」的处置不同：这里没有界面可让用户选出口。
 */
class ShareReceiverActivity : ComponentActivity() {

    companion object {
        private const val TAG = "ShareReceiverActivity"

        /** 回执 toast 出现后停留多久再关闭，给 toast 留出显示时间。 */
        private const val FINISH_DELAY_MS = 500L
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        // 深色系统下分享路径的窗口背景（需求 56）：无 UI 但 IO 期间窗口可见，防白闪
        ThemePreferences.applyWindowTheme(this)
        super.onCreate(savedInstanceState)

        // 配置变更重建（TD-078）：首个实例的追加已完成或在途（持锁到写完）。这个实例只收尾，不重复追加。
        if (savedInstanceState != null) {
            finish()
            return
        }

        // Perform file operations on background thread to prevent ANR
        lifecycleScope.launch(Dispatchers.IO) {
            val message = receiveShare(intent)

            // 主线程收尾经 Handler 投递，不经 withContext：配置变更时 lifecycleScope 已被取消，
            // withContext 会因取消而不执行，回执就丢了。toast 用 application context，不攥着已销毁的 Activity。
            val appContext = applicationContext
            Handler(Looper.getMainLooper()).post {
                showToast(appContext, message)
                Handler(Looper.getMainLooper()).postDelayed({ finish() }, FINISH_DELAY_MS)
            }
        }
    }

    /**
     * 追加分享内容，返回回执文案。全程阻塞 I/O，须在后台线程调用。
     *
     * 没有可追加的正文（无效、超长、分享的是文件）时，任何数据文件与配置都不碰（specs 109）——
     * 此前这种分享也会走「判定自定义目录失效就清配置回退默认」，而回执只字不提。
     */
    private fun receiveShare(intent: Intent?): String {
        val resolved = readShareContent(intent)
        if (resolved !is ShareContent.Valid) {
            return when (resolved) {
                ShareContent.TooLong -> Microcopy.toastTooLong(SHARE_MAX_CONTENT_LENGTH)
                ShareContent.FileOnly -> Microcopy.TOAST_FILE_NOT_SUPPORTED
                else -> Microcopy.TOAST_NOTHING_TO_APPEND
            }
        }

        val fileRepo = FileRepository(this)
        val config = fileRepo.storageConfig()
        // TD-021：SAF 授权失效的两个信号——写失败 / 自动回退默认（后者须明示，防"数据分家"困惑）
        var safWriteFailed = false
        var fellBackToDefault = false
        var priorDuplicates = 0
        val success = try {
            // Check if SAF mode is still valid
            val safValid = config.useSaf && fileRepo.isFileUriValid()
            // 批次二 S7（D9）：两条分支合流到唯一取用点——失效分支清配置后按明确指向默认文件的
            // 快照建句柄（不再直接实例化实现类），并消除「刚清配置就与主界面切换并发、写入目标漂移」
            // 的竞态；回退后的句柄与主界面同源、自带写后通知（mtime 由 onWritten 自动触碰）。
            val markdownFile = if (safValid) {
                openCurrentDocument(this, fileRepo, config)
            } else {
                if (config.useSaf) {
                    Log.w(TAG, "SAF URI invalid, falling back to default file")
                    fileRepo.clearFileUri()
                    fellBackToDefault = true
                }
                openCurrentDocument(this, fileRepo, StorageConfig(useSaf = false, uri = null, defaultFile = config.defaultFile))
            }
            if (!markdownFile.exists()) {
                markdownFile.initHeader()
            }
            val appended = markdownFile.append(resolved.text)
            if (!appended && safValid) safWriteFailed = true
            if (appended) {
                // 重复内容计数（追加后读，减去刚写入的 1 条）；读不到就不出重复旁注
                val after = markdownFile.readAllWithStatus()
                priorDuplicates = if (after.failed) 0 else
                    EntryParser.parse(after.content).count { it.content == resolved.text } - 1
            }
            appended
        } catch (e: Exception) {
            Log.e(TAG, "Failed to append content", e)
            false
        }

        return when {
            !success -> if (safWriteFailed) Microcopy.TOAST_APPEND_FAILED_SAF_REVOKED else Microcopy.TOAST_APPEND_FAILED
            fellBackToDefault -> Microcopy.TOAST_APPENDED_TO_DEFAULT // TD-021：明示回退，不让数据"无声分家"
            priorDuplicates > 0 -> Microcopy.toastReceivedWithDuplicates(priorDuplicates)
            else -> Microcopy.TOAST_RECEIVED
        }
    }

    /**
     * 读 Intent 并判定有没有可追加的正文。读 Intent 一律兜异常（TD-079）：`EXTRA_TEXT` 里放了
     * 反序列化不了的对象时，异常不得逃出协程让进程崩溃——按「没有可追加的内容」处置。
     */
    private fun readShareContent(intent: Intent?): ShareContent = try {
        val text = intent?.getStringExtra(Intent.EXTRA_TEXT)
        // 正文可读时不碰 EXTRA_STREAM（它可能带着读不了的对象）：以正文为准（specs 109）
        val hasStream = text.isNullOrBlank() && intent?.extras?.containsKey(Intent.EXTRA_STREAM) == true
        resolveShareContent(intent?.action, text, hasStream)
    } catch (e: Exception) {
        Log.w(TAG, "Malformed share intent", e)
        ShareContent.Invalid
    }
}

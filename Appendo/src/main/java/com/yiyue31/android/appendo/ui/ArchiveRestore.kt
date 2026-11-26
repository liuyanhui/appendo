package com.yiyue31.android.appendo.ui

import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import com.yiyue31.android.appendo.data.FileRepository
import com.yiyue31.android.appendo.data.openCurrentDocument
import com.yiyue31.android.appendo.util.EntryParser
import com.yiyue31.android.appendo.util.MarkdownFileOperations
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

/** 恢复（归档／主题 → 当前文档）的结果。 */
internal sealed interface RestoreResult {
    /** 已追加 [added] 条；[skipped] 条当前文档里已有。 */
    data class Appended(val added: Int, val skipped: Int) : RestoreResult

    /** 源里没有条目。 */
    object SourceEmpty : RestoreResult

    /** 一条也没追加：源读不了、当前文档读不了或写失败。可原样重试。 */
    object Failed : RestoreResult
}

/**
 * 把 [source] 里的条目追加到 [target]（架构评审批次一，TD-059／TD-067①）。
 *
 * 去重与写入都由 [MarkdownFileOperations.appendMissingEntries] 在同一次持锁内完成：一次读、按 key 去重、
 * 一次写——要么全部追加成功，要么一条不追加，没有「追加到一半」。此前在 onClick 里逐条 `appendEntry`
 * （每条一整文件读改写）并丢弃返回值，写失败也按计划条数报「已追加 N 条」。
 *
 * 不碰 UI，调用方负责放到 IO 线程。
 */
internal fun restoreFromFile(source: File, target: MarkdownFileOperations): RestoreResult {
    val archiveEntries = try {
        EntryParser.parse(source.readText())
    } catch (e: Exception) {
        return RestoreResult.Failed
    }
    if (archiveEntries.isEmpty()) return RestoreResult.SourceEmpty
    return try {
        target.appendMissingEntries(archiveEntries)
            ?.let { RestoreResult.Appended(it.added, it.skipped) }
            ?: RestoreResult.Failed
    } catch (e: Exception) {
        RestoreResult.Failed
    }
}

/** 恢复结果 → toast（specs 43：跳过数为 0 时不显示跳过后缀）。 */
internal fun restoreToast(result: RestoreResult): String? = when (result) {
    is RestoreResult.Appended ->
        if (result.skipped == 0) Microcopy.toastAppendedCount(result.added)
        else Microcopy.toastAppendedCountSkipped(result.added, result.skipped)
    RestoreResult.SourceEmpty -> Microcopy.TOAST_RESTORE_SOURCE_EMPTY
    RestoreResult.Failed -> Microcopy.TOAST_APPEND_FAILED
}

/**
 * 归档 / 主题恢复共用件（topic-move 设计 §8.4，T-07）：确认对话框＋批量追加，归档与主题两路消费。
 *
 * 1. 源经参数注入：[file] / [sourceName]（归档＝文件名含 .md，迁移前渲染原样；主题＝displayName 不含 .md）
 *    ＋正文名词 [sourceLabel]（「归档」/「主题」，归档路径渲染与迁移前逐字节一致）；
 * 2. [restoreNote]：主题路径正文末追加注明行（86 修订——[Microcopy.TOPIC_RESTORE_NOTE]）；归档传 null；
 * 3. 对话框状态清理与恢复后重载（§8.3「恢复/删除操作后重载」）经 [onDismiss] / [onConfirmed] 回调
 *    交调用方（[onConfirmed]：恢复结束后必触发，成败皆然）。
 *
 * 恢复在 [Dispatchers.IO] 执行（此前整段文件读写跑在 onClick 主线程）；执行期间按钮禁用、不可关闭。
 * 日志 tag 沿用迁移前 "ArchiveListScreen"。
 */
@Composable
internal fun RestoreConfirmDialog(
    /** 待恢复源文件（归档 / 主题文档同构：FILE_HEADER＋条目模板） */
    file: File,
    /** 正文名词：「归档」/「主题」 */
    sourceLabel: String,
    /** 正文展示名：归档＝文件名（含 .md，迁移前原样）；主题＝displayName（不含 .md） */
    sourceName: String,
    /** 恢复确认正文中的条数（滑动手势触发时点的源计数快照，迁移前同） */
    entryCount: Int,
    fileRepository: FileRepository,
    /** 主题路径注明行（追加在正文末）；归档传 null */
    restoreNote: String? = null,
    /** 取消 / 点外关闭：调用方清恢复对话框状态 */
    onDismiss: () -> Unit,
    /** 恢复执行完成（成败均触发，迁移前 onClick 尾部无条件清理同语义）：调用方清状态＋重载列表 */
    onConfirmed: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var restoring by remember { mutableStateOf(false) }
    AlertDialog(
        onDismissRequest = { if (!restoring) onDismiss() },
        title = {
            Text(
                Microcopy.DLG_RESTORE_TITLE,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.primary
            )
        },
        text = {
            val body =
                Microcopy.dlgRestoreBody(sourceLabel, sourceName, entryCount) +
                restoreNote?.let { "\n$it" }.orEmpty()
            Text(body)
        },
        confirmButton = {
            TextButton(
                enabled = !restoring,
                onClick = {
                    restoring = true
                    scope.launch {
                        val result = withContext(Dispatchers.IO) {
                            runCatching { restoreFromFile(file, openCurrentDocument(context, fileRepository)) }
                                .getOrDefault(RestoreResult.Failed)
                        }
                        if (result is RestoreResult.Appended && result.added > 0) {
                            fileRepository.setFileLastModified(System.currentTimeMillis())
                        }
                        restoreToast(result)?.let { showToast(context, it) }
                        onConfirmed()
                    }
                }
            ) {
                Text(Microcopy.BTN_APPEND, color = MaterialTheme.colorScheme.primary)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text(Microcopy.BTN_CANCEL)
            }
        }
    )
}

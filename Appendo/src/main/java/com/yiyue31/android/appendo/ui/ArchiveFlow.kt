package com.yiyue31.android.appendo.ui

import android.content.Context
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.yiyue31.android.appendo.util.ArchiveTransaction
import com.yiyue31.android.appendo.util.ArchiveTxResult
import com.yiyue31.android.appendo.util.MarkdownFileOperations
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

/**
 * 归档共享编排（己批次 WB-1 自 MainScreen 抽取，设计 §3）：ArchiveOutcome/Path/Action/
 * 决策映射＋参数化 [runArchive]（归档事务本体见 util.ArchiveTransaction）＋词族 [ArchiveWordbook]＋二选一框
 * [ArchiveChoiceDialog]。MainScreen 与工作区两消费方（102(g)/106）。
 */

/** 归档执行结果（修订二 93 ④：写盘段逐字节等价，仅返回值与 toast 通道变更）。 */
sealed interface ArchiveOutcome {
    data class Archived(val file: File) : ArchiveOutcome
    object NothingToArchive : ArchiveOutcome
    object Failed : ArchiveOutcome
}

/** 归档清空二选一路径（修订二 93 方案 X）。 */
enum class ArchivePath { ARCHIVE_AND_CLEAR, ARCHIVE_ONLY }

/** 二选一决策映射产物（§17.1 M1）。 */
data class ArchiveAction(
    val toast: String?,
    val shouldClear: Boolean,
)

/**
 * 归档词族（WB-1：单 lambda 表达不了四分支矩阵——成功两态按目的地分文案；
 * Failed/NothingToArchive 复用既有常量）。主界面传归档文件名；主题侧传主题名。
 */
data class ArchiveWordbook(
    val archivedAndCleared: (String) -> String,
    val archivedOnly: (String) -> String,
)

internal fun mainArchiveWordbook(): ArchiveWordbook = ArchiveWordbook(
    archivedAndCleared = { Microcopy.toastArchivedAndCleared(it) },
    archivedOnly = { Microcopy.toastArchivedTo(it) },
)

internal fun topicArchiveWordbook(topic: String): ArchiveWordbook = ArchiveWordbook(
    archivedAndCleared = { Microcopy.toastTopicArchivedAndCleared(topic) },
    archivedOnly = { Microcopy.toastTopicArchived(topic) },
)

/**
 * 归档二选一决策映射（§17.1 M1，纯函数 JVM 可测；WB-1 增 wordbook 参数缺省主界面）。
 */
internal fun archiveActionFor(
    outcome: ArchiveOutcome,
    path: ArchivePath,
    archiveName: String,
    wordbook: ArchiveWordbook = mainArchiveWordbook()
): ArchiveAction = when (outcome) {
    is ArchiveOutcome.Archived -> when (path) {
        ArchivePath.ARCHIVE_AND_CLEAR -> ArchiveAction(wordbook.archivedAndCleared(archiveName), true)
        ArchivePath.ARCHIVE_ONLY -> ArchiveAction(wordbook.archivedOnly(archiveName), false)
    }
    ArchiveOutcome.Failed -> when (path) {
        ArchivePath.ARCHIVE_AND_CLEAR -> ArchiveAction(Microcopy.TOAST_ARCHIVE_FAILED_CLEAR_KEPT, false)
        ArchivePath.ARCHIVE_ONLY -> ArchiveAction(Microcopy.TOAST_ARCHIVE_FAILED, false)
    }
    ArchiveOutcome.NothingToArchive -> ArchiveAction(Microcopy.TOAST_NOTHING_TO_ARCHIVE, false)
}

internal fun clearFailedAction(): ArchiveAction =
    ArchiveAction(Microcopy.TOAST_CLEAR_FAILED_ARCHIVED, shouldClear = false)

/**
 * 主题侧二选一框里某一路的说明（纯函数，JVM 可测）：两路各一句、紧贴各自的按钮——哪一句配哪一个按钮
 * 只在这里定，红钮「归档并清空」不会配上「条目保留」那句（specs 102(g)、103；工作区补全设计 §5.2／§7）。
 */
internal fun topicArchiveBody(path: ArchivePath, n: Int, topic: String): String = when (path) {
    ArchivePath.ARCHIVE_AND_CLEAR -> Microcopy.dlgTopicArchiveClearBody(n, topic)
    ArchivePath.ARCHIVE_ONLY -> Microcopy.dlgTopicArchiveOnlyBody(n, topic)
}

/**
 * 参数化归档编排（WB-1，设计 §3）：归档、清空、toast 全在共享编排 [ArchiveTransaction] 与 [archiveActionFor]；
 * [onCompleted] 仅宿主善后（主界面＝刷新；工作区＝reloadKey++，不触碰 fileRepository 三态与主文件 mtime 键）。
 * [getTarget] 返 null＝同秒后缀满→放弃本次归档，不覆盖既有归档件。
 *
 * 读源、写归档件、清空在同一次持锁内完成（TD-067②）；源读失败反馈「读取失败」，不报「暂无内容」（TD-075）。
 */
internal fun runArchive(
    context: Context,
    scope: CoroutineScope,
    sourceMd: MarkdownFileOperations,
    getTarget: () -> File?,
    wordbook: ArchiveWordbook,
    path: ArchivePath,
    onCompleted: (shouldClear: Boolean, outcome: ArchiveOutcome) -> Unit
) {
    scope.launch {
        val (target, result) = withContext(Dispatchers.IO) {
            val file = getTarget()
            file to ArchiveTransaction.run(context, sourceMd, file, clearSource = path == ArchivePath.ARCHIVE_AND_CLEAR)
        }
        when (result) {
            ArchiveTxResult.SourceReadFailed -> {
                showToast(context, Microcopy.TOAST_READ_FAILED)
                onCompleted(false, ArchiveOutcome.Failed)
            }
            ArchiveTxResult.ClearFailed -> {
                showToast(context, clearFailedAction().toast!!)
                onCompleted(false, ArchiveOutcome.Archived(target!!))
            }
            else -> {
                val outcome = when (result) {
                    is ArchiveTxResult.Archived -> ArchiveOutcome.Archived(result.file)
                    ArchiveTxResult.NothingToArchive -> ArchiveOutcome.NothingToArchive
                    else -> ArchiveOutcome.Failed
                }
                val archiveName = (outcome as? ArchiveOutcome.Archived)?.file?.name ?: ""
                val action = archiveActionFor(outcome, path, archiveName, wordbook)
                action.toast?.let { showToast(context, it) }
                onCompleted(action.shouldClear && outcome is ArchiveOutcome.Archived, outcome)
            }
        }
    }
}

/**
 * 归档二选一共享对话框（WB-1 自 MainScreen 内联抽取——防第三份复制）。
 * [topicName] 为 null＝主界面：一句正文＋两钮，破坏性警示在红钮（topic-move 设计 §15.3 C6）。
 * 非 null＝主题侧：两路各带一句说明、紧贴各自的按钮——正文一层明示作用域与清空后果，不叠第二层确认
 * （specs 102(g)、103；工作区补全设计 §5.2／§7，字面经 [topicArchiveBody]）。此前主题侧两路共用
 * 「将备份主题「X」的 N 条。」，「归档并清空」那一路看不出会清空（TD-096）。
 */
@Composable
internal fun ArchiveChoiceDialog(
    entryCount: Int,
    onArchiveAndClear: () -> Unit,
    onArchiveOnly: () -> Unit,
    onDismiss: () -> Unit,
    topicName: String? = null
) {
    val archiveAndClearFocus = remember { FocusRequester() }
    // requestFocusSafe＝N-4 恢复开态防崩（重建帧竞态）；93：默认焦点落「归档并清空」
    LaunchedEffect(Unit) { archiveAndClearFocus.requestFocusSafe() }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(Microcopy.DLG_ARCHIVE_TITLE, fontWeight = FontWeight.SemiBold) },
        text = {
            Column {
                Text(
                    if (topicName != null) {
                        topicArchiveBody(ArchivePath.ARCHIVE_AND_CLEAR, entryCount, topicName)
                    } else {
                        Microcopy.dlgArchiveBody(entryCount)
                    }
                )
                // 主题侧说明紧贴自己的按钮（8dp）；主界面正文与首钮间距不变（16dp）
                Spacer(modifier = Modifier.height(if (topicName != null) 8.dp else 16.dp))
                Button(
                    onClick = onArchiveAndClear,
                    modifier = Modifier
                        .fillMaxWidth()
                        .focusRequester(archiveAndClearFocus),
                    shape = RoundedCornerShape(16.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.error,
                        contentColor = MaterialTheme.colorScheme.onError
                    )
                ) {
                    Text(Microcopy.BTN_ARCHIVE_AND_CLEAR)
                }
                if (topicName != null) {
                    // 与上一组拉开距离（16dp）；这句归下面的按钮
                    Spacer(modifier = Modifier.height(16.dp))
                    Text(topicArchiveBody(ArchivePath.ARCHIVE_ONLY, entryCount, topicName))
                }
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedButton(
                    onClick = onArchiveOnly,
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(16.dp),
                    border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.5f)),
                    colors = ButtonDefaults.outlinedButtonColors(
                        contentColor = MaterialTheme.colorScheme.primary
                    )
                ) {
                    Text(Microcopy.BTN_ARCHIVE_ONLY)
                }
            }
        },
        confirmButton = {},
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("取消") }
        }
    )
}

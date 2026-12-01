package com.yiyue31.android.appendo.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.yiyue31.android.appendo.data.ArchiveRepository
import com.yiyue31.android.appendo.data.TopicDocument
import java.util.Date

/**
 * 「移入主题」流程对话框组（topic-move 设计 §8.1/§7.4，T-06）：
 * - [MoveFlowStep] ＋ MainScreen 侧状态机驱动：对话框 1 目标选择 → 2 新建命名 ⇄ 2b 同名指路
 *   → 3 确认（含执行中/失败重试态）；取消路径逐对话框定义（见各组件 KDoc）；
 * - [EntryPreviewDialog]：多选态长按预览（82 修订 b，§7.4）。
 * - 提醒联动已随自建提醒退役整体移除（95(e)，specs 16.C）：确认框不再有提醒相关的行。
 *
 * 颜色全部经 MaterialTheme.colorScheme（P6/P7/P8）：确认/创建/移入该主题按钮＝primary、
 * 辅助小字＝onSurfaceVariant、零写死色；用户可见字面全部经 [Microcopy]（§9 定稿）。
 */

/**
 * 「移入主题」对话框栈步骤（§8.1 流程图的代码化）：
 * SELECT_TARGET（对话框 1）→ NEW_TOPIC（对话框 2）⇄ SAME_NAME（对话框 2b）→ CONFIRM（对话框 3）；
 * null＝流程未开启。取消路径：3 与 1 关全部（保持多选态与选中集）；2 回 1；2b 回 2（输入保留）。
 */
internal enum class MoveFlowStep { SELECT_TARGET, NEW_TOPIC, SAME_NAME, CONFIRM }

/**
 * 对话框 1 目标选择（§8.1）：主题列表 createdAt 倒序（[TopicRepository.listTopics] 序），
 * 名称主文字＋「N 条 · 创建时间」弱化小字（P3/P8，onSurfaceVariant——时间格式与归档列表
 * [ArchiveRepository.formatTimestamp] 同源）；末项「新建主题…」（primary，P6 组件级用途）。
 * 点击已有主题 → [onSelect]（目标＝该主题，进对话框 3）；末项 → [onNewTopic]（进对话框 2）；
 * 点外/返回 → [onDismiss]（关全部，保持多选态与选中集）。
 *
 * [excludeName]（戊批次 T-26，§21.2）：排除集合＝当前主题（转移场景传——SameDocument 为
 * 事务层第二道防线，此处列表排除为第一道）；大小写不敏感（与同名检测同口径）。缺省
 * null＝不排除（MainScreen 移入场景零改动）。
 */
@Composable
internal fun TopicSelectDialog(
    topics: List<TopicDocument>,
    onSelect: (TopicDocument) -> Unit,
    onNewTopic: () -> Unit,
    onDismiss: () -> Unit,
    excludeName: String? = null
) {
    val context = LocalContext.current
    val archiveRepository = remember { ArchiveRepository(context) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(Microcopy.DLG_MOVE_TITLE, fontWeight = FontWeight.SemiBold) },
        text = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 360.dp)
                    .verticalScroll(rememberScrollState())
            ) {
                topics
                    .filterNot { excludeName != null && it.displayName.equals(excludeName, ignoreCase = true) }
                    .forEach { topic ->
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onSelect(topic) }
                            .padding(vertical = 10.dp)
                    ) {
                        Text(topic.displayName, style = MaterialTheme.typography.titleSmall)
                        Spacer(modifier = Modifier.height(4.dp))
                        Text(
                            "${topic.entryCount} 条 · ${archiveRepository.formatTimestamp(Date(topic.createdAt))}",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
                // 列表末项「新建主题…」（§8.1）：动作项 → 对话框 2
                Text(
                    Microcopy.ITEM_NEW_TOPIC,
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable { onNewTopic() }
                        .padding(vertical = 12.dp)
                )
            }
        },
        confirmButton = {}
    )
}

/**
 * 流程步恢复后的补数（TD-094）：两宿主在流程对话框栈之前调用。
 *
 * 流程步随 moveFlow 保存，目标选择步要用的主题列表、同名指路步要用的同名对象却不保存（td-051 设计 §3.2
 * 「不保存：moveTopics／topics／sameNameExisting（重载/重推导）」）——Activity 重建或进程死亡后恢复到这两步，
 * 此前目标选择框里只剩「新建主题…」、同名指路框里的主题名是空的。这里在流程步变化时按 [MoveFlowRestore]
 * 判定：列表不在就经 [listTopics] 重载，同名指路步缺同名对象就按命名草稿重推导，经 [onData] 写回宿主；
 * 重推导不出（主题已不在）则经 [onStep] 回命名步（草稿保留）。正常打开（宿主已先取好列表）与其余
 * 步骤不做任何事。同名对象补上之前 [SameNameDialog] 不弹（它自己认这个前提）。
 *
 * 「列表不在」按空列表判定——分不清「还没加载」与「没有主题」：后者在正常打开目标选择框时会多读一次
 * 空目录（读回的仍为空，不写回宿主），无界面影响，评审后记为已知取舍。
 *
 * @param step 当前流程步（null＝未开启）
 * @param topics 宿主持有的主题列表快照
 * @param sameNameExisting 宿主持有的同名指路对象
 * @param listTopics 取主题列表（宿主负责放到 IO 线程）
 * @param onData 写回重载后的列表与重推导出的同名对象（只在实际补了数时调用）
 * @param onStep 补数后流程步要变时调用（同名指路步回命名步）
 */
@Composable
internal fun MoveFlowRestoreEffect(
    step: MoveFlowStep?,
    newTopicInput: String,
    topics: List<TopicDocument>,
    sameNameExisting: TopicDocument?,
    listTopics: suspend () -> List<TopicDocument>,
    onData: (topics: List<TopicDocument>, sameNameExisting: TopicDocument?) -> Unit,
    onStep: (MoveFlowStep) -> Unit
) {
    LaunchedEffect(step) {
        if (step == null || !MoveFlowRestore.needsTopics(step)) return@LaunchedEffect
        val loaded = if (topics.isEmpty()) listTopics() else topics
        val settled = MoveFlowRestore.settle(step, newTopicInput, loaded, sameNameExisting)
        if (loaded !== topics || settled.sameName !== sameNameExisting) onData(loaded, settled.sameName)
        settled.step?.let { if (it != step) onStep(it) }
    }
}

/**
 * 对话框 2 新建命名（§8.1）：OutlinedTextField 自动聚焦弹键盘（沿 MainScreen 手动输入对话框惯例）。
 * 确认「创建」→ [onCreate]（校验链与创建一体经 TopicRepository.createEmptyTopic，原子无间隙；
 * 各校验失败分支→toast 且对话框保持，同名→对话框 2b，创建失败→中止流程，§8.1）。
 * 「取消」/点外 → [onDismiss]（回对话框 1）。输入状态由调用方持有——对话框 2b「取消」
 * 返回本对话框时输入保留（§8.1）。
 */
@Composable
internal fun NewTopicNameDialog(
    name: String,
    onNameChange: (String) -> Unit,
    onCreate: () -> Unit,
    onDismiss: () -> Unit
) {
    val focusRequester = remember { FocusRequester() }
    val keyboardController = LocalSoftwareKeyboardController.current

    LaunchedEffect(Unit) {
        // 打开即聚焦输入框并弹键盘（沿手动输入对话框先例）；requestFocusSafe＝N-4 恢复开态防崩
        focusRequester.requestFocusSafe()
        keyboardController?.show()
    }

    AlertDialog(
        onDismissRequest = {
            keyboardController?.hide()
            onDismiss()
        },
        title = { Text(Microcopy.DLG_NEW_TOPIC_TITLE, fontWeight = FontWeight.SemiBold) },
        text = {
            OutlinedTextField(
                value = name,
                onValueChange = onNameChange,
                modifier = Modifier
                    .fillMaxWidth()
                    .focusRequester(focusRequester),
                singleLine = true,
                placeholder = { Text(Microcopy.PLACEHOLDER_TOPIC_NAME) }
            )
        },
        confirmButton = {
            TextButton(onClick = onCreate) {
                Text(Microcopy.BTN_CREATE_TOPIC, color = MaterialTheme.colorScheme.primary)
            }
        },
        dismissButton = {
            TextButton(onClick = {
                keyboardController?.hide()
                onDismiss()
            }) {
                Text("取消")
            }
        }
    )
}

/**
 * 对话框 2b 同名指路（§8.1，83 修订 c）：「移入该主题」→ [onMoveToExisting]（目标切该已有主题，
 * 进对话框 3）；「取消」/点外 → [onDismiss]（回对话框 2，输入保留——输入状态在调用方未动）。
 *
 * [existing] 为 null 时不弹（TD-094）：流程步恢复到这一步时同名对象要先经 [MoveFlowRestoreEffect]
 * 重推导补上，补上之前没有名字可显示、也没有目标可移——不留一个空名字的框。
 */
@Composable
internal fun SameNameDialog(
    existing: TopicDocument?,
    onMoveToExisting: (TopicDocument) -> Unit,
    onDismiss: () -> Unit
) {
    if (existing == null) return
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(Microcopy.DLG_SAME_NAME_TITLE, fontWeight = FontWeight.SemiBold) },
        text = { Text(Microcopy.dlgSameNameBody(existing.displayName)) },
        confirmButton = {
            TextButton(onClick = { onMoveToExisting(existing) }) {
                Text(Microcopy.BTN_MOVE_TO_EXISTING, color = MaterialTheme.colorScheme.primary)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("取消") }
        }
    )
}

/**
 * 对话框 3 确认（§8.1，84(d)）：正文＝去向一句（后果与去向并一句，specs 92 修订注；按动词分场景，
 * 见下）；辅助小字 onSurfaceVariant（P8）。
 * 确认按钮三态：[executing]＝禁用＋「移入中…」（89(p) 可感知进行反馈）；[failed]＝「重试」
 * （对话框保持、保持勾选与目标，一键重试幂等收敛，84(b)）；其余＝「移入」（primary）。
 * 执行中「取消」与点外关闭一并禁用（事务在途，防中途关框竞态）。
 * 「取消」→ [onDismiss]（关全部对话框，**保持多选态与选中集**，§8.1）。
 *
 * 移出/转移变体（戊批次 T-26，§21.2 去向句分场景）：[bodyText] 覆盖缺省正文（移出＝
 * `dlgMoveOutConfirmBody`、转移＝`dlgTransferConfirmBody`）；[titleText]/[confirmLabel]
 * 覆盖标题与确认钮字面（移出场景＝「移出到主列表」；转移维持「移入主题」/「移入」——
 * 动词族归属正确 §24.2）。缺省三参＝移入现句，MainScreen 零改动。
 */
@Composable
internal fun MoveConfirmDialog(
    count: Int,
    topicName: String,
    executing: Boolean,
    failed: Boolean,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
    bodyText: String? = null,
    titleText: String = Microcopy.DLG_MOVE_TITLE,
    confirmLabel: String = Microcopy.BTN_MOVE_IN
) {
    AlertDialog(
        onDismissRequest = { if (!executing) onDismiss() },
        title = { Text(titleText, fontWeight = FontWeight.SemiBold) },
        text = {
            Column {
                Text(bodyText ?: Microcopy.dlgMoveConfirmBody(count, topicName))
            }
        },
        confirmButton = {
            TextButton(onClick = onConfirm, enabled = !executing) {
                Text(
                    when {
                        executing -> Microcopy.BTN_MOVING
                        failed -> Microcopy.BTN_RETRY
                        else -> confirmLabel
                    },
                    color = MaterialTheme.colorScheme.primary
                )
            }
        },
        dismissButton = {
            TextButton(
                onClick = { if (!executing) onDismiss() },
                enabled = !executing
            ) {
                Text("取消")
            }
        }
    )
}

/**
 * 多选态长按预览对话框（§7.4，82 修订 b）：复刻编辑对话框同构布局（标题＋正文滚动＋底部双按钮，
 * 不共享实现只对齐视觉结构）。标题＝条目时间戳（§9.2），按小字弱化（onSurfaceVariant——
 * 时间戳是元数据、内容才是主层级，P3/P8）；全文 verticalScroll；「复制」（primary）复制该条内容
 * ——[LinkEntry.content] 为 parse 产物语义（ZWSP 已剥离），出口天然干净（89(h) 零宽判据），
 * 复制后对话框保持、toast 复用 [Microcopy.TOAST_COPIED]（需求 79 句式）；「关闭」关闭。
 */
@Composable
internal fun EntryPreviewDialog(entry: LinkEntry, onDismiss: () -> Unit) {
    val context = LocalContext.current
    AlertDialog(
        onDismissRequest = onDismiss,
        title = {
            Text(
                entry.timestampDisplay,
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        },
        text = {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .verticalScroll(rememberScrollState())
            ) {
                Text(entry.content, style = MaterialTheme.typography.bodyMedium)
            }
        },
        confirmButton = {
            TextButton(
                onClick = {
                    // 与浏览态长按复制同款：复制 parse 产物内容（无 ZWSP），对话框保持
                    val clipboard =
                        context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    clipboard.setPrimaryClip(ClipData.newPlainText("entry", entry.content))
                    showToast(context, Microcopy.TOAST_COPIED)
                }
            ) {
                Text("复制", color = MaterialTheme.colorScheme.primary)
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("关闭") }
        }
    )
}

/**
 * 主题改名对话框（WB-4，104）：NewTopicNameDialog 预填变体——标题「重命名主题」＋
 * 当前名称语境行；输入由宿主持有（预填当前名）；「重命名」→ [onRename]；取消/点外→ [onDismiss]。
 * 校验链＋原名无操作语义归宿主（TopicRepository.renameTopic）。
 */
@Composable
internal fun RenameTopicDialog(
    currentName: String,
    name: String,
    onNameChange: (String) -> Unit,
    onRename: () -> Unit,
    onDismiss: () -> Unit
) {
    val focusRequester = remember { FocusRequester() }
    val keyboardController = LocalSoftwareKeyboardController.current
    LaunchedEffect(Unit) {
        focusRequester.requestFocusSafe() // N-4 恢复开态防崩（重建帧竞态）
        keyboardController?.show()
    }
    AlertDialog(
        onDismissRequest = {
            keyboardController?.hide()
            onDismiss()
        },
        title = { Text(Microcopy.DLG_TOPIC_RENAME_TITLE, fontWeight = FontWeight.SemiBold) },
        text = {
            Column {
                Text(
                    Microcopy.dlgTopicRenameBody(currentName),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(modifier = Modifier.height(8.dp))
                OutlinedTextField(
                    value = name,
                    onValueChange = onNameChange,
                    modifier = Modifier
                        .fillMaxWidth()
                        .focusRequester(focusRequester),
                    singleLine = true,
                    placeholder = { Text(Microcopy.PLACEHOLDER_TOPIC_NAME) }
                )
            }
        },
        confirmButton = {
            TextButton(onClick = onRename) {
                Text(Microcopy.SWIPE_LABEL_RENAME, color = MaterialTheme.colorScheme.primary)
            }
        },
        dismissButton = {
            TextButton(onClick = {
                keyboardController?.hide()
                onDismiss()
            }) { Text("取消") }
        }
    )
}

package com.yiyue31.android.appendo.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.AddCircle
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import com.yiyue31.android.appendo.BuildConfig
import com.yiyue31.android.appendo.data.FileRepository
import com.yiyue31.android.appendo.data.StorageConfig
import com.yiyue31.android.appendo.data.TopicCreateResult
import com.yiyue31.android.appendo.data.TopicDocument
import com.yiyue31.android.appendo.data.TopicRepository
import com.yiyue31.android.appendo.data.openCurrentDocument
import com.yiyue31.android.appendo.data.storageConfig
import com.yiyue31.android.appendo.ui.theme.AppendoDarkScheme
import com.yiyue31.android.appendo.ui.theme.AppendoLightScheme
import com.yiyue31.android.appendo.ui.theme.ThemeMode
import com.yiyue31.android.appendo.util.CalendarEntryMapper
import com.yiyue31.android.appendo.util.CalendarLauncher
import com.yiyue31.android.appendo.util.EntryKey
import com.yiyue31.android.appendo.util.EntryParser
import com.yiyue31.android.appendo.util.FileBasedMarkdownFile
import com.yiyue31.android.appendo.util.FileOperationLock
import com.yiyue31.android.appendo.util.MarkdownFileOperations
import com.yiyue31.android.appendo.util.MoveResult
import com.yiyue31.android.appendo.util.RefreshGuard
import com.yiyue31.android.appendo.util.TopicMoveTransaction
import com.yiyue31.android.appendo.util.takeRecoveryNotice
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.isActive
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// Constants for magic numbers
// 振动时长常量与 performVibration 已随 SwipeCard 骨架共享下沉（T-13，A-4/E-3），本文件直接引用
private const val FILE_CHANGE_POLL_INTERVAL_MS = 2000L

// parseMarkdownEntries 委托给 EntryParser 的薄包装（v1.1 收敛；主界面与归档详情页在用）。
fun parseMarkdownEntries(content: String): List<LinkEntry> =
    EntryParser.parse(content).map { LinkEntry.from(it) }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainScreen(
    fileRepository: FileRepository,
    onNavigateToArchiveList: () -> Unit = {},
    onNavigateToTopics: () -> Unit = {},
    currentThemeMode: ThemeMode = ThemeMode.SYSTEM,
    onThemeChange: (ThemeMode) -> Unit = {}
) {
    val context = LocalContext.current
    val coroutineScope = rememberCoroutineScope()
    val keyboardController = LocalSoftwareKeyboardController.current

    // 存储模式与文件 URI 不缓存在界面里：持久化配置是唯一真相，每次操作数据文件时重读
    // （见 getCurrentMarkdownFile）。此前缓存在三个 remember 里，分享接收路径回退默认后界面仍拿着旧 URI，
    // 读失败后弹出误导性的失效对话框（specs 108 技术前提、TD-072）。
    var entryCount by remember { mutableIntStateOf(0) }
    var entries by remember { mutableStateOf(emptyList<LinkEntry>()) }
    var showArchiveDialog by rememberSaveable { mutableStateOf(false) } // N-4：用户工作流对话框过重建
    var showInputDialog by rememberSaveable { mutableStateOf(false) }   // N-4：同上
    var showAboutDialog by remember { mutableStateOf(false) }
    var inputContent by rememberSaveable { mutableStateOf("") } // N-4/TD-051：输入草稿过重建（禁挂键/inputs——106 修订⑤红线）
    var lastModified by remember { mutableStateOf(fileRepository.getFileLastModified()) }
    var showMenu by remember { mutableStateOf(false) }
    var showThemePicker by remember { mutableStateOf(false) }
    var showSetupGuideDialog by remember { mutableStateOf(false) }
    var showStorageChooser by rememberSaveable { mutableStateOf(false) } // 菜单「自定义目录」二选一：打开已有文件／新建文件

    /**
     * 数据文件失效态（specs 108、TD-060）：读不到数据文件——自定义目录的访问授权失效或文件被移走、删除，
     * 或默认模式下建不出／读不了文件。此态下内容区显示一句说明与出口，不显示列表，也不显示
     * 「已收集 0 条」「暂无收集内容」这类假空态。过重建保全。
     */
    var accessFailed by rememberSaveable { mutableStateOf(false) }

    /**
     * 「数据文件访问已失效」引导对话框（TD-021）：自定义目录首次被判定读不到时弹出；过重建保全开态，
     * 冷启动后重新判定、失效即重弹（specs 108(c)(iv)）。
     */
    var showSafInvalidDialog by rememberSaveable { mutableStateOf(false) }
    var showDetailDialog by rememberSaveable { mutableStateOf(false) } // N-4：编辑框过重建
    var selectedEntry by rememberSaveable(stateSaver = LinkEntrySaver) { mutableStateOf<LinkEntry?>(null) } // N-4
    var editContent by rememberSaveable { mutableStateOf("") } // N-4：编辑草稿过重建
    /** 编辑草稿归属条目（关窗不丢字：同条目重开沿用草稿、换条目重置为原文；保存成功两者皆清）。按 key 归属（specs 110） */
    var lastEditedKey by rememberSaveable(stateSaver = NullableEntryKeySaver) { mutableStateOf<EntryKey?>(null) } // N-4：草稿归属标记过重建

    // 「移入主题」多选态（topic-move 设计 §7.2）：选中集按 EntryKey 维护（§7.3，与复合 key 解耦）
    var selectionMode by rememberSaveable { mutableStateOf(false) } // N-4：多选态过重建
    var selectedKeys by rememberSaveable(stateSaver = EntryKeySetSaver) { mutableStateOf(emptySet<EntryKey>()) } // N-4：选中集（容量守卫截断）

    /** 退出多选并清空选中集（§7.2：关闭 × / 系统返回 / SAF 失效回退共用） */
    fun exitSelectionMode() {
        selectionMode = false
        selectedKeys = emptySet()
    }

    // —— 「移入主题」流程（WA-1 迁 MoveFlowHolder：三动词单一状态机，工作区同款）——
    // 宿主自持：目标列表快照/同名指路对象/长按预览条目（Holder 持流程态与命名草稿）
    // N-4：移入流程过重建（save＝保存时点 snapshot 现值；restore＝restored 工厂——executing 暂记
    // failed＋restoredFromExecuting 标记，重载后经 MoveRestoreDecision 重推导真实结局）
    val moveFlow = rememberSaveable(saver = MoveFlowHolderSaver) { MoveFlowHolder() }
    var moveTopics by remember { mutableStateOf(emptyList<TopicDocument>()) } // 重载不保存——恢复后由 MoveFlowRestoreEffect 补（TD-094）
    var sameNameExisting by remember { mutableStateOf<TopicDocument?>(null) } // 由流程步重推导不保存（MoveFlowRestoreEffect）
    // N-4：删除确认态提升至顶层＋saveable（原嵌套列表分支 remember——重建丢失；提升后
    // refreshEntryCount 可做陈旧校验；读失败分支不参与组合＝自然不恢复＝正确行为）
    var showDeleteDialog by rememberSaveable { mutableStateOf(false) }

    /** 待删除条目：右滑所点的那一条，按 key 寻址（specs 110——同时间戳的另一条不能顶替）。 */
    var entryToDelete by rememberSaveable(stateSaver = NullableEntryKeySaver) { mutableStateOf<EntryKey?>(null) }
    // 多选态长按预览（§7.4）：持有预览条目，对话框本体＝TopicMoveDialogs.EntryPreviewDialog
    var previewEntry by rememberSaveable(stateSaver = LinkEntrySaver) { mutableStateOf<LinkEntry?>(null) } // N-4

    val topicRepository = remember { TopicRepository(context) }

    /**
     * 关闭移入流程全部对话框（§8.1「取消」路径：**保持多选态与选中集**——用户可换目标重来；
     * 本流程新建的空主题保留，可删可复用，§6.5）。Holder.close() 保留命名草稿（修订⑤）。
     */
    fun closeMoveFlow() {
        moveFlow.close()
        sameNameExisting = null
    }

    /** 打开对话框 1：主题列表 createdAt 倒序；每主题实时读文件计数，加载下放 [Dispatchers.IO]。 */
    fun openMoveFlow() {
        coroutineScope.launch {
            moveTopics = withContext(Dispatchers.IO) { topicRepository.listTopics() }
            moveFlow.start(MoveVerb.MOVE_IN, MoveFlowStep.SELECT_TARGET)
        }
    }

    val entryListState = rememberLazyListState()

    /** 当前数据文件的句柄：每次按持久化配置现取，不缓存。 */
    fun getCurrentMarkdownFile(): MarkdownFileOperations = openCurrentDocument(context, fileRepository)

    /**
     * 列表刷新的唯一读入口。顺序固定（设计 §3.8）：重读配置 → 建句柄 → 文件不存在则建文件 → 读 → 过判定。
     *
     * 判定见 [evaluateStorageAccess]：读成功即解除失效态；自定义目录读不到＝首次发现才弹框；默认模式读不到
     * 只显示失效面板。此前的启动路径是「自定义目录文件不可访问就清配置、回退默认文件」，无任何提示，
     * 换机后必现（TD-060）。
     *
     * @param fileSwitched 刚切换了数据文件（选文件／回退默认）：界面上的列表属于上一个文件，这次读到的
     *   空白内容如实呈现，不走刷新守卫的「空白跳过」——那条规则是为同一个文件的疑似异常读取设的
     */
    fun refreshEntryCount(fileSwitched: Boolean = false) {
        // 判定输入在主线程取好：此前是否已处于失效态决定这次读不到要不要弹框
        val failedBefore = accessFailed
        coroutineScope.launch {
            try {
                // 文件 I/O＋解析下放 Dispatchers.IO（2 秒轮询路径也走这里）
                val (access, newEntries, recovered) = withContext(Dispatchers.IO) {
                    val config = fileRepository.storageConfig()
                    val mdFile = openCurrentDocument(context, config)
                    if (!mdFile.exists()) {
                        // 默认模式：建文件（建不出即读失败，TD-076）；自定义目录：读不到时它不写
                        mdFile.initHeader()
                    }
                    val result = mdFile.readAllWithStatus()
                    val verdict = evaluateStorageAccess(config.useSaf, result.failed, failedBefore)
                    if (verdict !is StorageAccess.Readable) {
                        Triple(verdict, null, false)
                    } else {
                        val parsed = parseMarkdownEntries(result.content)
                        // 刷新守卫（TD-012/016，决策收敛于 RefreshGuard 纯函数）：内容空白且解析为空而上轮非空 →
                        // 跳过刷新与对账（疑似异常读取）；header-only 合法空 → 放行（防删至 0 条 UI 滞留）
                        val skipped = !fileSwitched &&
                            RefreshGuard.shouldSkipRefresh(false, result.content, parsed.size, entries.size)
                        // 回滚提示经 takeRecoveryNotice 取：回滚可能由另一次读完成（启动期与旧数据迁移并发读），
                        // 只看本次读的 recovered 会丢提示（TD-095）
                        Triple(verdict, if (skipped) null else parsed, result.takeRecoveryNotice())
                    }
                }
                when (access) {
                    is StorageAccess.Readable -> {
                        accessFailed = false
                        showSafInvalidDialog = false // 访问已恢复：在显示的失效对话框一并关闭
                    }
                    else -> {
                        accessFailed = true
                        // 源不可读：选中集与移入确认框的条数都不可信（§7.2），一并收掉
                        closeMoveFlow()
                        exitSelectionMode()
                        if (access is StorageAccess.SafUnreadable && access.showDialog) {
                            showSafInvalidDialog = true
                        }
                    }
                }
                // SAF 软恢复发生时透明提示（specs 46）；默认模式 recovered 恒 false
                if (recovered) {
                    showToast(context, Microcopy.TOAST_RECOVERED_FROM_BACKUP)
                }
                if (newEntries == null) return@launch
                entries = newEntries
                entryCount = newEntries.size
                // §7.3：刷新后保留仍存在的选中项——被删剔除、新插入默认未选（勾选按 key 查 Set，不错位）
                selectedKeys = retainedSelection(selectedKeys, newEntries)
                // N-4 陈旧校验（TD-051 §3.4）：恢复目标不存在→关框留草稿（editContent 归属 lastEditedKey 保留）。
                // 按 key 校验（specs 110）：同时间戳的另一条还在，不算「仍存在」
                val editingKey = selectedEntry?.entryKey
                if (editingKey != null && newEntries.none { it.entryKey == editingKey }) {
                    selectedEntry = null
                }
                val deletingKey = entryToDelete
                if (deletingKey != null && newEntries.none { it.entryKey == deletingKey }) {
                    entryToDelete = null
                    showDeleteDialog = false
                }
                // N-4 executing 重推导（TD-051 §3.3）：事务被重建打断后按选中集存空判定真实结局
                if (moveFlow.restoredFromExecuting) {
                    moveFlow.consumeRestoredFromExecuting()
                    when (MoveRestoreDecision.decide(true, selectedKeys.isEmpty())) {
                        MoveRestoreDecision.Action.CLOSE_FLOW -> {
                            moveFlow.close() // 事务实际已完成——静默收尾，不发假失败信号
                            exitSelectionMode()
                        }
                        MoveRestoreDecision.Action.KEEP_RETRY -> Unit // 已暂记 failed＝重试面貌（84(d) 幂等收敛）
                        MoveRestoreDecision.Action.NONE -> Unit
                    }
                }
            } catch (e: CancellationException) {
                throw e // 离开主界面时的正常取消，不是读失败
            } catch (e: Exception) {
                if (BuildConfig.DEBUG) {
                    android.util.Log.e("MainScreen", "Failed to refresh entries", e)
                }
                // 异常同样按「读不到」处置：不清成空列表（此前会清空，界面呈假空态，TD-075）
                accessFailed = true
            }
        }
    }

    /**
     * 单条删除（按 key，specs 110）：同 key 的完全重复条目一并删除；未命中（条目已被改动）按失败提示，
     * 不降级为按时间戳删掉另一条。主线程同步执行（TD-008：一次性用户操作，维持现状）。
     */
    fun deleteEntry(key: EntryKey) {
        try {
            if (getCurrentMarkdownFile().deleteEntry(key)) {
                fileRepository.setFileLastModified(System.currentTimeMillis())
                refreshEntryCount()
                showToast(context, Microcopy.TOAST_ENTRY_DELETED)
            } else {
                showToast(context, Microcopy.TOAST_ENTRY_DELETE_FAILED)
            }
        } catch (e: Exception) {
            if (BuildConfig.DEBUG) {
                android.util.Log.e("MainScreen", "Failed to delete entry", e)
            }
            showToast(context, Microcopy.TOAST_ENTRY_DELETE_FAILED)
        }
    }

    // —— 「移入主题」执行（T-06，§8.1 对话框 3 确认/重试共用入口；§6.6/§8.2 处置）——
    /**
     * 执行移入组合事务（失败重试同走本入口，move 幂等收敛，84(b)）：
     * - 事务在 [Dispatchers.IO]（200 条＝2 次全文件写，不 ANR，89(p)）；
     * - 成功分支仅首次指路旗标消费（提醒联动随自建提醒退役整体删除——R 批次，specs 16.C）。
     * - 成功：关全部对话框＋退出多选＋toast 三态＋setFileLastModified＋
     *   refreshEntryCount（§6.6 立即主动刷新，不等 2 秒轮询）。
     * - 失败：toast 按分类、对话框 3 保持变「重试」、保持勾选与目标；仅 SourceDeleteFailed
     *   例外同时刷新（源可能已部分移除，即刻如实反映，§6.6），其余失败态源未动不刷新。
     */
    fun executeMove() {
        val target = moveFlow.transferTarget ?: return
        val keys = selectedKeys
        if (keys.isEmpty()) {
            // 防御：确认停留期间选中集被清空（轮询剔除/SAF 失效退出）——无条目可移，关流程保多选语义
            closeMoveFlow()
            return
        }
        val source = getCurrentMarkdownFile()
        val sourceIsSaf = fileRepository.isUsingSAF() // 失败文案按源当时的存储模式
        val targetMd = FileBasedMarkdownFile(context, target.file)
        moveFlow.markExecuting(true)
        coroutineScope.launch {
            var firstMoveGuide = false
            val result = withContext(Dispatchers.IO) {
                val r = TopicMoveTransaction.move(source, targetMd, keys)
                if (r is MoveResult.Success) {
                    // 首次指路（§15.4 U1）：仅 moved>0 的 Success 消耗旗标（N=0 不消耗不展示）——
                    // 旗标判定归宿主（WA-1：经 Mapping.guideSuffix 拼装，防迁移丢失）
                    if (r.moved > 0) {
                        firstMoveGuide = topicRepository.consumeFirstMoveGuide()
                    }
                }
                r
            }
            moveFlow.markExecuting(false)
            // 产出映射（WA-1：全动词统一经 MoveOutcomeMapping——移入组合随 Holder 迁入）
            val outcome = MoveOutcomeMapping.map(
                result = result,
                verb = MoveVerb.MOVE_IN,
                useSAF = sourceIsSaf,
                sourceName = "主列表",
                targetName = target.displayName,
                guideSuffix = if (firstMoveGuide) Microcopy.firstMoveGuideSuffix else null
            )
            when (result) {
                is MoveResult.Success -> {
                    closeMoveFlow()
                    exitSelectionMode()
                }
                is MoveResult.SameDocument -> Unit // 防御（96）：只提示，不动选择上下文
                else -> if (outcome.keepRetryState) moveFlow.markFailed() // 对话框 3 保持变「重试」（84(b)）
            }
            if (outcome.refreshMain) {
                // §6.6：主文件条目增减→立即主动刷新（mtime 双保险，不等 2 秒轮询）；
                // 移入 SourceDeleteFailed 例外同理（源可能已部分移除，即刻如实反映）
                fileRepository.setFileLastModified(System.currentTimeMillis())
                refreshEntryCount()
            }
            showToast(context, outcome.toast ?: return@launch)
        }
    }

    /**
     * 归档二选一执行编排（修订二 §15.3）：归档、清空、toast 都在共享编排里，这里只负责善后——
     * 归档并清空后清刷新靶并刷新（主文件 mtime 键仅主界面触碰）。TD-017：归档失败不清空。
     */
    fun runArchiveAction(path: ArchivePath) {
        runArchive(
            context = context,
            scope = coroutineScope,
            sourceMd = getCurrentMarkdownFile(),
            getTarget = { fileRepository.getArchiveFile() },
            wordbook = mainArchiveWordbook(),
            path = path,
            onCompleted = { shouldClear, _ ->
                if (shouldClear) {
                    fileRepository.clearFileLastModified()
                    refreshEntryCount()
                }
            }
        )
    }

    /**
     * 选定数据文件后的切换（specs 108(a)）：后台线程先校验（可写、授权可持久化）再切换；校验不过则提示，
     * 配置保持不变。
     *
     * 切换成功后无条件补一次文件头：新建的或本就是空的文档由此成为合法空文档。补不上（文档空且
     * 写不进）时，随后的刷新如实显示空文档——界面上的列表属于上一个文件，不能留着。
     */
    fun applySelectedFile(uri: Uri) {
        coroutineScope.launch {
            val switched = withContext(Dispatchers.IO) {
                if (fileRepository.saveFileUri(uri)) {
                    openCurrentDocument(context, fileRepository).initHeader() // 非空文档上是空操作
                    true
                } else {
                    false
                }
            }
            if (switched) {
                fileRepository.clearFileLastModified()
                showSetupGuideDialog = false
                showSafInvalidDialog = false
                refreshEntryCount(fileSwitched = true)
            } else {
                showToast(context, Microcopy.TOAST_FILE_NOT_WRITABLE)
            }
        }
    }

    /** 「回退默认」（specs 108(b)）：用户显式选择后才清配置、释放授权并回到默认文件。 */
    fun fallbackToDefault() {
        coroutineScope.launch {
            withContext(Dispatchers.IO) { fileRepository.clearFileUri() }
            showSafInvalidDialog = false
            fileRepository.clearFileLastModified()
            refreshEntryCount(fileSwitched = true)
        }
    }

    /** 「打开已有文件」：只选既有文档，不新建、不覆盖——重选文件、菜单二选一、首启引导共用。 */
    val openExistingFileLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) applySelectedFile(uri) // 在选择器里取消：什么都不做
    }

    /** 「新建文件」：菜单二选一与首启引导共用。 */
    val createNewFileLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.CreateDocument("text/markdown")
    ) { uri: Uri? ->
        if (uri != null) applySelectedFile(uri)
    }

    /** 「打开已有文件」的 MIME 范围（沿首启引导既有取值）。 */
    val markdownMimeTypes = arrayOf("text/markdown", "text/*")

    // 启动：刷新即判定（建文件、读、失效处置都在 refreshEntryCount 里）。此前这里先做「自定义目录文件
    // 不可访问就清配置、回退默认文件」，无任何提示（TD-060）；现在读不到时保留配置与授权，进入失效态并弹框。
    LaunchedEffect(Unit) {
        refreshEntryCount()

        // 旧数据一次性隔离迁移（2026-09-01 决策③）：为未隔离的边界形态内容行补 ZWSP，旧条目不再丢行。
        // 幂等（无需迁移返回 null）；完成后靠 mtime 轮询自然刷新 UI。读与写放在同一次持锁里——
        // 分两次持锁时，其间分享接收追加的条目会被迁移产物（基于旧内容）覆写掉（TD-067③）。
        coroutineScope.launch(Dispatchers.IO) {
            try {
                val mdFile = getCurrentMarkdownFile()
                synchronized(FileOperationLock) {
                    if (mdFile.exists()) {
                        val result = mdFile.readAllWithStatus()
                        if (!result.failed) {
                            EntryParser.migrateLegacyIsolation(result.content)?.let { migrated ->
                                if (mdFile.writeAll(migrated)) {
                                    fileRepository.setFileLastModified(System.currentTimeMillis())
                                }
                            }
                        }
                    }
                }
            } catch (e: Exception) {
                if (BuildConfig.DEBUG) {
                    android.util.Log.e("MainScreen", "Legacy isolation migration failed", e)
                }
            }
        }

        // Show setup guide on fresh install
        if (fileRepository.isFirstLaunch()) {
            showSetupGuideDialog = true
        }
    }

    // 回到前台时重新判定（specs 108(c)(v)）：访问恢复即解除失效态并刷新；仍不可访问不重复弹框
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME && accessFailed) refreshEntryCount()
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    // Poll for file changes every 2 seconds with proper cancellation
    LaunchedEffect(Unit) {
        while (isActive) {  // IMPORTANT: Check isActive to prevent memory leak
            delay(FILE_CHANGE_POLL_INTERVAL_MS)
            val currentModified = fileRepository.getFileLastModified()
            if (currentModified != lastModified) {
                lastModified = currentModified
                refreshEntryCount()
            }
        }
    }

    // §7.2：系统返回手势退出多选并清空选中集（仅多选态拦截）
    BackHandler(enabled = selectionMode) { exitSelectionMode() }

    Scaffold(
        topBar = {
            if (selectionMode) {
                // 多选态：顶栏整体切换为 contextual bar（§7.2）——浏览态主标题/副标题由此隐藏
                MultiSelectTopBar(
                    selectedCount = selectedKeys.size,
                    onExit = { exitSelectionMode() },
                    onMoveIn = { openMoveFlow() } // T-06：打开对话框 1 目标选择（§8.1）
                )
            } else {
                TopAppBar(
                    title = {
                        Column {
                            Text(
                                "Appendo",
                                fontWeight = FontWeight.SemiBold,
                                color = MaterialTheme.colorScheme.primary
                            )
                            // 数据文件读不到时不显示计数——那不是「已收集 0 条」（specs 108(c)(i)）
                            if (!accessFailed) {
                                Text(
                                    "已收集 $entryCount 条",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(
                        // v1.4 视觉裁定：顶栏随页面底色（colorScheme.background），与内容区无缝
                        containerColor = MaterialTheme.colorScheme.background
                    ),
                    actions = {
                        // 主题页入口（修订二 §15.1，90）：浏览态常驻（主文件 0 条仍显示，此时排列退化为
                        // [主题][菜单]）；多选态随 contextual bar 整体隐藏（本顶栏整体替换，P3-13），
                        // 退出多选即恢复。排列 [主题][多选][菜单]——浏览导航类动作靠左、工具靠右；
                        // contentDescription 直写沿本文件既有惯例（「多选」「菜单」同款）
                        IconButton(onClick = onNavigateToTopics) {
                            // AutoMirrored 版（方向敏感图标 RTL 镜像；与本文件 KeyboardArrowLeft 同款先例）
                            Icon(Icons.AutoMirrored.Filled.List, contentDescription = "主题")
                        }
                        // 多选入口（§7.1 方案 A）：浏览态常驻，条目数为 0 时隐藏（空列表无从选择）。
                        // contentDescription 直写沿本文件既有惯例（「菜单」同款），字面=§9.2 定稿
                        if (entryCount > 0 && !accessFailed) {
                            IconButton(onClick = { selectionMode = true }) {
                                Icon(Icons.Default.CheckCircle, contentDescription = "多选")
                            }
                        }
                        IconButton(onClick = { showMenu = true }) {
                            Icon(
                                Icons.Default.MoreVert,
                                contentDescription = "菜单"
                            )
                        }
                        DropdownMenu(
                            expanded = showMenu,
                            onDismissRequest = { showMenu = false }
                        ) {
                            // 「归档」菜单项已移除（修订二 93：入口唯一化到 2x2 网格「归档」二选一）
                            DropdownMenuItem(
                                text = { Text("归档管理") },
                                onClick = {
                                    showMenu = false
                                    onNavigateToArchiveList()
                                }
                            )
                            DropdownMenuItem(
                                text = { Text(Microcopy.MENU_OPEN_FILE) },
                                onClick = {
                                    showMenu = false
                                    if (accessFailed) {
                                        // 读不到数据文件时查看器同样打不开：如实提示，不拉起一个注定失败的选择器
                                        showToast(context, Microcopy.TOAST_READ_FAILED)
                                    } else {
                                        openFile(context, fileRepository.storageConfig())
                                    }
                                }
                            )
                            DropdownMenuItem(
                                text = { Text(Microcopy.MENU_CUSTOM_DIR) },
                                onClick = {
                                    showMenu = false
                                    // 先选方式（打开已有文件／新建文件）——此前直接拉起新建文档选择器（specs 108(b)）
                                    showStorageChooser = true
                                }
                            )
                            DropdownMenuItem(
                                text = { Text("外观") },
                                onClick = {
                                    showMenu = false
                                    showThemePicker = true
                                }
                            )
                            DropdownMenuItem(
                                text = { Text("关于") },
                                onClick = {
                                    showMenu = false
                                    showAboutDialog = true
                                }
                            )
                        }
                    }
                )
            }
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            // §7.2：多选态隐藏 2x2 按钮网格（整屏只服务选择，P1）；退出多选即恢复
            if (!selectionMode) {
                // Button grid - 2x2 layout
                // First row: Manual Input and Copy
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Button(
                        onClick = {
                            showInputDialog = true
                            // Auto-show keyboard
                            keyboardController?.show()
                        },
                        modifier = Modifier
                            .weight(1f)
                            .height(56.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.primary
                        ),
                        shape = RoundedCornerShape(16.dp)
                    ) {
                        Icon(
                            Icons.Default.AddCircle,
                            contentDescription = null,
                            modifier = Modifier.size(20.dp)
                        )
                        Spacer(modifier = Modifier.size(4.dp))
                        Text(
                            "手动输入",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.SemiBold
                        )
                    }

                    OutlinedButton(
                        onClick = {
                            copyContent(context, getCurrentMarkdownFile())
                        },
                        modifier = Modifier
                            .weight(1f)
                            .height(56.dp),
                        shape = RoundedCornerShape(16.dp),
                        border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.5f)),
                        colors = ButtonDefaults.outlinedButtonColors(
                            contentColor = MaterialTheme.colorScheme.primary
                        )
                    ) {
                        Text("复制全部", fontWeight = FontWeight.Medium)
                    }
                }

                Spacer(modifier = Modifier.height(12.dp))

                // Second row: Share and Clear (Long press)
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    OutlinedButton(
                        onClick = {
                            shareContent(context, getCurrentMarkdownFile())
                        },
                        modifier = Modifier
                            .weight(1f)
                            .height(56.dp),
                        shape = RoundedCornerShape(16.dp),
                        border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.5f)),
                        colors = ButtonDefaults.outlinedButtonColors(
                            contentColor = MaterialTheme.colorScheme.primary
                        )
                    ) {
                        Text("分享全部", fontWeight = FontWeight.Medium)
                    }

                    // 第四格「归档」（修订二 93：清空/归档合并，点击触发二选一；旧长按清空退役）
                    OutlinedButton(
                        onClick = {
                            if (accessFailed) {
                                // 读不到数据文件 ≠ 没有内容可归档（specs 108(c)(iii)、TD-075）
                                showToast(context, Microcopy.TOAST_READ_FAILED)
                            } else if (entries.isEmpty()) {
                                // 触发守卫（§15.3 ②）：0 条不开框，消除旧路径双 toast 冗余
                                showToast(context, Microcopy.TOAST_NOTHING_TO_ARCHIVE)
                            } else {
                                showArchiveDialog = true
                            }
                        },
                        modifier = Modifier
                            .weight(1f)
                            .height(56.dp),
                        shape = RoundedCornerShape(16.dp),
                        // 2026-11-05 用户裁定：颜色回 error 红（沿旧「清空」格视觉；78 语义上红＝注意，
                        // 与二选一含清空路径相符——设计修订二 A6 中性色裁定反转）
                        border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.error.copy(alpha = 0.7f)),
                        colors = ButtonDefaults.outlinedButtonColors(
                            contentColor = MaterialTheme.colorScheme.error
                        )
                    ) {
                        Text(Microcopy.BTN_CELL_ARCHIVE, fontWeight = FontWeight.Medium)
                    }
                }

                Spacer(modifier = Modifier.height(24.dp))
            }

            // Content section
            if (accessFailed) {
                // 数据文件失效态（specs 108(c)(i)）：说明＋出口，取代列表与空态
                StorageUnavailablePanel(
                    safConfigured = fileRepository.isUsingSAF(),
                    onPickFile = { openExistingFileLauncher.launch(markdownMimeTypes) },
                    onFallbackDefault = { fallbackToDefault() },
                    onRetry = { refreshEntryCount() },
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f)
                )
            } else if (entries.isEmpty()) {
                // Empty state
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .weight(1f),
                    contentAlignment = Alignment.Center
                ) {
                    Column(
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.Center
                    ) {
                        Text(
                            "暂无收集内容",
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Spacer(modifier = Modifier.height(8.dp))
                        Text(
                            "从任意应用分享链接或文字\n到本应用即可自动收集",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f),
                            textAlign = TextAlign.Center
                        )
                    }
                }
            } else {
                // Entry list with shared component（N-4：删除确认态已提升至顶层 saveable）
                EntryListScreen(
                    entries = entries,
                    entryCount = entryCount,
                    listState = entryListState,
                    selectionMode = selectionMode,
                    selectedKeys = selectedKeys,
                    onToggleSelection = { entry ->
                        // §7.3：按 key 增删选中集（与 LazyColumn 复合 key 解耦）
                        val key = entry.entryKey
                        selectedKeys = if (key in selectedKeys) selectedKeys - key else selectedKeys + key
                    },
                    onPreview = { entry ->
                        // T-06（§7.4，82 修订 b）：多选态长按预览——持有条目，弹 EntryPreviewDialog
                        previewEntry = entry
                    },
                    onEntryLongClick = { content ->
                        // Copy to clipboard
                        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                        clipboard.setPrimaryClip(ClipData.newPlainText("entry", content))
                        showToast(context, Microcopy.TOAST_COPIED)
                    },
                    onEntrySwipeToDelete = { entry ->
                        entryToDelete = entry.entryKey
                        showDeleteDialog = true
                    },
                    onEntryClick = { entry ->
                        // 关窗不丢字（2026-11-11）：同一条目重开沿用未保存草稿（仅换条目时重置为原文）。
                        // 归属按 key（specs 110）：同时间戳的两条之间切换，草稿不串
                        if (lastEditedKey != entry.entryKey) {
                            editContent = entry.content
                        }
                        lastEditedKey = entry.entryKey
                        selectedEntry = entry
                        showDetailDialog = true
                    }
                )

                // Delete entry confirmation dialog（按 key 寻址，specs 110）
                if (showDeleteDialog) {
                    entryToDelete?.let { targetKey ->
                        AlertDialog(
                            onDismissRequest = {
                                showDeleteDialog = false
                                entryToDelete = null
                            },
                            title = {
                                Text(
                                    Microcopy.DLG_ENTRY_DELETE_TITLE,
                                    fontWeight = FontWeight.SemiBold,
                                    color = MaterialTheme.colorScheme.error
                                )
                            },
                            text = {
                                // 完全相同的重复条目按 key 全删：多于一条时如实写明
                                Text(Microcopy.dlgEntryDeleteBody(entries.count { it.entryKey == targetKey }))
                            },
                            confirmButton = {
                                TextButton(
                                    onClick = {
                                        showDeleteDialog = false
                                        entryToDelete = null
                                        deleteEntry(targetKey)
                                    }
                                ) {
                                    Text(Microcopy.BTN_DELETE, color = MaterialTheme.colorScheme.error)
                                }
                            },
                            dismissButton = {
                                TextButton(
                                    onClick = {
                                        showDeleteDialog = false
                                        entryToDelete = null
                                    }
                                ) {
                                    Text(Microcopy.BTN_CANCEL)
                                }
                            }
                        )
                    }
                }
            }
        }
    }

    // Setup guide dialog (first launch)
    if (showSetupGuideDialog) {
        AlertDialog(
            onDismissRequest = { showSetupGuideDialog = false },
            title = {
                Text(
                    "选择存储位置",
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.primary
                )
            },
            text = {
                Column {
                    Text(
                        // specs 111：只对主列表数据作承诺——移入主题的条目与归档在应用私有目录，卸载即清除
                        Microcopy.SETUP_GUIDE_LEAD,
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Spacer(modifier = Modifier.height(16.dp))
                    Text(
                        "你可以：",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        "• 打开已有文件 — 恢复之前保存的数据\n• 新建文件 — 在外部位置创建新文件",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            },
            confirmButton = {
                TextButton(
                    onClick = {
                        openExistingFileLauncher.launch(markdownMimeTypes)
                    }
                ) {
                    Text(Microcopy.BTN_OPEN_EXISTING_FILE, color = MaterialTheme.colorScheme.primary)
                }
            },
            dismissButton = {
                Row {
                    TextButton(onClick = {
                        createNewFileLauncher.launch("Appendo.md")
                    }) {
                        Text(Microcopy.BTN_CREATE_NEW_FILE)
                    }
                    TextButton(onClick = { showSetupGuideDialog = false }) {
                        Text("暂不设置")
                    }
                }
            }
        )
    }

    // 主题选择（需求 48）：选中即生效并持久化，无需二次确认
    if (showThemePicker) {
        ThemePickerDialog(
            current = currentThemeMode,
            onPick = { mode ->
                onThemeChange(mode)
                showThemePicker = false
            },
            onDismiss = { showThemePicker = false }
        )
    }

    // About dialog
    if (showAboutDialog) {
        AlertDialog(
            onDismissRequest = { showAboutDialog = false },
            title = {
                Text(
                    "关于 Appendo",
                    fontWeight = FontWeight.SemiBold
                )
            },
            text = {
                Column(
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = "Appendo",
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.primary
                    )
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "版本 ${BuildConfig.VERSION_NAME}",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Spacer(modifier = Modifier.height(16.dp))
                    Text(
                        text = "功能简介",
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold
                    )
                    Spacer(modifier = Modifier.height(4.dp))
                    Text(
                        text = "• 通过分享收集来自其他应用的链接和文本\n• 手动输入快速记录内容\n• 实时预览已收集的条目\n• 一键复制、分享、清空内容",
                        style = MaterialTheme.typography.bodySmall
                    )
                    Spacer(modifier = Modifier.height(16.dp))
                    Text(
                        text = "作者: yiyue31",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            },
            // 2026-11-11 换机验证裁定：纯信息弹窗去单「关闭」按钮——点框外/系统返回双通道可关
            //（沿 TopicSelectDialog 无按钮先例）；confirmButton 为必填槽传空
            confirmButton = {}
        )
    }

    // 归档清空二选一对话框（WB-1：本体迁共享 ArchiveChoiceDialog）
    if (showArchiveDialog) {
        ArchiveChoiceDialog(
            entryCount = entryCount,
            onArchiveAndClear = {
                showArchiveDialog = false
                runArchiveAction(ArchivePath.ARCHIVE_AND_CLEAR)
            },
            onArchiveOnly = {
                showArchiveDialog = false
                runArchiveAction(ArchivePath.ARCHIVE_ONLY)
            },
            onDismiss = { showArchiveDialog = false }
        )
    }

    // Detail/edit dialog（WA-2：对话框本体迁共享组件 EntryEditDialog——草稿/时序宿主持有）
    if (showDetailDialog && selectedEntry != null) {
        /**
         * 编辑保存核心（宿主单一保存路径，§2.3 消重——保存/日历两按钮共用）：
         * 空→toast 保持开框；未变→关框清草稿；写成功→toast＋刷新＋关框清草稿；
         * **写失败→toast 保持开框不清草稿**（WA-2 行为修正 1：原失败仍关框清草稿——修订⑤
         * 「保存成功才清空」精神）。返回值＝是否已落盘可继续后续（日历跳转）。
         */
        fun performEditSaveCore(): Boolean {
            val entry = selectedEntry ?: return false
            // /simplify 收敛：核心逻辑共享 tryEditSave；core 不清对话框状态（调用方成功后统一清）。
            // 按 key 保存（specs 110）：作用于所点的那一条，同时间戳的另一条不受影响
            return tryEditSave(context, getCurrentMarkdownFile(), entry.entryKey, entry.content, editContent) {
                fileRepository.setFileLastModified(System.currentTimeMillis())
                refreshEntryCount()
            }
        }

        fun closeEditDialog() {
            showDetailDialog = false
            selectedEntry = null
            editContent = ""
            lastEditedKey = null
        }

        EntryEditDialog(
            entry = selectedEntry!!,
            draft = editContent,
            onDraftChange = { editContent = it },
            onSave = {
                if (performEditSaveCore()) closeEditDialog() // 失败保持开框（行为修正 1）
            },
            onRequestCalendar = {
                // 需求 75 先落盘；**先捕获草稿内容**再保存（防 core 后状态被清读空——code-review 修）
                val content = editContent
                if (!performEditSaveCore()) return@EntryEditDialog
                val entry = CalendarEntryMapper.map(content)
                closeEditDialog()
                keyboardController?.hide()
                if (!CalendarLauncher.launch(context, entry)) {
                    showToast(context, Microcopy.TOAST_NO_CALENDAR)
                }
            },
            // 点外/取消/返回三通道：仅关窗不清草稿（修订⑤；不走 closeEditDialog 因其清草稿）
            onDismiss = { showDetailDialog = false; selectedEntry = null }
        )
    }

    // 自定义目录访问失效引导（TD-021；specs 108 修订触发时机与正文）：配置与授权都保留，由用户选出口。
    // 绝不静默清配置，也绝不把读不到呈现成空列表。
    if (showSafInvalidDialog) {
        AlertDialog(
            onDismissRequest = { showSafInvalidDialog = false }, // 关闭＝配置与授权保留（specs 108(c)）
            title = {
                Text(
                    Microcopy.DLG_SAF_INVALID_TITLE,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.error
                )
            },
            text = {
                Text(Microcopy.DLG_SAF_INVALID_BODY)
            },
            confirmButton = {
                TextButton(onClick = {
                    showSafInvalidDialog = false
                    // 以「打开已有文件」重选：只选，不新建、不覆盖。此前用新建文档的契约，重选原文件不可靠（TD-061）
                    openExistingFileLauncher.launch(markdownMimeTypes)
                }) {
                    Text(Microcopy.BTN_RESELECT_FILE, color = MaterialTheme.colorScheme.primary)
                }
            },
            dismissButton = {
                TextButton(onClick = { fallbackToDefault() }) {
                    Text(Microcopy.BTN_FALLBACK_DEFAULT, color = MaterialTheme.colorScheme.error)
                }
            }
        )
    }

    // 菜单「自定义目录」二选一（specs 108(b)「来路可回」：回退默认后仍能经此选回任一既有文件）
    if (showStorageChooser) {
        AlertDialog(
            onDismissRequest = { showStorageChooser = false },
            title = {
                Text(Microcopy.MENU_CUSTOM_DIR, fontWeight = FontWeight.SemiBold)
            },
            text = {
                Text(Microcopy.DLG_STORAGE_CHOOSER_BODY)
            },
            confirmButton = {
                TextButton(onClick = {
                    showStorageChooser = false
                    openExistingFileLauncher.launch(markdownMimeTypes)
                }) {
                    Text(Microcopy.BTN_OPEN_EXISTING_FILE, color = MaterialTheme.colorScheme.primary)
                }
            },
            dismissButton = {
                Row {
                    TextButton(onClick = {
                        showStorageChooser = false
                        createNewFileLauncher.launch("Appendo.md")
                    }) {
                        Text(Microcopy.BTN_CREATE_NEW_FILE)
                    }
                    TextButton(onClick = { showStorageChooser = false }) {
                        Text(Microcopy.BTN_CANCEL)
                    }
                }
            }
        )
    }

    // Manual input dialog（WA-2：对话框本体迁共享组件 EntryInputDialog——草稿宿主持有）
    if (showInputDialog) {
        /**
         * 追加失败且配置为自定义目录（specs 108(c)(ii)）：toast「追加失败」照旧；**收起输入框（草稿保留）并重弹
         * 失效对话框**。不区分读失败与写失败——文件可读不可写时，同样是这个对话框的两条出口能解决的。
         * 两个对话框不层叠：它们各是独立窗口，重建后叠放顺序会变。空内容校验不触发。
         */
        fun onAppendFailed() {
            if (inputContent.isNotBlank() && fileRepository.isUsingSAF()) {
                showInputDialog = false
                showSafInvalidDialog = true
            }
        }

        /**
         * 追加保存核心（保存路径——查重＋节流旁注经共享 helper [chooseAppendToast]，§2.3）：
         * 空→toast 保持开框；成功→toast（含重复旁注）＋刷新；失败→toast（自定义目录下见 [onAppendFailed]）。
         */
        fun performAppendSave(): Boolean {
            val saved = tryAppend(context, getCurrentMarkdownFile(), inputContent, Microcopy.TOAST_APPENDED, true) {
                fileRepository.setFileLastModified(System.currentTimeMillis())
                refreshEntryCount()
            } != null
            if (!saved) onAppendFailed()
            return saved
        }

        /** 日历路径核心（75 先落盘；不带查重旁注沿现状）。返回落盘内容供预填。 */
        fun performAppendForCalendar(): String? {
            val appended = tryAppend(context, getCurrentMarkdownFile(), inputContent, Microcopy.TOAST_APPENDED, false) {
                fileRepository.setFileLastModified(System.currentTimeMillis())
                refreshEntryCount()
            }
            if (appended == null) onAppendFailed()
            return appended
        }

        EntryInputDialog(
            draft = inputContent,
            onDraftChange = { inputContent = it },
            onAppend = {
                if (performAppendSave()) {
                    inputContent = ""
                    showInputDialog = false
                } // 失败：默认模式保持开框（行为修正 1）；自定义目录下由 onAppendFailed 处置。草稿都保留
            },
            onRequestCalendar = {
                val appended = performAppendForCalendar() ?: return@EntryInputDialog
                val entry = CalendarEntryMapper.map(appended)
                inputContent = ""
                showInputDialog = false
                if (!CalendarLauncher.launch(context, entry)) {
                    showToast(context, Microcopy.TOAST_NO_CALENDAR)
                }
            },
            onDismiss = { showInputDialog = false } // 仅关窗，草稿保留（修订⑤；键盘组件内收起）
        )
    }

    // —— 「移入主题」流程对话框栈（T-06，§8.1；对话框本体在 TopicMoveDialogs.kt）——
    // TD-094：目标列表与同名对象不保存——流程步恢复到目标选择／同名指路步时补数（重建后列表曾是空的）
    MoveFlowRestoreEffect(
        step = moveFlow.step,
        newTopicInput = moveFlow.newTopicInput,
        topics = moveTopics,
        sameNameExisting = sameNameExisting,
        listTopics = { withContext(Dispatchers.IO) { topicRepository.listTopics() } },
        onData = { topics, sameName ->
            moveTopics = topics
            sameNameExisting = sameName
        },
        onStep = { moveFlow.goTo(it) }
    )
    when (moveFlow.step) {
        MoveFlowStep.SELECT_TARGET -> TopicSelectDialog(
            topics = moveTopics, // createdAt 倒序（TopicRepository.listTopics 序）
            onSelect = { topic ->
                // 点选已有主题 → 对话框 3（§8.1）
                moveFlow.selectTarget(topic)
                moveFlow.clearFailed()
                moveFlow.goTo(MoveFlowStep.CONFIRM)
            },
            onNewTopic = { moveFlow.goTo(MoveFlowStep.NEW_TOPIC) },
            // 点外/返回关全部——保持多选态与选中集（与对话框 3「取消」同处置）
            onDismiss = ::closeMoveFlow
        )
        MoveFlowStep.NEW_TOPIC -> NewTopicNameDialog(
            name = moveFlow.newTopicInput,
            onNameChange = { moveFlow.newTopicInput = it },
            onCreate = {
                // 校验链＋创建一体经 createEmptyTopic（原子，无「先校验后创建」间隙）；
                // 校验各失败分支 → 对应 toast 且对话框保持（§8.1）；取消留空文档不回收（§6.5）
                coroutineScope.launch {
                    val created = withContext(Dispatchers.IO) {
                        topicRepository.createEmptyTopic(moveFlow.newTopicInput)
                    }
                    when (created) {
                        is TopicCreateResult.Created -> {
                            // 进确认框前已建空文档（§6.5 创建时机取舍）：确认框取消留空文档，可删可复用
                            moveFlow.selectTarget(TopicDocument(
                                file = created.file,
                                displayName = moveFlow.newTopicInput.trim(),
                                createdAt = System.currentTimeMillis(),
                                entryCount = 0
                            ))
                            moveFlow.clearFailed()
                            moveFlow.newTopicInput = "" // 名称已消费进目标（关窗不丢字口径：此处清）
                            moveFlow.goTo(MoveFlowStep.CONFIRM)
                        }
                        is TopicCreateResult.NameExists -> {
                            // 同名 → 对话框 2b 指路（83 修订 c）
                            sameNameExisting = created.existing
                            moveFlow.goTo(MoveFlowStep.SAME_NAME)
                        }
                        TopicCreateResult.NameEmpty -> showToast(context, Microcopy.TOAST_TOPIC_NAME_EMPTY)
                        TopicCreateResult.NameReserved -> showToast(context, Microcopy.TOAST_TOPIC_NAME_RESERVED)
                        TopicCreateResult.NameIllegalChars -> showToast(context, Microcopy.TOAST_TOPIC_NAME_ILLEGAL)
                        TopicCreateResult.NameTooLong -> showToast(context, Microcopy.TOAST_TOPIC_NAME_TOO_LONG)
                        TopicCreateResult.WriteFailed -> {
                            // 创建失败 → toast 中止流程（§8.1）；多选态与选中集保持
                            showToast(context, Microcopy.toastMoveFailedCreateTopic())
                            closeMoveFlow()
                        }
                    }
                }
            },
            onDismiss = { moveFlow.goTo(MoveFlowStep.SELECT_TARGET) } // 「取消」→ 回对话框 1（§8.1）
        )
        MoveFlowStep.SAME_NAME -> SameNameDialog(
            existing = sameNameExisting,
            onMoveToExisting = { existing ->
                // 「移入该主题」→ 目标切该已有主题，直达对话框 3（§8.1）
                moveFlow.selectTarget(existing)
                sameNameExisting = null
                moveFlow.clearFailed()
                moveFlow.goTo(MoveFlowStep.CONFIRM)
            },
            onDismiss = { moveFlow.goTo(MoveFlowStep.NEW_TOPIC) } // 「取消」→ 回对话框 2，输入保留（§8.1）
        )
        MoveFlowStep.CONFIRM -> MoveConfirmDialog(
            count = selectedKeys.size, // N＝所选条数（84(d)/88 口径）
            topicName = moveFlow.transferTarget?.displayName ?: "",
            executing = moveFlow.executing,
            failed = moveFlow.failed,
            onConfirm = { executeMove() }, // 失败重试同入口（move 幂等收敛）
            onDismiss = ::closeMoveFlow // 「取消」关全部对话框，保持多选态与选中集（§8.1）
        )
        null -> {}
    }

    // 多选态长按预览对话框（§7.4，82 修订 b；本体 TopicMoveDialogs.EntryPreviewDialog）
    previewEntry?.let { entry ->
        EntryPreviewDialog(entry = entry, onDismiss = { previewEntry = null })
    }
}


/** 主题三选对话框（需求 48）：跟随系统整行 + 浅色/深色并列（真机验收两轮修正：纯横排四字换行、纯纵排面板偏高）。 */
@Composable
private fun ThemePickerDialog(
    current: ThemeMode,
    onPick: (ThemeMode) -> Unit,
    onDismiss: () -> Unit
) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("外观", fontWeight = FontWeight.SemiBold) },
        text = {
            Column {
                // 首行整宽：四字标签独占一行不换行；次行两个二字标签并列（真机两轮验收定稿）
                // 预览样式：浅色/深色按钮用对应主题真实配色（引用全局 scheme，不写死），
                // 跟随系统用当前生效主题（=系统现在的样子）；选中态=加粗主色描边（不覆盖预览底色）
                ThemeOptionButton(
                    label = "跟随系统",
                    selected = current == ThemeMode.SYSTEM,
                    previewScheme = MaterialTheme.colorScheme,
                    modifier = Modifier.fillMaxWidth(),
                    onClick = { onPick(ThemeMode.SYSTEM) }
                )
                Spacer(modifier = Modifier.height(8.dp))
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    ThemeOptionButton(
                        label = "浅色",
                        selected = current == ThemeMode.LIGHT,
                        previewScheme = AppendoLightScheme,
                        modifier = Modifier.weight(1f),
                        onClick = { onPick(ThemeMode.LIGHT) }
                    )
                    ThemeOptionButton(
                        label = "深色",
                        selected = current == ThemeMode.DARK,
                        previewScheme = AppendoDarkScheme,
                        modifier = Modifier.weight(1f),
                        onClick = { onPick(ThemeMode.DARK) }
                    )
                }
            }
        },
        confirmButton = {},
        dismissButton = { TextButton(onClick = onDismiss) { Text("取消") } }
    )
}

/**
 * 主题选项按钮：以 [previewScheme] 的 surface/onSurface 预览该主题观感
 * （颜色引用全局主题定义，不在按钮内写死）；选中态=加粗主色描边，不覆盖预览底色。
 */
@Composable
private fun ThemeOptionButton(
    label: String,
    selected: Boolean,
    previewScheme: ColorScheme,
    modifier: Modifier = Modifier,
    onClick: () -> Unit
) {
    OutlinedButton(
        onClick = onClick,
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        border = BorderStroke(
            if (selected) 2.dp else 1.dp,
            if (selected) MaterialTheme.colorScheme.primary
            else previewScheme.outline.copy(alpha = 0.4f)
        ),
        colors = ButtonDefaults.outlinedButtonColors(
            containerColor = previewScheme.surface,
            contentColor = previewScheme.onSurface
        )
    ) {
        Text(label, fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal)
    }
}

internal fun copyContent(context: Context, mdFile: MarkdownFileOperations) {
    try {
        val result = mdFile.readAllWithStatus()
        if (result.failed) {
            // 读不到 ≠ 没内容（TD-075）：此前读失败返回空串，被报成「暂无内容可复制」
            showToast(context, Microcopy.TOAST_READ_FAILED)
            return
        }
        // 出口格式化（v1.3，specs 68~70）：经 parse 产物构建，无结构标记、无 ZWSP、秒级时间戳
        val entries = EntryParser.parse(result.content)
        if (entries.isEmpty()) {
            showToast(context, Microcopy.TOAST_NOTHING_TO_COPY)
            return
        }
        val content = EntryParser.formatForExport(entries)
        val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
        clipboard.setPrimaryClip(ClipData.newPlainText("appendo", content))
        showToast(context, Microcopy.TOAST_COPIED_ALL)
    } catch (e: Exception) {
        if (BuildConfig.DEBUG) {
            android.util.Log.e("MainScreen", "Copy failed", e)
        }
        showToast(context, Microcopy.TOAST_COPY_FAILED)
    }
}

internal fun shareContent(context: Context, mdFile: MarkdownFileOperations) {
    try {
        val result = mdFile.readAllWithStatus()
        if (result.failed) {
            // 读不到 ≠ 没内容（TD-075），同 [copyContent]
            showToast(context, Microcopy.TOAST_READ_FAILED)
            return
        }
        // 出口格式化（v1.3，specs 68~70）：经 parse 产物构建，无结构标记、无 ZWSP、秒级时间戳
        val entries = EntryParser.parse(result.content)
        if (entries.isEmpty()) {
            showToast(context, Microcopy.TOAST_NOTHING_TO_SHARE)
            return
        }
        val content = EntryParser.formatForExport(entries)
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_TEXT, content)
        }
        context.startActivity(Intent.createChooser(intent, "分享内容"))
    } catch (e: Exception) {
        if (BuildConfig.DEBUG) {
            android.util.Log.e("MainScreen", "Share failed", e)
        }
        showToast(context, Microcopy.TOAST_SHARE_FAILED)
    }
}

/** FileProvider authority 后缀（N-5/TD-052：与 manifest `${applicationId}.fileprovider` 联动）。 */
private const val FILE_PROVIDER_AUTHORITY_SUFFIX = ".fileprovider"

/** 「打开文件」：数据文件交外部查看器。低频路径（见根 CLAUDE.md「用户使用习惯」第 2 条），不为它加失败态界面。 */
private fun openFile(context: Context, config: StorageConfig) {
    try {
        val uri = if (config.useSaf && config.uri != null) {
            config.uri
        } else {
            // N-5（TD-052）：file:// URI 在 targetSdk≥24 抛 FileUriExposedException →
            // FileProvider content:// URI（androidx.core 已含，零新依赖）；SAF 分支不变。
            androidx.core.content.FileProvider.getUriForFile(
                context, context.packageName + FILE_PROVIDER_AUTHORITY_SUFFIX, config.defaultFile
            )
        }
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "text/markdown")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            // chooser 接收方授权传播（API 24+ ClipData 通道）
            clipData = android.content.ClipData.newRawUri(null, uri)
        }
        context.startActivity(Intent.createChooser(intent, "打开文件"))
    } catch (e: android.content.ActivityNotFoundException) {
        if (BuildConfig.DEBUG) {
            android.util.Log.e("MainScreen", "Open file failed: no viewer", e)
        }
        showToast(context, Microcopy.TOAST_OPEN_FAILED_NO_VIEWER)
    } catch (e: Exception) {
        if (BuildConfig.DEBUG) {
            android.util.Log.e("MainScreen", "Open file failed", e)
        }
        showToast(context, Microcopy.TOAST_OPEN_FAILED)
    }
}

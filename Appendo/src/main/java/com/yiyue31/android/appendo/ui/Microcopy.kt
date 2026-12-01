package com.yiyue31.android.appendo.ui

/**
 * 微文案常量源（v1.3.x S1，specs 第 15 章 / design「v1.3.x 微文案与交互一致性设计」§3）。
 *
 * 集中「新增条目、修改条目、归档恢复」三类写盘动作的按钮与反馈文案：按钮与 Toast
 * 引用同一常量，编译期保证"按钮/成功/失败动词一致"（specs 74）。含参文案用函数返回。
 *
 * 范围控制：仅第 15 章涉及文案及其直接共用项（含两处达标同族文案"已复制全部内容"
 * "已追加（已有相同内容 N 条）"），不做全量 ~50 条收敛（超出本批范围）。
 * 选型理由：单语言中文、无 localized 需求，Kotlin 常量 object 成本低于 strings.xml
 * 且编译期引用（设计 §3）。
 */
internal object Microcopy {

    // ---- 确认按钮（specs 74 术语表 / 77 动词化）----

    /** 归档恢复的确认按钮（2026-10-08 修订：手动输入确认按钮改用 BTN_SAVE）。 */
    const val BTN_APPEND = "追加"

    /** 手动输入与编辑两对话框的确认按钮（2026-10-08 修订：字面统一「保存」）。 */
    const val BTN_SAVE = "保存"

    // ---- 新增条目 / 归档恢复反馈（specs 74）----

    /** 追加成功（无旁注；手动输入两次级动作路径共用，不带重复旁注）。 */
    const val TOAST_APPENDED = "已追加"

    /** 追加失败（手动输入 / 分享接收 / 归档恢复全路径共用）。 */
    const val TOAST_APPEND_FAILED = "追加失败"

    /** 追加成功 + 重复旁注（需求 42 语义不变；仅手动输入确认按钮路径使用）。 */
    fun toastAppendedWithDuplicates(count: Int): String = "已追加" + duplicateSuffix(count)

    /** 重复计数旁注（code-review 收敛：主/题共用，防硬编码漂移）。 */
    fun duplicateSuffix(count: Int): String = "（已有相同内容 $count 条）"

    /** 归档恢复成功（无跳过，specs 43：Y=0 不显示跳过后缀）。 */
    fun toastAppendedCount(added: Int): String = "已追加 $added 条"

    /** 归档恢复成功（有跳过）。 */
    fun toastAppendedCountSkipped(added: Int, skipped: Int): String = "已追加 $added 条（跳过 $skipped 条已存在）"

    // ---- 修改既有条目反馈（specs 74）----

    const val TOAST_SAVED = "已保存"

    const val TOAST_SAVE_FAILED = "保存失败"

    // ---- 空内容校验（specs 76a：手动输入/编辑两对话框五处共用一个常量）----

    const val TOAST_CONTENT_EMPTY = "内容不能为空"

    // ---- 复制反馈（specs 79）----

    /** 复制全部 / 归档长按复制全文（两处同字面，入常量保证一致）。 */
    const val TOAST_COPIED_ALL = "已复制全部内容"

    // ---- 编辑态占位（specs 79：「无内容」→「请输入内容」）----

    const val PLACEHOLDER_EDIT = "请输入内容"

    // ---- 分享接收路径（specs 74/76b；成功回执「Appendo已收到」保留原状）----

    /** 分享超长：拒绝写入（不截断）。 */
    fun toastTooLong(limit: Int): String = "内容过长（上限 $limit 字符），未追加"

    /** 分享无有效内容（76b 拒绝写入）。 */
    const val TOAST_NOTHING_TO_APPEND = "未找到可追加的内容"

    /** 分享的是文件且没有可读文本：拒绝写入（specs 109）。 */
    const val TOAST_FILE_NOT_SUPPORTED = "不支持接收文件，未追加"

    /** 分享成功回执（字面保留原状，入常量）。 */
    const val TOAST_RECEIVED = "Appendo已收到"

    /** 分享成功＋重复旁注（分享路径不节流，与手动输入的旁注同字面）。 */
    fun toastReceivedWithDuplicates(count: Int): String = TOAST_RECEIVED + duplicateSuffix(count)

    /** SAF 授权失效自动回退默认文件（TD-021：明示回退，防数据"无声分家"）。 */
    const val TOAST_APPENDED_TO_DEFAULT = "已追加到默认文件（自定义目录已失效，可打开 appendo 重选）"

    /** SAF 写失败（授权可能已失效，附注保留）。 */
    const val TOAST_APPEND_FAILED_SAF_REVOKED = "追加失败：自定义目录授权可能已失效，请打开 appendo 重选文件"

    /** 打开文件（N-5/TD-052）：无查看器分支（ActivityNotFoundException）——此时「请安装」才诚实。 */
    const val TOAST_OPEN_FAILED_NO_VIEWER = "打开失败，请安装 Markdown 查看器"

    /** 打开文件（N-5/TD-052）：通用失败分支（FileProvider/其他异常）——不再误导为缺查看器。 */
    const val TOAST_OPEN_FAILED = "打开失败"

    // ---- 次级动作后续反馈（specs 75：独立反馈，不回滚已落盘内容）----

    const val TOAST_NO_CALENDAR = "未找到日历应用"

    // ---- 「移入主题」多选（topic-move 设计 §9.1/§9.2；T-05 增量落盘，T-08 全套核对收口）----

    /** 多选顶栏「移入」按钮（§9.2 多选顶栏行）；与 §9.1 对话框 3 确认按钮同字面同常量（T-06 复用）。 */
    const val BTN_MOVE_IN = "移入"

    /** 多选态顶栏标题「已选 N 条」（§9.2，N = selectedKeys.size 实时）。 */
    fun topBarSelectedCount(count: Int): String = "已选 $count 条"

    /** 预览对话框复制反馈（§9.2 预览行；需求 79「已复制」句式，浏览态长按复制同字面共用）。 */
    const val TOAST_COPIED = "已复制"

    // ---- 「移入主题」移入词族（topic-move 设计 §9.1；T-06 增量落盘，T-08 全套核对收口）----
    // 数字口径（§9.1 句式对齐说明，88「全部有着落」）：
    // N＝所选条数＝moved＋skippedExisting（＋missingFromSource，恒 0 不显示——keys 取自当前源
    //    解析，所选必在源；成功文案 N 取实际 moved 实写数）；
    // M＝目标已存在跳过条数（skippedExisting，去重 key＝timestamp|content 与归档恢复同源）；
    //    （原第三口径 K＝提醒取消数，已随自建提醒退役移除。）

    /** 执行中按钮（对话框 3；89(p) 可感知进行反馈，事务在 Dispatchers.IO 不 ANR）。 */
    const val BTN_MOVING = "移入中…"

    /** 失败重试按钮（对话框 3 失败态：对话框保持，重试幂等收敛，84(b)）。 */
    const val BTN_RETRY = "重试"

    /** 成功（M=0）：「移入主题 N 条」——N＝moved 实写数（所选全部写入目标，无跳过）。2026-11-11 换机验证话术修订（用户模板「移入主题x条，提醒失效y条」，弃「已移入」句式）。 */
    fun toastMovedCount(n: Int): String = "移入主题 $n 条"

    /** 成功（M>0）：N＝moved 实写数、M＝目标已存在跳过（skippedExisting）。2026-11-11 话术修订：主句对齐用户模板、跳过项改括注短式。 */
    fun toastMovedCountSkipped(n: Int, m: Int): String = "移入主题 $n 条（$m 条已存在）"

    /** 成功（N=0，87 修订）：M＝全部所选（moved=0、全 skipped）——直陈事实句式，禁「已移入 0 条」失败读感。2026-11-11 精炼：「该/当前」赘词删。 */
    fun toastMovedAllExisting(m: Int): String = "$m 条已在主题中，已从列表移除"

    /** 失败（统一兜底；非 SAF 源读失败等无专属句式场景）。 */
    const val TOAST_MOVE_FAILED = "移入失败"

    /** 失败·源读（SAF 授权失效）：对齐 TOAST_APPEND_FAILED_SAF_REVOKED 冒号句式（动词失败：原因，行动指引）。 */
    const val TOAST_MOVE_FAILED_SAF_REVOKED = "移入失败：自定义目录授权可能已失效，请打开 appendo 重选文件"

    /** 失败·写入段（84(b)：目标可能已部分写入，可整体重试）。 */
    fun toastMoveFailedTargetWrite(): String = "移入失败（写入主题文档失败）"

    /** SameDocument 护栏兜底（96，设计 §24.1）：正常 UI 不可达（目标列表排除当前文档），防御路径专用。 */
    fun toastSameTopicGuard(): String = "已在当前主题中"

    /** 失败·删除段（84(b)：明示「重试安全」——内容已在目标，重试只完成移除）。 */
    fun toastMoveFailedSourceDelete(): String = "移入失败（主题已保存，从当前列表移除未完成，请重试）"

    // ---- 「移入主题」流程与校验（topic-move 设计 §9.2；T-06 增量落盘，T-08 收口）----

    /** 对话框 1/3 标题。 */
    const val DLG_MOVE_TITLE = "移入主题"

    /** 确认正文（84(d) 后果与去向；2026-11-11 换机验证话术精炼裁定：两句并一句，弃「将把…消失」冗式——specs 92 修订注）；N＝所选条数（selectedKeys.size，打开对话框时快照）。 */
    fun dlgMoveConfirmBody(n: Int, topic: String): String =
        "将 $n 条移入「$topic」，并从主列表移除（顶栏『主题』可查看）。"

    /** 对话框 1 列表末项。 */
    const val ITEM_NEW_TOPIC = "新建主题…"

    /** 对话框 2 标题 / 输入占位。 */
    const val DLG_NEW_TOPIC_TITLE = "新建主题"
    const val PLACEHOLDER_TOPIC_NAME = "请输入主题名称"

    /** 对话框 2 确认按钮。 */
    const val BTN_CREATE_TOPIC = "创建"

    /** 命名·空（对齐「内容不能为空」句式）。 */
    const val TOAST_TOPIC_NAME_EMPTY = "名称不能为空"

    /** 命名·保留字。 */
    const val TOAST_TOPIC_NAME_RESERVED = "不能用“Appendo”命名，也不能以“Appendo_”开头"

    /** 命名·非法字符。 */
    const val TOAST_TOPIC_NAME_ILLEGAL = "名称不能包含 / \\ : * ? “ < > | 等字符"

    /** 命名·超长。 */
    const val TOAST_TOPIC_NAME_TOO_LONG = "名称过长（上限 50 字符）"

    /** 同名指路（83 修订 c）：标题 / 正文 / 「移入该主题」按钮。 */
    const val DLG_SAME_NAME_TITLE = "已存在同名主题"
    fun dlgSameNameBody(x: String): String = "已存在同名主题“$x”，是否移入该主题？"
    const val BTN_MOVE_TO_EXISTING = "移入该主题"

    /** 创建文档失败（新建路径，§8.1：toast 后流程中止）。 */
    fun toastMoveFailedCreateTopic(): String = "移入失败（创建主题文档失败）"

    // ---- 主题卡片与空主题删除/恢复（topic-move 设计 §8.3/§9.2→修订二 §15.1 主题页消费；
    //      T-07 落盘，T-16 分家收口：分区标题与合并页空态常量随 §15.2 退役）----

    /** 空主题删除（§9.2）：标题（error 红，78(a) 破坏性=红）/ 正文；按钮「删除」（红）/「取消」沿既有字面。 */
    const val DLG_TOPIC_DELETE_TITLE = "删除空主题"
    fun dlgTopicDeleteBody(x: String): String = "确定删除空主题“$x”吗？此操作无法撤销。"

    /** 空主题删除失败 toast（NotEmpty 兜底同文案）。 */
    const val TOAST_TOPIC_DELETE_FAILED = "删除失败"

    /** 主题恢复注明行（86 修订，§9.2：追加在恢复确认正文末——恢复＝复制语义）。 */
    const val TOPIC_RESTORE_NOTE = "追加后主题文档中仍保留这些条目。"

    /** 主题卡片副文案（修订二 §16.2：「N 条 · 创建时间」**条数在前**，90；[timeLabel] 为调用方格式化串，
     *  弱化小字 onSurfaceVariant；唯一消费方＝主题页 TopicCard）。 */
    fun topicCardSubtitle(count: Int, timeLabel: String): String = "$count 条 · $timeLabel"

    /** 空主题副文案（§8.3：可发现性——右滑删除手势不可见，副文案「空」补位提示可删状态）。 */
    const val TOPIC_EMPTY_SUBTITLE = "空"

    // ---- 归档页空态（topic-move 设计修订二 §15.2/§16.1；T-16 落盘，分家后归档单态，C8）----

    /** 归档页整页空态两行（§15.2：沿合并前旧文案口径；合并页两区空态常量随分家退役）。 */
    const val ARCHIVE_EMPTY_TITLE = "暂无归档"
    const val ARCHIVE_EMPTY_BODY = "归档文件会显示在这里"

    // ---- 主题独立页（topic-move 设计修订二 §16.1；T-14 增量落盘，T-16 全套核对收口）----

    /** 页级空态两行（§15.1：无任何主题时的引导文案，90）。 */
    const val TOPIC_PAGE_EMPTY_TITLE = "暂无主题"
    const val TOPIC_PAGE_EMPTY_BODY = "点击右上角“＋”新建主题，或在主界面多选条目后「移入主题」"

    /** 页内新建·同名提示正文（§15.1 C5：提示非指路——主题页语境无移入动作，无「移入该主题」按钮）。 */
    fun dlgTopicPageSameNameBody(x: String): String = "已存在同名主题“$x”，请换一个名称。"

    /** 页内新建·同名提示确认按钮（C5：回命名框，输入保留可改名）。 */
    const val BTN_GOT_IT = "知道了"

    /** 页内新建成功（§15.1 新建流程行：关框＋重载）。 */
    const val TOAST_TOPIC_CREATED = "已创建"

    /** 页内新建·创建文档失败（框保持、输入保留可重试）。 */
    const val TOAST_TOPIC_CREATE_FAILED = "创建失败"

    // ---- 主题工作区屏（戊批次 T-25，设计 §22.1/§24.1；L1 骨架字面）----

    /** 顶栏同行计数小字（97(f) 计数镜像；labelSmall onSurfaceVariant）。 */
    fun topicEntryCountLine(n: Int): String = "$n 条"

    /** 读失败如实呈现（§22.1，评审 C3——禁「读失败呈空」旧例；重试按钮复用 [BTN_RETRY]）。 */
    const val TOPIC_READ_FAILED = "读取失败，请重试"

    /**
     * 工作区空态两行（§24.1）。L1 中性句：无新增钮可指（新增＝L3 T-31），TITLE 单行、
     * BODY 留空不渲染；T-31 落地后切「暂无条目／点右上角“＋”添加条目」终句（§25.4）。
     */
    /** F1（16.D 修订注一⑥，2026-11-19）退役：空态「暂无条目」行——0 条已由标题行计数表达（去重）。
     *  常量保留注记，消费方已移除。 */
    @Deprecated("F1 空态去重退役（2026-11-19）——注记保留", level = DeprecationLevel.WARNING)
    const val TOPIC_WORKSPACE_EMPTY_TITLE = "暂无条目"
    const val TOPIC_WORKSPACE_EMPTY_BODY = "点右上角“＋”添加条目"

    // ---- 主题改名词族（己批次 WB-4，104/§24.1）----

    const val DLG_TOPIC_RENAME_TITLE = "重命名主题"
    fun dlgTopicRenameBody(current: String): String = "当前名称：$current"
    const val TOAST_TOPIC_RENAMED = "已重命名"
    const val TOAST_TOPIC_RENAME_FAILED = "重命名失败"
    const val SWIPE_LABEL_RENAME = "改名"

    // ---- 条目删除词族（己批次 WB-2，102(b)(c)）----

    /** 单条删除确认（error 红＋振动，78 口径；主/题共用）。 */
    const val DLG_ENTRY_DELETE_TITLE = "删除条目"
    const val DLG_ENTRY_DELETE_BODY = "确定要删除这条内容吗？此操作无法撤销。"

    /**
     * 单条删除确认正文（specs 110）：完全相同的重复条目按 key 全删，[duplicates] 大于 1 时如实写明条数——
     * 否则「这条」与实际删掉的对不上。
     */
    fun dlgEntryDeleteBody(duplicates: Int): String =
        if (duplicates > 1) "有 $duplicates 条相同内容，将全部删除。此操作无法撤销。"
        else DLG_ENTRY_DELETE_BODY

    /** 单条删除确认按钮（error 红）。 */
    const val BTN_DELETE = "删除"
    const val TOAST_ENTRY_DELETED = "已删除"
    const val TOAST_ENTRY_DELETE_FAILED = "删除失败"

    /** 批量删除确认（明示 N，97(d)/102(c)）。 */
    fun dlgBatchDeleteBody(n: Int): String = "将删除所选 $n 条条目。"

    // ---- 主题归档词族（己批次 WB-1，设计 §7 定稿）----

    /** 主题二选一框「归档并清空」一句：一层明示作用域与清空后果（§5.2／§7；specs 102(g)、103）。 */
    fun dlgTopicArchiveClearBody(n: Int, topic: String): String = "将备份并清空主题「$topic」的 $n 条。"

    /** 主题二选一框「只归档」一句：一层明示作用域，写明条目保留（§5.2／§7）。 */
    fun dlgTopicArchiveOnlyBody(n: Int, topic: String): String = "将备份主题「$topic」的 $n 条（条目保留）。"

    /** 主题归档并清空成功（含指路，§7）。 */
    fun toastTopicArchivedAndCleared(topic: String): String = "已备份并清空主题「$topic」，可在归档管理查看"

    /** 主题新增成功（目的地标识，102(d)/97(c)）。 */
    fun toastAppendedToTopic(name: String): String = "已追加到「$name」"

    /** 主题只归档成功。 */
    fun toastTopicArchived(topic: String): String = "已备份主题「$topic」"

    /** 非空主题右滑钳 0 指路（会话级一次性）。 */
    const val TOAST_TOPIC_DELETE_GUIDE = "清空主题后方可删除"

    // ---- 共享对话框词族（己批次 WA-2 抽取随入）----

    /** 编辑/输入对话框标题（抽取常量化——原 MainScreen 直写）。 */
    const val DLG_EDIT_TITLE = "编辑条目"
    const val DLG_INPUT_TITLE = "手动输入内容"

    /** 手动输入占位符（常量化——原直写「请输入要追加的内容」）。 */
    const val PLACEHOLDER_INPUT = "请输入要追加的内容"

    /** 「添加到日历」按钮（16.C 承接提醒；编辑/输入对话框主操作位共用）。 */
    const val BTN_ADD_TO_CALENDAR = "添加到日历"

    // ---- 移出/转移（戊批次 T-26，设计 §21.2/§24.1；96/100 定稿字面）----

    /** 工作区多选 bar 钮一（96 钉死；禁裸「移入主题」——§21.2）。 */
    const val BTN_MOVE_OUT = "移出到主列表"

    /** 工作区多选 bar 钮二（96 钉死）。 */
    const val BTN_MOVE_TO_OTHER = "移入其他主题"

    /** 移出确认去向句（96 分场景）。 */
    fun dlgMoveOutConfirmBody(n: Int): String = "将 $n 条移出到主列表。"

    /** 转移确认去向句（96 分场景；源/目标主题名语境）。 */
    fun dlgTransferConfirmBody(n: Int, target: String, source: String): String =
        "将 $n 条移入「$target」，并从「$source」移除。"

    /** 移出成功（M=0 简形，100）。 */
    fun toastMovedOutCount(n: Int): String = "移出到主列表 $n 条"

    /** 移出成功（M>0，100 主模板）。 */
    fun toastMovedOutSkipped(n: Int, m: Int): String = "移出到主列表 $n 条（$m 条已存在）"

    /** 移出成功（N=0，100）——「已从主题移除」源语境句。 */
    fun toastMovedOutAllExisting(m: Int): String = "$m 条已在主列表中，已从主题移除"

    /** 转移成功（N=0 专用，100/评审 E4——不得复用 toastMovedAllExisting：源＝主题时其句为事实错误）。 */
    fun toastMovedAllExistingTransfer(m: Int, target: String, source: String): String =
        "$m 条已在「$target」中，已从「$source」移除"

    /** 移出失败（100 统一兜底）。 */
    const val TOAST_MOVE_OUT_FAILED = "移出失败"

    /** 移出失败·目标读（SAF 授权失效变体，A10——冒号句式对齐既有移入 SAF 变体）。 */
    const val TOAST_MOVE_OUT_FAILED_SAF = "移出失败：自定义目录授权可能已失效，请重新选择文件"

    // ---- 归档清空合并（topic-move 设计修订二 §16.1；T-15 增量落盘，T-16 全套核对收口）----

    /** 网格第四格按钮（§15.3：与「复制全部/分享全部」同款形态，点击触发；旧长按清空退役）。 */
    const val BTN_CELL_ARCHIVE = "归档"

    /** 二选一对话框标题（§15.3 C6：默认色——路径选择非破坏）。 */
    const val DLG_ARCHIVE_TITLE = "归档"

    /** 二选一对话框正文（§15.3：N＝entryCount 实时值，88 数字透明口径）。 */
    fun dlgArchiveBody(n: Int): String = "将把已收集的 $n 条全部备份为归档文件。"

    /** 路径一「归档并清空」（78(a) 破坏性警示下沉至此按钮=error 红填充；默认焦点，93）。 */
    const val BTN_ARCHIVE_AND_CLEAR = "归档并清空"

    /** 路径二「只归档，保留列表」（78(b) 备份非破坏=primary；需求 12 快照语义）。 */
    const val BTN_ARCHIVE_ONLY = "只归档，保留列表"

    /** 只归档成功（§16.1：现状字面去「: 」常量化）。 */
    fun toastArchivedTo(name: String): String = "已归档到 $name"

    /** 归档并清空成功（C6 双 toast 归并：备份去向＋清空结果一句说完，信息零丢失）。 */
    fun toastArchivedAndCleared(name: String): String = "已归档到 $name，已清空"

    /** 只归档失败。 */
    const val TOAST_ARCHIVE_FAILED = "归档失败"

    /** 归档并清空·归档失败（TD-017：失败不得清空，94(d) 断言）。 */
    const val TOAST_ARCHIVE_FAILED_CLEAR_KEPT = "归档失败，未清空"

    /** 归档并清空·清空段失败（明示备份安全）。 */
    const val TOAST_CLEAR_FAILED_ARCHIVED = "清空失败（归档已保存）"

    /** 触发守卫（§15.3：主列表 0 条点击 → toast 不开框；现状字面常量化）。 */
    const val TOAST_NOTHING_TO_ARCHIVE = "暂无内容可归档"

    /** 首次指路后缀（§15.4 U1：拼接在移入成功 toast 之后，单 toast 原则）。 */
    // 复审#7：首次移入指路兼告知「复制全部」不含已移入条目（发现性，会话级一次性）
    const val firstMoveGuideSuffix = "，可在顶栏『主题』查看；复制全部需在各主题内操作"

    // ---- 归档／主题恢复（架构评审批次一：恢复下放 IO 后文案入常量，字面不变）----

    const val DLG_RESTORE_TITLE = "追加到当前文档"
    fun dlgRestoreBody(sourceLabel: String, sourceName: String, entryCount: Int): String =
        "确定要将" + sourceLabel + " " + '"' + sourceName + '"' + " 中的 " + entryCount + " 条内容追加到当前文档吗？"

    /** 源里没有条目时的反馈。 */
    const val TOAST_RESTORE_SOURCE_EMPTY = "归档为空，无需追加"

    /** 通用「取消」。 */
    const val BTN_CANCEL = "取消"

    // ---- 读失败与数据文件访问（架构评审批次一，specs 108、TD-075）----

    /** 读类动作（复制全部／分享全部／归档／打开文件）读不到数据文件时的反馈——读不到 ≠ 没内容。 */
    const val TOAST_READ_FAILED = "读取失败"

    /** 复制全部／分享全部的既有四则，入常量。 */
    const val TOAST_NOTHING_TO_COPY = "暂无内容可复制"
    const val TOAST_COPY_FAILED = "复制失败"
    const val TOAST_NOTHING_TO_SHARE = "暂无内容可分享"
    const val TOAST_SHARE_FAILED = "分享失败"

    /** 数据文件访问失效对话框（TD-021 标题沿用；specs 108 修订正文与触发时机）。 */
    const val DLG_SAF_INVALID_TITLE = "数据文件访问已失效"

    /**
     * 失效对话框正文：原因须涵盖应用更新、重装、换机三种触发；对「文件已被移动或删除」措辞两可
     * （不能再说「数据仍在原文件中」）；不用「本机系统行为」这类说法。
     */
    const val DLG_SAF_INVALID_BODY =
        "自定义目录的数据文件暂时无法访问。常见原因：应用更新、重装或更换设备后访问授权失效，或文件已被移动、删除。" +
            "\n\n重新选择原来的文件即可恢复访问；也可以改用应用默认文件。"

    const val BTN_RESELECT_FILE = "重选文件"
    const val BTN_FALLBACK_DEFAULT = "回退默认"

    /** 主界面失效态（内容区取代列表与空态）：自定义目录与默认模式各一句，附各自的出口。 */
    const val PANEL_SAF_UNAVAILABLE = "自定义目录的数据文件暂时无法访问"
    const val PANEL_READ_FAILED = "读取数据文件失败"
    const val BTN_PICK_FILE = "重新选择文件"

    /** 重选文件校验不过（specs 108(a)）：配置不变。 */
    const val TOAST_FILE_NOT_WRITABLE = "该文件不可写，未切换"

    /** 菜单「自定义目录」二选一（来路可回：回退默认后仍能经此选回任一既有文件）。 */
    const val MENU_CUSTOM_DIR = "自定义目录"
    const val DLG_STORAGE_CHOOSER_BODY = "选择已有的数据文件，或新建一个。切换后主列表显示所选文件的内容。"
    const val BTN_OPEN_EXISTING_FILE = "打开已有文件"
    const val BTN_CREATE_NEW_FILE = "新建文件"

    /** SAF 软恢复发生时的透明提示（specs 46；默认模式不发生）。 */
    const val TOAST_RECOVERED_FROM_BACKUP = "检测到上次异常退出，已从备份恢复，请检查近期改动"

    /** 菜单项：经外部查看器打开当前数据文件（低频路径，见根 CLAUDE.md「用户使用习惯」）。 */
    const val MENU_OPEN_FILE = "打开文件"

    /** 首启存储引导首句（specs 111：只对主列表数据作承诺）。 */
    const val SETUP_GUIDE_LEAD =
        "建议将数据文件保存在外部存储位置，这样重装应用后主列表的数据不会丢失。移入主题的条目和归档保存在应用内，卸载会清除。"
}

# UI 层目录说明 (`ui/`)

## 目录职责

UI 层，包含所有 Compose 界面组件。采用 Jetpack Compose + Material 3 构建。

## 关键文件

| 文件 | 职责 | 复杂度 |
|------|------|--------|
| `MainScreen.kt` | 主页面：笔记列表、2x2 操作网格（手动输入/复制全部/分享全部/归档）、多选模式与移入主题、归档二选一对话框、输入/编辑/关于/外观选择对话框、首启存储引导、文件轮询刷新、数据文件失效态与切换入口（失效对话框、菜单「自定义目录」二选一）。归档编排与 `ArchiveOutcome` 在 `ArchiveFlow.kt` | 高 |
| `StorageAccess.kt` | 数据文件访问判定的纯函数：可读／默认模式读不到／自定义目录读不到（决策表见 `docs/architecture.md` §4.1）。界面只执行判定 | 低 |
| `StorageUnavailablePanel.kt` | 失效态面板：一句说明＋出口（自定义目录＝重新选择文件、回退默认；默认模式＝重试）。无状态 | 低 |
| `EntryListScreen.kt` | 可复用笔记列表组件：条目卡片、滑动删除、长按复制、点击编辑、多选勾选；`headerSlot` 参数＝随列表滚动的头部槽（v1.6.1 工作区标题行消费，主宿主不传零变化）；滑动删除回调传整条，宿主按 `entryKey` 寻址 | 中 |
| `ArchiveListScreen.kt` | 归档管理页：归档卡片、滑动删除/追加恢复（去重）——v1.4 分家后仅整文件归档（主题在 `TopicListScreen`）；`ArchiveEntryKind` 枚举定义留驻本文件 | 中 |
| `ArchiveDetailScreen.kt` | 归档详情页：复用 EntryListScreen（只读模式） | 低 |
| `TopicListScreen.kt` | 主题独立页（v1.4，`topics` 路由）：主题卡片（彩色首字标）、页内新建（同名提示）、空主题右滑删除、左滑改名（v1.6.0 起；此前的左滑恢复已退役） | 中 |
| `SwipeCard.kt` | 滑动手势骨架共用组件（v1.4）：offset/120dp 阈值/方向背景指示（右滑红＝删除，左滑绿＝恢复或改名）/禁删钳 0；平面卡（elevation 恒 0，v1.4 换机验证视觉裁定，层级靠页面底色分层）；`ArchiveCard`/`TopicCard` 为薄包装；`performVibration` internal 共享 | 中 |
| `TopicBadge.kt` | 主题首字标色板派生纯函数（v1.4）：`deriveBadgePalette`/`contentColorFor`/`badgeIndex`/`firstGrapheme`，全 JVM 可测 | 低 |
| `MultiSelect.kt` | 多选选中集维护纯函数（`retainedSelection`）＋多选态 contextual 顶栏（`onMoveIn` 可空缺省——工作区不经移入流程，只经 action 槽注入自己的按钮）；`LinkEntry.entryKey` 扩展属性 | 低 |
| `TopicMoveDialogs.kt` | 移入主题流程对话框：目标选择/新建命名/同名确认/确认（含失败重试态）/多选长按预览 | 中 |
| `EntryEditDialog.kt` / `EntryInputDialog.kt` | 无状态共享对话框（草稿提升宿主、onSave 单源、日历时序归宿主；MainScreen/工作区两消费方） | 低 |
| `EntrySaveOps.kt` | 共享写盘/出口小件：`tryEditSave`（按条目 key 保存）/`tryAppend`/`copyToClipboard`/`validationToast`——两宿主写盘与复制样板单源 | 低 |
| `ArchiveFlow.kt` | 归档共享编排（`runArchive` 调 `util.ArchiveTransaction` 单次持锁完成读源、写归档、清空；`ArchiveWordbook`/`ArchiveChoiceDialog`/`ArchiveOutcome`/决策映射；主/题两消费方 onCompleted 差异化善后） | 中 |
| `MoveFlow.kt` | 三动词（移入/移出/转移）状态 holder＋`MoveOutcomeMapping` 全组合（guideSuffix 承载首次指路）＋共享执行编排 `executeMove`（返 `Job?`、防重入、取消不复位 executing——批次二收口两宿主）＋重载后对账纯函数 `reconcileAfterReload` | 中 |
| `TopicWorkspaceScreen.kt` | 主题工作区（编辑/删除/批量/新增/复制/分享/归档；与主界面同权；topic_workspace 路由）；v1.6.1 顶栏下方全宽标题行（随列表滚动＋titleCount 防闪计数） | 高 |
| `ArchiveRestore.kt` | 归档恢复：确认框＋`restoreFromFile`（经 `appendMissingEntries` 一次写入、全有或全无，在 IO 线程）＋toast 映射；归档页消费（主题恢复入口已随 v1.6.0 退役） | 中 |
| `Microcopy.kt` | 微文案常量源：追加/保存/复制反馈＋移入主题词族＋归档二选一词族＋读失败与数据文件访问失效词族 | 低 |
| `LinkEntry.kt` | UI 层条目模型：`timestamp`＋`content`，派生 `timestampDisplay`；寻址用 `entryKey`（时间戳＋内容） | 低 |
| `AppColors.kt` | ~~全局颜色常量~~ **已删除（v1.3）**：迁移为 `ui/theme/Theme.kt` 语义色（`MaterialTheme.colorScheme.primary`/`.error` + `successColor` 扩展），详见 `theme/CLAUDE.md` | — |
| `ToastUtils.kt` | 自定义 Toast：反色药丸（v1.4 视觉裁定——随应用主题反转，近不透明；ThemePreferences 偏好＋系统夜间同 Compose 解析规则），兼容旧版 Android | 低 |
| `StateSavers.kt` | 状态保全 Saver 六枚（含编码原语 `NullableStringSaver`；`NullableEntryKeySaver` 按 key 保全编辑草稿归属与待删除条目；另有 `TopicListScreen` 局部 `CreateStepSaver`）——**纯核心禁 import android.\***（JVM 假绿围栏），容量守卫确定性截断 | 低 |
| `SafeFocus.kt` | 对话框恢复开态防崩：`requestFocusSafe`（等一帧＋runCatching——重建恢复帧 FocusRequester 晚挂载竞态） | 低 |
| `theme/`（子包） | 主题基础设施（v1.3）：`AppendoTheme` 双色板、`success` 扩展色、`ThemeMode` 三态、状态栏同步——见 `theme/CLAUDE.md` | 中 |

## 页面入口

（触发方式导读；路由图与路径参数约定以 `docs/architecture.md` §1.2 为准，不在此复制。）

- MainScreen 顶栏「主题」（浏览态常驻含 0 条；多选态隐藏）→ TopicListScreen → 点击主题卡片 → TopicWorkspaceScreen（可编辑工作区）
- MainScreen 菜单「归档管理」→ ArchiveListScreen → 点击归档卡片 → ArchiveDetailScreen（只读）
- 网格「归档」（第四格）→ 二选一对话框：「归档并清空」／「只归档，保留列表」（不导航，入口唯一）
- 菜单其余项：「打开文件」→ 外部查看器（数据文件读不到时提示「读取失败」）；「自定义目录」→ 先选「打开已有文件」或「新建文件」；「外观」→ 三态对话框；「关于」→ 对话框
- 数据文件读不到：内容区显示失效面板；自定义目录首次发现时弹「数据文件访问已失效」对话框（重选文件／回退默认／关闭）

## 数据模型

```kotlin
// LinkEntry.kt 中定义（v1.1 从 MainScreen 拆出），由 util/ParsedEntry 映射而来
data class LinkEntry(
    val timestamp: String,  // 完整时间戳串（新条目毫秒级 .SSS，旧条目秒级）；只用于排序与显示
    val content: String     // 还原后的用户原文（ZWSP 已剥离）
) {
    val timestampDisplay: String = EntryParser.displayTimestamp(timestamp) // UI 渲染只显这个
}
// 条目寻址一律用 LinkEntry.entryKey（util.EntryKey：时间戳＋内容，MultiSelect.kt）——时间戳会重复，不能单独作标识
```

## 核心交互模式

| 操作 | 触发方式 | 行为 |
|------|---------|------|
| 复制单条 | 长按条目卡片 | 复制该条目内容到剪贴板，触感反馈 |
| 编辑条目 | 点击条目卡片 | 弹出编辑对话框，按条目 key（时间戳＋内容）`updateEntry` 保存，时间戳不变；同时间戳的另一条不受影响 |
| 删除条目 | 右滑条目卡片 | 弹出确认对话框，按 key 删除；内容完全相同的重复条目一并删除（确认框写明条数） |
| 复制全部 | 点击"复制全部"按钮 | 复制格式化纯文本（经 parse＋`formatForExport`：秒级时间戳＋内容，无结构标记、无 ZWSP）；读不到数据文件时提示「读取失败」 |
| 分享全部 | 点击"分享全部"按钮 | 系统分享，文本同「复制全部」 |
| 归档 | 点击网格"归档"按钮（第四格） | 弹出二选一：「归档并清空」＝先备份为归档文件再清空／「只归档，保留列表」＝仅生成归档副本、主列表不动（v1.4 起替代长按"清空"）；读源、写归档、清空在同一次持锁内完成，读不到或归档失败绝不清空 |
| 移入主题 | 顶栏多选图标进入多选态，勾选后点"移入" | 组合事务先写主题文档后删源条目；失败对话框保持可重试；成功/去重计数透明 |
| 主题页 | 顶栏"主题"图标 | 点击进工作区、长按复制全文、左滑改名、空主题右滑删除（非空右滑钳 0 并一次性指路） |
| 手动输入 | 点击"手动输入"按钮 | 弹出输入对话框，追加到文件（可「添加到日历」——先追加后跳日历）；自定义目录下追加失败＝toast「追加失败」、输入框收起、重弹失效对话框，草稿保留 |
| 添加到日历 | 详情对话框/输入对话框主按钮区 | ACTION_INSERT 单向预填系统日历（先保存/追加再跳日历） |
| 归档恢复 | 左滑归档卡片 | 按时间戳\|内容去重后一次写入当前文档（全有或全无），原时间戳保留 |

## EntryListScreen 复用设计

`EntryListScreen` 是跨场景复用的列表组件，通过参数控制行为：

- **MainScreen 使用**：传入 `readOnly = false`，启用滑动删除与点击编辑；`listState` 参数由 MainScreen 传入
- **TopicWorkspaceScreen 使用**：传入 `readOnly = false`；`headerSlot` 传标题行
- **ArchiveDetailScreen 使用**：传入 `readOnly = true`，禁用滑动删除（标题＝归档名）

## 文件刷新机制

2 秒轮询、SP 逻辑 mtime、写后通知等刷新语义是系统级现状，只在 `docs/architecture.md` §6.1/§6.3 维护（含写入刷新全景图）。UI 侧纪律（批次二起）：主文件句柄一律经 `data.openCurrentDocument` 取得——写盘成功由句柄回调自动触碰刷新键，新增写入路径**不须**手工补调；主题文档句柄不带通知、不得误刷主列表；切换数据文件与回退默认后仍主动清键并刷新。

## 依赖关系

```
MainScreen → data/FileRepository（isUsingSAF／清刷新键／归档文件名）＋data.openCurrentDocument（当前数据文件句柄，自带写后通知）
           → data/TopicRepository（移入主题目标列表/新建/首次指路旗标）
           → ui/MoveFlow 共享编排 executeMove（移入组合事务）＋reconcileAfterReload（重载后对账）
           → util/MarkdownFileOperations、FileBasedMarkdownFile（移入目标＝主题文档句柄）、EntryKey
           → util/ArchiveTransaction（经 ui/ArchiveFlow）
           → util/CalendarEntryMapper、CalendarLauncher（添加到日历）

TopicWorkspaceScreen → data.openCurrentDocument（移出目标＝主文件）、data/FileRepository、data/TopicRepository
                     → util/FileBasedMarkdownFile（主题文档）、EntryKey
                     → ui/MoveFlow 共享编排（移出/转移事务）与对账、ui/ArchiveFlow、EntryListScreen、EntryEditDialog、EntryInputDialog

ArchiveListScreen → data/FileRepository、data/ArchiveRepository
                  → ui/EntryListScreen（共享组件）、ui/SwipeCard、ui/ArchiveRestore

TopicListScreen → data/FileRepository、data/ArchiveRepository、data/TopicRepository
                 → ui/SwipeCard（主题卡）、ui/TopicMoveDialogs（NewTopicNameDialog 复用）、ui/TopicBadge（首字标）

ArchiveDetailScreen → ui/EntryListScreen（只读模式）
```

## 扩展指南

- **添加新页面**：创建新的 `@Composable` 函数，在 `MainActivity.AppendoNavHost` 注册路由（路径参数由 Navigation 解码一次，接收侧不要再解）
- **修改列表样式**：修改 `EntryListScreen` 的 `EntryCard` 组件
- **添加新交互**：在 `EntryListScreen` 添加新回调参数，注意 `readOnly` 模式下的行为
- **添加新按钮**：在 `MainScreen` 的按钮区域（2x2 Row 布局）中添加
- **修改数据文件失效态**：判定只改 `StorageAccess.kt` 的纯函数并补 `StorageAccessDecisionTest`；不要在界面里缓存存储模式或 URI
- **修改颜色主题**：修改 `ui/theme/Theme.kt` 的 `Palette`（同步 `res/values/colors.xml` 状态栏色）；取色一律经 `MaterialTheme.colorScheme` / `successColor` 扩展

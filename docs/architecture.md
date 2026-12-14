# Appendo 架构文档

> **本文定位（维护规则，任何修订须遵守）**：本文面向**人类程序员**，服务三个用途——
> 1. **学习**：理解系统现状与设计理由（"是什么、为什么"）；
> 2. **评审（review）**：作为代码评审依据——用 §3/§4 的不变量与 §11 的清单核对改动；
> 3. **验收**：作为功能验收依据——用 §12 的验收手段逐项验证。
>
> 因此本文是"现在的系统长什么样"的**唯一权威来源**，人与 AI 共用（AI 不另设架构文档）；内容须与代码一致，不一致时以代码为准并**回头修订本文**；只写"是什么、为什么"，不写过程史（历史见 [design.md](./design.md)、[design/](./design/)、[specs.md](./specs.md)）；结论可核验（引用 `文件#符号`，不引行号）。图表用 Mermaid 表达（GitHub/GitLab 原生渲染；VS Code 预览需较新版本或 Mermaid 插件）；交互式全景与批次二改动可视化见单文件附图 [architecture-map.html](./architecture-map.html)（非权威源，以本文为准）。

**编号图例**（正文引用的内部编号体系）：

| 编号 | 含义 | 定义处 |
|---|---|---|
| `TD-xxx` | 技术债编号 | [plans/debt-tracker.md](./plans/debt-tracker.md) |
| `K-x` | 代码级已知问题 | 本文 §8.1 |
| `specs NNN` | 需求/修订条款号 | [specs.md](./specs.md) 对应条目（正文引用处均附内容摘要） |
| `TC-xxx` | 测试用例编号 | [test-cases.md](../qa/test-cases.md) |
| 批次案号（如 `N-4`、`F1`、`C-1`） | 某版本质量/修缮批次内的案例号 | 对应批次的设计/计划文档（正文随文标注） |

## 修订记录

| 日期 | 变更人 | 变更摘要 |
|------|--------|---------|
| 2026-08-31 | Yiyue + Claude | 初版（v1.2.0 源码逐文件核实的现状快照，收敛此前散落的架构知识）；三轮多角色评审修正事实错误；定位为学习/评审/验收三用途并新增 §11/§12；v1.2.1 技术债批次（TD-010~015）落地同步 |
| 2026-09-01 | Yiyue + Claude | 四项产品决策落地（§9 ADR：输入不 trim／allowBackup 拥抱云备份／旧数据首启一次性迁移／贪睡漂移取舍） |
| 2026-09-02 | Yiyue + Claude | v1.2.2 收尾：K10~K13 修复与真机验收同步（含 TD-021 SAF 授权失效自愈）；TD-022 决策维持现状 |
| 2026-09-17 | Yiyue + Claude | v1.3 主题功能（需求 48~56）同步：`ui/theme`、`theme_mode` 键；浅色对比度取舍登记 TD-023 |
| 2026-11-06 | Claude | v1.4「移入主题＋主题 IA 分家＋归档清空合并」同步：§1.2/§2/§3.3/§3.5/§3.6/§4.2/§6 与 §11 SP 键清单 |
| 2026-11-23 | Claude | v1.6.1 质量批同步：新增 §6.4 UI 状态保全；§7 补三测试类（JVM 用例 246→270）；细节权威＝workspace-completion-design.md 与 td-051-state-hoisting-design.md |
| 2026-11-24 | Claude | 面向人类程序员的可读性修订：内部编号引用自足化（specs/批次条款号降为括号附注）；§1.1 分层图重绘（清提醒组件残留）、§1.2 增导航路由图、§3.5 增事务时序图并修正事务通用化现状（六分类）、§6.1 增写入刷新数据流图；§2 模块地图补 MoveFlow/EntrySaveOps/StateSavers/SafeFocus/RefreshGuard；修正 ArchiveOutcome/archiveActionFor 迁址（MainScreen→ArchiveFlow，§2/§4.2）与 §8.1 K3/K4/K5/K9 过期状态；清理 v1.5.0 提醒退役残留（§3.3/§8.3/§9/§11/§12）；修订记录压缩 |
| 2026-11-24 | Claude ＋ 三方评审 | 三方评审修复批（新工程师/架构师/资深工程师并行，用户拍板范围）：§2 拆一行一文件＋视觉裁定入 §9 ADR＋版本注记只留共存形态；接口枚举改指向源文件（补 appendReturningTimestamp/deleteEntries/existsCheckDefinitive）；头部编号图例；§3.1 拆条、§3.3 两不变量精确化、§3.5 补归档创建入口/复制语义/兜底；§4.2 写读路径分组＋退化分支限定、§4.4 去退役语境；§6.2 墓碑升标题级、§6.3 补工作区移出写点、§6.4 Saver 计数修正（六枚）；§10 补三行路由、§11 补两组盲区、§12 补三验收行＋状态列瘦身；维护约定两级化；文末立包级 CLAUDE.md 分工规则（系统级现状只在本文维护） |
| 2026-11-25 | Claude | 图表专业化（用户要求）：§1.1 分层图/§1.2 导航路由/§3.5 事务时序/§6.1 写入刷新四张 ASCII 图改 Mermaid（flowchart/sequenceDiagram，语义不变）；头部维护规则加图表渲染说明；design.md 与 design/ 的 ASCII 图属历史归档不动 |
| 2026-11-26 | Claude | 架构评审批次一「数据完整性修缮」同步（设计 `design/data-integrity-design.md`）：§1.1/§1.2 句柄取用点与分享接收三则；§2 模块地图增 `SafDocumentIo`／`ArchiveTransaction`／`ShareIntake`／`StorageConfig`／`StorageAccess`／`StorageUnavailablePanel`；§3.2 寻址改 `EntryKey`、重复时间戳后果改写、单调策略两项修正；§3.5 恢复与归档改单次持锁、主题「左滑恢复」更正为改名；§4.1 取用点与主界面失效态、§4.2 SAF 写入协议与恢复判定重写、§4.4 补读失败消费方；§6.1/§6.3 线程与写点更正；§6.4 Saver 计数；§7 测试清单与发布形态；§8.2/§8.3 用户约束改写；§9 增五条决策；§10/§11/§12 随动 |
| 2026-11-30 | Claude | 架构评审批次一真机验收回填：§8.1 K12 补「覆盖安装不清授权」实测注、新登记 TD-094／095／096；§8.2 SAF 软恢复条加开发者注（提示不可靠，TD-095；README 未改）；§12 状态列按 2026-11-27、11-30 两天的执行更新，补设备通道说明（RMX3560 上 `run-as` 读不了外部私有目录、改走 `adb backup`；写入窗口内中断的配方） |
| 2026-12-01 | Claude | 架构评审批次一验收缺陷修复同步（TD-094／095／096）：§4.2 读路径「已恢复」一格与新增的「提示归属」段；§6.4「已知缺口」改为「不保存项的重载／重推导」；§7 用例数 366→382；§8.1 待办段、§8.2 开发者注、§11 清单两条、§12 三行随动（修复后的真机回归待补） |
| 2026-12-02 | Claude | 验收缺陷修复的真机回归回填：§8.1 与 §8.2 开发者注、§12 的 SAF 模式／归档／UI 状态保全／qa 包隔离／构建五行，把「待复验」改成通过（8 条腿、回滚与提示 12/12） |
| 2026-12-02 | Claude | 路径随动（文档清理）：§7、§12 两处指向批次一计划的指针改指 `plans/completed/`（该计划已归档） |
| 2026-12-02 | Claude | v1.6.2 发布：版本 1.6.1／14 → 1.6.2／15（qa 包 1.6.2-qa）；§12 增「归档删除」一行（TC-023 首次真机通过），「单元回归」「构建」两行补发布前的重跑 |
| 2026-12-03 | Claude | 建立测试子项目 `qa/`：用例文件 `docs/test-cases.md` → `qa/test-cases.md`（图例 TC-xxx 指向随动），真机驾驭库、批次一验收脚本与发布核对脚本自仓库外收进版本管理；§7 表增「真机验收（qa 包）」「正式包核对」两行并补两条命令；§10「加新测试」拆成 JVM／真机两行；§12 设备通道说明补指向 `qa/`。应用代码未动 |
| 2026-12-07 | Claude | 架构评审批次二「当前文档单点归属与存储重构」同步（设计 `design/batch2-refactor-design.md` v0.2 定稿）：§1.1 依赖收窄（ArchiveTransaction/BaseMarkdownFile 不依赖 Android）；§2 增 `BaseMarkdownFile.kt`／`FileBasedDocumentIo.kt` 两行并改写接口/工厂/两实现/两缝/两事务/StorageConfig/MoveFlow/MultiSelect/ShareReceiver 各行；§3.5 时序图步骤 ⓪③ 改走 documentIdentity／readExistingOrNull；§4.1 分享入口合流到唯一取用点、易漏成员换中性契约；§4.2 恢复件摘要命名＋两阶段双前缀判定；§4.3 锁收口进基类模板；§6.1 边标签、§6.3 写后通知替代手工补调；§7 用例 433／37 类＋四个新测试类；§8.1 批次二落地状态；§11 两条随动。真机受影响面回归待执行 |
| 2026-12-03 | Claude | 头部增交互式可视化附图指针 [architecture-map.html](./architecture-map.html)（非权威源，覆盖全景、八条链路、批次二改动影响图与测试子项目视图） |

---

## 1. 系统概览

appendo 是一个极简 Android 速记应用：通过系统分享或手动输入收集文字，全部追加到一个 Markdown 文件里；支持条目编辑/删除、归档、主题工作区、添加到日历（v1.5.0 起应用内提醒退役，日历承接）。

核心设计判断：**Markdown 文件是唯一数据源（source of truth）**。没有数据库、没有 ORM——条目即文件里的文本块，时间戳标题行既是边界也决定排序；条目的标识是「时间戳＋内容」（`EntryKey`，§3.2）。整个系统的复杂度都源于把"一个人类可读的文本文件"当数据库用时必须回答的问题：

- 用户内容可能长得像条目边界 → 用零宽空格隔离（§3.3）
- 两个 Activity 会并发写 → 全局锁 + 原子写（§4）
- 文件可能被系统杀进程写到一半 → 原子写/软恢复（§4.2）
- 数据文件可能访问不了（换机后自定义目录的授权失效）→ 主界面进失效态、由用户选出口，不自动回退（§4.1）

### 1.1 分层与依赖方向

```mermaid
flowchart TD
    ACT["Activity 层（入口，业务基本下沉到子包）<br/>MainActivity（Compose 导航宿主）· ShareReceiverActivity（分享写入，无 UI）"]
    UI["ui/（Compose 界面＋状态持有）<br/>MainScreen · EntryListScreen · TopicWorkspaceScreen …"]
    DATA["data/（存储偏好与归档/主题管理）<br/>FileRepository · ArchiveRepository · TopicRepository · ThemePreferences"]
    UTIL["util/（纯逻辑核心，不碰 Android UI，多数可纯 JVM 单测）<br/>EntryParser（条目知识唯一收敛点）· MarkdownFileOperations 接口＋FileBased/Saf 两实现 · CalendarEntryMapper / DuplicateHintThrottle …"]

    ACT --> UI
    UI --> DATA
    UI --> UTIL
    DATA --> UTIL
```

依赖规则（实际代码遵循）：

- **util 不依赖 ui / data**（`EntryParser`、`CalendarEntryMapper`、`DuplicateHintThrottle` 全是纯函数/纯数据；`FileBasedMarkdownFile` 与 `SafMarkdownFile` 的 I/O 各经 `FileBasedDocumentIo`／`SafDocumentIo` 缝——`android.content`/`androidx.documentfile` 只出现在两缝的生产实现里，两个算法类仅余 `android.util.Log` 调试日志；`ArchiveTransaction`、`BaseMarkdownFile`、`TopicMoveTransaction` 完全不依赖 Android，2026-12-07 批次二起）。
- ui / data → util 单向依赖。util 内部被共享的除 `EntryParser` 外，还有 `MarkdownFormatter` 常量。
- `ui.MainScreen` 直接拿 `MarkdownFileOperations` 句柄做读写——句柄经 `data.openCurrentDocument` 按持久化配置现取，不缓存在界面里（§4.1）；**没有 ViewModel、没有 Repository 中间层**。这是刻意保留的简单性（也是已知债务，见 §8 与 debt-tracker TD-008）。

### 1.2 双 Activity

| Activity | 职责 | 要点 |
|---|---|---|
| `MainActivity` | Compose 导航宿主（路由图见下） | — |
| `ShareReceiverActivity` | 接收 `ACTION_SEND`（text/plain），IO 协程里写入后 Toast + `finish()`。只接收 `EXTRA_TEXT` 里的文本：分享的是文件（只有 `EXTRA_STREAM`）不写入、提示「不支持接收文件，未追加」（判定见 `util/ShareIntake`）；配置变更重建出的实例直接收尾，不重复追加 | `noHistory` + `excludeFromRecents` + 空 taskAffinity，用户无感 |

导航路由（`MainActivity#AppendoNavHost`；带参数路由：`topic_workspace/{filePath}`、`archive_detail/{filePath}`。路径由发送侧 `Uri.encode` 一次，Navigation 对 String 类型的路径参数解码一次——**接收侧不要再解**，多解一次会把名字里的字面「%」解坏）：

```mermaid
flowchart LR
    MAIN["main<br/>MainScreen（主页）"]
    TOPICS["topics<br/>TopicListScreen（主题独立页）"]
    WS["topic_workspace<br/>TopicWorkspaceScreen（工作区，与主界面同权可编辑）"]
    AL["archive_list<br/>ArchiveListScreen（归档列表）"]
    AD["archive_detail<br/>ArchiveDetailScreen（只读详情）"]

    MAIN -- "顶栏「主题」" --> TOPICS
    TOPICS -- "点击主题" --> WS
    MAIN -- "菜单「归档管理」" --> AL
    AL -- "点击归档" --> AD
```

（`archive_detail` 的 kind 路由参数保留但恒缺省＝归档——主题详情路径已随 v1.5 工作区承接而退役。）

两 Activity 同进程（manifest 无 `android:process`），这是 `FileOperationLock` 进程内锁有效的前提。

为什么是两个 Activity：分享接收是独立、无需 UI 的动作——独立 Activity 不干扰主界面导航栈，`noHistory` 用完即弃；且它不经 Compose 直接写文件，是刻意保留的简洁快路径。

## 2. 模块地图

每文件一行的导航地图（职责一句话；细节以文件头 KDoc 与对应小节为准）。新增文件＝在此加一行。

**根包（入口）**

| 文件 | 职责 |
|---|---|
| `MainActivity.kt` | Compose 导航宿主（路由图见 §1.2）；持有主题三态 State、冷启动窗口主题 |
| `ShareReceiverActivity.kt` | 分享接收写入（`ACTION_SEND`，IO 协程）——两条分支都经 `data.openCurrentDocument` 取句柄（失效时清配置后显式传默认 `StorageConfig`，不再直接实例化实现类）；无 Application 子类（通知渠道随提醒子系统退役删除） |

**`util/`（条目与文件协议层——纯逻辑核心，多数可纯 JVM 单测）**

| 文件 | 职责 |
|---|---|
| `EntryParser.kt` | **条目知识唯一收敛点**：parse/format/条目区间定位 `findEntrySpan`／单条编辑 `buildUpdatedLines`／时间戳单调/隔离标记/出口格式化 `formatForExport`/计数/批量删除行算法 `buildContentWithoutEntries`／批量追加规划 `buildContentWithAppendedMissing`——纯函数，写、读、删三侧与 `parse` 共享扫描（§3） |
| `MarkdownFileOperations.kt` | 文件操作接口＋全局锁 `FileOperationLock`；中性契约 `documentIdentity`（物理文档身份，带 `file:`/`saf:` 前缀）与 `readExistingOrNull`（事务目标读）也在此；接口成员以本文件为准（§4.1/§4.3） |
| `MarkdownFileFactory.kt` | 按存储模式创建实现（`internal`，2026-12-07 批次二收窄）；唯一调用方＝`data.openCurrentDocument`，`onWritten` 无缺省——不经取用点拿不到无通知句柄（§4.1） |
| `BaseMarkdownFile.kt` | 模板基类（批次二）：两实现逐行重复的 5 个读—改—写算法＋`append`/`readAll` 包装只写一遍；加锁收口 final 模板方法（子类只实现无锁 `*Locked` 钩子）；写后通知单点 `notifyWritten()`（构造参数 `onWritten`，runCatching 隔离）（§4.3/§6.3） |
| `FileBasedMarkdownFile.kt` | 默认模式实现（继承基类）：真原子写 temp+fsync+rename，I/O 经 `FileBasedDocumentIo` 缝（§4.2） |
| `FileBasedDocumentIo.kt` | 默认模式的 I/O 缝（批次二）：read/exists/createNewFile/listSiblings/delete/createTemp/writeAndSync/rename/overwrite 九原语＋生产实现 `RealFileBasedDocumentIo`——JVM 测试注入确定性写失败（§4.2） |
| `SafMarkdownFile.kt` | SAF 模式实现（继承基类）：备份落盘→标记→写主文件→删标记的写入协议，与两阶段双前缀恢复判定（§4.2） |
| `SafDocumentIo.kt` | SAF 的 I/O 缝：读／写／存在性三原语＋恢复件命名（新名＝URI 的 SHA-256 前 16 位小写 hex；`legacyPrefixFor` 旧名兼容）＋目录项落盘钩子。`SafMarkdownFile` 只依赖它，因此可以在 JVM 上测（§4.2） |
| `MarkdownFormatter.kt` | 仅文件级常量：文件头/归档文件名格式/分隔形态 |
| `ParsedEntry.kt` / `ReadResult.kt` | 解析条目／读结果（含 `failed` 标志，§4.4） |
| `EntryKey.kt` | `timestamp\|content` 条目标识：单条编辑与删除、批量删除、移入事务、去重、多选勾选都按它寻址（§3.2） |
| `RefreshGuard.kt` | 列表刷新守卫纯函数：读失败/疑似异常跳过、header-only 合法空放行（§4.4） |
| `TopicMoveTransaction.kt` | 移入/移出/转移组合事务：单次持锁先写目标后删源，`MoveResult` 六分类；步骤 ⓪ 同文档护栏与 ③ 目标读走接口中性契约（§3.5 时序图） |
| `ArchiveTransaction.kt` | 归档事务：单次持锁内读源→写归档件→（按路径）清空源，结果五分类（§4.2）；不依赖 Android（批次二去 context） |
| `CalendarEntryMapper.kt` / `CalendarLauncher.kt` | 添加到日历：标题映射纯函数＋`ACTION_INSERT` 单向预填（零日历权限） |
| `DuplicateHintThrottle.kt` | 重复内容提示：追加内容与已有条目相同时 Toast 报数；手动输入路径 5 秒节流，分享路径每次报数 |
| `ShareIntake.kt` | 分享内容判定纯函数：文本／超长／仅文件／无效（`ShareReceiverActivity` 消费） |

**`data/`（存储偏好与归档/主题管理）**

| 文件 | 职责 |
|---|---|
| `FileRepository.kt` | SP 偏好＋URI 权限＋逻辑 mtime（§6.3）；切换数据文件先校验后提交、切换与回退先消费恢复件（§4.1）；归档文件名生成（两形态＋`_n` 同秒防覆盖，§3.5） |
| `StorageConfig.kt` | 持久化存储配置的一次快照（`storageConfig()`）＋当前数据文件句柄的唯一取用点（`openCurrentDocument(context, repository, config)`——注入写后通知 `setFileLastModified`，只留此一个重载）；界面不缓存存储模式（§4.1/§6.3） |
| `ArchiveRepository.kt` | 归档增删查＋`archiveFileFor` 尾部锚定解析单点（§3.5） |
| `TopicRepository.kt` | `topics/` 主题文档管理＋`appendo_topics` 元数据＋首次指路旗标＋`renameTopic`（锁内三步、createdAt 保留、失败回滚） |
| `ThemePreferences.kt` | 外观三态偏好（一律 `commit()` 落盘）＋冷启动窗口主题 |

**`ui/`（Compose 界面）**

| 文件 | 职责 |
|---|---|
| `MainScreen.kt` | 主界面＋全部对话框：多选与移入、归档二选一、外观三选、首启引导、2 秒轮询刷新（§6.3）、数据文件失效态与切换入口（§4.1） |
| `StorageAccess.kt` | 数据文件访问判定的纯函数：可读／默认模式读不到／自定义目录读不到（决策表见 §4.1） |
| `StorageUnavailablePanel.kt` | 失效态面板：一句说明＋出口（自定义目录＝重新选择文件、回退默认；默认模式＝重试） |
| `EntryListScreen.kt` | 可复用条目列表：滑动删除/长按复制/点击编辑/多选勾选；`headerSlot` 头部槽（四宿主共用：主列表/归档详情/主题详情/工作区） |
| `TopicWorkspaceScreen.kt` | 主题工作区：编辑/删除/批量/新增/复制/分享/归档，与主界面同权（`topic_workspace/{filePath}` 路由）；标题行＋防闪计数 |
| `TopicListScreen.kt` | 主题独立页：卡片/页内新建/空主题删除/左滑改名（左滑恢复已于 v1.6.0 退役） |
| `ArchiveListScreen.kt` | 归档管理：仅整文件归档（主题入口在 `TopicListScreen`）；`ArchiveEntryKind` 枚举在此 |
| `ArchiveDetailScreen.kt` | 归档详情只读页（kind 路由参数保留但主题路径已退役，§1.2） |
| `EntryInputDialog.kt` / `EntryEditDialog.kt` | 无状态共享对话框（草稿提升宿主、onSave 单源、日历时序归宿主） |
| `EntrySaveOps.kt` | 共享写盘/出口小件：`tryEditSave`/`tryAppend`/`copyToClipboard`/`validationToast`——两宿主样板单源 |
| `MoveFlow.kt` | 移入/移出/转移三动词共享状态机：`MoveFlowHolder`＋`MoveOutcomeMapping` 决策映射＋`MoveRestoreDecision` 恢复重推导＋共享执行编排 `executeMove`（返 `Job?`）与重载后对账纯函数 `reconcileAfterReload`（§6.4；批次二收口两宿主镜像） |
| `ArchiveFlow.kt` | 归档共享编排：sealed `ArchiveOutcome` 三分类＋决策映射 `archiveActionFor`＋`runArchive`（调 `util.ArchiveTransaction`）＋词族＋二选一框——主界面/工作区两消费方 |
| `TopicMoveDialogs.kt` | 移入流程对话框：目标选择/新建命名/同名确认/失败重试/多选预览 |
| `ArchiveRestore.kt` | 归档恢复：确认框＋`restoreFromFile`（经 `appendMissingEntries` 一次写入，在 IO 线程）＋toast 映射；归档页消费（主题恢复入口已退役） |
| `MultiSelect.kt` | 多选选中集 `retainedSelection` 纯函数＋contextual 顶栏（`onMoveIn` 可空缺省——工作区不再传空 lambda）；`LinkEntry.entryKey` 扩展属性 |
| `SwipeCard.kt` | 滑动手势骨架：右删/左恢复/禁删钳 0；`ArchiveCard`/`TopicCard` 薄包装；振动反馈 internal 共享 |
| `TopicBadge.kt` | 主题首字标色板派生纯函数（对比度 ≥4.5:1，测试以 WCAG 公式独立复算） |
| `StateSavers.kt` | 状态保全 Saver 六枚（§6.4）——纯核心禁 import android.* |
| `SafeFocus.kt` | 恢复开态自动聚焦防崩：`requestFocusSafe()`（等一帧＋runCatching） |
| `Microcopy.kt` | 微文案常量源 |
| `LinkEntry.kt` | UI 条目模型：`timestamp`＋`content`，派生 `timestampDisplay`；寻址用 `entryKey`（§3.2） |
| `ToastUtils.kt` | 反色药丸 Toast（随应用主题反转），兼容旧版 Android |

**`ui/theme/`**

| 文件 | 职责 |
|---|---|
| `Theme.kt` | `ThemeMode` 三态（跟随系统/浅色/深色）＋双 ColorScheme（AA ≥4.5:1）＋success 扩展色＋状态栏同步；全 UI 经 `MaterialTheme.colorScheme` 取色（平面卡视觉裁定见 §9 ADR，色值表见 theme/CLAUDE.md）；XML 侧只管冷启动窗口背景/状态栏 |

**`EntryParser` 的地位**：所有"什么是一条条目"的知识（判定/解析/格式化/边界/时间戳单调/隔离标记/SAF 恢复判定）都收敛在这一个 object 里，纯函数。写侧（`format`）和读侧（`parse`）对称，两个存储实现共享同一套算法——v1.1 之前这套逻辑在两个实现里各复制一份，曾因此产生行为分叉。

## 3. 数据协议

这是本项目最重要的部分。改任何一条都可能破坏既有用户数据，先读这里再动 `EntryParser`。

### 3.1 Markdown 条目格式

文件头 + 条目块。一条条目由 `EntryParser.format` 写成：

```markdown
# Appendo

---

## 2026-08-12 14:30:00.123

用户内容（原样保留）

---

## 2026-08-12 15:00:01.456

另一条

---
```

（与 `EntryParser.format` 的确切输出逐字符一致：`\n---\n\n## {ts}\n\n{content}\n\n---\n`）

- 编码 UTF-8 无 BOM；内容**原样写入**（换行、缩进、符号不处理），唯一的**写侧**例外是 §3.3 的隔离标记。
- 条目边界 = **时间戳标题行**（不是 `---`，因为用户内容可能包含 `---`）。`---` 只是视觉分隔；删除条目时若前面紧跟 `---` 会连带删掉。
- **读侧隔离（编辑不再丢行）**：内容中恰为 `---` 或以 `# Appendo` 开头的行，写入侧与时间戳行同样加 ZWSP 隔离、读侧还原。
- **旧数据迁移**：进入主界面时经 `EntryParser.migrateLegacyIsolation`（2026-09-01 决策③）补隔离——覆盖"被内容夹住的 `---` 行"与"文件头之外的 `# Appendo` 行"。每次进入主界面都会跑（以「当前文件是否需要」为准，换入的旧格式文件也会被迁移）；只在确有需要迁移的行时才写文件，读与写在同一次持锁里完成。**迁移会改写当前数据文件**（补隔离标记；文件含 CRLF 行时一并归一为 LF），包括经「自定义目录」选定的第三方 Markdown 文件。残余不可恢复边界（保守规则宁漏勿误）：已被旧格式当作边界拆分的**时间戳形态**内容行、条目末尾紧贴收尾分隔线的 `---`。
- **trim 双侧政策**：`parse` 对整段内容 `trim()`——解析侧 trim 保留（模板空行与用户首尾空白不可区分，显示层去除首尾空白行）；**输入侧不 trim**（2026-09-01 决策①，分享内容首尾空白原样写入文件）；空内容条目不保留。
- 历史文件（v1.0.x）的时间戳是秒级，新文件是毫秒级，两者混存合法（§3.2）。

### 3.2 时间戳

| 属性 | 值 | 说明 |
|---|---|---|
| 写入格式 | `yyyy-MM-dd HH:mm:ss.SSS`（Locale.US，系统默认时区，java.time） | 自 **1.0.2** 起新条目毫秒级（1.0.x 为秒级；specs 修订记录称该批次为"v1.1"系设计阶段代号，实际发布版本 1.0.2） |
| 解析正则（宽松） | `^## \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(\.\d{1,3})?$` | 同时匹配秒级旧条目与 0–3 位毫秒，**所有**解析/计数必须用它 |
| 角色 | 排序键 | 字符串降序＝时间降序，列表排序直接 `sortedByDescending { timestamp }`；**不作条目标识**——寻址一律用 `EntryKey`（`timestamp\|content`，见下）。LazyColumn key 是 `"${timestamp}_$index"` 复合键（容忍重复时间戳） |
| 单调防碰撞 | `EntryParser.nextTimestamp`：反向扫描最后一条时间戳，新值 = `max(now, last+1ms)`；`now` 先截断到毫秒再比较；时区每次调用时读取 | 同毫秒连续追加不重号；仅约束 `append()`（now 路径），`appendEntry` 允许插入旧时间戳（归档恢复） |
| UI 显示 | `EntryParser.displayTimestamp` 剥掉毫秒段 | 用户永远看不到 `.SSS` |

**重复时间戳是真实存在的**：`appendEntry` 不查碰撞——归档恢复按 `timestamp|content` 去重，**同时间戳不同内容**的条目（典型：归档后编辑过该条再恢复）会被同时保留；v1.0.x 秒级旧数据同秒两条也可能重复。

所以**条目寻址一律用 `EntryKey`（`timestamp|content`）**：单条编辑、单条删除、批量删除、移入事务、多选勾选都按它定位用户所操作的那条（`EntryParser.findEntrySpan` 按 key 取首个命中的行区间，与 `parse` 共享扫描）。

- 同一时间戳、内容不同的两条并存时，编辑／删除作用于所点的那条，另一条逐字节不变；
- 完全相同的重复条目共享 key：单条删除时全删（确认框写明条数），编辑作用于文件中靠前的那条；
- 按 key 未命中（条目已被改动）＝失败并提示，**不降级为「按时间戳找一条」**；
- 时间戳只负责排序与单调：严格唯一只由 `append()`（now 路径）的单调时间戳保证。

**时间戳接续的已知约束**（specs 112）：系统时钟被回拨或向西跨时区后，新条目时间戳接续文件内末条继续递增，直到真实时间追上——这段时间里新条目显示的时间不是真实时间；若曾有系统时间误设到未来时写入的条目，需删除或移入主题后才恢复真实时间。

### 3.3 内容隔离（ZWSP）与出口剥离——两条不变量

**问题**：用户收集的内容里可能有一行恰好是 `## 2026-01-01 10:00:00`，会被解析器误判成条目边界，导致条目被"劈开"。

**方案**：零宽空格 U+200B（`EntryParser.ISOLATION_MARKER`）。

> **不变量 1（写入隔离）**：任何写入路径（`format`/`buildUpdatedLines`）都会对"去掉前导 ZWSP 后命中**三类隔离形态之一**（时间戳行／恰为 `---`／`# Appendo` 开头——共用 `EntryParser.isSkippableLine` 谓词）"的内容行加一个 ZWSP 前缀；已带前缀则不加（幂等，防 read-modify-write 重复叠加）。
>
> **不变量 2（出口剥离）**：任何"内容离开本应用"的出口（复制、分享、日历预填）必须剥离标记——统一走 `EntryParser.stripIsolationMarkers`。剥离规则两情形：
> ① 行去掉全部前导 ZWSP 后是三类隔离形态之一 → 整行采用剥后版本（边界形态行前的多个前导 ZWSP 被整体剥除）；
> ② 否则原样返回（用户自打的 ZWSP 保留）。
>
> 读侧 `parse` 收集内容时用同一函数（`restoreLine`）还原。

当前出口清单（新增出口时必须加进这张表）：

| 出口 | 剥离方式 |
|---|---|
| 复制全部 / 分享全部（主界面与主题工作区共用 `copyContent`/`shareContent`） | **v1.3 起经 `parse` 产物 + `EntryParser.formatForExport` 格式化纯文本**（秒级时间戳行+内容，无结构标记——接收端智能解析丢内容问题，specs 68；原文直出的旧路径已删除）。读失败提示「读取失败」，不报「暂无内容」 |
| 添加到日历（`CalendarEntryMapper.map`） | 显式 `stripIsolationMarkers` |
| 归档列表长按复制归档（`ArchiveListScreen`） | **v1.3 起同上：`parse` + `formatForExport`**（全文复制出口统一格式） |
| **主题页长按复制主题全文**（`TopicListScreen`，v1.4） | **同上：`parse` + `formatForExport`**（与归档长按复制同款——主题内容出口统一格式，出口铁律同 §3.3 两条不变量） |
| **长按复制单条**（主列表 / 归档与主题详情页 / 多选预览「复制」） | **经 `parse` 产物天然干净**——`parse` 收集内容时已用 `restoreLine` 还原（与 `stripIsolationMarkers` 内部同一函数），无需再剥 |
| 打开文件（`MainScreen#openFile` → 外部查看器） | **有意不剥离**（原文含 ZWSP 直出）——外部编辑器/查看器场景按已知约束不受支持（§8.2）；新增出口勿仿效，除非同样声明为不支持场景 |

**内部读取保留标记**（`readAll()`／`readAllWithStatus()`）；要做解析或出口格式化，一律先 `parse`。出口干净度有字符级 JVM 检查（`ExportFormatTest`）：内容本身长得像结构标记时，导出与「秒级时间戳＋用户原文」逐字符相等，且不含应用加的零宽字符。

**隔离形态清单（v1.2.1 起，TD-015）**：时间戳行、恰为 `---`、以 `# Appendo` 开头，共三类；**隔离谓词与解析跳过谓词共用 `EntryParser.isSkippableLine`，不可分叉**（这是 TD-015 的根因修复原则）。旧条目经首启一次性迁移补隔离（§3.1，残余边界见该节）。

已知边界：历史归档（v1.1 之前创建）无 ZWSP 保护；外部编辑器直编 `Appendo.md` 不受支持（复制/分享是内容离开应用的主路径，为其保真；README 已声明）。

### 3.4 提醒 sidecar（已退役）

> **v1.5.0 整节退役（specs 16.C，2026-11-16）**：自建提醒子系统（sidecar SP `appendo_reminders`、闹钟调度、通知、开机补发、对账、深链）整体移除；提醒诉求由系统日历承接（`CalendarLauncher` ACTION_INSERT 单向预填）。存量 sidecar 升级后静默作废（文件残留无害，卸载随清）。历史设计＝tag `archive/self-built-reminders-final`。

### 3.5 归档文件与主题文档

**归档文件**：

- 命名两形态（并存于盘上，按前缀区分）：主界面归档 `Appendo_<yyyyMMdd_HHmmss>[_n].md`；主题归档 `Appendo_<主题名>_<yyyyMMdd_HHmmss>[_n].md`。同秒冲突以 `_n` 递增后缀规避（`FileRepository.getArchiveFile` 上限 100，满则返 null＝归档失败不覆盖）；存应用私有外部目录 `getExternalFilesDir`（即使当前活动文件是 SAF 模式；外部目录不可得时兜底内部 `filesDir`，与 topics 同款）。
- 识别与解析：同目录下文件名以 `Appendo_` 开头、`.md` 结尾（`ArchiveRepository.listArchiveFiles`）；时间戳/来源解析收敛 `archiveFileFor` 单点——尾部锚定正则（主题名可含下划线/纯数字，只能从尾部匹配时间戳；旧式先试，两式皆支持 `_n`），新式名产出 `ArchiveFile.sourceTopic`。
- 创建：经 `util.ArchiveTransaction`——单次持锁内读源、写归档件（`FileBasedMarkdownFile.writeAll`，与活动文件同格式，含 ZWSP），「归档并清空」路径再清空源；期间分享接收的追加被锁挡住（§4.2）。入口＝主界面网格「归档」二选一（「归档并清空」／「只归档，保留列表」，产主界面归档名）；**主题工作区同一「归档」动作产主题归档**（`Appendo_<主题名>_<ts>…` 入名）——编排共享于 `ui/ArchiveFlow`，两消费方仅词族与善后不同。
- 恢复（归档管理页左滑）：`ui/ArchiveRestore.restoreFromFile` 解析归档与当前文件，按 `timestamp|content` 去重，经 `appendMissingEntries` **单次持锁、一次写入**——全有或全无：读不了或写不了就一条也不加，可原样重试。保留原时间是去重真正生效的前提。按实追加数出 toast。**复制语义**：归档文件原条目保留。

**主题文档**（v1.4「移入主题」，`topics/` 子目录）——与归档同级的第二种衍生文档：

- 存储位置：`getExternalFilesDir/topics/<用户命名>.md`，**与主文件存储模式无关**（SAF 主文件时主题仍在私有目录）；正向标识＝`topics/` 目录成员关系（非命名排除式判据）。`topicsDir()` 对 `getExternalFilesDir` 为 null 的兜底与双候选目录合并扫描自愈见 `TopicRepository`。
- 文件格式：**完全沿用 §3.1 协议**（`# Appendo` 文件头＋同一条目模板＋ZWSP 隔离不变量）——`parse`/`formatForExport` 直接可用；移入条目**原时间戳原样**、按时间戳字符串升序追加到目标末尾。
- 创建时间元数据：SP `appendo_topics` 的 `created_<文件名含.md>`（epoch millis，一律 `commit()`）；key 丢失时首见以 `file.lastModified()` 回写一次后冻结；移入只改文件不动 SP——列表排序＝createdAt 倒序，稳定不漂移；条数不入 SP，加载时实时 `EntryParser.countEntries`。
- 命名规则（`TopicNameRules` 纯函数，校验顺序固定）：空名 → 保留字（`Appendo` 全等/`Appendo_` 前缀，大小写不敏感）→ 非法字符（`/ \ : * ? " < > |` ∪ C0 控制）→ 长度 ≤50 → 同名（displayName 大小写不敏感比对，阻止并确认）。
- 删除：仅空主题（0 条）可删（先删文件成功后删 SP key）；非空主题右滑钳 0 零响应。
- **移入/移出/转移组合事务**（`util/TopicMoveTransaction`；v1.4 为移入单向，v1.6 通用化三动词——移入＝主→主题、移出＝主题→主、转移＝主题A→主题B，源/目标均可为 FileBased 或 SAF）：单次持 `FileOperationLock` 先写目标后删源（`deleteEntries` 按 `EntryKey` 寻址、行算法与 `parse` 共享扫描）；`MoveResult` 六分类（`Success`/`SameDocument` 防御护栏/`SourceReadFailed`/`TargetReadFailed`/`TargetWriteFailed`/`SourceDeleteFailed`），任一失败态不出现"两边都没有"，重试幂等收敛；源读失败＝干净失败零副作用。六步编排时序：

```mermaid
sequenceDiagram
    participant UI as MoveFlowHolder（UI，executing=true）
    participant TX as TopicMoveTransaction
    participant SRC as 源（主文件或主题文档）
    participant TGT as 目标（主题文档或主文件）

    UI->>TX: move(source, target, keys)——Dispatchers.IO 发起
    Note over TX: synchronized(FileOperationLock) 全程持锁、零挂起点<br/>⓪ 同文档护栏：源===目标，或双方 documentIdentity 非空且相等 → SameDocument（零副作用）
    TX->>SRC: ① readAllWithStatus 读源全文
    Note over TX,SRC: 失败 → SourceReadFailed（源/目标均未动，干净失败）
    SRC-->>TX: 源全文
    Note over TX: ② parse 取所选条目（内容以锁内源读取为准，UI 只传 EntryKey）
    TX->>TGT: ③ readExistingOrNull()（确定不存在返回 null 懒创建起步；SAF 缺省＝直接读，不查 exists——授权失效≠不存在）
    Note over TX,TGT: 失败 → TargetReadFailed（源未动）
    TGT-->>TX: 目标全文
    Note over TX: ④ 去重（timestamp｜content 键）：<br/>toAdd＝所选−目标已有；skipped＝所选∩目标已有
    TX->>TGT: ⑤ writeAll（目标全文＋toAdd 按时间戳升序追加，一次写入）
    Note over TX,TGT: 失败 → TargetWriteFailed（源未动，可整体重试）
    TX->>SRC: ⑥ deleteEntries(keys)
    Note over TX,SRC: 失败 → SourceDeleteFailed（目标已写全＝「两边都有」软中间态，重试幂等收敛：再跑目标全 skipped、源续删）
    TX-->>UI: MoveResult 六分类
    Note over UI: MoveOutcomeMapping（ui/MoveFlow）→ toast 文案／对话框保持重试／是否刷新主列表
```
- 左滑：改名（v1.6.0 起；此前的「左滑恢复到当前文档」入口已退役，恢复交互 `ui/ArchiveRestore` 现仅归档页消费）。
- 指路旗标：`TopicRepository.consumeFirstMoveGuide()`——首次有效移入（moved>0 成功）toast 附指路后缀，读后置位一次完成（§3.6 键清单）；数据层仅此一个与协议无关的旗标方法。

### 3.6 SharedPreferences 清单

| 文件 | 键 | 用途 |
|---|---|---|
| `appendo` | `use_saf` / `file_uri` / `file_last_modified` / `theme_mode` | 存储模式、SAF URI、**逻辑 mtime**（§6.3）、主题三态（v1.3，缺省=system 不写入） |
| `appendo_topics`（v1.4） | `created_<文件名含.md>` / `first_move_guide_shown` | 主题创建时间元数据（§3.5；元数据一律同步 `commit()` 落盘——TD-024：realme 实测 `apply()` 异步落盘可长时间不落盘、进程死即丢）＋首次移入指路旗标（`TopicRepository.consumeFirstMoveGuide`，纯 UI 引导元数据） |

> `appendo` 这个名字是历史沿革（更早叫 `link_appending`）；老设计文档里写的 `link_appending` 已过时。

## 4. 存储双模式与完整性

### 4.1 双模式

| | 默认模式 | SAF 模式 |
|---|---|---|
| 实现 | `FileBasedMarkdownFile` | `SafMarkdownFile` |
| 位置 | `getExternalFilesDir/Appendo.md` | 用户经 SAF 选择的外部文件（URI） |
| 进入方式 | 首次启动默认；用户在失效对话框或面板上选「回退默认」 | 首启引导、菜单「自定义目录」（先选「打开已有文件」或「新建文件」）、失效态的「重新选择文件」 |
| 原子性 | **真原子**（temp+fsync+rename） | **软恢复**（`.bak`／`.pending`，写入协议见 §4.2） |

**构造：持久化配置是唯一真相。** 界面不缓存存储模式与 URI——每次要操作数据文件时经 `data.openCurrentDocument(context, repository)` 现取句柄（重读配置、内部走 `MarkdownFileFactory.create`、注入写后通知）。此前主界面把这三样缓存在 `remember` 里，分享接收路径回退默认后界面仍拿着旧 URI。分享入口的两条分支自批次二（2026-12-07）都经取用点：自定义目录有效时按配置快照；失效时 `clearFileUri()` 后显式传指向默认文件的 `StorageConfig`——**不再直接实例化实现类**，且回退句柄自带写后通知、与主界面同源。

接口成员**以 `util/MarkdownFileOperations.kt` 为准**（勿依本文散文清单），其中易漏的四个：`appendReturningTimestamp`（追加并返回实际写入时间戳——「先落盘再跳日历」时序用）、`deleteEntries`（按 `EntryKey` 批量删除，失败返 null ⟺ 操作未发生）、`appendMissingEntries`（按 key 去重的批量追加，全有或全无，null ⟺ 操作未发生）、`documentIdentity`／`readExistingOrNull`（批次二中性契约，2026-12-07 替代已删除的 `existsCheckDefinitive`——物理文档身份比对与事务目标读，§3.5）。两个危险默认实现（丢时间戳的 `appendEntry`、报不出 `failed` 的 `readAllWithStatus`）已删、改抽象成员。算法在 `BaseMarkdownFile` 模板基类只写一遍，两实现差异只剩 `*Locked` 协议钩子与 I/O 缝。

**自定义目录访问不了时，两个入口的处置不同：**

- **主界面不自动回退**（specs 108，2026-11-26 起；此前启动时判定一次不可访问就清配置、回退默认，无任何提示）。读不到就保留配置与授权，进入**失效态**：内容区由面板取代列表与假空态（不显示「已收集 0 条」「暂无收集内容」），首次发现时弹「数据文件访问已失效」对话框，由用户选出口——「重选文件」（系统选择器，只选既有文档）／「回退默认」／关闭（配置与授权都保留）。判定收敛在纯函数 `ui/StorageAccess.evaluateStorageAccess(useSaf, readFailed, failedBefore)`：

  | 持久化配置 | 本次读 | 此前已失效 | 判定 | 界面 |
  |---|---|---|---|---|
  | 任意 | 成功 | 否 | 可读 | 正常 |
  | 任意 | 成功 | 是 | 可读 | **解除失效态**并刷新，在显示的失效对话框一并关闭 |
  | 默认 | 失败 | 任意 | 默认模式读不到 | 面板（重试）；不弹框 |
  | 自定义目录 | 失败 | 否 | 自定义目录读不到 | 面板；**弹框** |
  | 自定义目录 | 失败 | 是 | 自定义目录读不到 | 面板；不重复弹框 |

  触发点：每次列表刷新（`MainScreen.refreshEntryCount`，唯一读入口——重读配置、建句柄、文件不存在则建文件、读、过判定）、回到前台且处于失效态、手动输入追加失败且配置为自定义目录（收起输入框、草稿保留、重弹对话框）。失效态下读类动作（复制全部／分享全部／归档／菜单「打开文件」）一律提示「读取失败」，不报「暂无内容」。
- **切换数据文件先校验后提交**（`FileRepository.saveFileUri`）：写探针确认可写 → 取得可持久化授权 → 才写配置；任一步不过即提示「该文件不可写，未切换」，配置与授权都不变。切换与回退都先经 `SafMarkdownFile.releaseRecoveryFiles()` 消费旧文件的恢复件，消费不了就原样保留（§4.2）。
- **分享接收路径维持自动回退**（需求 34）：`ShareReceiverActivity` 每次写入前检查 `isFileUriValid()`，失效即 `clearFileUri()`（先清偏好再释放权限，防中途崩溃永久丢 URI）后写默认文件，并以 toast 明示。已知残余：换机后若分享先于主界面发生，自定义目录的配置仍会被清掉（README 已声明）。

（`SafMarkdownFile.exists()` 捕获 SecurityException 只记日志返回 false，不单独触发任何回退。）首启时 `isFirstLaunch()` 为真会弹引导对话框，建议把数据文件放在外部存储位置（文案只对主列表数据作承诺——主题与归档在应用私有目录，卸载即清除，specs 111）。

**SAF 授权为什么会失效（TD-021）**：实测（realme）`takePersistableUriPermission` 未能持久化 + 覆盖安装会清除授权，而 `isFileUriValid()` 此时常仍返回 true——所以主界面除启动期与每次刷新的判定外，读到「自定义目录 + 读失败」同样进失效态并弹同一个对话框；`ShareReceiverActivity` 在 SAF 写失败时 toast「追加失败：自定义目录授权可能已失效，请打开 appendo 重选文件」，自动回退默认时提示「已追加到默认文件」（防数据无声分家）。

### 4.2 原子写语义

**默认模式（真原子）** `FileBasedMarkdownFile.atomicWrite`：
同目录临时文件（避免跨文件系统 rename EXDEV；命名 `<文件名>.tmp_<随机数>.tmp`，不以 `.md` 结尾——崩溃残留不会被当成主题或归档）→ 写入 + `fd.sync()` → `renameTo`，rename 失败退化为直接覆写；写前清理上次崩溃残留的孤儿临时件（只清符合本文件命名规则的那些）。建临时件、写入、改名各段的异常都在内部吞为 false。rename 路径下任何时刻崩溃，文件要么是旧内容要么是新内容（覆写退化分支除外——该分支覆写中崩溃可能半写，罕见）。

**SAF 模式（软恢复）** `SafMarkdownFile`：SAF 无原子重命名能力，承诺降级为——崩溃或断电后回滚到上一次确认良好的状态；最近一次未完成的写入可能丢失，文件不停在半写状态。恢复件（`.bak` 备份、`.pending` 标记）存应用私有目录，文件名自批次二（2026-12-07，TD-090）起按 URI 字符串的 SHA-256 前 8 字节（16 位小写十六进制）派生——两个 URI 同 32 位哈希互串的问题就此消除；升级前落盘的旧名（32 位带符号整数）恢复件不再新建，仅按同表惰性兼容消费（见下「两阶段双前缀判定」）。

**写路径**（持锁，`safAtomicWrite`）：

1. 把当前内容写进 `.bak` 并 fsync；
2. 建 `.pending`（内容＝`.bak` 的字节数）并 fsync，再让目录项落盘（`AndroidFs.syncDirectory`）；
3. 写主文档（`openFileDescriptor("wt")`，fsync 尽力而为）；
4. 删 `.pending`，再让目录项落盘。

任一时刻断电，磁盘上只有三种状态：写前（无标记）、写中（有标记，且备份一定已完整落盘）、写后。第 3 步失败返回 false，标记留给下次读回滚；第 4 步删不掉标记也算失败——下次读会回滚这次写入，与返回值一致。写路径一律先经 `readMainForWrite`（先让主文件回到一致状态再读），保证 `.bak` 始终基于上次确认良好的状态、半写内容不会经写路径固化。

**读路径**（读本身可能触发恢复，`ensureConsistent`，持锁）：

| 盘上状态 | 处置 | 结局 |
|---|---|---|
| 无 `.pending` | — | 无需恢复 |
| 有 `.pending`、无 `.bak` | 删标记 | 无需恢复 |
| 标记记录的字节数 ≠ `.bak` 实际长度 | 不碰主文件，两件都保留 | **恢复不了** |
| 旧版标记（未记字节数）且 `.bak` 为空 | 删标记 | 无需恢复（空备份对应的写前状态本就是空文档） |
| 其余 | 用 `.bak` 回写主文件；成功后删标记并让目录项落盘 | 已恢复（本次读 `readAllWithStatus` 返回 `recovered=true`；界面提示经 `takeRecoveryNotice()` 取，见表下「提示归属」） |
| 回写失败（典型：授权失效） | 标记必须留着——删掉等于承认半写内容 | **恢复不了** |

**恢复不了**时主文件内容不可信：读按失败上报（界面进失效态，不显示内容）、写入一律中止、恢复件不删。它不会自愈——备份不可信时没有安全的自动出口，出口是失效态上的「重新选择文件／回退默认」，用户也可经文件管理器自行处置原文件。只在存储本身损坏、或断电恰好落在备份落盘中途时出现。

**两阶段双前缀判定**（2026-12-07，TD-090）：上表对「新名」「旧名」两套恢复件各套用一次——第一阶段**只读预检**（任一套备份不可信即整体恢复不了：不碰主文件、不删标记、不记提示，两套原样保留）；第二阶段清理无效标记后**至多一次**主文件回写（仅旧名需回写时用旧名 `.bak`，其余含双需回写都用新名一次——双 `.pending` 并存只在「降级再升级」后出现，两套写前内容同源，次序不影响结果）。清理顺序固定先 `.pending` 后 `.bak`；旧名 `.bak` 删除失败以 runCatching 隔离、不逆转结局；写成功后与释放时顺带清理旧名孤立 `.bak`（读路径与 `initHeader` 直写不清扫）。

**提示归属**（2026-12-01，TD-095）：回滚由哪次读完成不确定——启动期列表刷新与旧数据隔离迁移并发读同一个数据文件，写路径读前也会回滚。只看「本次读的 `recovered`」会丢提示（真机 18 次回滚只提示 4 次）。所以回滚完成时在进程内记一笔「有回滚没告知」，由之后的列表刷新经 `ReadResult.takeRecoveryNotice()` 取走并提示：本次读完成了回滚、或此前有一次没被带走 → 提示，取到即清（一次回滚只提示一次）。标志按进程记、不分数据文件，不落盘；拒绝回滚与回写失败不记提示。

> 以上写入协议 2026-11-26 落地（此前 `.bak` 不 fsync、不记字节数：断电可能留下「标记在、备份没落盘」，下次读会把空备份盖到主文件上；回写失败会删标记，把半写内容固化）。断电安全无法实测，正确性靠上面的状态论证与 `SafMarkdownFileTest` 对各分支的覆盖；目录项落盘失败（`Os.fsync` 报错被忽略）时仍有极小窗口（debt-tracker TD-091）。 三态论证还有一个前提（2026-11-27 补记）：第 3 步主文档的写入已经落盘——`fd.sync()` 生效，或 provider 自行保证。本机存储类 provider 满足。`sync` 不生效的 provider（经管道或代理描述符承接写入）上，标记删除后断电，主文档可能停在旧内容或半写状态，且没有标记可回滚；进程被杀不受影响（写入中途被杀时标记还在，下次读回滚）。残余，登记 debt-tracker TD-093；provider 的实际行为待 `background/saf-poc-spike.md` 验证（TD-005）。

`releaseRecoveryFiles()`（切换数据文件、回退默认时由 `FileRepository` 调用）：先消费 `.pending`，恢复得了才删 `.bak`；恢复不了则两件原样保留——文件名按 URI 派生，重新选回该文件时自愈。

`clear()`：默认模式直接写文件头，不走备份——数据安全由「清空前自动归档」兜底，避免崩溃回滚把清空前的内容又还回来。SAF 模式自 2026-11-26 起走同一套软恢复协议：`wt` 模式下 provider 先截断后写，写到一半被杀会留下空文档且无从回滚；现在最坏结局是「已清空的内容回来」，而归档件已经写成。

**归档并清空**（`util.ArchiveTransaction.run`）：读源、写归档件、清空源在**同一次持锁**内完成——此前读源与清空各持一次锁，其间分享接收插入的条目会被清掉且不在归档件里。结果五分类：

| 结果 | 含义 | 「归档失败绝不清空」（TD-017） |
|---|---|---|
| `Archived(file, cleared)` | 归档件已写成；`cleared` 说明清空段是否执行并成功 | — |
| `NothingToArchive` | 源里没有条目 | 不产归档件 |
| `SourceReadFailed` | 源读不到：不清空、不产归档件 | 反馈「读取失败」，不报「暂无内容可归档」 |
| `ArchiveFailed` | 归档件写失败，源不动 | 提示「归档失败，未清空」 |
| `ClearFailed` | 归档件已写成，清空段失败 | 提示「清空失败（归档已保存）」 |

只归档不清空的路径不执行清空段。决策映射 `archiveActionFor`（`ui/ArchiveFlow`）把结果映射为 toast 与善后，由 `ArchiveOutcomeMappingTest` 全组合钉死。

### 4.3 并发：FileOperationLock

`MarkdownFileOperations.kt` 里的全局 `object`。**接口全部成员**都 `synchronized(FileOperationLock)`——批次二（2026-12-07）起加锁收口在 `BaseMarkdownFile` 的 final 模板方法里（子类只实现无锁 `*Locked` 钩子），核对时以基类与接口文件为准，勿依任何枚举清单。

- 为什么是全局对象而不是实例锁：`MainScreen` 与 `ShareReceiverActivity` 各自 new 实例，实例锁挡不住跨实例并发。
- 为什么读也要持锁：SAF 读前要做恢复判定（读本身有写副作用）；且 read-modify-write 语义要求读到的不是半写状态。
- 跨多个原语的「读—改—写」各在**一次**持锁里完成，中途不放锁：归档事务（读源、写归档、清空）、批量追加与批量删除、旧数据迁移的读与写、恢复件的消费。新增这类复合操作时照此办理。

### 4.4 错误处理契约（读失败 = 空串的防线，K7）

两个实现的 `readAll()` 在读失败时仍返回**空串**（兼容既有调用方），`ReadResult` 另设 `failed` 标志，破坏链已全部加守卫：

1. ~~`initHeader` 把空串当空文件 → 覆写已有文件~~ → **已守卫**：读失败返回 false，不写；
2. ~~`append` 见空 → 全量重写为 header+新条目~~ → **已守卫**：读失败中止返回 false（`appendEntry`／`writeAll`／`deleteEntry`／`updateEntry`／`appendMissingEntries` 同）；
3. ~~把"解析得 0 条"当真空 → 误清数据~~ → **已守卫**：`MainScreen.refreshEntryCount` 经 `RefreshGuard` 纯函数判定——读失败或"内容空白且解析为空且上轮非空"跳过；header-only 是合法空文件放行。（该守卫最早为已退役的提醒对账而设，现保护的是列表刷新：曾因"空且上轮非空"一刀切产生删至 0 条 UI 滞留回归，K10/TD-016，修复并有 `RefreshGuardTest` 固定。）
4. ~~读失败被报成「暂无内容」或显示成空列表~~ → **已守卫**（2026-11-26）：读类出口一律用 `readAllWithStatus`——复制全部／分享全部、归档事务、列表刷新都先看 `failed` 再解释内容。读失败反馈「读取失败」，界面进失效态而不是显示空列表。

**纪律**：任何"读结果为空"的分支都应先怀疑读失败，而非真空文件；存储层以外的读侧消费方一律用 `readAllWithStatus` 的 `failed` 判断。唯一一处仍须自己解释空白内容的例外是切换数据文件后的首次刷新：此时界面上的列表属于上一个文件，读到的空白内容如实呈现，不走「空白跳过」（`refreshEntryCount(fileSwitched = true)`）。

## 5. 提醒子系统（已退役）

> **v1.5.0 整章退役（specs 16.C，2026-11-16）**：自建提醒子系统整体移除（组件/状态机/开机恢复/对账/自检/深链各节随之作废，历史内容见修订记录或 tag `archive/self-built-reminders-final`）。提醒诉求由系统日历承接：`CalendarLauncher`（ACTION_INSERT 单向预填，零日历权限）＋`CalendarEntryMapper`（标题映射纯函数，出口经 stripIsolationMarkers）——入口在详情对话框与手动输入对话框主按钮区。

## 6. 并发与线程模型（现状）

### 6.1 线程

- `ShareReceiverActivity`：全部文件 I/O 在 `lifecycleScope + Dispatchers.IO`；回执 toast 与收尾经主线程 Handler 投递（配置变更重建时 lifecycleScope 已被取消，重建出的实例直接收尾、不重复追加）。
- `MainScreen.refreshEntryCount`：读文件+解析在 `Dispatchers.IO`。
- 仍在主线程同步 I/O 的用户操作：追加/删除/更新/复制/分享——个人笔记体量下可容忍，属已知债务（TD-008，随 ViewModel 重构一并下放）。
- 已下放 IO 的：列表刷新；归档二选一两路径（`util.ArchiveTransaction`，由 `runArchive` 发起）；归档恢复（`restoreFromFile`，一次写入）；移入/移出/转移事务（`executeMove`）；旧数据迁移；主题页列表加载与操作后重载。
- 归档列表的**首次**加载与归档详情加载在 `withContext(Dispatchers.IO)`；归档页操作后的重载（滑动删除、恢复之后）仍在主线程（TD-008 范围，未动）。
- 锁是 JVM 内置 `synchronized`，跨这些线程互斥有效。

写入与列表刷新全景（谁在写、怎么互斥、UI 怎么知道该刷新）：

```mermaid
flowchart TD
    W1["手动输入/编辑/删除/复制/分享<br/>MainScreen 用户操作（主线程*）"]
    W2["分享接收（其他 App → ACTION_SEND）<br/>ShareReceiverActivity（Dispatchers.IO）"]
    W3["归档／恢复／移入事务／列表刷新<br/>主界面与工作区（Dispatchers.IO）"]
    LOCK["FileOperationLock（进程内全局锁，§4.3）<br/>各处各自创建实例，锁挂在全局 object 上"]
    IMPL["MarkdownFileOperations 实现（§4.1–4.2）<br/>FileBased 真原子 / Saf 软恢复"]
    FILE["Appendo.md（默认私有目录）或 SAF 外部文件"]
    MTIME["SP 逻辑 mtime（§6.3；应用自维护，非文件系统 mtime）"]
    POLL["MainScreen 每 2 秒轮询<br/>变化即重读重析 → 列表刷新（外部编辑不触发）"]

    W1 --> LOCK
    W2 --> LOCK
    W3 --> LOCK
    LOCK --> IMPL
    IMPL --> FILE
    FILE -- "句柄写盘成功后 onWritten → setFileLastModified(now)（仅当前文档句柄带回调）" --> MTIME
    MTIME --> POLL
```

* 主线程同步 I/O＝已知债务（TD-008，见上清单）；归档、恢复、移入与列表刷新已在 IO 线程。

### 6.2 （已随提醒子系统退役，编号保留防既有引用漂移）

原 §6.2 提醒线程模型随 v1.5.0 子系统退役移除；历史内容见 §3.4/§5 墓碑与 tag `archive/self-built-reminders-final`。

### 6.3 列表刷新：2 秒轮询 + 逻辑 mtime

`MainScreen` 每 2 秒比对 `FileRepository.getFileLastModified()`——注意这是**存在 SP 里的逻辑时间戳**（应用每次写完调 `setFileLastModified(now)`），不是文件系统 mtime。效果：本应用各入口（分享接收、手动输入）的写入都会被轮询捕获；**外部编辑不会触发刷新**（与"不支持外部编辑"的立场一致）。该 mtime 由**「当前文档」句柄的写后回调**维护（批次二起，TD-063/064：`BaseMarkdownFile.onWritten` 经 `data.openCurrentDocument` 注入 `setFileLastModified`——写盘成功即触碰；免写（无命中／未命中／全部已存在）、读失败中止、写失败均不触碰；回调异常 runCatching 隔离不逆转写结果）。分享写入、归档恢复、移入事务、编辑删除等主文件写点都不再手工补调——句柄自己通知。仍手工维护的只剩三处「清键＋显式刷新」：归档并清空的善后（`clearFileLastModified`——`clear()` 触发通知后由善后清键，键的终值与现状一致）、切换数据文件、回退默认。主题文档/归档件的句柄不带回调、不该刷主列表。**新增主文件写入路径不须补调**——句柄经取用点取得即可；不经取用点的句柄写的是别的文件、本就不该刷主列表。v1.4 新写盘点口径：**主题文档（`topics/`）写入不触发主文件 mtime**（不同文件，主题页自身导航加载）；「归档并清空」清空成功后改调 `clearFileLastModified()`（清键驱动下轮轮询重读——文件已空、清键语义更准）＋`refreshEntryCount()`，「只归档」主文件未动不调。切换数据文件与「回退默认」后同样清键并主动刷新（§4.1）。

### 6.4 UI 状态保全（v1.6.1，2026-11-20）

Activity 重建（uiMode 深浅切换等）与 SavedInstanceState 恢复路径上，**用户工作流状态经 `rememberSaveable` 保全**（此前 remember 级全丢——TD-051 债已偿）。设计权威＝`docs/design/td-051-state-hoisting-design.md`（定稿）。

- **分立式接线**：各字段原位 `remember` → `rememberSaveable`；自定义 Saver 共**七枚**：`ui/StateSavers.kt` 六枚（`EntryKeySetSaver` 选中集——排序确定性编码＋200KB 容量守卫**确定性截断**、`NullableStringSaver` 字符串编码原语、`LinkEntrySaver`／`TopicDocumentSaver` 目标身份、`MoveFlowHolderSaver` 快照/恢复工厂、`NullableEntryKeySaver` 编辑草稿归属与待删除条目——2026-11-26 增，按 `EntryKey` 保全，同时间戳的两条不串）＋`TopicListScreen.kt` 局部 `CreateStepSaver`（新建流程步骤）。StateSavers.kt **纯核心禁 import android.\***（`isReturnDefaultValues=true` 下 JVM 假绿围栏）。
- **保存面**（两宿主镜像＋主题页）：草稿三件套／多选态＋选中集／编辑与删除目标身份（按 `EntryKey`）／用户工作流对话框旗标／moveFlow（含 `newTopicInput`）。**不保存**：重载可再得的数据态（entries/topics）、瞬态 UI（菜单/关于/外观框）、系统态对话框（首启引导）、`scrollAfterAdd`。例外：数据文件失效态与失效对话框的开态自 2026-11-26 起过重建保全——失效态每次刷新重判，对话框冷启动后失效即重弹（§4.1）。**不保存项的重载／重推导**（2026-12-01，TD-094）：`moveTopics`（移入目标列表）与同名指路对象按「不保存、重载再得」处理，但此前没有对应的重载——流程步恢复到目标选择步时列表里只剩「新建主题…」，恢复到同名指路步时指路框显示空名字（2026-11-30 真机发现）。现在两宿主在对话框栈之前调用 `MoveFlowRestoreEffect`：流程步变化时按需重载主题列表、按命名草稿重推导同名对象（`MoveFlowRestore` 纯函数，JVM 钉死）；`SameNameDialog` 只在同名对象非空时弹，重推导不出（主题已不在）则流程回命名步、草稿保留。
- **红线**：草稿/多选/flow 的 `rememberSaveable` **既无 key 也无 inputs**（`rememberSaveable` 不带 key/inputs 时，代码位置或 inputs 任一变化即静默丢已保存状态——specs 106 修订⑤确立的纪律）。
- **executing 重推导**：move 事务全程在 `synchronized` 块内**零挂起点**——重建不能打断事务中段，事务跑完但结果被丢弃＝快照 `executing` 可能失真。恢复＝暂记 failed 呈重试面貌＋一次性标记，**首次重载成功后按选中集（经 retainedSelection 过滤）存空重推导**真实结局：空＝事务已完成→静默关流程；非空＝未发生或部分完成（「两边都有」的软中间态，specs 84(d)）→保持重试幂等收敛（`MoveRestoreDecision` 纯函数，JVM 钉死）。
- **恢复开态副作用防御**：恢复帧 LaunchedEffect 自动聚焦早于对话框窗口挂载会崩（真机实证，v1.6.1 验收用例 C-1）——所有自动聚焦走 `ui/SafeFocus.kt` 的 `requestFocusSafe()`（等一帧＋runCatching）。
- **工作区标题行（v1.6.1 修缮案 F1；specs 16.D 修订注一）**：主题名＋计数在顶栏下方全宽标题行（LazyColumn 首项，随列表滚动）；计数走独立 `titleCount` 状态**仅成功分支赋值**（重载不闪 0、读失败保留旧值）；多选 contextual bar 三长钮（「移出到主列表」「移入其他主题」「删除」——specs 96 定稿字面）挤压下主题上下文由标题行承载。
- 进程死亡：同一 SavedStateRegistry 机制覆盖（Saver round-trip JVM 钉死）。2026-11-30 起真机已验：RMX3560 上 `run-as <qa 包> kill -9 <pid>` 可行（此前「配方不可达」指的是 `am kill` 与 `WRITE_SECURE_SETTINGS`，这两项仍被 ROM 拒）——主界面与工作区的输入草稿、编辑草稿、多选态随进程死亡后的重拉恢复（TC-104、TC-105）；「不保留活动」腿仍只能靠 uiMode 重建覆盖（test-cases TC-104）。注意系统只在 Activity 停下时保存状态：前台直接杀进程后重拉，没有已保存状态可恢复。

## 7. 测试策略

| 层 | 现状 | 说明 |
|---|---|---|
| 纯 JVM 单测 | ✅ 主体（433 用例／37 类，2026-12-07 批次二后） | `EntryParserTest`、`CalendarEntryMapperTest`、`DuplicateHintThrottleTest`、`FileBasedMarkdownFileTest`（真 FS＋I/O 缝注入）、`FileRepositoryFirstLaunchTest`、`MarkdownParserTest`（parseMarkdownEntries 薄包装，K5 对应）、`ArchiveRestoreDeduplicationTest`、`EntryDeletionIntegrationTest`；v1.4~v1.6.1 增 `TopicMoveTransactionTest`、`TopicRepositoryTest`、`MoveOutcomeMappingTest`、`ArchiveOutcomeMappingTest`、`MultiSelectTest`、`SecondLevelEquivalenceTest`、`StateSaversTest`/`MoveFlowHolderRestoreTest`/`MoveRestoreDecisionTest`（状态保全纯核心）；**架构评审批次一（2026-11-26）增** `EntryParserIntegrityTest`、`FileBasedMarkdownFileIntegrityTest`、`SafMarkdownFileTest`（经 I/O 缝＋临时目录恢复件，覆盖写入协议与恢复判定全部分支）、`ArchiveTransactionTest`、`ShareIntakeTest`、`StorageAccessDecisionTest`、`FileRepositorySwitchTest`、`FileRepositoryStorageTest`、`EntryKeySaverTest`；`EntryDeletionIntegrationTest`／`ArchiveRestoreDeduplicationTest` 重写为直调生产路径，`ExportFormatTest` 补字符级出口检查；**验收缺陷修复（2026-12-01）增** `MoveRestoreDecisionTest` 的流程步补数 8 例、`SafMarkdownFileTest` 的回滚提示 5 例、`ArchiveOutcomeMappingTest` 的主题归档文案 3 例；**架构评审批次二（2026-12-07）增** `WriteNotifyTest`（写后通知矩阵，两后端）、`BaseMarkdownFileTest`（双后端等价契约）、`MoveExecutionTest`（共享编排与取消语义）、`ReloadReconcileTest`（重载对账全组合）四个新类，另有退化覆写/临时件自删 2 例、身份契约 3 例、恢复件双前缀矩阵 9 例、通知落点 3 例随批 |
| Robolectric | ⚠️ 依赖已声明，当前环境跑不了（android-all jar 下载失败，TD-003） | FileBased 与 SAF 路径都用纯 JVM 覆盖（后者经 I/O 缝） |
| Instrumented | ⚠️ 源集未建（`src/androidTest` 不存在） | 真实 provider 的行为（授权失效、各家文档选择器差异）与界面失效态靠 **qa 包真机验证**（见下「真机验收」行；清单见 `plans/completed/data-integrity-plan.md` §3） |
| 真机验收（qa 包） | ✅ 脚本化——测试子项目 `qa/` | 只有在设备上才成立的判据：真实 provider 的授权失效、系统文件选择器、软恢复、进程死亡。用例与判据的唯一权威源是 `qa/test-cases.md`；驾驭库 `qa/lib/`，按批次归档的验收脚本 `qa/suites/`。操作手册与红线见 [`qa/README.md`](../qa/README.md) |
| 正式包核对 | ✅ `qa/release/` | 发布门槛里操作**正式包**的部分：升级前只读备份、覆盖安装、TC-001 装机冷启冒烟、升级后数据逐字节比对（[`qa/release/README.md`](../qa/release/README.md)） |

原则：**新增逻辑优先落纯函数**（util 的 `object`），让它在纯 JVM 可测——这是 `EntryParser` 存在的直接原因；读不了 Android 的路径经可注入的 I/O 缝进 JVM（`SafDocumentIo` 是第一例）。

**发布形态**：debug APK（无 release 配置）。另有 `qa` 构建类型——与 debug 同源，包名加 `.qa` 后缀、应用名「Appendo QA」，与日常包并存。真机验收一律装 qa 包，不碰日常数据；文件级断言用 `run-as com.yiyue31.android.appendo.qa`（这台验收机上读外部私有目录被拒，改走 `adb backup`，见 §12）。

```bash
./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1   # 单元测试
./gradlew :Appendo:assembleDebug :Appendo:assembleQa            # 日常包与验收包
python -I qa/tools/tc_index.py check                            # 用例目录校验：ID 重复、表列不齐、悬空引用
python -I qa/lib/selftest.py                                    # qa/ 驾驭库的免真机自检
```

## 8. 已知问题与约束

### 8.1 代码级已知问题（v1.2.1 批次后）

| # | 问题 | 状态 |
|---|---|---|
| K1 | `ArchiveRepository`/`MainActivity` 归档计数用严格秒级正则，新建归档显示"0 条" | ✅ 已修复（v1.2.1，TD-010）：改 `EntryParser.getTimestampRegex()` |
| K2 | `MarkdownFormatter.formatEntry` 死代码 + 误导注释 | ✅ 已删除（v1.2.1，TD-011），连同 `TIMESTAMP_FORMAT` 与严格正则 |
| K3 | `lifecycle-viewmodel-compose` 已声明未使用（无 ViewModel） | 保留（随 ViewModel 重构启用，与 TD-008 关联） |
| K4 | `AppendoApplication` 创建的 `write_feedback` 渠道无使用方 | ✅ 已消解（v1.5.0：Application 子类随提醒子系统退役删除） |
| K5 | `MainScreen.parseMarkdownEntries` 薄包装（TD-007）、主线程 I/O（TD-008） | 保留（随 ViewModel 重构一并处理，见 §6.1） |
| K6 | 解析层静默丢内容（`---`/`# Appendo` 行编辑后丢失） | ✅ 已修复（v1.2.1，TD-015）：隔离谓词与跳过谓词共用 `isSkippableLine`；旧条目不可回溯（限制已声明） |
| K7 | 读失败=空串三条破坏链（覆写/清库/误杀提醒） | ✅ 已关闭（v1.2.1，TD-012）：`ReadResult.failed` + 存储层守卫 + 对账守卫（§4.4） |
| K8 | SAF 写路径不先恢复、脏内容污染 `.bak` | ✅ 已修复（v1.2.1，TD-013）：写路径统一 `readMainForWrite` 先恢复（§4.2） |
| K9 | 应用更新后闹钟全丢直至重启 | ✅ 已修复（v1.2.1，TD-014）——该修复已随 v1.5.0 提醒退役一并移除（`MY_PACKAGE_REPLACED` Receiver 不复存在） |
| K10 | K7 对账守卫假阳性回归：删至 0 条后 UI 滞留已删条目 | ✅ 已修复（v1.2.2，TD-016）：守卫收敛 `RefreshGuard` 纯函数（header-only 合法空放行）；真机验收通过 |
| K11 | 清空前归档兜底不设防 | ✅ 已修复（v1.2.2，TD-017）：归档失败阻止清空并提示 |
| K12 | SAF 授权丢失（覆盖安装清授权；realme 实测 `takePersistableUriPermission` 未持久化）→ 静默空列表、分享数据"无声分家" | ✅ 已修复（v1.2.2，TD-021）：读失败+SAF 弹「数据文件访问已失效」对话框（重选/回退）；分享失效明示；真机活体验收。2026-11-26 起启动期判定不可访问也不再自动回退（specs 108，§4.1）。2026-11-30 实测补注：RMX3560／Android 14 上同包 `adb install -r` 后持久化授权**保留**（「覆盖安装清授权」这一触发在该机未复现）；失效路径改以「文件被移走」触发验证，对话框、两个出口均通过 |
| K13 | 归档详情残留活动文件的提醒徽标（快照视图语义错位） | ✅ 已修复（v1.2.2，真机验收发现）：readOnly 视图不渲染徽标 |

架构评审批次一（2026-11-26）修复的 TD-057~085 及各自状态见 [plans/debt-tracker.md](./plans/debt-tracker.md) 的结项登记；批次二「当前文档单点归属与存储重构」（TD-063~066、TD-084、TD-090，连同 TD-020 ④）已于 2026-12-07 代码落地（JVM 433 绿），真机受影响面回归 2026-12-08～12-14 执行通过（`plans/completed/batch2-refactor-plan.md` §3／§5），随 v1.6.3（2026-12-14）发布，结项登记见 debt-tracker 文末。仍开着的：旧版本残留的 `.tmp_<随机>.md` 孤儿件不按新规则清理（TD-092），以及 TD-082/083/086/087。2026-11-27 新登记：SAF 写入协议断电安全的前提未验证（TD-093，§4.2 注）。2026-11-30 真机验收新登记的三条存量缺陷——「移入主题」目标选择框经 Activity 重建后目标列表为空（TD-094，§6.4）、SAF 软恢复的提示在冷启动时可能丢失（TD-095，§4.2）、主题归档文案在设计、实现、用例三处不一致（TD-096）——已于 2026-12-01 修复（提交 `607eb15`、`174a284`、`cc25407`），2026-12-02 真机回归通过（计划 §4／§5）。结项登记与遗留见 [plans/debt-tracker.md](./plans/debt-tracker.md) 文末。

### 8.2 对用户的约束声明（README 同步）

- 外部编辑器直编 `Appendo.md` 不支持（ZWSP 机制会被破坏；复制/分享出口已剥离标记）。
- 自定义目录（SAF）为软恢复：崩溃或断电后回滚到上一次确认良好的状态——最近一次未完成的写入可能丢失，文件不停在半写状态；回滚发生时提示「检测到上次异常退出，已从备份恢复，请检查近期改动」。备份本身不可信时（极罕见）应用进失效态，不显示也不写入该文件。断电保护以主文档的 `fsync` 生效为前提（本机存储满足；云盘类 provider 未实测——§4.2 注、TD-093）。〔开发者注：TD-095——2026-11-30 真机实测冷启动时提示约半数丢失（回滚本身每次都发生）；2026-12-01 起提示不再依赖「哪次读完成了回滚」（§4.2「提示归属」），README 表述不变；2026-12-02 真机复验 12 次回滚、提示 12 次〕
- 不建议降级安装（旧版读不了毫秒条目——数据仍在文件中，重装新版恢复显示；T-dgchk 已核实 v1.0.x 追加为纯 append 模式、不会重写文件）。
- 旧数据 `---`/`# Appendo` 行：进入主界面时自动迁移修复（§3.1），残余边界极少数仍不可见；迁移会改写当前数据文件（含经「自定义目录」选定的第三方 Markdown 文件）。
- 重复时间戳（归档恢复＋编辑的组合会产生）：编辑／删除作用于所点的那条；完全相同的重复条目在删除时一并删除。时间戳被回拨或向西换时区后，新条目的时间戳接续文件内末条递增，直到真实时间追上（§3.2）。
- 单次分享上限 10,000 字符（拒绝并提示，不截断）；分享「文件」（只有附件、没有文本）不接收，提示「不支持接收文件，未追加」。
- 多设备/云盘同步不支持（外部编辑不触发刷新 + 锁仅进程内，§6.3）。
- 换机与备份：数据随 Android 系统云备份迁移（决策②，README「换机与备份」小节）。自定义目录的访问授权不随备份恢复：换机后首次打开主界面会提示「数据文件访问已失效」，重新选择原文件即可；若在打开主界面之前先分享了内容，那次分享会写到默认文件并提示（§4.1）。

### 8.3 安全与隐私事实

- **攻击面**：仅两个 Activity exported（`MainActivity` MAIN/LAUNCHER；`ShareReceiverActivity` ACTION_SEND text/plain）。（v1.5.0：提醒双 Receiver 与全部 PendingIntent 随子系统退役移除，不再有 receiver 组件。）另有一个不导出的 FileProvider（「打开文件」用，§8.3 末条）。
- 分享入口限长 10,000 字符（防 DoS）；超长被拒绝写入（不截断），Toast 明确提示『内容过长（上限 N 字符），未追加』（N=10000，v1.3.x 微文案统一）；分享的是文件时不读取其内容（只判定，不打开流）；读 Intent 兜住异常，畸形 Intent 不致崩溃。
- **hashCode 派生标识的碰撞面**（个人级概率极低，已知约束）：SAF 软恢复的 `.bak`/`.pending` 文件名按 URI 哈希派生，理论碰撞会导致恢复文件互串——未加防护（TD-090）。（闹钟/通知 id 哈希派生已随 v1.5.0 提醒退役移除。）
- **「打开文件」的 FileProvider**（默认模式）：provider 不导出，只对显式授予的单个 content:// URI 放行、无前缀授权；路径声明覆盖整个外部私有目录与 `filesDir`（收窄到单个文件的评估结论＝不做，理由见 `design/data-integrity-design.md` §5）。
- **`allowBackup="true"`——已决策（2026-09-01，决策②）**：保持开启、拥抱云备份。`Appendo.md`、`topics/` 主题文档与 SP 偏好随 Android 云备份迁移/恢复；理由：默认模式数据在应用私有目录、卸载即失，云备份对用户是净收益。对用户的口径："应用自身不联网、无第三方 SDK"（README「换机与备份」小节落地）。

## 9. 设计决策索引（ADR）

| 决策 | 结论 | 为什么（一句话） | 详见 |
|---|---|---|---|
| 数据存储 | 单 Markdown 文件为唯一数据源 | 用户可读可迁移，符合"速记"定位；代价是协议复杂度（本文 §3） | specs |
| 条目排序键 | 完整时间戳串（毫秒） | 索引会漂移；字符串降序即时间降序 | design.md v1.1 节 |
| 内容隔离 | ZWSP 前缀，出口统一剥离 | 零侵入且可逆；保"内容原样"承诺 | design.md v1.1 节 |
| 原子写 | 默认真原子 / SAF 软恢复 | SAF 无原子重命名，诚实降级优于假装原子 | design.md v1.1 节 |
| 并发 | 进程内全局锁 | 双 Activity 同进程，锁即足够；无跨进程需求 | — |
| 重复提醒语义（已随 v1.5.0 提醒退役，历史决策） | 开机错过只补发最新一次；"完成"保留系列 | 不刷屏；用户要的是"别丢下一次" | 历史 tag `archive/self-built-reminders-final` |
| 日历集成 | `ACTION_INSERT` 预填拉起（方案 A） | 零权限不上云；定位为次要入口 | design/local-reminder-design.md §3 |
| 平面卡视觉（v1.4 两轮裁定） | 浅 `#E8EDF4` 蓝调底＋`#FFFFFF` 纯白卡／深 `#000000` 底＋`#26252B` 卡；卡片零投影，层级靠底色差，条目间距 8dp | 换机验证反馈：投影在双模式都显脏，参考 iOS 分组列表；色值详表见 ui/theme/CLAUDE.md | ui/theme/CLAUDE.md |
| 架构形态 | 无 ViewModel/Repository 中间层 | 单屏小应用，YAGNI；债务记录在案 | §8、TD-008 |
| 内容保真边界（2026-09-01①） | 输入侧不 trim（首尾空白原样入文件）；解析侧 trim 保留（模板空行与用户首尾空白不可区分，显示层去除）；空内容条目不保留 | 可避免的丢失全消除，不可区分处以显示层语义披露 | §3.1 |
| 隐私与备份（2026-09-01②） | `allowBackup=true` 拥抱云备份 | 私有目录卸载即失，备份是净收益；口径"应用自身不联网" | §8.3 |
| 旧数据迁移（2026-09-01③） | 进入主界面时补隔离（`migrateLegacyIsolation`，保守规则宁漏勿误；以当前文件是否需要为准，不设一次性旗标） | 拆"旧条目编辑即丢行"的雷；旗标会让之后换入的旧格式文件失去迁移 | §3.1 |
| 贪睡语义（2026-09-01④；已随 v1.5.0 提醒退役） | 系列随贪睡漂移（重锚点） | 符合"我贪睡了，以后就这个点"的直觉 | 历史 tag `archive/self-built-reminders-final` |
| 重启锁屏期提醒（TD-022，2026-09-02；已随 v1.5.0 提醒退役） | 维持现状：解锁后重注册/补发（不丢只延迟） | DE 镜像方案成本中高 + OEM 送达不可控 + 双写新债，vs 低频场景已有兜底 | debt-tracker TD-022 |
| 条目标识（2026-11-26，specs 110） | `EntryKey`＝`timestamp\|content`；时间戳只管排序与单调 | 归档恢复保留原时间戳，时间戳不唯一；按时间戳会改错／删错另一条 | §3.2 |
| 时间戳单调策略保留（2026-11-25，specs 112） | 新条目＝`max(now, 末条+1ms)`，时钟回拨后接续末条 | 列表按时间戳降序，改「时间诚实」会让新条目掉到中部 | §3.2、§8.2 |
| 主界面遇数据文件不可访问（2026-11-26，specs 108） | 不自动回退：保留配置、进失效态、由用户选出口 | 自动清配置会把用户选的文件无声丢掉，换机云备份恢复后必现 | §4.1 |
| SAF 写入协议（2026-11-26） | 备份落盘 → 带字节数的标记落盘 → 写主文件 → 删标记；备份不可信就进失效态 | 断电后「标记在、备份没落盘」会让恢复把空备份盖到主文件上 | §4.2 |
| 归档并清空（2026-11-26） | 读源、写归档、清空在一次持锁内完成 | 分两次持锁时，其间的追加会被清掉且不在归档件里 | §4.2 |
| 验收包（2026-11-26） | `qa` 构建类型（包名 `.qa` 后缀），与日常包并存 | 验收曾直接打在真实笔记上，出过勾选打偏、脏草稿落盘的事故 | §7 |
| 分享「文件」（2026-11-25，specs 109） | 不接收、提示；不读取文件内容 | 读取文件内容属新能力，按范围冻结线另行立项 | §1.2 |

## 10. 阅读地图

想改某类东西 → 先读哪：

| 想做什么 | 先读 | 再动 |
|---|---|---|
| 条目格式/解析/时间戳/条目寻址 | §3.1–3.3 | `EntryParser`（及 `EntryParserTest`） |
| 新增复制/分享类出口 | §3.3 不变量 2 | `stripIsolationMarkers` 接入点 |
| 存储后端行为 | §4 | `FileBasedMarkdownFile` / `SafMarkdownFile` |
| 数据文件访问失效／切换数据文件 | §4.1 | `ui/StorageAccess`、`FileRepository`、`MainScreen` |
| 分享接收 | §1.2、§3.3 出口表 | `util/ShareIntake`、`ShareReceiverActivity` |
| 页面/交互 | §1、`ui/` 各文件头注释 | `MainScreen`（状态在 Compose `remember`/`rememberSaveable` 里，无 ViewModel，§6.4） |
| 主题/移入/移出/转移 | §3.5 | `TopicMoveTransaction`＋`ui/MoveFlow` |
| 归档/恢复/清空 | §3.5＋§4.2 | `util/ArchiveTransaction`＋`ArchiveRepository`＋`ui/ArchiveFlow`/`ui/ArchiveRestore` |
| 对话框/多选状态保全 | §6.4 | `ui/StateSavers`/`ui/SafeFocus` |
| 加 JVM 单元测试 | §7 | `src/test/` 对应包 |
| 加真机用例／验收脚本 | §7、§12 | 先在 `qa/test-cases.md` 登记用例，脚本放 `qa/suites/`（流程见 `qa/README.md`） |
| **review 一个改动** | §11 | 按改动面过评审清单 |
| **验收一个功能** | §12 | 单测 + 真机验证要点 |

## 11. 变更评审清单（review 用）

评审 PR / 自查时按改动面逐条核对。清单是下限不是上限——§3/§4 的不变量永远适用。

**动了数据协议（`EntryParser` / 条目格式 / 时间戳）**
- 宽松正则仍同时匹配秒级与毫秒级；写入仍固定 3 位毫秒
- 写侧隔离（不变量 1）与出口剥离（不变量 2）保持对称；新增出口已登记进 §3.3 出口表
- 单调性只约束 `append()` now 路径；`appendEntry` 仍允许插入旧时间戳
- 旧文件仍可解析：秒级条目、无 ZWSP 的历史归档、混合格式
- 批量删除/移入事务/单条编辑与 `parse` 共享扫描（`buildContentWithoutEntries`、`findEntrySpan` 消费同一行区间产物，无平行边界逻辑）；移入事务单次持锁先写后删（§3.5）
- 有纯 JVM 单测；`architecture.md` §3 已同步修订

**动了存储层（`FileBasedMarkdownFile` / `SafMarkdownFile` / 工厂）**
- 新增读写方法持 `FileOperationLock`；跨多个原语的「读—改—写」在一次持锁里完成，中途不放锁（§4.3）
- 读失败没有被当成空文件处理（对照 §4.4 四条破坏链，不要新增第五条）
- SAF 写路径若变，核对写入协议四步与恢复判定表（§4.2）——「标记在则备份必完整」与「恢复不了不删标记」两条不能破
- 动了切换数据文件／回退默认：先消费恢复件，消费不了不得删（`releaseRecoveryFiles`，§4.2）
- 界面要提示「已从备份恢复」时经 `takeRecoveryNotice()` 取，不直接读本次读的 `recovered`（§4.2「提示归属」，TD-095）
- 动了 `FileRepository` 的配置读写：界面侧不得缓存存储模式，句柄经 `openCurrentDocument` 现取（§4.1）
- 分享入口两条分支都经 `openCurrentDocument` 取句柄（§4.1）——改取用点或工厂签名时核对这里

**动了 UI / 内容出口**
- 新的内容出口走 `stripIsolationMarkers` 或经 `parse` 产物（§3.3 出口表）
- 新写入路径的句柄须经 `data.openCurrentDocument` 取得（写后通知自动触碰刷新键）；不经取用点的句柄（主题/归档）不得触碰主列表刷新（§6.3）
- 新增耗时操作不落在主线程同步 I/O（对照 §6.1 清单，只减不增）
- 动了共享组件（`EntryListScreen`/`SwipeCard` 等）→ 逐宿主核对（主列表/归档详情/主题详情/工作区），readOnly 页语义是否仍成立
- 单条编辑／删除一律按 `EntryKey` 寻址，不新增按时间戳的入口（§3.2）
- 读类动作先看 `readAllWithStatus().failed` 再解释内容（§4.4）
- UI 决策逻辑落纯函数并配 JVM 全组合测试；出口格式化改动扩 `ExportFormatTest`
- 新增「不保存、重载再得」的状态时，同时写它在恢复路径上的重载——首次进入时的那次加载，恢复路径上不会再跑一遍（§6.4，TD-094）

**动了 manifest / 权限**
- exported 组件清单未意外扩大（当前仅双 Activity）；新增 receiver/组件须同步核对 §8.3 攻击面描述
- 新增权限有明确用途；`allowBackup` 若变动，须先推翻 §8.3 决策②（拥抱云备份）再动

**动了 SP 键（事实上的持久化协议）**
- SP 文件名与键（`appendo`、`appendo_topics`、`created_` 前缀与 `first_move_guide_shown`，§3.6）：改名即丢用户偏好/主题元数据

**任何改动（通用）**
- 按根 CLAUDE.md「任务完成检查」逐项过文档清单，**"改动面 → 本文回改小节"的映射显式过一遍**——§4.3/§8.3 曾因漏做此步而与代码脱节（四角色评审教训）

## 12. 验收手段（验收用）

> "状态"列如实记录最近一次执行情况；"未执行"≠ 通过。架构评审批次一的真机验收已于 2026-11-27、11-30 执行（RMX3560／Android 14，qa 包），逐例结论与证据位置在 `plans/completed/data-integrity-plan.md` §5。**设备通道说明**：这台 ROM 上 `run-as` 读不了外部私有目录（`Android/data/<包>/files`：Permission denied），默认文件、主题文档、归档件的字节级证据改走 `adb backup -noapk -f <文件> <qa 包名>`（应用须 debuggable；系统确认框点「备份我的数据」；备份后应用进程被杀）；`run-as` 对内部目录仍可读写。造不出只读的自定义目录文档（共享存储经 FUSE 忽略 `chmod`）。更多通道备忘见该计划 §4。**驾驭库与验收脚本在测试子项目 `qa/`**（[`qa/lib`](../qa/lib/)、[`qa/suites`](../qa/suites/)）——设备通道的差异封装在驾驭库里（`abk.py` 走 `adb backup`，`drv.runas` 读写内部目录），操作手册见 [`qa/README.md`](../qa/README.md)。这批脚本 2026-12-03 收进仓库后**尚未在真机上重跑**，首次实跑随下一个批次的验收进行。

| 验收对象 | 手段 | 状态 |
|---|---|---|
| 单元回归 | `./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1` 全绿（改数据协议/存储层必跑） | ✅ 2026-11-27（架构评审批次一 366 用例，0 失败 0 跳过，`--rerun-tasks` 从零重跑；此前基线 v1.6.1 的 270）；2026-12-01 验收缺陷修复后 382 用例，0 失败 0 跳过（三个提交各自的树上全量重跑：374／379／382）；2026-12-02 v1.6.2 发布前 `--rerun` 重跑：382 用例 0 失败 0 错误 0 跳过 |
| 构建 | `./gradlew :Appendo:assembleDebug :Appendo:assembleQa` 成功 | ✅ 2026-11-27；`assembleDebug`／`assembleQa` 2026-12-01 在 `cc25407` 上重跑成功；2026-12-02 `assembleQa` 在 `8308214` 上重跑成功并装机；v1.6.2 发布前 `assembleDebug`／`assembleQa` 在发布提交的树上重跑成功 |
| 默认模式数据完整性（真机） | 追加/删除/编辑后核对文件：qa 包用 `adb shell run-as com.yiyue31.android.appendo.qa cat /storage/emulated/0/Android/data/com.yiyue31.android.appendo.qa/files/Appendo.md`（Android 11+ 文件管理器**无法**访问该目录，勿用"文件管理器查看"）；核对内容完整、无半写、无 BOM。RMX3560／Android 14 上这条 `run-as` 读法被拒，改走 `adb backup`（见上） | ✅ 2026-11-27（qa 包；毫秒时间戳严格递增、按 key 编辑／删除后其余条目逐字节不变） |
| SAF 模式（真机） | 切换外部文件 → 写入 → 读回一致。崩溃恢复需**在写入窗口内中断**才触发（"限制后台后杀进程"发生在后台化时、造不出窗口，勿用）；定时 `am crash` 命中不了十几毫秒的窗口，配方改用同 uid 的看门狗：`run-as <qa 包> sh -c '…'` 在应用数据目录轮询 `.pending`，一有内容就 `kill -9`（数据文件用约 6MB 的，窗口才够长） | ✅ 2026-11-30：切换、写入、读回一致；写入窗口内杀进程 8 次（主文件没动／被截成 0 字节／已整份写入三种落点）＋摆状态 10 次，每次重拉都回滚到写前字节、`.pending` 删除、之后追加正常。**提示曾不可靠**：「检测到上次异常退出，已从备份恢复」18 次只出现 4 次（TD-095）——2026-12-01 已修（`174a284`，JVM 5 例钉住）；✅ 2026-12-02 复验：写入窗口内杀进程 3 次（三种落点）＋摆状态冷启动 6 次＋分享接收写路径 3 次，回滚 12/12、提示 12/12 |
| 数据文件失效态与切换（真机） | TC-110、111、119、124（qa 包）：撤销授权或移走文件后冷启动 → 弹框、配置仍在；重选原文件 → 数据完整；回退默认 → 显示默认文件；选只读文件 → 提示、不切换 | ✅ 2026-11-27（首启引导）、11-30（其余）：移走文件后冷启动弹框、配置保留；关闭后面板可见、无假空态；失效态下追加失败并重弹、草稿保留；恢复访问后回前台即恢复；失效对话框的「重选文件」「回退默认」出口均过；重选同一文件逐字节不变；切到空文件显示空态；四个读类动作均「读取失败」。**未做**：只读文件（本机造不出，JVM 覆盖）；「撤销授权」触发（同包覆盖安装后授权仍在） |
| 同时间戳两条（specs 110） | 只归档 → 编辑其中一条 → 恢复该归档；对其中一条编辑／删除 → 该条生效、另一条逐字节不变；两条间切换编辑草稿不串 | JVM ✅ 2026-11-26（`FileBasedMarkdownFileIntegrityTest`、`SafMarkdownFileTest`、`EntryDeletionIntegrationTest`）；真机 ✅ 2026-11-27（TC-117 主界面与工作区，改前／改后逐字节比对） |
| 删除最后一条（TD-016 修复后） | 删除唯一条目 → 列表立即清空、计数归 0、与"已删除"Toast 一致 | ✅ 2026-09-02（用户验证：删空立即归零） |
| 出口干净度 | 复制全部/复制单条/分享/日历预填 → 粘贴进**可检测 U+200B 的工具**（支持"显示不可见字符"的编辑器或在线 zero-width 检查器）比对无零宽字符 | JVM 字符级 ✅ 2026-11-26（`ExportFormatTest`：内容本身长得像结构标记时与用户原文逐字符相等、零宽字符扫描）；真机粘贴检查 ⛔ 未做 |
| 归档并清空／归档恢复 | 归档失败不清空；恢复只追加缺失条目、Toast 报「已追加 X 条（跳过 Y 条已存在）」 | JVM ✅ 2026-11-26（`ArchiveTransactionTest` 含并发追加不丢；`ArchiveRestoreDeduplicationTest` 直调生产路径）；真机回归 TC-020／021／022／097／099b／099c ✅ 2026-11-27（恢复 toast「已追加 1 条（跳过 4 条已存在）」）。TC-097 的用例字面与实现不一致已订正；主题侧二选一框正文 2026-12-01 按设计改为两路各一句（TD-096，`cc25407`），✅ 2026-12-02 真机：两路各一句、紧贴各自的按钮，「只归档」结果不变，主界面框不变 |
| 归档删除（TC-023） | 归档管理右滑归档卡 → 确认框「删除归档」→ 删除；「取消」不删 | ✅ 2026-12-02（qa 包 1.6.2-qa：删前归档件 1 份、删后 0 份，主文件不变；这条代码自 v1.6.1 未动，此前没有执行记录） |
| 分享接收 | 分享一个文件（只有附件）→ toast「不支持接收文件，未追加」、文件不动；分享到达后立即切深浅模式 → 只追加一条 | 判定 JVM ✅ 2026-11-26（`ShareIntakeTest`）；真机 ✅：仅文件、文本＋文件、非 SEND 动作（2026-11-27），分享后 0.05 秒切系统深色——接收 Activity 被重建，回执 1 次、只追加 1 条（2026-11-30）。分享上限 10000／10001 字（TC-053）与自定义目录失效时分享回退默认文件并明示（TC-057）同日真机过 |
| qa 包隔离 | 安装 qa 包 → 桌面出现「Appendo QA」，与日常包并存，日常包数据不变 | 构建、包名与应用名核对 ✅ 2026-11-26；装机 ✅ 2026-11-27；日常包不变 ✅ 2026-11-30（验收前后内部文件与数据文件的大小、sha256、修改时间逐项相同）；2026-12-02 回归前后同法复核不变 |
| 导航参数含 `%` | 新建名含 `%` 的主题并进入 → 可正常进入工作区 | ✅ 2026-11-27（TC-125：名含 `%` 的主题可进工作区、名含 `%` 的归档可打开） |
| 升级兼容 | 旧秒级数据装新版本条目可读、计数正确（默认模式需 adb 推送旧格式文件；SAF 模式可外部构造后选择） | ✅ 2026-08-31（1.2.0→1.2.1 数据保留） |
| 移入/移出/转移（真机） | 多选移入主题 → 工作区与主列表两侧核对；移出/转移往返；失败态（授权失效）对话框保持重试幂等收敛 | ✅ 移入：v1.4.0 真机合并验收（`plans/completed/topic-ia-split-plan.md`）；转移等：v1.6.1 真机马拉松 TC-045／050 与 09x 段过（执行注记见 test-cases 修订记录 v1.2.1） |
| 主题工作区（真机） | 编辑/删除/批量/新增/复制/分享/归档与主界面同权走查；标题行计数防闪（重载不闪 0） | ✅ 2026-11-23（v1.6.1 真机马拉松：09x 段真机全过，降级清单见 `plans/completed/v1.6.1-quality-plan.md` §4） |
| UI 状态保全（真机） | 多选/对话框/草稿在深浅切换重建后恢复；恢复开态对话框聚焦不崩（SafeFocus）；进程死亡后重拉同样恢复；陈旧目标校验 | 部分 ✅：重建恢复＋SafeFocus 防崩 2026-11-20；进程死亡（`run-as kill -9`）2026-11-30——主界面与工作区的输入草稿（TC-104）、编辑目标被外部删掉后关框且草稿保留、选中集剔除已删条目（TC-105）均过；移入流程的目标列表经重建后为空（TD-094）已于 2026-12-01 修复（`607eb15`）；✅ 2026-12-02 复验：两宿主的目标选择步与同名指路步，经 uiMode 重建与进程死亡重拉共 8 条腿全过。TC-103（对话框堆叠）与「不保留活动」腿本机构造不出 |
| 主题（v1.3，真机） | ①三态切换即时生效 + 重启保持 + 滚动/导航不重置；②跟随系统：前台实时/后台切回/切回手动独立；③深色走查（三页+全部对话框+菜单+空状态+滑动中间态+状态栏图标）；④冷启动三模式无闪屏 + 深色系统分享无白闪；⑤浅色回归 | ✅ 2026-09-18 全部通过（三态/跟随系统前后台/深色走查/浅色回归；含持久化 `commit()` 修复 TD-024） |
| 出口格式化（v1.3，真机） | 分享全部 → 有道云笔记/系统便签全部条目完整可见（原只显示第一条）；复制全部粘贴干净；单条复制不变 | ✅ 2026-09-18 用户验证通过 |

---

**维护约定（两级）**：①涉及 §3 数据协议或 §4 完整性语义的代码改动，**必须**同步修订本文对应小节（"单一权威源"成立的前提）；②其余任何改动（新文件/新写点/测试/验收状态），按 §11 通用条款的"改动面 → 本文回改小节"映射显式过一遍——§4.1 接口清单与 §6.4 Saver 计数曾因漏过此步而滞后（三方评审教训）。

**与源码树各包 CLAUDE.md 的分工（2026-11-24 裁定）**：**系统级现状描述（数据协议/路由/刷新语义/不变量/接口成员）只在本文维护**；包级 CLAUDE.md 只保留目录导读＋扩展指南，不复制协议细节——同一事实不两处维护。包级文档与本文冲突时以本文为准。

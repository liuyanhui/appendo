# Appendo 架构文档

> **本文定位（维护规则，任何修订须遵守）**：本文面向**人类程序员**，服务三个用途——
> 1. **学习**：理解系统现状与设计理由（"是什么、为什么"）；
> 2. **评审（review）**：作为代码评审依据——用 §3/§4 的不变量与 §11 的清单核对改动；
> 3. **验收**：作为功能验收依据——用 §12 的验收手段逐项验证。
>
> 因此本文是"现在的系统长什么样"的**唯一权威来源**，人与 AI 共用（AI 不另设架构文档）；内容须与代码一致，不一致时以代码为准并**回头修订本文**；只写"是什么、为什么"，不写过程史（历史见 [design.md](./design.md)、[design/](./design/)、[specs.md](./specs.md)）；结论可核验（引用 `文件#符号`，不引行号）。图表用 Mermaid 表达（GitHub/GitLab 原生渲染；VS Code 预览需较新版本或 Mermaid 插件）；交互式全景与批次二改动可视化见单文件附图 [architecture-map.html](./architecture-map.html)（非权威源，以本文为准）。

**编号图例**（正文偶尔引用的内部编号体系）：

| 编号 | 含义 | 定义处 |
|---|---|---|
| `TD-xxx` | 技术债编号 | [plans/debt-tracker.md](./plans/debt-tracker.md) |
| `K-x` | 代码级已知问题 | 本文 §8.1 |
| `specs NNN` | 需求条款号 | [specs.md](./specs.md) |
| `TC-xxx` | 测试用例编号 | [qa/test-cases.md](../qa/test-cases.md) |

## 0. 30 秒速览与新手上手

| 维度 | 当前现状（**v1.6.3 / versionCode 16**，2026-12-14） |
|---|---|
| **架构形态** | 极简 Android Compose 应用，**无数据库、无 ViewModel**；单个 Markdown 文件即唯一数据源 |
| **源码根目录** | `Appendo/src/main/java/com/yiyue31/android/appendo/`（Gradle 模块名是 `:Appendo`，不是 `:app`） |
| **构建前提** | JDK 17+、Android SDK 34（详见 [`README.md`](./../README.md)「构建」）；日常使用用 `debug` 变体，本地真机验收用 `qa` 变体（包名带 `.qa` 后缀，可与日常包并存） |
| **四层分工** | 入口（双 Activity 同进程）→ `ui/`（Compose 屏＋状态保全）→ `data/`（配置/仓库＋唯一句柄取用点）→ `util/`（条目协议＋模板基类＋双存储 I/O 接口＋事务） |
| **写后刷新** | 主文档句柄一律经 `data.openCurrentDocument` 取得并自带 `onWritten` 回调，写盘成功自动更新逻辑修改时间，主界面每 2 秒轮询自刷 |
| **测试资产** | 纯 JVM 单测 **37 类 / 433 用例**（`Appendo/src/test/`）＋ 独立真机测试子项目 **`qa/`**（103 条用例、现行断点续跑回归套件、正式包发布核对 `rel.py`） |
| **可视化附图** | 交互式单文件网页 [architecture-map.html](./architecture-map.html)（浏览器直接打开，离线可用，支持浅/深色） |

**新手高频词速查（先扫一眼再读正文）**：

| 词 | 大白话含义 |
|---|---|
| **SAF** | Android Storage Access Framework（系统文件选择器）。Appendo 的「自定义目录」模式通过它读写用户自选的外部文件（拿的是 `Uri`，不是普通 `java.io.File`） |
| **ZWSP** | 零宽空格（`U+200B`，肉眼看不见）。若用户写的文字长得像条目分隔线或时间戳标题，写入时在行首加一个 ZWSP 防止解析出错，复制/分享时自动剥掉（§3.3） |
| **EntryKey** | 条目的唯一寻址键，由「完整时间戳 ＋ 原文内容」组成（`util/EntryKey.kt`）。时间戳允许重复，所以编辑/删除不能只按时间戳找条目 |
| **逻辑 mtime** | 应用自己存在 `SharedPreferences` 里的「最近写入时间戳」，不是文件系统 mtime。用来通知 2 秒轮询「文件变了，快刷新列表」（§6.3） |
| **I/O 缝（Seam）** | 把底层磁盘/系统读写抽成小接口（`FileBasedDocumentIo`、`SafDocumentIo`），让单元测试可以替换成假实现、稳定模拟写入失败，而不必真搞坏磁盘 |
| **宿主** | 复用同一套列表、多选或移入流程的页面组件（主要是主界面 `MainScreen` 和主题工作区 `TopicWorkspaceScreen`） |
| **软恢复** | SAF 不支持原子重命名，写入时先写 `.bak` 备份和 `.pending` 标记；如果写一半崩溃，下次读取自动用备份还原——最近一次未写完的改动可能丢，但文件不会损坏成半截 |
| **SP** | Android `SharedPreferences` 本地轻量键值对存储 |
| **qa 包** | 专用于真机测试的构建变体（`./gradlew :Appendo:assembleQa`，应用名「Appendo QA」），数据与日常包完全隔离 |

**按阅读目的直达**：
- **第一天上手**：[§1 系统概览](#1-系统概览)（含「10 分钟读代码路线」）→ [§2 模块地图](#2-模块地图) → [§10 阅读地图](#10-阅读地图)（建议配合浏览器打开 [architecture-map.html](./architecture-map.html)）
- **要改核心协议或存储**：[§3 数据协议](#3-数据协议) → [§4 存储双模式与完整性](#4-存储双模式与完整性) → [§6 并发与线程模型](#6-并发与线程模型现状)
- **要做评审或验收**：[§11 变更评审清单](#11-变更评审清单review-用) → [§7 测试策略](#7-测试策略) → [§12 验收手段](#12-验收手段验收用)

<details>
<summary>修订记录（2026-08-31 ～ 2026-12-14，共 20 条，点此展开）</summary>

| 日期 | 变更人 | 变更摘要 |
|------|--------|---------|
| 2026-08-31 | Yiyue + Claude | 初版（v1.2.0 源码逐文件核实的现状快照）；定为学习/评审/验收三用途并新增 §11/§12；v1.2.1 技术债批次（TD-010~015）同步 |
| 2026-09-01 | Yiyue + Claude | 四项产品决策落地（§9 ADR：输入不 trim／allowBackup 拥抱云备份／旧数据首启迁移／贪睡漂移） |
| 2026-09-02 | Yiyue + Claude | v1.2.2 收尾：K10~K13 修复与真机验收同步（含 TD-021 SAF 授权失效自愈） |
| 2026-09-17 | Yiyue + Claude | v1.3 主题功能（`ui/theme`、`theme_mode` 键）同步；浅色对比度取舍登记 TD-023 |
| 2026-11-06 | Claude | v1.4「移入主题＋主题 IA 分家＋归档清空合并」同步 |
| 2026-11-23 | Claude | v1.6.1 质量批同步：新增 §6.4 UI 状态保全（JVM 用例 246→270） |
| 2026-11-24 | Claude ＋ 三方评审 | 面向人类程序员的可读性大修与三方评审修复；建立包级 `CLAUDE.md` 分工规则（系统级现状只在本文维护） |
| 2026-11-25 | Claude | 四张 ASCII 架构图升级为 Mermaid 图表 |
| 2026-11-26 | Claude | 架构评审批次一「数据完整性修缮」同步（`EntryKey` 寻址、SAF 写入协议与失效态、`ArchiveTransaction`、验收包 `qa`） |
| 2026-11-30 | Claude | 批次一真机验收回填与设备通道说明（TD-094/095/096 登记） |
| 2026-12-01 | Claude | 批次一验收缺陷修复同步（TD-094/095/096，JVM 366→382） |
| 2026-12-02 | Claude | 验收缺陷真机复验回填与 **v1.6.2 发布**（TC-023 首次真机通过） |
| 2026-12-03 | Claude | 建立独立测试子项目 `qa/`（用例迁至 `qa/test-cases.md`）并新增可视化附图 [architecture-map.html](./architecture-map.html) |
| 2026-12-07 | Claude | 架构评审批次二「当前文档单点归属与存储重构」同步（`BaseMarkdownFile`、`FileBasedDocumentIo`、写后通知收口、TD-090 摘要命名、JVM 382→433） |
| 2026-12-14 | Yiyue + Claude | **v1.6.3 发布同步与多角色评审可读性大修**：补 §0 速览/上手/高频词词典与 §1「10 分钟读代码路线」；折叠修订记录与已关闭的 K1~K13；修正源码级事实偏差（`android.util.Log` 边界、`isTimestampLine`/`isSkippableLine`、`EntryListScreen` 三宿主、`Theme.kt` 浅色对比度、`rememberSaveable` 红线因果、`onWritten` 边界、TD-086 例外、SP `commit()`/`apply()` 契约、TD-090 已修复）；同步 `qa/` 清理与 v1.6.3 验收记录 |

</details>

---

## 1. 系统概览

appendo 是一个极简 Android 速记应用：通过系统分享或手动输入收集文字，全部追加到一个 Markdown 文件里；支持条目编辑/删除、归档、主题工作区、添加到日历（v1.5.0 起应用内提醒退役，日历承接）。

核心设计判断：**Markdown 文件是唯一数据源（source of truth）**。没有数据库、没有 ORM——条目即文件里的文本块，时间戳标题行既是边界也决定排序；条目的标识是「时间戳＋内容」（`EntryKey`，§3.2）。整个系统的复杂度都源于把"一个人类可读的文本文件"当数据库用时必须回答的问题：

- 用户内容可能长得像条目边界 → 用零宽空格隔离（§3.3）
- 两个 Activity 会并发写 → 全局锁 + 原子写（§4）
- 文件可能被系统杀进程写到一半 → 原子写/软恢复（§4.2）
- 数据文件可能访问不了（换机后自定义目录的授权失效）→ 主界面进失效态、由用户选出口，不自动回退（§4.1）

> **和常见 Android 架构不一样的地方（新人防误拆提醒）**：
> 1. **为什么不用 Room 数据库**？用户需要的是随时可复制、可备份、人类肉眼可读的纯 Markdown 文件，单文件即真相。
> 2. **为什么不用 ViewModel / StateFlow**？页面极少、逻辑集中在纯函数 `util/` 中，Compose `rememberSaveable` 已足够保全状态（刻意保持简单，记在 TD-008）。
> 3. **为什么主列表用「每 2 秒轮询 SP 逻辑时间戳」而不是内存回调**？因为系统分享经由独立的 `ShareReceiverActivity` 写入，主界面当时在后台不知道发生了写入——两者共用一个 `SharedPreferences` 时间戳作信号最简单可靠（§6.3）。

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

- **util 不依赖 ui / data**：真正零 `android.*` import 的纯核心包括 `EntryParser`、`ArchiveTransaction`、`TopicMoveTransaction`、`ShareIntake`、`RefreshGuard`、`CalendarEntryMapper`、`DuplicateHintThrottle` 等；`BaseMarkdownFile`、`FileBasedMarkdownFile`、`FileBasedDocumentIo` 仅依赖 `android.util.Log`（靠 `build.gradle.kts` 的 `isReturnDefaultValues = true` 跑纯 JVM 单测）；`SafMarkdownFile` 的算法骨架经 `internal` 主构造与 Android I/O 隔离，公有便捷次级构造仍接受 `Context`/`Uri`。
- **ui / data 单向依赖 util**（已知唯一反向依赖例外：`data/ThemePreferences.kt` 引用了 `ui/theme/Theme.kt#ThemeMode`，登记在 TD-086）。
- **`ui.MainScreen` 直接拿 `MarkdownFileOperations` 句柄做读写**：句柄经 `data.openCurrentDocument` 按持久化配置现取，不缓存在界面里（§4.1）；无 ViewModel / Repository 中间层（TD-008）。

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

> **新手 10 分钟读代码路线（串通「新增一条笔记 → 落盘 → 列表刷新」）**：
> 1. `MainActivity.kt` — 看 5 条页面路由，定位首页 `MainScreen`；
> 2. `ui/MainScreen.kt` — 搜索 `performAppendSave` 和 `refreshEntryCount`，看界面如何发起写入与 2 秒轮询刷新；
> 3. `data/StorageConfig.kt` — 看 `openCurrentDocument` 如何按配置创建当前文档句柄并挂上写后回调 `onWritten`；
> 4. `util/BaseMarkdownFile.kt` — 看加锁模板方法（`synchronized(FileOperationLock)`）与写盘后触发 `notifyWritten()`；
> 5. `util/EntryParser.kt` — 看单条 Markdown 块是如何格式化、隔离零宽空格与解析回列表的。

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
| `EntryListScreen.kt` | 可复用条目列表：滑动删除/长按复制/点击编辑/多选勾选；`headerSlot` 头部槽（**三宿主共用**：主列表 / 主题工作区 / 归档详情） |
| `TopicWorkspaceScreen.kt` | 主题工作区：编辑/删除/批量/新增/复制/分享/归档，与主界面同权（`topic_workspace/{filePath}` 路由）；标题行＋防闪计数 |
| `TopicListScreen.kt` | 主题独立页：卡片/页内新建/空主题删除/左滑改名（左滑恢复已于 v1.6.0 退役） |
| `ArchiveListScreen.kt` | 归档管理：仅整文件归档（主题入口在 `TopicListScreen`）；`ArchiveEntryKind` 枚举在此 |
| `ArchiveDetailScreen.kt` | 归档详情只读页（kind 路由参数保留但主题路径已退役，§1.2） |
| `EntryInputDialog.kt` / `EntryEditDialog.kt` | 无状态共享对话框（草稿提升宿主、onSave 单源、日历时序归宿主） |
| `EntrySaveOps.kt` | 共享写盘/出口小件：`tryEditSave`/`tryAppend`/`copyToClipboard`/`validationToast`——两宿主样板单源 |
| `MoveFlow.kt` | 移入/移出/转移三动词共享状态机：`MoveFlowHolder`＋`MoveOutcomeMapping` 决策映射＋`MoveRestoreDecision` 恢复重推导＋共享执行编排 `executeMove`（返 `Job?`）与重载后对账纯函数 `reconcileAfterReload`（§6.4；批次二收口两宿主镜像） |
| `ArchiveFlow.kt` | 归档共享编排：sealed `ArchiveOutcome` 三分类＋决策映射 `archiveActionFor`＋`runArchive`（调 `util.ArchiveTransaction`）＋配套文案与二选一框——主界面/工作区共用 |
| `TopicMoveDialogs.kt` | 移入流程对话框：目标选择/新建命名/同名确认/失败重试/多选预览 |
| `ArchiveRestore.kt` | 归档恢复：确认框＋`restoreFromFile`（经 `appendMissingEntries` 一次写入，在 IO 线程）＋toast 映射；归档页消费（主题恢复入口已退役） |
| `MultiSelect.kt` | 多选选中集 `retainedSelection` 纯函数＋contextual 顶栏（`onMoveIn` 可空缺省——工作区不再传空 lambda）；`LinkEntry.entryKey` 扩展属性 |
| `SwipeCard.kt` | 滑动手势骨架：右删/左恢复或改名/禁止删除时偏移锁死为 0；`ArchiveCard`/`TopicCard` 薄包装；振动反馈 internal 共享 |
| `TopicBadge.kt` | 主题首字标色板派生纯函数（对比度 ≥4.5:1，测试以 WCAG 公式独立复算） |
| `StateSavers.kt` | 状态保全 Saver 六枚（§6.4）——纯核心禁 import android.* |
| `SafeFocus.kt` | 恢复开态自动聚焦防崩：`requestFocusSafe()`（等一帧＋runCatching） |
| `Microcopy.kt` | 微文案常量源 |
| `LinkEntry.kt` | UI 条目模型：`timestamp`＋`content`，派生 `timestampDisplay`；寻址用 `entryKey`（§3.2） |
| `ToastUtils.kt` | 反色药丸 Toast（随应用主题反转），兼容旧版 Android |

**`ui/theme/`**

| 文件 | 职责 |
|---|---|
| `Theme.kt` | `ThemeMode` 三态（跟随系统/浅色/深色）＋双 ColorScheme（深色 WCAG AA ≥4.5:1；浅色沿用组件级 3:1 取舍，TD-023）＋success 扩展色＋状态栏同步；全 UI 经 `MaterialTheme.colorScheme` 取色（平面卡视觉裁定见 §9 ADR，色值表见 `ui/theme/CLAUDE.md`）；XML 侧只管冷启动窗口背景/状态栏 |

**`EntryParser` 的地位**：所有"什么是一条条目"的知识（判定/解析/格式化/边界/时间戳单调/隔离标记/出口格式化/批量删除与追加规划）都收敛在这一个纯函数 object 里。写侧（`format`）和读侧（`parse`）对称，两个存储实现经 `BaseMarkdownFile` 共享同一套算法——避免行为分叉。（SAF 软恢复判定独立收在 `SafMarkdownFile` 与 `SafDocumentIo` 中。）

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
- **读侧隔离（编辑不再丢行）**：内容中恰为 `---` 或以 `# Appendo` 开头的行，写入侧与时间戳行同样加 ZWSP（零宽空格 `U+200B`，详见 §3.3）隔离、读侧还原。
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

> **不变量 1（写入隔离）**：任何写入路径（`format`/`buildUpdatedLines`）都会对「去掉前导 ZWSP 后命中**三类隔离形态之一**」的内容行加一个 ZWSP 前缀；已带前缀则不加（幂等，防多次读写重复叠加）。三类隔离形态由一对谓词组合定义：`EntryParser.isTimestampLine`（时间戳标题行）与 `EntryParser.isSkippableLine`（恰为 `---` 或以 `# Appendo` 开头）。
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

**隔离形态清单（TD-015）**：时间戳行（`EntryParser.isTimestampLine`）与分隔/文件头行（恰为 `---` 或以 `# Appendo` 开头，`EntryParser.isSkippableLine`），共三类；**写侧隔离、读侧跳过与还原共用同一对谓词，不可分叉**。旧条目经进入主界面时自动迁移补隔离（§3.1）。

已知边界：历史归档（v1.1 之前创建）无 ZWSP 保护；外部编辑器直编 `Appendo.md` 不受支持（复制/分享是内容离开应用的主路径，为其保真；README 已声明）。

### 3.4 提醒 sidecar（已退役）

> **v1.5.0 整节退役（specs 16.C，2026-11-16）**：自建提醒子系统（sidecar SP `appendo_reminders`、闹钟调度、通知、开机补发、对账、深链）整体移除；提醒诉求由系统日历承接（`CalendarLauncher` ACTION_INSERT 单向预填）。存量 sidecar 升级后静默作废（文件残留无害，卸载随清）。历史设计＝tag `archive/self-built-reminders-final`。

### 3.5 归档文件与主题文档

**归档文件**：

- 命名两形态（并存于盘上，按前缀区分）：主界面归档 `Appendo_<yyyyMMdd_HHmmss>[_n].md`；主题归档 `Appendo_<主题名>_<yyyyMMdd_HHmmss>[_n].md`。同秒冲突以 `_n` 递增后缀规避（`FileRepository.getArchiveFile` 上限 100，满则返 null＝归档失败不覆盖）；存应用私有外部目录 `getExternalFilesDir`（即使当前活动文件是 SAF 模式；外部目录不可得时兜底内部 `filesDir`，与 topics 同款）。
- 识别与解析：同目录下文件名以 `Appendo_` 开头、`.md` 结尾（`ArchiveRepository.listArchiveFiles`）；时间戳/来源解析收敛 `archiveFileFor` 单点——尾部锚定正则（主题名可含下划线/纯数字，只能从尾部匹配时间戳；旧式先试，两式皆支持 `_n`），新式名产出 `ArchiveFile.sourceTopic`。
- 创建：经 `util.ArchiveTransaction`——单次持锁内读源、写归档件（`FileBasedMarkdownFile.writeAll`，与活动文件同格式，含 ZWSP），「归档并清空」路径再清空源；期间分享接收的追加被锁挡住（§4.2）。主界面和主题工作区共用 `ui/ArchiveFlow` 编排，仅配套文案与善后不同。
- 恢复（归档管理页左滑）：`ui/ArchiveRestore.restoreFromFile` 解析归档与当前文件，按 `timestamp|content` 去重，经 `appendMissingEntries` **单次持锁、一次写入**——全有或全无：读不了或写不了就一条也不加，可原样重试。保留原时间是去重真正生效的前提。按实追加数出 toast。**复制语义**：归档文件原条目保留。

**主题文档**（v1.4「移入主题」，`topics/` 子目录）——与归档同级的第二种衍生文档：

- 存储位置：`getExternalFilesDir/topics/<用户命名>.md`，**与主文件存储模式无关**（SAF 主文件时主题仍在私有目录）；正向标识＝`topics/` 目录成员关系（非命名排除式判据）。`topicsDir()` 对 `getExternalFilesDir` 为 null 的兜底与双候选目录合并扫描自愈见 `TopicRepository`。
- 文件格式：**完全沿用 §3.1 协议**（`# Appendo` 文件头＋同一条目模板＋ZWSP 隔离不变量）——`parse`/`formatForExport` 直接可用；移入条目**原时间戳原样**、按时间戳字符串升序追加到目标末尾。
- 创建时间元数据：SP `appendo_topics` 的 `created_<文件名含.md>`（epoch millis，一律 `commit()`）；key 丢失时首见以 `file.lastModified()` 回写一次后冻结；移入只改文件不动 SP——列表排序＝createdAt 倒序，稳定不漂移；条数不入 SP，加载时实时 `EntryParser.countEntries`。
- 命名规则（`data/TopicRepository.kt#TopicNameRules` 纯函数，校验顺序固定）：空名 → 保留字（`Appendo` 全等/`Appendo_` 前缀，大小写不敏感）→ 非法字符（`/ \ : * ? " < > |` 与 ASCII 不可见控制字符）→ 长度 ≤50 → 同名（按显示名大小写不敏感比对，阻止并确认）。
- 删除：仅空主题（0 条）可删（先删文件成功后删 SP key）；非空主题禁止右滑删除（偏移锁死为 0，并给一次性提示）。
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

| 文件 | 键 | 落盘方式 | 用途 |
|---|---|---|---|
| `appendo` | `use_saf` / `file_uri` / `file_last_modified` | `apply()`（异步） | 存储模式、SAF URI、**逻辑 mtime**（§6.3，仅作进程内刷新信号） |
| `appendo` | `theme_mode` | `commit()`（同步） | 外观三态（缺省=跟随系统不写入；同步防异步延迟丢设置，TD-024） |
| `appendo_topics` | `created_<文件名含.md>` / `first_move_guide_shown` | `commit()`（同步） | 主题创建时间元数据（§3.5）与首次移入指路旗标（`TopicRepository#consumeFirstMoveGuide`） |

> `appendo` 这个名字是历史沿革（更早叫 `link_appending`）；老设计文档里写的 `link_appending` 已过时。

## 4. 存储双模式与完整性

### 4.1 双模式

| | 默认模式 | SAF 模式（系统文件选择器） |
|---|---|---|
| 实现 | `FileBasedMarkdownFile` | `SafMarkdownFile` |
| 位置 | `getExternalFilesDir/Appendo.md` | 用户经 Android SAF（Storage Access Framework）选择的外部文件（URI） |
| 进入方式 | 首次启动默认；用户在失效对话框或面板上选「回退默认」 | 首启引导、菜单「自定义目录」（先选「打开已有文件」或「新建文件」）、失效态的「重新选择文件」 |
| 原子性 | **真原子**（临时文件 + `fsync` 刷盘 + `rename`） | **软恢复**（`.bak` 备份／`.pending` 标记，写入协议见 §4.2） |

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
- **切换数据文件先校验后提交**（`FileRepository.saveFileUri`）：写探针确认可写 → 取得可持久化授权 → 才写配置；任一步不过即提示「该文件不可写，未切换」，配置与授权都不变。切换与回退都先经 `SafMarkdownFile.releaseRecoveryFiles()` 检查并还原/清理旧文件的崩溃备份，处理不了就原样保留（§4.2）。
- **分享接收路径维持自动回退**（需求 34）：`ShareReceiverActivity` 每次写入前检查 `isFileUriValid()`，失效即 `clearFileUri()`（先清偏好再释放权限，防中途崩溃永久丢 URI）后写默认文件，并以 toast 明示。已知残余：换机后若分享先于主界面发生，自定义目录的配置仍会被清掉（README 已声明）。

（`SafMarkdownFile.exists()` 捕获 SecurityException 只记日志返回 false，不单独触发任何回退。）首启时 `isFirstLaunch()` 为真会弹引导对话框，建议把数据文件放在外部存储位置（文案只对主列表数据作承诺——主题与归档在应用私有目录，卸载即清除，specs 111）。

**SAF 授权为什么会失效（TD-021）**：实测（realme）`takePersistableUriPermission` 未能持久化 + 覆盖安装会清除授权，而 `isFileUriValid()` 此时常仍返回 true——所以主界面除启动期与每次刷新的判定外，读到「自定义目录 + 读失败」同样进失效态并弹同一个对话框；`ShareReceiverActivity` 在 SAF 写失败时 toast「追加失败：自定义目录授权可能已失效，请打开 appendo 重选文件」，自动回退默认时提示「已追加到默认文件」（防数据无声分家）。

### 4.2 原子写语义

**默认模式（真原子）** `FileBasedMarkdownFile.atomicWrite`：
在同目录建临时文件（避免跨分区 `rename` 报 `EXDEV` 失败；命名 `<文件名>.tmp_<随机数>.tmp`，不以 `.md` 结尾，防止崩溃残留被误当成主题或归档）→ 写入并 `fd.sync()`（强制刷入闪存防断电）→ `renameTo` 原子替换（若改名失败则退化为直接覆写）；写前会顺带清理同文件上次崩溃留下的孤儿临时件。rename 路径下任何时刻崩溃，文件要么是旧内容、要么是新内容（覆写退化分支极罕见，若恰在覆写中途崩溃可能留下半写）。

**SAF 模式（软恢复）** `SafMarkdownFile`：SAF 不支持原子重命名，承诺降级为——崩溃或断电后回滚到上一次确认良好的状态；最近一次未写完的改动可能丢失，但文件不停在半写状态。恢复件（`.bak` 备份、`.pending` 标记）存应用私有目录，文件名按 URI 字符串的 **SHA-256 前 8 字节（16 位小写十六进制）** 派生（TD-090，消除 32 位哈希碰撞）；升级前落盘的旧名（32 位 `uri.hashCode()`）恢复件不再新建，仅在读取/释放时惰性兼容处理。

**写路径**（持锁，`safAtomicWrite`）：

1. 把当前内容写进 `.bak` 并 `fsync`（刷盘）；
2. 建 `.pending`（记录 `.bak` 的字节数）并 `fsync`，再调用 `SafDocumentIo.kt#AndroidFs.syncDirectory` 刷新目录项；
3. 写主文档（`openFileDescriptor("wt")`，`"wt"` 表示打开时先清空原文件再写；`fsync` 尽力而为）；
4. 删 `.pending`，再刷新目录项。

任一时刻断电，磁盘只存在三态：写前（无标记）、写中（有标记且备份已完整落盘）、写后。第 3 步失败或第 4 步删不掉标记均返回 `false`（留标记供下次读回滚）。写路径一律先让主文件回到一致状态再读，保证 `.bak` 始终基于确认良好的内容。

**读路径**（读本身可能触发恢复，`ensureConsistent`，持锁）：

| 盘上状态 | 处置 | 结局 |
|---|---|---|
| 无 `.pending` | — | 无需恢复 |
| 有 `.pending`、无 `.bak` | 删标记 | 无需恢复 |
| 标记记录的字节数 ≠ `.bak` 实际长度 | 不碰主文件，两件都保留 | **恢复不了** |
| 旧版标记（未记字节数）且 `.bak` 为空 | 删标记 | 无需恢复（空备份对应空文档） |
| 其余 | 用 `.bak` 回写主文件；成功后删标记并刷新目录项 | 已恢复（本次读 `recovered=true`；界面提示经 `SafMarkdownFile.kt#takeRecoveryNotice` 扩展函数取走） |
| 回写失败（典型：授权失效） | 标记必须留着（删掉等于承认半写内容） | **恢复不了** |

**恢复不了**时主文件不可信：读按失败上报（界面进失效态，不显示内容）、写入一律中止、恢复件不删，由用户在失效面板选「重新选择文件」或「回退默认」。

**两阶段双前缀判定（兼容旧版恢复件，TD-090）**：
1. **第一阶段（只读预检）**：同时检查新名（SHA-256）与旧名（`hashCode`）两套恢复件；任一套备份损坏（字节数不符）即整体判「恢复不了」，不碰主文件、不删标记、不记提示；
2. **第二阶段（清理＋至多一次回写）**：清理无效标记后，至多回写主文件一次（仅旧名需回写时用旧名 `.bak`，其余均用新名 `.bak`）。清理顺序固定先 `.pending` 后 `.bak`；写成功后与释放时顺带清理孤立旧 `.bak`。

**提示归属（TD-095）**：由于启动期列表刷新、旧数据迁移和写路径都可能先完成回滚，单看本次读的 `recovered` 会丢提示。因此回滚完成时在进程内记一笔待提示标记，列表刷新时通过 `SafMarkdownFile.kt#takeRecoveryNotice()`（`ReadResult` 扩展函数）取走并清零，保证一次回滚恰好提示一次。

> **断电保护的前提与残余边界**：上述三态论证以第 3 步主文档 `fd.sync()` 生效（或存储提供方自行保证持久化）为前提——本机存储满足，云盘类提供方未实测（TD-093 / TD-005）；目录项 `Os.fsync` 失败被忽略时仍有极小窗口（TD-091）。进程被杀不受此前提影响（写入中途被杀标记仍在，下次读必定回滚）。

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

> **v1.5.0 整章退役**（历史归档见 tag `archive/self-built-reminders-final`；编号保留防旧引用断链）。提醒需求现由「添加到日历」单向预填承接（`util/CalendarLauncher.kt`、`util/CalendarEntryMapper.kt`，见 §2 / §3.3）。

## 6. 并发与线程模型（现状）

### 6.1 线程

- `ShareReceiverActivity`：全部文件 I/O 在 `lifecycleScope + Dispatchers.IO`。配置变更重建时，原实例的 `lifecycleScope` 会被取消（所以回执 Toast 与收尾经主线程 `Handler` 投递），新建的重建实例则在 `onCreate` 检查 `savedInstanceState != null` 直接 `finish()`，避免重复追加。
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

- **机制**：`MainScreen` 每 2 秒比对 `FileRepository.getFileLastModified()`——这是**存在 SP 里的逻辑时间戳**，而非文件系统 mtime。本应用各入口的写入都会被轮询捕获；**外部编辑不会触发刷新**（与「不支持外部编辑」立场一致）。
- **自动通知（v1.6.3 批次二起，TD-063/064）**：主文件句柄一律经 `data.openCurrentDocument` 取得，构造时由 `BaseMarkdownFile.onWritten` 注入 `setFileLastModified(now)`：
  - 写盘成功自动触碰；免写（无命中／未命中／全部已存在）、读失败中止、写失败，以及 **`initHeader()` 建文件头**与 **SAF 读路径回滚**均故意**不触碰**；回调异常由 `runCatching` 隔离，不逆转写结果。
  - 主界面、分享接收、归档恢复、工作区移出等所有主文件写点都不再手工补调；**新增主文件写入路径只要经取用点拿句柄即可自动刷新**。
- **仅余三处主动「清键＋显式刷新」**（非普通追加写盘）：① 归档并清空善后（`clear()` 写成功会先触发一次 `onWritten`，随后 `MainScreen` 善后立刻调用 `clearFileLastModified()` 使其终值为空并主动刷新）；② 切换数据文件；③ 回退默认文件。
- **主题文档与归档件不刷主列表**：它们的句柄不经 `openCurrentDocument`，不带 `onWritten` 回调；「只归档」未动主文件也不触碰刷新键。

### 6.4 UI 状态保全（旋转 / 切深浅色 / 后台被杀不丢用户输入）

**解决什么问题**：系统切换深浅模式会重建 Activity，退到后台太久系统也可能杀掉进程。所有用户输入中的草稿、多选勾选和移入流程步都通过 Compose `rememberSaveable` 保存到 `SavedStateRegistry`（详见 `docs/design/td-051-state-hoisting-design.md`）。

**哪些存、哪些不存**：

| 分类 | 具体状态 |
|---|---|
| **保存（`rememberSaveable`）** | 输入/编辑/新建主题草稿；多选开关与选中集；编辑/删除的目标条目身份（按 `EntryKey`）；工作流对话框开态与 `moveFlow`；数据文件失效态及失效对话框开态 |
| **不保存（重建后重载或重推导）** | 可从磁盘重读的列表数据（`entries` / `topics`）；瞬态菜单/关于/外观框；首启引导框；移入目标列表 `moveTopics` 与同名指路对象（重建时由 `ui/TopicMoveDialogs.kt#MoveFlowRestoreEffect` 调 `ui/MoveFlow.kt#MoveFlowRestore` 按需重载/重推导，TD-094） |

**改界面必守的 3 条红线**：
1. **`rememberSaveable` 禁止传动态 `key` 或 `inputs`**：`inputs` 或动态 `key` 一旦变化会静默重置并丢掉用户草稿；不带显式 key 时依赖组合树声明位置稳定，重构代码时切勿随意把状态声明挪进 `if` 条件分支。
2. **对话框恢复开态的自动聚焦必须走 `ui/SafeFocus.kt#requestFocusSafe()`**：重建恢复首帧里 `LaunchedEffect` 会早于对话框窗口挂载，直接调 `focusRequester.requestFocus()` 会闪退。
3. **新增「不保存、靠重载再得」的状态，必须补恢复路径的重载**：首次打开界面时的加载代码，在 Activity 重建恢复到弹窗中间步时不会重跑。

**进阶实现细节**：
- **自定义 Saver**：`ui/StateSavers.kt` 6 枚（`EntryKeySetSaver` 含 **100,000 字符（约 200KB UTF-16）** 容量守卫与确定性截断；`LinkEntrySaver`；`TopicDocumentSaver`；`MoveFlowHolderSaver`；`NullableEntryKeySaver`；另 `NullableStringSaver` 目前仅留作通用原语、暂无生产调用）＋ `TopicListScreen.kt` 局部 `CreateStepSaver`。`StateSavers.kt` **禁止 `import android.*`**，保证纯 JVM 测试不会出现假绿。
- **移入事务 `executing` 重推导**：`TopicMoveTransaction.move` 在锁内零挂起点执行；若执行期间发生重建，恢复时暂显「重试」态，首次列表重载后由 `ui/MoveFlow.kt#MoveRestoreDecision` 按剩余选中集是否为空重推导真实结局（空＝已完成→静默收起；非空＝保持重试幂等收敛）。
- **工作区标题行计数**：`TopicWorkspaceScreen` 顶栏下方全宽标题行用独立 `titleCount`（仅读成功时更新，避免重载瞬间闪成 0）。
- **进程死亡提示**：Android 只在 Activity 进入后台停下时保存状态——前台直接强杀进程没有已保存状态可恢复。

## 7. 测试策略

| 通道 | 现状 | 覆盖重点与位置 |
|---|---|---|
| **纯 JVM 单测** | ✅ **37 类 / 433 用例**（0 失败 0 跳过，v1.6.3 基线） | 位于 `Appendo/src/test/`，按包对应：`util/` 15 类（条目协议、双存储后端＋I/O 缝、模板基类契约、写后通知矩阵、双事务、分享判定、出口字符级干净度）、`ui/` 15 类（结果映射、共享编排 `MoveExecutionTest`、重载对账 `ReloadReconcileTest`、状态保全 Saver、访问判定、归档恢复去重）、`data/` 6 类（存储配置/切换/恢复件释放、主题管理、归档解析、外观偏好）、`integration/` 1 类（真文件直调生产删除）。逐类清单见 [`Appendo/src/test/.../CLAUDE.md`](../Appendo/src/test/java/com/yiyue31/android/appendo/CLAUDE.md) |
| **真机验收（qa 包）** | ✅ 独立子项目 **`qa/`**（已真机实跑验证） | 覆盖只有在设备上才成立的判据（系统选择器、真实 SAF 授权失效、写入窗口内杀进程软恢复、进程死亡恢复、深浅切换重建）。用例唯一权威源 [`qa/test-cases.md`](../qa/test-cases.md)（103 条）；驾驭库 `qa/lib/`（`selftest.py` 18 项）；现行唯一回归套件 `qa/suites/batch2-refactor/`（可重跑、63 腿断点续跑＋步级时间线＋40 分钟会话租约，`common.py` 自检 54 项）。操作手册与 7 条红线见 [`qa/README.md`](../qa/README.md) |
| **正式包核对** | ✅ **`qa/release/rel.py`** | 发布门槛操作**正式包**（日常包）：自动读取 `build.gradle.kts` 版本号，依次做升级前只读备份 → 覆盖安装 → TC-001 冷启冒烟 → 升级后数据文件与外部目录逐字节比对（[`qa/release/README.md`](../qa/release/README.md)） |
| Robolectric / `androidTest` | ⚠️ 未启用（TD-003 / 源集未建） | 存储层与纯核心通过可注入 I/O 缝（`FileBasedDocumentIo`、`SafDocumentIo`）在纯 JVM 确定性覆盖，其余真机行为由 `qa/` 承接 |

原则：**新增逻辑优先落纯函数**（`util/` 的 `object`），让它在纯 JVM 可测；碰 Android I/O 的路径抽成可注入的缝（`FileBasedDocumentIo`／`SafDocumentIo`），不为了测试去改生产异常边界。

**发布形态**：debug APK（无 release 配置，不建 GitHub Release 页）。另有 `qa` 构建类型——与 debug 同源，包名加 `.qa` 后缀、应用名「Appendo QA」，与日常包并存。真机验收一律装 qa 包，不碰日常数据。

```bash
./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1   # 全量 JVM 单元测试（433 例）
./gradlew :Appendo:assembleDebug :Appendo:assembleQa            # 日常包与验收包
python -I qa/tools/tc_index.py check                            # 用例目录校验：ID 重复、表列不齐、悬空引用
python -I qa/lib/selftest.py                                    # qa/ 驾驭库免真机自检（18 项，含全量 lint）
python -I qa/suites/batch2-refactor/common.py                   # 回归套件共用件与断点续跑自检（54 项）
```

## 8. 已知问题与约束

### 8.1 当前仍在的代码已知问题与低优债

**现存代码级保留项**（其余 K1~K13 共 11 项均已在 v1.2.1～v1.5.0 修复或消解，见下方折叠）：

| # | 问题 | 当前状态 |
|---|---|---|
| K3 | `lifecycle-viewmodel-compose` 已声明未使用（无 ViewModel） | 保留（随 ViewModel 评估，关联 TD-008） |
| K5 | `MainScreen.parseMarkdownEntries` 薄包装（TD-007）、部分编辑/删除仍在主线程 I/O（TD-008） | 保留（个人笔记体量下可容忍，见 §6.1） |

**近期架构评审落地与仍在账上的低优债**（完整台账见 [plans/debt-tracker.md](./plans/debt-tracker.md)）：
- **已结项发布**：架构评审批次一「数据完整性修缮」（TD-057~085 含 TD-094~096）已随 **v1.6.2**（2026-12-02）发布；批次二「当前文档单点归属与存储重构」（TD-063~066、TD-084、TD-090、TD-020 ④）已完成 JVM 433 绿与真机 38 例受影响面回归，随 **v1.6.3**（2026-12-14）发布（计划归档于 `plans/completed/batch2-refactor-plan.md`）。
- **仍在账上的低优债（均标为可后置）**：
  - 应用侧：TD-008（部分主线程 I/O）、TD-082（归档详情路径路由）、TD-083（存储根解析四处重复）、TD-086（`data/ThemePreferences` 反向依赖 `ui.theme.ThemeMode`）、TD-087（选中集 Saver 100,000 字符容量守卫）、TD-092（升级前旧 `.tmp_<随机>.md` 孤儿件）、TD-093 / TD-005（云盘类 SAF 提供方的 `fsync` 实测）、TD-099（`TopicMoveTransaction` `documentIdentity` 非 `IOException` 兜底）、TD-100（2 处过期 KDoc 注释）。
  - 测试侧：TD-097（续跑脚本半途中止专项演练）、TD-098（`qa/lib` `entries_of` 与双 `---` 尾 TD-002）。

<details>
<summary>历史已关闭的代码级已知问题（K1/K2/K4/K6~K13，点此展开）</summary>

| # | 问题 | 结局 |
|---|---|---|
| K1 | 归档计数用严格秒级正则导致新建归档显示「0 条」 | ✅ 已修复（v1.2.1，TD-010） |
| K2 | `MarkdownFormatter.formatEntry` 死代码与误导注释 | ✅ 已删除（v1.2.1，TD-011） |
| K4 | `AppendoApplication` 的 `write_feedback` 通知渠道无使用方 | ✅ 已消解（v1.5.0 随提醒退役删除） |
| K6 | `---` / `# Appendo` 内容行编辑后静默丢失 | ✅ 已修复（v1.2.1，TD-015） |
| K7 | 读失败当空串引发覆写/清库/误清三条破坏链 | ✅ 已关闭（v1.2.1，TD-012，§4.4） |
| K8 | SAF 写路径未先恢复导致脏内容污染 `.bak` | ✅ 已修复（v1.2.1，TD-013，§4.2） |
| K9 | 更新后闹钟全丢直至重启 | ✅ 已修复（v1.2.1）并随 v1.5.0 提醒退役移除 |
| K10 | 删至 0 条后 UI 滞留已删条目 | ✅ 已修复（v1.2.2，TD-016，`RefreshGuard`） |
| K11 | 清空前归档失败未拦截清空 | ✅ 已修复（v1.2.2，TD-017） |
| K12 | SAF 授权丢失导致静默空列表与分享无声分家 | ✅ 已修复（v1.2.2，TD-021；v1.6.2 起主界面不自动回退） |
| K13 | 归档详情残留提醒徽标 | ✅ 已修复（v1.2.2） |

</details>

### 8.2 对用户的约束声明（README 同步）

- 外部编辑器直编 `Appendo.md` 不支持（ZWSP 机制会被破坏；复制/分享出口已剥离标记）。
- 自定义目录（SAF）为软恢复：崩溃或断电后回滚到上一次确认良好的状态——最近一次未完成的写入可能丢失，文件不停在半写状态；回滚发生时提示「检测到上次异常退出，已从备份恢复，请检查近期改动」。备份本身不可信时（极罕见）应用进失效态，不显示也不写入该文件。断电保护以主文档的 `fsync` 生效为前提（本机存储满足；云盘类提供方未实测——§4.2 注、TD-093）。
- 不建议降级安装（旧版读不了毫秒条目——数据仍在文件中，重装新版恢复显示；已核实 v1.0.x 追加为纯 append 模式、不会重写文件）。
- 旧数据 `---`/`# Appendo` 行：进入主界面时自动迁移修复（§3.1），残余边界极少数仍不可见；迁移会改写当前数据文件（含经「自定义目录」选定的第三方 Markdown 文件）。
- 重复时间戳（归档恢复＋编辑的组合会产生）：编辑／删除作用于所点的那条；完全相同的重复条目在删除时一并删除。时间戳被回拨或向西换时区后，新条目的时间戳接续文件内末条递增，直到真实时间追上（§3.2）。
- 单次分享上限 10,000 字符（拒绝并提示，不截断）；分享「文件」（只有附件、没有文本）不接收，提示「不支持接收文件，未追加」。
- 多设备/云盘同步不支持（外部编辑不触发刷新 + 锁仅进程内，§6.3）。
- 换机与备份：数据随 Android 系统云备份迁移（决策②，README「换机与备份」小节）。自定义目录的访问授权不随备份恢复：换机后首次打开主界面会提示「数据文件访问已失效」，重新选择原文件即可；若在打开主界面之前先分享了内容，那次分享会写到默认文件并提示（§4.1）。

### 8.3 安全与隐私事实

- **攻击面**：仅两个 Activity exported（`MainActivity` MAIN/LAUNCHER；`ShareReceiverActivity` ACTION_SEND text/plain）。（v1.5.0：提醒双 Receiver 与全部 PendingIntent 随子系统退役移除，不再有 receiver 组件。）另有一个不导出的 FileProvider（「打开文件」用，§8.3 末条）。
- 分享入口限长 10,000 字符（防 DoS）；超长被拒绝写入（不截断），Toast 明确提示『内容过长（上限 N 字符），未追加』（N=10000，v1.3.x 微文案统一）；分享的是文件时不读取其内容（只判定，不打开流）；读 Intent 兜住异常，畸形 Intent 不致崩溃。
- **SAF 恢复件文件名派生（TD-090 已修复，v1.6.3）**：此前按 32 位 `uri.hashCode()` 派生存在理论碰撞面；v1.6.3 起改用 URI 字符串的 **SHA-256 前 8 字节（16 位小写十六进制）** 消除碰撞，旧名恢复件仅在升级后经两阶段双前缀判定惰性消费（§4.2）。（闹钟/通知 id 哈希派生已随 v1.5.0 提醒退役移除。）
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
| 自建提醒历史决策（v1.5.0 已退役） | 重复/贪睡/锁屏期提醒策略整体退役，由系统日历接管 | 减少闹钟与 OEM 后台兼容复杂度 | tag `archive/self-built-reminders-final` |
| 日历集成 | `ACTION_INSERT` 预填拉起（方案 A） | 零权限不上云；定位为次要入口 | design/local-reminder-design.md §3 |
| 平面卡视觉（v1.4 两轮裁定） | 浅 `#E8EDF4` 蓝调底＋`#FFFFFF` 纯白卡／深 `#000000` 底＋`#26252B` 卡；卡片零投影，层级靠底色差，条目间距 8dp | 换机验证反馈：投影在双模式都显脏，参考 iOS 分组列表；色值详表见 ui/theme/CLAUDE.md | ui/theme/CLAUDE.md |
| 架构形态 | 无 ViewModel/Repository 中间层 | 单屏小应用，YAGNI；债务记录在案 | §8、TD-008 |
| 内容保真边界（2026-09-01①） | 输入侧不 trim（首尾空白原样入文件）；解析侧 trim 保留（模板空行与用户首尾空白不可区分，显示层去除）；空内容条目不保留 | 可避免的丢失全消除，不可区分处以显示层语义披露 | §3.1 |
| 隐私与备份（2026-09-01②） | `allowBackup=true` 拥抱云备份 | 私有目录卸载即失，备份是净收益；口径"应用自身不联网" | §8.3 |
| 旧数据迁移（2026-09-01③） | 进入主界面时补隔离（`migrateLegacyIsolation`，保守规则宁漏勿误；以当前文件是否需要为准，不设一次性旗标） | 拆"旧条目编辑即丢行"的雷；旗标会让之后换入的旧格式文件失去迁移 | §3.1 |
| 条目标识（2026-11-26，specs 110） | `EntryKey`＝`timestamp\|content`；时间戳只管排序与单调 | 归档恢复保留原时间戳，时间戳不唯一；按时间戳会改错／删错另一条 | §3.2 |
| 时间戳单调策略保留（2026-11-25，specs 112） | 新条目＝`max(now, 末条+1ms)`，时钟回拨后接续末条 | 列表按时间戳降序，改「时间诚实」会让新条目掉到中部 | §3.2、§8.2 |
| 主界面遇数据文件不可访问（2026-11-26，specs 108） | 不自动回退：保留配置、进失效态、由用户选出口 | 自动清配置会把用户选的文件无声丢掉，换机云备份恢复后必现 | §4.1 |
| SAF 写入协议（2026-11-26） | 备份落盘 → 带字节数的标记落盘 → 写主文件 → 删标记；备份不可信就进失效态 | 断电后「标记在、备份没落盘」会让恢复把空备份盖到主文件上 | §4.2 |
| 归档并清空（2026-11-26） | 读源、写归档、清空在一次持锁内完成 | 分两次持锁时，其间的追加会被清掉且不在归档件里 | §4.2 |
| 验收包（2026-11-26） | `qa` 构建类型（包名 `.qa` 后缀），与日常包并存 | 验收曾直接打在真实笔记上，出过勾选打偏、脏草稿落盘的事故 | §7 |
| 分享「文件」（2026-11-25，specs 109） | 不接收、提示；不读取文件内容 | 读取文件内容属新能力，按范围冻结线另行立项 | §1.2 |
| 写后通知单点收口（2026-12-07，v1.6.3） | 经 `data.openCurrentDocument` 给当前主文档句柄注入 `onWritten` 回调，`MarkdownFileFactory` 收窄 `internal` 且回调无缺省 | 拆除分散在 4 个入口的 9 处手工刷新调用，新写点不再漏刷，主题/归档句柄不会误刷主列表 | §4.1、§6.3 |
| 存储模板基类与 I/O 缝（2026-12-07，v1.6.3） | `BaseMarkdownFile` 统一收口 5 个读—改—写算法＋锁＋通知；默认模式补 `FileBasedDocumentIo`（9 原语） | 消除双实现逐行复制导致的漂移风险，且写失败注入在三平台确定性执行（关 TD-084/TD-020 ④） | §4.1–4.3 |
| SAF 恢复件摘要命名（2026-12-07，v1.6.3） | 新名改 URI 的 SHA-256 前 16 位小写 hex；两阶段双前缀惰性兼容旧 `hashCode` 名恢复件 | 消除 32 位哈希碰撞互串风险，同时保证老版本升级无感且不串联覆写（TD-090） | §4.2 |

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
- 界面要提示「已从备份恢复」时经 `SafMarkdownFile.kt#takeRecoveryNotice()` 取，不直接读本次读的 `recovered`（§4.2「提示归属」，TD-095）
- 动了 `FileRepository` 的配置读写：界面侧不得缓存存储模式，句柄经 `openCurrentDocument` 现取（§4.1）
- 分享入口两条分支都经 `openCurrentDocument` 取句柄（§4.1）——改取用点或工厂签名时核对这里

**动了 UI / 内容出口**
- 新的内容出口走 `stripIsolationMarkers` 或经 `parse` 产物（§3.3 出口表）
- 新写入路径的句柄须经 `data.openCurrentDocument` 取得（写后通知自动触碰刷新键）；不经取用点的句柄（主题/归档）不得触碰主列表刷新（§6.3）
- 新增耗时操作不落在主线程同步 I/O（对照 §6.1 清单，只减不增）
- 动了共享组件（`EntryListScreen`/`SwipeCard` 等）→ 逐宿主核对（主列表 / 主题工作区 / 归档详情），readOnly 页语义是否仍成立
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

> 「最近状态」列记录最近一次通过的版本与日期；完整逐例台账与读数见 `plans/completed/batch2-refactor-plan.md` §3/§5（v1.6.3）与 `plans/completed/data-integrity-plan.md` §4/§5（v1.6.2）。
>
> **真机自动化与设备通道说明**：验收脚本集中在测试子项目 `qa/`（驾驭库 `qa/lib/`、现行回归套件 `qa/suites/batch2-refactor/`、正式包发布核对 `qa/release/`，操作手册见 [`qa/README.md`](../qa/README.md)）。早期不可直接重跑的 `batch1-data-integrity/` 已移除（历史归档于 git tag `v1.6.3`，其中 TC-023 归档删除脚本改造并入 `m3_archive_delete.py`）。设备侧约束：RMX3560 上 `run-as` 读不了外部私有目录（改用 `adb shell cat`/`adb push` 或 `adb backup`）；共享存储经 FUSE（Android 文件系统代理层）忽略 `chmod`，因此只读文档等场景由 JVM 覆盖。

| 验收对象 | 命令 / 脚本 | 最近通过状态 |
|---|---|---|
| 全量 JVM 单元测试 | `./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1` | ✅ **v1.6.3（2026-12-14）**：37 类 / 433 用例全绿 |
| 构建与正式包升级核对 | `assembleDebug` / `assembleQa` ＋ `qa/release/rel.py`（备份→覆盖升级→TC-001 冷启→前后逐字节比对） | ✅ **v1.6.3（2026-12-14）**：冷启正常、数据与外部目录逐字节不变 |
| 默认模式基础与分享 | `qa/suites/batch2-refactor/a_basic_share.py` | ✅ **v1.6.3（2026-12-11）**：手动输入、编辑、删除、分享全边界与句柄自动刷新通过 |
| SAF 软恢复与旧名兼容 | `qa/suites/batch2-refactor/s2_saf_recover.py`（写入窗口杀进程＋模拟崩溃残留冷启） | ✅ **v1.6.3（2026-12-14）**：新名摘要备份、回滚提示、旧名恢复件兼容全过 |
| 数据文件失效态与切换 | `qa/suites/batch2-refactor/s1_saf_invalid.py` | ✅ **v1.6.3（2026-12-11）**：切文件、失效框/面板、分享回退、启动读失败不闪退全过 |
| 归档与恢复（主＋主题） | `m1_archive.py` ＋ `m2_topic_archive.py` | ✅ **v1.6.3（2026-12-11）**：归档二选一、清空无回跳、恢复去重与主题归档全过 |
| 归档删除（TC-023） | `m3_archive_delete.py`（由原 `t023.py` 改造并入） | ✅ **v1.6.2（2026-12-02）**（原脚本通过；新脚本已过静态门禁，待下次真机顺带实跑） |
| 移入/移出/转移与工作区 | `tw_topics.py` ＋ `d2_move_out_ab.py` | ✅ **v1.6.3（2026-12-10）**：三动词闭环、N=0 免写、失败重试幂等收敛全过 |
| 配置变更与进程死亡 | `cfg_recreate.py` | ✅ **v1.6.3（2026-12-11）**：移入流程步重建保持、陈旧目标校验保草稿全过（TC-104 2026-11-30 过） |
| 2 秒轮询性能（TC-080） | `dumpsys gfxinfo` 帧计数＋人眼滑动观感走查 | △ **v1.6.3（2026-12-11）仅机检旁证**：静置空转渲染 0 帧，人眼走查未做 |
| 同时间戳两条 / 出口干净度 / 深浅主题 / `%` 参数 | JVM 主通道（`EntryParserIntegrityTest`、`ExportFormatTest`、`ThemeModeTest`、`TopicRepositoryTest`）＋ 真机 | ✅ JVM 随 433 套件全绿；真机最近通过：同时间戳与 `%` 导航（2026-11-27）、深浅主题与出口分享（2026-09-18） |

---

**维护约定（两级）**：①涉及 §3 数据协议或 §4 完整性语义的代码改动，**必须**同步修订本文对应小节（"单一权威源"成立的前提）；②其余任何改动（新文件/新写点/测试/验收状态），按 §11 通用条款的"改动面 → 本文回改小节"映射显式过一遍——§4.1 接口清单与 §6.4 Saver 计数曾因漏过此步而滞后（三方评审教训）。

**与源码树各包 CLAUDE.md 的分工（2026-11-24 裁定）**：**系统级现状描述（数据协议/路由/刷新语义/不变量/接口成员）只在本文维护**；包级 CLAUDE.md 只保留目录导读＋扩展指南，不复制协议细节——同一事实不两处维护。包级文档与本文冲突时以本文为准。

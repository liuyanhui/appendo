# Appendo 架构设计评审——交接文档

| 项 | 值 |
|---|---|
| 日期 | 2026-11-25 |
| 状态 | **评审完成，用户已裁定（2026-11-25）**：最终收敛表见 §10，裁定与执行见 §10.6；已登记 debt-tracker TD-057~089；specs 第 17 章已评审修订并提交 |
| 评审对象 | v1.6.1（HEAD `b6ac160`） |
| 仓库 | `D:\liuyh\code\project\github\appendo` |
| 交接原因 | 旧会话主评审员上下文过大，每次请求都很重，与子评审员抢同一账户的速率额度 |
| 用法 | 新会话读完本文档，按 §1 执行；§7 的 brief 可原样使用 |

> 本文是工作交接件，不是需求/设计文档。评审结论尚未写入 debt-tracker / specs / test-cases，用户也尚未对 §4 的建议点头。

> **进度注（2026-11-27 追加）**：批次一「数据完整性修缮」已编码完成——设计与计划见 `docs/design/data-integrity-design.md`、`docs/plans/active/data-integrity-plan.md`，分支 `batch1-data-integrity`，JVM 366 / 0 / 0，真机验收待执行；各债务条目的状态见 `docs/plans/debt-tracker.md` 末节「结项登记」。上文状态行里的「尚未写入 / 尚未点头」已不成立（2026-11-25 已登记、已裁定）。§1、§7、§8 是当时的工作指令，已执行完毕；§3~§5、§10 作为评审记录保留。批次二（TD-063~066「当前文档单点归属」）尚未启动，本文仍是它的输入，故暂留 `active/`，批次二立项时归档。
>
> **进度注（2026-11-30 追加）**：批次一真机验收已执行（2026-11-27、11-30，RMX3560／qa 包），逐例结论见 `docs/plans/active/data-integrity-plan.md` §5；上条「真机验收待执行」自此了结。验收新发现三条问题登记在 `docs/plans/debt-tracker.md` 文末（TD-094、TD-095、TD-096），均未修、待用户裁定是否并入批次一。
>
> **进度注（2026-12-01 追加）**：上条的三条已修（用户裁定「按照你的建议修复」），提交 `607eb15`、`174a284`、`cc25407`，JVM 382 / 0 / 0；结项登记在 `debt-tracker.md` 文末「架构评审批次一 — 验收缺陷修复」。修复后的真机回归未做（手机未连接），待补。
>
> **进度注（2026-12-02 追加）**：上条三条修复的真机回归已执行并通过（计划 §4／§5）：TD-094 的 8 条腿、TD-095 的回滚与提示 12/12、TD-096 的归档框字面。批次一至此没有欠着的真机腿；合并 main 仍待用户发话。

## 1. 新会话要做的事（按序）

1. 读完本文档。**不必重读全部源码**——§3–§5 的事实点都已对照代码核实过；只有复核子评审员的新发现时才需要读对应行段。
2. **启动资深工程师子评审**：用 §7 的 brief 原文，`subagent_type` 用 `general-purpose`。**只启动这一个。**
3. 启动后**立即结束回合、保持静默**，等完成通知。运行期间不要发任何请求（包括 ListAgents 以外的探活调用）。
4. 如果怀疑它卡住，按 §8 的方法取活体信号（只取元数据，不要读转录内容）。
5. 子评审返回后：逐条对照代码复核它的发现，给出行号；区分「已核实／存疑」。
6. 出**最终三方收敛表**：把 §3–§5 的已有结论与工程师的新发现合并，每条标注「三方收敛／两方收敛／单方」，并按「应修／应补／可后置」分级。格式可沿用 §3 的编号体系。
7. 把最终结论交用户裁定（§4 的两个待裁定点＋新发现）。用户点头后按项目流程走：登记 debt-tracker 与 test-cases → B5（SAF 启动期回退）追加进 specs 交确认 → 出「批次一」的设计与计划 → 编码。

新会话的第一条指令可以是：
> 读 `docs/plans/active/arch-review-handoff.md`，按 §1 执行：先用 §7 的 brief 单独启动资深工程师子评审，然后静默等它完成。

## 2. 背景与已核实的事实基线

- 项目规范见根 `CLAUDE.md`：需求变更先追加 `docs/specs.md` 并等用户确认，再设计、再计划、再编码；评审后按「必修／应补／可后置」分级；需求/设计文档只追加不改历史。
- 主评审员已通读全部主源码，并实跑三项验证：
  - JVM 单测强制重跑：**270 用例，0 失败 0 跳过**（第一次 Gradle 判 UP-TO-DATE 没真跑，须加 `--rerun`）。
  - `./gradlew :Appendo:assembleRelease --offline`：**失败**，`Supplied proguard configuration does not exist: …\Appendo\proguard-rules.pro`。
  - 用 javap 核对 `navigation-common-2.7.7.aar`：`NavDeepLink.getMatchingPathArguments` 会对路径参数做一次 `Uri.decode`。
- **用户已裁定**（2026-11-25）：个人项目，不需要 release；debug APK 是唯一发布形态。
- 旧会话没有改动任何已跟踪文件；只在 `D:\tmp\appendo-review\` 留了构建日志。本交接文档是工作区唯一的未跟踪文件。

下文源码路径未写全的，均相对 `Appendo/src/main/java/com/yiyue31/android/appendo/`。

## 3. 已核实的发现（三方合并，工程师一路待补）

「来源」列：主＝主评审员亲自读码/实跑；测＝资深测试子评审；架＝架构师子评审。测与架的事实点均已由主评审员对照代码复核。

### 3.1 应修

| 编号 | 问题 | 证据 | 来源 |
|---|---|---|---|
| A1 | SAF 软恢复：恢复写失败仍报成功并删掉恢复标记。`writeMain` 返回值被丢弃（它内部吞掉全部异常），随后删 `.pending` 并返回 `true`。主文件保持半写且再无恢复入口；下一次追加会把半写内容写进 `.bak` | `util/SafMarkdownFile.kt:111-120`；`architecture.md` §4.2（:340）对失败分支的描述与代码不符 | 测发现 |
| A1b | `clearFileUri()` 无条件清该 URI 的 `.bak/.pending`。同一 URI 的失效回退（启动期、对话框「回退默认」、分享前）会删掉尚未消费的恢复件 | `data/FileRepository.kt:99`；调用点 `ui/MainScreen.kt:422`、`:1026`、`ShareReceiverActivity.kt:65` | 测发现 |
| A2 | 归档恢复循环忽略 `appendEntry` 返回值，失败仍提示「追加 N 条」；且每次追加是一次全文件读加一次全文件原子写，全在主线程（主评审员估计 500 条约 2–5 秒，未实测） | `ui/ArchiveRestore.kt:80-85` | 主＋测收敛 |
| A4 | SAF 启动期 `isFileUriValid()` 一次为假即静默永久回退默认文件并释放授权，主界面路径无任何提示。换机云备份恢复后必现（URI 授权不随备份恢复）。分享路径同型，但那里已由 TC-057 钉为 P0 | `ui/MainScreen.kt:419-426`；`ShareReceiverActivity.kt:58-69` | 主＋测＋架三方收敛 |

release 构建不可用（`Appendo/build.gradle.kts:21-24` 引用从未入库的 `proguard-rules.pro`；发布资产历来是 debug APK）已由用户裁定不处理，只剩两件顺手的事：删掉这几行死配置、在 architecture.md §7 写明发布形态。

### 3.2 应补（架构级）

| 编号 | 问题 | 证据 | 来源 |
|---|---|---|---|
| B1 | 「当前文档」没有唯一归属：四处各自构造主文件句柄；SP 与主界面状态是两份真相；主界面手工回写 6 处 | `ui/MainScreen.kt:134-136,201-203`；`ui/TopicWorkspaceScreen.kt:128-130,255`；`ui/ArchiveRestore.kt:71-76`；`ShareReceiverActivity.kt:45-47,59-68`；回写点 `MainScreen.kt:339-341,376-377,389-390,403-404,423-425,1027-1029` | 主＋架收敛 |
| B1b | 刷新靶 14 处手工 `setFileLastModified` 维持（当前无漏调）。`file_last_modified` 是持久化键，实际只当进程内信号用，冷启动无消费者 | `ui/MainScreen.kt:467-476`；`data/FileRepository.kt:170-178` | 主＋架收敛 |
| B1c | 两宿主约 220 行镜像接线（`executeMove`、重载后对账、新建主题六分支、移入对话框栈、输入/编辑对话框接线、状态声明等）。「无 ViewModel」这条决策的理由（单屏小应用）已失效 | `MainScreen.kt:139-177,243-264,285-335,966-1002,1045-1077,1081-1156` ↔ `TopicWorkspaceScreen.kt:103-125,152-172,177-196,246-283,479-561,564-618` | 主＋架收敛（整改方案有分歧，见 §4） |
| B2 | 存储双实现的算法骨架重复（注释自述「逐行对照」）；接口默认方法是陷阱（`appendEntry` 默认实现丢弃时间戳、`readAllWithStatus` 默认实现报不出失败）；`existsCheckDefinitive` 把实现能力泄漏给消费者；事务靶 `is FileBasedMarkdownFile` 判具体类；分享入口绕过工厂；`FileBasedMarkdownFile` 的 `context` 参数未使用 | `util/MarkdownFileOperations.kt:60,134,142,151`；`util/SafMarkdownFile.kt:180`；`util/TopicMoveTransaction.kt:132`；`util/MarkdownFileFactory.kt:27-32` | 主＋测＋架三方收敛 |
| B3 | 复合操作的事务边界留在 UI 层，由调用方把多次持锁拼起来：归档恢复；归档并清空（读源、写归档、清空三次独立持锁，且「归档失败绝不清空」只有映射被测试）；旧数据迁移（读与写跨两次持锁，且每次主界面进入组合都会重跑，并非「首启一次性」） | `ui/ArchiveRestore.kt:66-104`；`ui/ArchiveFlow.kt:114-131,146`；`ui/MainScreen.kt:447-448` | 主＋测收敛 |
| B4 | 验收体系三件事：① 发布门槛「P0 全过」不可追溯——architecture.md §12 写「出口干净度：未做字符级检查」，`v1.6.1-quality-plan.md` 却记「P0 全过✓」，TC-003/008/012/013/014/053/056/057/063 在 test-cases.md 之外零执行记录；② 真机验收包与日常包是同一个 applicationId，验收直接打在真实笔记上（v1.6.1 计划记录了勾选打偏勾中真实条目、脏草稿落盘等事故）；③ `EntryDeletionIntegrationTest` 三个用例都不调用生产删除逻辑，却被列为 TC-007 的 JVM 主通道 | `architecture.md:554`；`docs/plans/completed/v1.6.1-quality-plan.md:71-82`；`Appendo/src/test/.../integration/EntryDeletionIntegrationTest.kt:57-76` | 测发现 |
| B5 | 单条编辑/删除按时间戳首命中寻址，批量操作才用 `EntryKey`。同时间戳两条并存时（归档→编辑→恢复）：主界面右滑删错条；**工作区同样删错**——它用时间戳在列表里取靠前的一条，删掉的是编辑过的新版本 | `ui/EntrySaveOps.kt:33`；`ui/MainScreen.kt:783`；`ui/TopicWorkspaceScreen.kt:629-631`；`ui/EntryListScreen.kt:88`；`util/EntryParser.kt:340-354` | 主＋架收敛；已知约束（§3.2/§8.2） |
| B6 | 首启引导文案承诺「保存在外部存储位置，重装应用后数据不会丢失」，但 v1.4 起移入主题的条目与全部归档都在应用私有目录。README 写得对，应用内文案过期 | `ui/MainScreen.kt:838`；`README.md:68-71` | 架发现 |
| B7 | 分享回退后主界面的误导链：分享入口判定 SAF 失效后清配置并写默认文件，主界面仍持旧 URI；随后弹出的对话框说「数据仍在原文件中」，用户照提示重选原文件后，刚分享的那条笔记看不到了 | `ShareReceiverActivity.kt:63-67`；`ui/MainScreen.kt:1013` | 架发现 |

### 3.3 可后置

| 问题 | 证据 | 来源 |
|---|---|---|
| 导航参数二次解码：名字含 `%XX` 的主题打不开 | `MainActivity.kt:103,116,136,153` | 主（字节码核实） |
| 崩溃残留的临时文件会变成幽灵主题：临时文件以 `.md` 结尾，主题列表按 `.md` 后缀识别，非空的删不掉 | `util/FileBasedMarkdownFile.kt:165`；`data/TopicRepository.kt:165` | 主（读码推演） |
| `refreshEntryCount` 外层 catch 把异常吞成空列表 | `ui/MainScreen.kt:265-271` | 主＋测 |
| `initHeader()` 在启动 Effect 里没包 try，外部存储不可写时会闪退 | `ui/MainScreen.kt:432-434` | 主＋测 |
| TD-034 是确定性缺陷而非 flake：`nextTimestamp` 用全精度比较、按毫秒截断输出。真机上单次追加超过 1 毫秒，实际影响只在开发机 | `util/EntryParser.kt:262-264` | 主＋测 |
| 时区：① `timestampZone` 在进程启动时冻结，落地后新笔记按出发地时间记直到进程重启（两行可修）；② 向西跨时区后新条目被盖上未来时间（本地墙钟时间戳的固有性质，「顺序正确」与「时间诚实」二选一） | `util/EntryParser.kt:43,257-265` | 主＋架 |
| `ShareReceiverActivity.onCreate` 不判 `savedInstanceState`，存活窗口内配置变更可能重复追加（存疑，未实测）；分享入口零自动化 | `ShareReceiverActivity.kt:37` | 测 |
| 归档详情页：路由参数是绝对路径，文件不存在时整页空白（无 else 分支）；元数据靠组合期主线程整文件读重建 | `MainActivity.kt:155-173` | 主＋架 |
| 存储根重复 4 处；外部目录不可得时主题有双目录合并自愈、归档只扫当前根、主文件静默换文件 | `data/FileRepository.kt:31-39,159`；`data/ArchiveRepository.kt:40-60`；`data/TopicRepository.kt:142-174` | 架 |
| 写失败注入只在 Windows 成立（`file.setWritable(false)` 在 POSIX 不阻断 rename），资深测试数到约 6 处 | `Appendo/src/test/.../util/FileBasedMarkdownFileTest.kt:300` | 测 |
| `atomicWrite` 的 `createTempFile` 在 try 之外，`writeAll`/`clear` 可能抛异常，与接口注释「false otherwise」不符 | `util/FileBasedMarkdownFile.kt:161-166` | 主＋测 |
| `readAll()` 把读失败吞成空串的形态在 UI 层复发：归档时误报「暂无可归档」、复制/分享时误报「暂无内容」 | `ui/ArchiveFlow.kt:146`；`ui/MainScreen.kt:1247,1267`；`ui/EntrySaveOps.kt:64` | 架 |
| `readAllForExternal` 无调用方；`count()` 只出现在调试日志；`MainScreen.kt` 有 8 个死 import | `util/MarkdownFileOperations.kt:142`；`ui/MainScreen.kt:94,102` 等 | 架 |
| `data` 包反向依赖 `ui`（`ThemePreferences` 引 `ui.theme.ThemeMode`）；`util` 混居纯协议、文件 I/O、事务编排、Intent 启动器 | `data/ThemePreferences.kt:8` | 主＋架 |
| `EntryKey` 内嵌全文，选中集 Saver 需要 100k 字符容量守卫并静默截断 | `ui/StateSavers.kt:70` | 主 |
| 归档文件名用 `Locale.getDefault()` 生成，识别却用 ASCII `\d` 正则 | `data/FileRepository.kt:148`；`data/ArchiveRepository.kt:30` | 主＋测 |
| `migrateLegacyIsolation` 注释说 CRLF 行不迁移，实现里 `lines()` 已剥 `\r`，CRLF 文件会被迁移并整体归一为 LF | `util/EntryParser.kt:283` | 测 |
| 主线程同步 I/O（TD-008，已知）：追加/编辑/删除/复制/分享；归档列表删除与恢复后的重载也在主线程 | `ui/ArchiveListScreen.kt:238,280` | 主＋架 |

### 3.4 文档与代码不一致

- 主题「左滑恢复」已在 v1.6.0 退役为改名（`RestoreConfirmDialog` 只剩 `ui/ArchiveListScreen.kt:264` 一个消费方），但 `architecture.md` §2、§3.5、§6.3，`ui/CLAUDE.md`，以及 test-cases TC-034 仍按存在描述。
- test-cases §9（:231）仍写「打开文件抛 FileUriExposedException」，v1.6.1 已改 FileProvider。
- `architecture.md` §12 状态列滞后：移入/移出/转移、主题工作区仍标「未定向」（test-cases 记 2026-11-23 真机全过）；「最近全量实跑 2026-11-05」过期。
- `architecture.md` §6.1 称归档列表加载在 IO 线程，实际只有首次加载在 IO。
- `architecture.md` §4.4 纪律「新增读侧消费方优先用 `readAllWithStatus`」有 4 处反例（见 3.3）。
- `architecture.md` §7 写「androidTest 用例未写」，实际整个 `src/androidTest` 源集不存在；TD-006 所述阻塞前提（需 FileProvider）在 v1.6.1 已不成立。
- `architecture.md:318` 的句柄构造点清单漏了 `ArchiveRestore.kt:71` 与 `TopicWorkspaceScreen.kt:255`。
- `util/MarkdownFileOperations.kt:131` 注释「临时占位，由 FileBased/Saf 在 T-008/T-011 覆写」已过期；`util/EntryKey.kt:7-8` KDoc 指向已迁移的位置。
- test-cases TC-022 仍写「镜像算法腿」，实际测试已直调生产 `selectRestoreAdditions`。
- test-cases §0.2（:40）的文件级断言配方 `run-as … cat files/Appendo.md` 指向内部目录，默认模式主文件在外部私有目录，照做读不到文件。
- `architecture.md` 通篇未提发布形态是 debug 包（用户已裁定，可补一句）。

### 3.5 站得住、不建议动的决策（三方一致）

1. 单 Markdown 文件为唯一数据源，`EntryParser` 是唯一协议权威，读/删共用同一次扫描的行区间。
2. 纯核心加薄壳的测试方针：FileBased 与移入事务用真实临时文件加真实全局锁测试，没有被 mock 掏空。
3. 写入失败方向的设计：默认模式真原子写；SAF 诚实降级；移入事务先写目标后删源；读失败不等于空文件。所有写都经接口在全局锁内。
4. ZWSP 两条不变量在代码里成立：全部出口都经 `parse` 产物或 `stripIsolationMarkers`，唯一例外「打开文件」是有意的并已声明。
5. 整文件读改写加全局锁，个人体量下够用。

## 4. 待用户裁定的点与已给出的建议

用户尚未对以下两点点头（只裁定了 release）。

| 议题 | 主评审员的建议 | 架构师子评审的意见 | 合并后的建议 |
|---|---|---|---|
| B1 怎么改 | 做「文档门面」的前一半：当前文档身份＋打开句柄＋全部写操作；界面状态搬迁等触发 | 现在不建议上 ViewModel；最小整改三步：① 每宿主状态收成一个类（6 枚 Saver 并成 2 枚）② `executeMove` 并入 `MoveFlow` ③ 重载后对账抽共享函数；另设三条触发条件 | 采纳架构师更轻的归属方案：只加 `FileRepository.currentDocument()` 一个取用点，删三个 `remember` 与工作区快照。写后通知先只做「工厂注入回调补 mtime」，轮询不动。采纳 ②③；① 仍建议后置（重开 TD-051 验收面而无功能收益）。触发条件采纳：第三个同权宿主／无法从现状反推结局的长操作／跨屏共享状态 |
| SAF 启动期静默回退 | 只改启动路径：`isFileUriValid()` 为假时弹 TD-021 现成对话框（重选／回退默认），不再自动清配置；分享路径保持 TC-057 不动。属需求变更，需追加 specs 与一条新用例 | 未单独给方案，但其 B7 场景支持「主界面不该持有旧 URI」 | 维持。A1b（同 URI 不删恢复件）作为缺陷修复两条路径都改 |

### 建议的落地顺序

**批次一：数据完整性修缮**（缺陷修复，每项可在 JVM 验证）

1. `qa` 构建类型（`applicationIdSuffix`），验收包与日常包隔离。
2. A1＋A1b，连同 SAF 的可注入 I/O 与 `SafMarkdownFileTest`（不开 I/O 缝，A1 的修复没法测）。
3. A2：存储接口加批量追加，恢复循环按实追加数报数。
4. 归档清空改成 util 级单锁函数并补编排测试。
5. SAF 启动路径改弹框。
6. 几行级小修：release 死配置、二次解码、临时文件后缀、TD-034 截断、时区冻结、首启引导文案（走 specs）。
7. 测试修正：空转的 `EntryDeletionIntegrationTest`、只在 Windows 成立的写失败注入。
8. 文档漂移（§3.4）。

**批次二：当前文档单点归属**（重构，行为等价；按「抽取提交独立合入、先绿后进」的既有规矩）

主线程 I/O（TD-008）除恢复路径外维持现状。

## 5. 两位已完成的子评审各自的补充信息

主评审员认为对最终定级有用、但 §3 表格放不下的部分：

- **资深测试的 Top 5 测试缺口**（按风险）：SAF 软恢复（I/O 缝＋7 条用例）＞归档→清空编排（注入 toast 出口＋假源 4 条）＞恢复循环（假实现第 k 次失败）＞分享接收（抽 3 个纯函数约 12 条）＞启动期 URI 失效回退（抽 `resolveStorageOnProbe` 钉决策表）。速赢：抽 `buildExportText`，一条用例即可关闭出口干净度的自动化侧。
- **资深测试未能核实的点**：「重选文件」与「自定义目录」都用 `ActivityResultContracts.CreateDocument`（`MainScreen.kt:372,555,1018`），系统选择器对已存在的同名文件是否清空内容没能确认（realme 上 TD-021 验收记录显示重选后数据完整），建议做一次五分钟的定向检查；`FileRepository.saveFileUri` 对 `use_saf`/`file_uri` 仍用 `apply()`，与 TD-024 的 commit 教训不一致（TD-024 已登记为维持现状）。
- **架构师的量化**：主源码约 8,400 行中 `ui/` 约 5,750 行（约 68%）；粗估纯函数决策逻辑约 1,000 行、composable 内联编排约 750 行。
- **架构师补充的文档问题**：`ui/CLAUDE.md`「EntryListScreen 复用设计」只列两个宿主、缺工作区；`MultiSelectTopBar.onMoveIn` 是必填参数，工作区只能传空 lambda 再走 `action` 槽（`TopicWorkspaceScreen.kt:293`）。

## 6. 旧会话的执行记录（供参考）

| 时间 | 动作 | 结果 |
|---|---|---|
| 09:30 | 三个子评审员并发启动 | 资深测试完成（44 分钟）；资深工程师、架构师启动后 2–4 分钟被 429 中断 |
| 09:49 | 架构师重试（与资深测试并发） | 6 分钟后被 429 中断 |
| 11:04 | 架构师＋资深工程师并发启动（主会话静默） | 架构师完成（25 分钟，32 次调用）；资深工程师 6 分钟后被 429 中断 |
| 11:33 | 资深工程师单独启动（主会话静默） | 13 分钟内 27 次响应、39 次读取后卡死；此后 30 多分钟重试 8 次全败；12:18 手动停止 |
| 新会话 12:25 | 资深工程师单独启动（§7 轮次受限 brief；主会话因用户询问发过约 8 次元数据小请求） | **完成**（约 29 分钟、26 次调用、6 次请求）；两次请求以 `max_tokens` 结束后自动续发；11 条发现，复核见 §10 |

资深工程师那一路前四次的失败原因依次是：并发启动撞限（三次）、单独跑时逐轮小读导致上下文过大（一次）。§7 的 brief 是针对最后一次的失败方式改写的。

## 7. 资深工程师子评审 brief（原文，直接使用）

```text
你是一次「架构设计评审」中的独立评审员之一（共三位：架构师／资深工程师／资深测试，视角互斥、各自独立、互不通气）。**你的角色：资深工程师（实现健全性视角：正确性、并发、故障路径）。** 另外两位已经完成各自的独立评审，你看不到也不需要猜他们的结论；主评审员也会把自己的结论留到最后再对照。

评审对象：Appendo——一个极简 Android 速记应用（Kotlin + Jetpack Compose，单模块，主源码约 8,400 行、测试约 4,300 行），仓库：`D:\liuyh\code\project\github\appendo`，源码根：`Appendo/src/main/java/com/yiyue31/android/appendo/`（子包 util/ data/ ui/ ui/theme/）。核心设计：单个 Markdown 文件是唯一数据源（无数据库），时间戳标题行既是条目边界也是主键，零宽空格（ZWSP，U+200B）隔离用户内容中长得像边界的行；存储双模式（私有目录 FileBased 真原子写 / SAF 外部文件软恢复 .pending+.bak）；两个 exported Activity（主界面与分享接收）同进程，靠进程内全局锁 `FileOperationLock` 互斥；无 ViewModel，状态在 Compose `remember`/`rememberSaveable` 里。

## ⚠️ 速率限制与轮次纪律（最重要，先读）
本账户有严格的请求速率限制。这个角色前四次尝试都没跑成：并发时启动几分钟即被 `429` 中断；单独跑时逐轮小读、上下文滚大后请求发不出去，卡死半小时。**现在只有你一个在运行，主评审员在你完成前不发任何请求。** 你必须严格按下面的轮次走：
- **第 1 轮**：在一个回复里**并行发出全部 Read**（必读清单见下，共 17 项；行段用 offset/limit 分段读）。
- **第 2 轮**：在一个回复里并行发出下面给出的 5 条 Bash grep（可再加最多 2 条你自己的）。
- **第 3 轮**：直接写完整报告，不再调用任何工具。
- 总共不超过 4 次响应。不要逐个文件串行读，不要为了翻遍每个角落追加调用；拿不准的标「存疑」。

## 必读清单
整文件（12 个，路径相对源码根）：`util/MarkdownFileOperations.kt`、`util/FileBasedMarkdownFile.kt`、`util/SafMarkdownFile.kt`、`util/TopicMoveTransaction.kt`、`util/EntryParser.kt`、`data/FileRepository.kt`、`data/TopicRepository.kt`、`data/ArchiveRepository.kt`、`ShareReceiverActivity.kt`、`ui/ArchiveRestore.kt`、`ui/ArchiveFlow.kt`、`ui/EntrySaveOps.kt`。
行段与资源（5 个，路径相对源码根）：`ui/MainScreen.kt` 第 200–275、416–476、753–803、1244–1284 行；`ui/TopicWorkspaceScreen.kt` 第 132–283、618–636 行；`MainActivity.kt` 第 100–184 行；`Appendo/src/main/AndroidManifest.xml`；`Appendo/src/main/res/xml/file_paths.xml`。

## 第 2 轮的 5 条 grep（在仓库根执行，一条 Bash 里用 && 串起来一次跑完）
1. `grep -rnE "readText\(\)|writeText\(|FileInputStream|FileOutputStream|openInputStream|openOutputStream|openFileDescriptor|\.delete\(\)|renameTo|listFiles|createNewFile" Appendo/src/main --include=*.kt`
2. `grep -rn "synchronized(FileOperationLock)" Appendo/src/main --include=*.kt`
3. `grep -rnE "setPrimaryClip|EXTRA_TEXT|CalendarEntryMapper.map|stripIsolationMarkers|formatForExport|isolateContent|isolateLine" Appendo/src/main --include=*.kt`
4. `grep -rnE "\.apply\(\)|\.commit\(\)" Appendo/src/main --include=*.kt`
5. `grep -rnE "setFileLastModified|clearFileLastModified|clearFileUri|saveFileUri|clearSafRecoveryFiles|takePersistableUriPermission" Appendo/src/main --include=*.kt`

## 已核实的事实（直接引用，不必重复验证）
- 2026-11-25 实跑：JVM 单测 270 用例 0 失败 0 跳过。
- 发布形态已由用户裁定：个人项目、发布物是 debug APK、不做 release——**不必评 release／签名／R8／依赖版本**。
- Navigation 2.7.7 会对路径参数做一次 `Uri.decode`，`MainActivity.kt` 又解了一次。已知，不必重查。
- 主题卡「左滑恢复」已在 v1.6.0 退役为「改名」（`RestoreConfirmDialog` 仅 `ArchiveListScreen` 一个消费方）。
- 主文件写点 `setFileLastModified` 调用点共 14 处，当前未发现漏调。

## 硬性约束
- **只读评审**：不得修改/创建/删除任何文件；**不得运行 gradle**；不得执行改变仓库状态的 git 命令。
- 每条发现必须**读源码求证**，给出 `相对路径:行号` ＋关键代码片段（≤6 行）。明确区分「已核实」（读过代码并推演了失败路径）与「存疑」。不许把推测写成结论。
- 测试覆盖与测试基建、系统设计取舍分别由其他评审员负责——除非支撑实现判断所必需，不必在那两个方向花时间。
- 客观批判、不溢美。不要为了凑数报问题；没有问题的方面直说「未发现」。
- 不接受「最佳实践如此」作为论据——每条发现要有**具体的失败场景或具体代价**。项目是个人速记应用（单用户、个人笔记体量），评估性能/规模问题要按真实体量判断。
- 严重度定义：**高**＝数据丢失/损坏、主路径（复制/分享/追加）行为错误、或会让后续功能必然出错的设计缺陷；**中**＝真实风险或成本但有绕行/目前可容忍；**低**＝卫生问题。
- 用中文输出。

## 你要回答的总问题
**这套设计落到代码里，在真实故障条件下（崩溃、授权失效、并发、异常输入、时钟/时区变化）是否仍然兑现它对用户的承诺——文件不损坏、内容原样、出口干净？**

## 探查问题（读完后逐条求证；答案并入下方「发现」或「站得住的决策」）
1. **锁覆盖与跨持锁的读-改-写**：全部对数据文件的读/写调用点是否经 `MarkdownFileOperations` 且在 `FileOperationLock` 内；哪些操作是「读在一次持锁内、写在另一次持锁内」，中间别的写入者（典型：`ShareReceiverActivity` 的分享追加）可以插入，插入后后果是什么。
2. **写路径**：`append`/`appendEntry`/`updateEntry`/`deleteEntries`/`writeAll`/`clear` 是否都是「整文件读→内存改→整文件写」；哪些在主线程执行；归档恢复（`ui/ArchiveRestore.kt`）是逐条还是批量，每条的返回值有没有被检查。
3. **SAF 软恢复**：`safAtomicWrite`/`ensureConsistent`/`readMainForWrite` 时序是否与文档 §4.2 一致；恢复动作本身失败（回写主文件失败）时的返回值与副作用；`.bak`/`.pending` 在哪些地方被删除，删除时是否存在未完成的恢复；`.bak`/`.pending` 文件名按 URI `hashCode` 派生的碰撞面；`clear()` 不消费 `.pending` 的时序边界是否真的「不可达」。
4. **`TopicMoveTransaction`**：六步顺序、全程持锁零挂起是否属实；`SourceDeleteFailed` 后源处于什么状态、重试是否真能幂等收敛；`existsCheckDefinitive` 分派在 SAF 目标「授权失效≠不存在」时的行为。
5. **`ShareReceiverActivity`**：SAF 写失败→回退写默认文件的完整分支；是否存在重复写入/两处都写的窗口；`onCreate` 不判 `savedInstanceState` 在配置变更重建时会不会重复追加；写入期间 Activity 被销毁时 `lifecycleScope` 取消会否让写入中断到一半（对两种实现分别判断）。
6. **ZWSP 两条不变量在代码里是否真成立**：全部内容出口逐一核对剥离方式；全部写入口核对隔离是否遗漏。
7. **`EntryParser` 边界**：CRLF 文件、BOM、末尾无换行、用户内容本身以 ZWSP 开头、跨时区/夏令时/系统时钟回拨时的单调性与字符串排序、秒级旧条目与毫秒条目混排的排序正确性、`trim()` 政策与 `EntryKey` 的一致性、注释与实现是否相符（如 `migrateLegacyIsolation` 对 CRLF 的处理）。
8. **Compose/Android 细节**：2 秒轮询 `LaunchedEffect` 在应用退到后台时是否仍在跑、有无磁盘 I/O；SharedPreferences `apply()` 与 `commit()` 分别用在哪些键上、在哪些线程；`FileRepository.saveFileUri` 的 `takePersistableUriPermission` 有无异常路径；`file_paths.xml` 暴露的路径范围；无 `dataExtractionRules`/`fullBackupContent` 时云备份恢复后 SAF URI 权限与 SP 状态是否自洽；崩溃残留的临时文件（`FileBasedMarkdownFile.atomicWrite` 的命名方式）会不会被 `TopicRepository.listTopics`/`ArchiveRepository.listArchiveFiles` 当成文档。
9. **manifest/权限/导出面**：exported 组件、FileProvider、权限是否最小；`ShareReceiverActivity.resolveIntentContent` 对外部输入的处理是否安全。

## 输出格式（严格遵守；结果由主评审员逐条对照代码复核，所以行号与证据必须准确）
## 一、发现（按严重度降序，最多 12 条；宁缺毋滥）
### ENG-<序号> <一句话标题>
- 严重度：高／中／低
- 置信：已核实／存疑
- 证据：<相对路径:行号> ＋代码片段
- 场景：<具体输入/状态> → <具体后果或代价>
- 建议：<具体可执行的改法>
- 是否已在 debt-tracker 登记：否／是（TD-xxx；若认为分级不当请说明）

## 二、站得住、应当保留的决策（≤5 条，各一句话理由）
## 三、文档与代码不一致处（上面已列的事实不必重复；没有就写「未发现」）
## 四、探查问题 1–9 的简要结论（每题 1–3 句，已并入发现的写「见 ENG-x」；明确核查过且未发现问题的写「已核查，未发现」并说明核查了哪些调用点）
## 五、本次未能覆盖或未能核实的范围
```

## 8. 速率限制的经验（新会话必读）

- **一次只跑一个子评审员。** 实证：3 个并发时 2 个在启动后 2–4 分钟被 429 中断；2 个并发时新起的那个被中断（两次）；单跑的资深测试（44 分钟、81 次调用）与架构师（25 分钟、32 次调用）都完成了。
- **子评审员运行期间主会话完全静默**，结束回合等通知。旧会话失败的根本原因之一就是主会话同时在高频调用。
- **只写「目标 30 次调用」不够。** 第四次尝试单独跑，13 分钟内发了 27 次响应、39 次读取，上下文滚大后请求发不出去，卡死 30 多分钟、重试 8 次全败。§7 的 brief 因此改为限定轮次。
- **harness 显示「running」不等于活着。** 活体信号在 `C:\Users\liuya\.claude\projects\D--liuyh-code-project-github-appendo\<会话ID>\subagents\agent-<子评审员ID>.jsonl`：看 `"type":"assistant"` 的条数是否增长。`"type":"api-request"` 只是请求记录，重试也会追加，不算进展。任务输出文件 `tasks\<ID>.output` 恒为 0 字节，没有信息量。只取元数据（条数、类型、时间戳），不要读内容，会撑爆上下文。
- 卡死特征：assistant 数长时间不变、api-request 持续追加。出现即停掉重来，不要干等。
- 实跑类验证（gradle、javap）由主会话统一做，不让子评审员跑 gradle。
- **`max_tokens` 不是卡死（2026-11-25 第 5 次尝试实测）。** 两次请求各约 7 分钟才回，回包是 `stop_reason: max_tokens`（整轮只有 thinking、零输出），harness 自动续发后下一轮正常。转录格式也已变化：行顶层类型是 `uid`／`api-request` 等，没有顶层 `assistant`，要数 `uid` 行里嵌套的 assistant。判活办法：挂一个后台看门狗数转录行数，`max_tokens` 行落地后若紧跟新的 `api-request` 就说明还在推进。

## 9. 相关文件

- 项目记忆（自动加载索引）：`appendo-arch-review-2026-11-25`（评审状态）、`appendo-subagent-rate-limit`（限流经验）、`appendo-v1.1-phase-a-status`（发布形态裁定）。
- 旧会话的构建与测试日志：`D:\tmp\appendo-review\`（`test-rerun.log`、`release-build.log`），可删。
- 批次计划落点（用户点头后）：`docs/plans/active/`；技术债登记：`docs/plans/debt-tracker.md`。

## 10. 新会话补跑：资深工程师一路（2026-11-25 12:25–12:55）

子评审员单独启动，26 次工具调用、6 次请求、约 29 分钟完成。以下「复核」均为主评审员对照代码亲自读过；路径约定同 §2。

### 10.1 工程师的 11 条发现：逐条复核

| 编号 | 工程师定级 | 复核结论 | 与 §3 的关系 | 最终分级 |
|---|---|---|---|---|
| ENG-1 SAF 恢复回写失败被当成功，`.bak` 随即失效 | 高 | **已核实**。`util/SafMarkdownFile.kt:108-125`（`writeMain` 返回值丢弃，:113-115）、`:252-274`（`writeMain` 吞异常返 false，catch 分支基本不可达）、`:235-246`（后续写入把截断内容写进 `.bak`）。「`wt` 先截断再失败」是软恢复设计的前提，不是新增假设 | 即 A1；补全了后果链 | 应修 |
| ENG-2 归档/主题恢复丢弃 `appendEntry` 返回值，主线程逐条整文件重写 | 高 | **已核实**。`ui/ArchiveRestore.kt:82-85` | 即 A2 | 应修 |
| ENG-3 时间戳唯一性未强制，单条编辑/删除按首条命中 | 高 | **已核实**。`util/EntryParser.kt:340-354`、`ui/ArchiveRestore.kt:128-134`、`ui/MainScreen.kt:783`、`ui/EntrySaveOps.kt:33`、`util/MarkdownFileOperations.kt:128-134`。工程师的存疑项已排除：`ui/EntryListScreen.kt:125` 的 key 含 index，同时间戳两条不会崩 | 即 B5；给出最小复现序列（只归档→编辑→恢复） | 应修（建议从「应补」升级） |
| ENG-4 分享接收在配置变更重建时重复追加 | 中 | **代码路径已核实，真机未实测**。`ShareReceiverActivity.kt:37-43`、`:92`；`AndroidManifest.xml:24-36` 无 `configChanges` | 即 §3.3 同名条（测提出时标存疑） | 可后置（几行级） |
| ENG-5 时钟回拨/西向换时区后的「毒丸」时间戳；时区进程内冻结 | 中 | **机制已核实**（`util/EntryParser.kt:43`、`:257-265`），**但改法的前提不成立**：工程师称「列表按文件位置、字符串序只被移入事务依赖」，实际 `ui/EntryListScreen.kt:124` 是 `sortedByDescending { it.timestamp }`，界面顺序依赖时间戳字符串序。另两处依赖：`util/TopicMoveTransaction.kt:181`、`ui/StateSavers.kt:80` | 即 §3.3 时区条；新增「误设到远未来再改正→后续全部被带偏」场景 | 可后置；策略待裁定（10.5-4） |
| ENG-6 `topics/` 下崩溃残留的临时文件被当成主题；前缀清理会误删同前缀主题 | 低 | **已核实**。`util/FileBasedMarkdownFile.kt:164-165`、`data/TopicRepository.kt:165`；命名规则（`:82-93`）允许 `.`，主题名 `X.md.tmp` 合法，写主题 `X` 时其文件被整文件删除 | 幽灵主题＝§3.3 已有（主）；「误删同前缀主题」为新角案，需病态命名 | 可后置（几行级） |
| ENG-7 分享内容解析在 try 之外，畸形 Intent 可致崩溃 | 低 | **已核实**。`ShareReceiverActivity.kt:49`（try 始于 `:56`）、`:136`、`:150/:153` | 新 | 可后置（几行级） |
| ENG-8 启动路径 `initHeader` 未包异常 | 低 | **已核实**。`ui/MainScreen.kt:430-435`；`util/FileBasedMarkdownFile.kt:96`、`:165` | 即 §3.3 同名条 | 可后置（几行级） |
| ENG-9 `saveFileUri` 的 `takePersistableUriPermission` 无异常路径，且排在 `apply()` 之后 | 低 | **已核实**。`data/FileRepository.kt:76-86`；三个调用点 `ui/MainScreen.kt:375/388/402` 均无 try | 新；与 A4 同族（崩溃重启后走 A4 的静默回退） | 可后置 |
| ENG-10 `ISOLATION_MARKER` 以不可见字面量内嵌源码 | 低 | **已核实**。`util/EntryParser.kt:34` 字节为 `e2 80 8b`。工程师担心的「被清成空串」有测试护栏：`ExportFormatTest.kt:13` 用 `'\u200B'`，`EntryParserTest.kt:17` 用 `ISOLATION_MARKER.first()` | 新 | 可后置（卫生） |
| ENG-11 FileProvider 暴露范围宽于所需 | 低 | **已核实**。`Appendo/src/main/res/xml/file_paths.xml:5-6`；唯一消费方 `ui/MainScreen.kt:1296` | 新 | 可后置（卫生） |
| （第 5 题附带）分享文件时写入的是 URI 字符串，不是文件内容 | 未定级 | **已核实**。`ShareReceiverActivity.kt:157-164`。`docs/specs.md:51` 只写「文本或链接」，未覆盖文件；`docs/test-cases.md:96` 的 TC-055 把现行为钉为 P2 | 新 | 产品问题，待裁定（10.5-5） |

小结：11 条事实全部站得住；ENG-5 的整改建议因前提错误不采纳；ENG-3（即 B5）建议升级。工程师未读 `debt-tracker.md`，各条「是否登记」由主评审员补核，见 10.4。

### 10.2 探查问题里影响定级的结论（未列为发现）

- **第 1 题**：经接口的读写全部持锁；跨持锁的读-改-写有三处——恢复循环（A2）、归档读（`ui/ArchiveFlow.kt:146`）到清空（`:124`）之间、启动迁移（`ui/MainScreen.kt:447-448`）。后两处窗口为毫秒级且需并发分享，工程师判「现实不可达」但建议并入同一持锁段 → **B3 升为三方收敛**。
- **第 3 题**：SAF 时序与 `architecture.md` §4.2（:331-334）一致（工程师未读文档，已由主评审员比对）；`.bak/.pending` 删除点 `util/SafMarkdownFile.kt:114/118/122/240`、`data/FileRepository.kt:125`，与 A1b 一致；`clear()` 不消费 `.pending` 在现调用面不可达（接口层隐患）。
- **第 4 题**：`TopicMoveTransaction` 单次持锁、零挂起、重试幂等；SAF 目标授权失效走 `TargetReadFailed`，源未动 → B2 的 `existsCheckDefinitive` 属接口卫生，不是缺陷。
- **第 5 题**：锁内全是阻塞调用，写入不会被 `lifecycleScope` 取消打断到一半；分享入口没有「两处都写」的窗口（B7 的问题出在主界面后续，不在分享路径自身）。
- **第 6 题**：ZWSP 两条不变量成立。工程师未读的两处单条复制出口已补核：`ui/EntryListScreen.kt:136` 透传 `entry.content`（parse 产物）。
- **第 7 题**：首尾空白只在文件字节层保真——单条复制与移入拿到的是 `trim()` 后内容（`util/EntryParser.kt:98`、`:111`），已知性质，与「输入侧不 trim」决策不冲突。CRLF、BOM、末尾无换行、秒毫秒混排未发现问题。
- **第 8 题**：2 秒轮询不随生命周期暂停（后台仍每 2 秒醒一次，只读内存 SP，代价可忽略）；云备份恢复后 URI 授权不恢复、启动回退默认文件——工程师判「自洽」，依据是「弹引导」，而该行段他未读。**A4 结论不变**（主＋测＋架）：默认文件有内容时无任何提示，只有默认文件为空才会触发首启引导。
- **两处文档缺口**（工程师以「设计层问题」带过）：① 启动迁移对用户新选的第三方 Markdown 文件同样生效（补隔离标记、换行归一），`specs.md` 无对应条文（grep 无命中）；② 见 10.1 末行的文件分享。

### 10.3 新增的文档/注释与代码不一致

- `util/SafMarkdownFile.kt:16-17` 与 `architecture.md:338`「文件不会损坏」——与 A1 的失败路径不符。
- `util/EntryParser.kt:338`「唯一性是优化而非正确性依赖」、`util/MarkdownFileOperations.kt:77-79`「Timestamp is the unique identifier」、`ui/CLAUDE.md` LinkEntry「条目唯一 key」——与 B5 不符（后两处为主评审员补）。
- `ui/CLAUDE.md:62-63`「复制全部＝复制完整文件内容」「分享全部（剥离 ZWSP）」——v1.3 起实为 `formatForExport`（无结构标记、秒级时间戳，`ui/MainScreen.kt:1247-1252`）。
- `ui/MainScreen.kt:1246/1266` 注释「无 ZWSP」不准确：用户自有的非边界形态行 ZWSP 按设计保留。

### 10.4 最终收敛表

收敛度列写明独立得出的角色（主＝主评审员，架／测／工＝三位子评审）。证据与行号见 §3 对应行与 10.1，此处不重复。

**应修**

| 编号 | 问题 | 收敛度 | 相对 §3 的变化 | debt-tracker |
|---|---|---|---|---|
| A1 | SAF 恢复回写失败仍报成功并删 `.pending`；后续写入用截断内容覆盖 `.bak` | 测＋工 | 后果链补全 | 否 |
| A1b | `clearFileUri()` 同 URI 无条件删恢复件 | 测 | 工程师列出删除点，未单独评价 | 否 |
| A2 | 归档恢复循环丢返回值；主线程逐条整文件写 | 主＋测＋工 | 升为三方 | 否 |
| A4 | SAF 启动期一次失效即静默永久回退 | 主＋测＋架 | 工程师判「自洽」，依据未核实；结论不变 | 否（TD-021 只覆盖读失败弹框路径） |
| B5 | 同时间戳两条并存时改错/删错条 | 主＋架＋工 | **建议升为应修** | 部分（TD-028 登记为主题条目管理缺失，未登记改错/删错后果） |

**应补（架构级）**

| 编号 | 问题 | 收敛度 | 相对 §3 的变化 | debt-tracker |
|---|---|---|---|---|
| B1 | 「当前文档」无唯一归属 | 主＋架 | 无 | 否 |
| B1b | 刷新靶 14 处手工维护 | 主＋架 | 工程师佐证轮询代价可忽略 | 否 |
| B1c | 双宿主镜像接线 | 主＋架 | 无 | 部分（TD-053） |
| B2 | 存储双实现骨架重复、接口默认方法陷阱 | 主＋测＋架 | 工程师佐证移入事务行为正确，属卫生 | 否 |
| B3 | 复合操作事务边界留在 UI 层 | 主＋测＋工 | **升为三方** | 否 |
| B4 | 验收体系三件事 | 测 | 工程师按 brief 未涉及 | 部分（TD-003/006/024） |
| B6 | 首启引导文案过期 | 架 | 无 | 否 |
| B7 | 分享回退后主界面误导链 | 架 | 工程师佐证分享路径自身无误 | 否 |

**可后置**

| 问题 | 收敛度 | 相对 §3 的变化 |
|---|---|---|
| 导航参数二次解码 | 主 | 无 |
| 崩溃残留临时文件成幽灵主题；前缀清理误删名为 `X.md.tmp` 的主题 | 主＋工 | 升为两方，新增角案 |
| `refreshEntryCount` 吞异常 | 主＋测 | 无 |
| `initHeader()` 未包 try | 主＋测＋工 | 升为三方 |
| TD-034 确定性缺陷 | 主＋测 | 无 |
| 时区冻结；回拨/西向换时区后的时间戳 | 主＋架＋工 | 升为三方；策略待裁定 |
| 分享接收配置变更重复追加 | 测＋工 | 升为两方；代码路径已核实 |
| 归档详情白屏等（§3.3 主＋架两条） | 主＋架 | 无 |
| 存储根重复 4 处等（§3.3 架三条） | 架 | 无 |
| 写失败注入只在 Windows 成立 | 测 | 无 |
| `atomicWrite` 的 `createTempFile` 在 try 外 | 主＋测 | 工程师引用 |
| `readAll()` 吞读失败在 UI 层复发 | 架 | 无 |
| 死代码/死 import | 架 | 无 |
| `data` 反向依赖 `ui`；`util` 混居 | 主＋架 | 无 |
| `EntryKey` 内嵌全文的 Saver 守卫 | 主 | 无 |
| 归档文件名 Locale | 主＋测 | 无 |
| `migrateLegacyIsolation` 注释与实现不符 | 测＋工 | 升为两方 |
| 主线程同步 I/O（TD-008） | 主＋架＋工 | 工程师补工作区批删 `ui/TopicWorkspaceScreen.kt:215` |
| **新** 畸形 Intent 致分享入口崩溃 | 工 | — |
| **新** `takePersistableUriPermission` 无异常路径、顺序在后 | 工 | — |
| **新** `ISOLATION_MARKER` 不可见字面量 | 工 | — |
| **新** FileProvider 暴露范围偏宽 | 工 | — |
| **新（文档）** 迁移会改写所选第三方文件，specs 未声明 | 工 | — |

**§3.4 文档与代码不一致**：原有 11 条不变，新增 10.3 的 4 组。

### 10.5 待用户裁定

| # | 议题 | 主评审员建议 |
|---|---|---|
| 1 | B1 怎么改（§4 原有） | 采纳架构师的轻方案，见 §4 |
| 2 | SAF 启动期静默回退改弹框（§4 原有，需求变更） | 维持 §4 建议 |
| 3 | B5 是否升为应修并入批次一 | 是：后果是改错/删错条（编辑内容丢失），三方收敛，修法收敛在 util |
| 4 | 时间戳单调策略 | 保留现状。工程师的「时间诚实」改法前提不成立：界面列表按时间戳降序排（`ui/EntryListScreen.kt:124`），改后回拨期间新条目不在列表顶端。只修时区冻结与 TD-034 截断；「毒丸时间戳」登记为已知约束 |
| 5 | 分享「文件」到 Appendo 的期望行为 | 现行为（写入 URI 字符串）由 TC-055 钉住但 specs 未覆盖，对用户无意义。建议改为拒绝并明确提示（需改 specs 与 TC-055）；可后置 |
| 6 | 最终收敛表整体点头 | 点头后按 §1 第 7 步登记 debt-tracker 与 test-cases |

### 10.6 用户裁定与执行（2026-11-25）

- **裁定**（「同意，继续吧」）：10.5 的 1~6 全部按主评审员建议——B1 采纳架构师轻方案；SAF 启动期改弹框（需求变更）；B5 升为应修并入批次一；时间戳单调策略保留（只修时区冻结与 TD-034 截断，「毒丸」登记已知约束）；分享「文件」改为拒绝并提示；最终收敛表全表同意。
- **补登记的一条存疑项**：TD-061——失效对话框「重选文件」复用新建文档契约（`ui/MainScreen.kt:371-373,1018`），可能清空所选文件；资深测试在 §5 点名未能确认，未实测。
- **已登记**：`docs/plans/debt-tracker.md` 新增 TD-057~089（33 条）；`docs/test-cases.md` v1.2.2（§10 登记评审应补项，用例本体待 specs 确认后追加）。
- **需求修订草案**：`docs/specs.md` 第 17 章（108~112，修订需求 1/10/22/24/34/36/76/97(b)/102(a)）——待多角色评审与用户确认。
- **后续**：specs 确认 → 批次一设计与计划 → 编码。
- **specs 第 17 章评审（2026-11-25 下午）**：产品经理子评审完成（9 项：1 必修、6 应补、2 可后置，已全部落入草案）；架构师子评审约一小时内三次撞输出上限、未出报告，已停；用户视角一路未跑（由用户确认时把关）。修订后草案待用户确认。
- **用户指示（2026-11-25 傍晚）「评审一下，再提交」**：就地注落盘；补跑架构师视角（精简 brief，约 11 分钟，6 项：必修 1、应补 4、可后置 1——其中「末条应取最大值」经核对代码不采纳，理由写在 specs 112）与用户视角（读完后请求未回：期间机器进入现代待机约两小时，已停，由主评审员自查补位两处）；specs 第 17 章按评审修订后提交。

# 交接：架构评审批次二「当前文档单点归属与存储重构」

| 项 | 值 |
|---|---|
| 写入日期 | 2026-12-03 |
| 代码基线 | `main` @ `18d82e2`（tag `v1.6.2`，versionCode 15，已推送远端；旧开发分支 `batch1-data-integrity` 已删） |
| JVM 测试基线 | 382 用例 / 0 失败 / 0 跳过（33 个测试类，`--rerun`） |
| 来源 | 2026-11-25 四角色架构设计评审（`docs/plans/completed/arch-review-handoff.md` §3.2、§4、§10.4~§10.6） |
| 批次性质 | **纯重构（行为等价）**——不引入新功能，不改动需求条文（`docs/specs.md` 第 17 章已注：TD-063~065 属行为等价架构整改，落设计文档） |
| 当前状态 | **待立项**——本文件为新会话的续接入口，尚未开分支、未写设计文档 |

> 本文是跨会话交接件（非需求/设计文档）。批次二正式立项并出设计/计划后，内容归入设计/计划文档；批次收尾时按本仓库清理口径删除本交接件。

---

## 1. 基线与批次一已落下的「前半截」

批次一「数据完整性修缮」已于 2026-12-02 随 **v1.6.2** 发布，并在落码过程中顺带完成了批次二的一部分地基，避免返工：

1. **TD-063 的取用点已落地**：新建 `data/StorageConfig.kt`（`FileRepository.storageConfig()` + `openCurrentDocument(...)`），已删掉 `MainScreen` 的 3 个 `remember` 缓存与工作区快照；`MainScreen`、`TopicWorkspaceScreen`、`ArchiveRestore` 以及 `ShareReceiverActivity` 的 SAF 有效分支都已改走 `openCurrentDocument`。
2. **TD-066 的第一块砖已落地**：`util/SafDocumentIo.kt` 抽出 SAF 的读／写／存在性三原语与恢复件命名，`SafMarkdownFile` 仅依赖该 I/O 缝，已可在 JVM 上测（`SafMarkdownFileTest`）。
3. **测试与设备现状**：
   - `Appendo/build.gradle.kts` 已有 `qa` 构建类型（包名 `com.yiyue31.android.appendo.qa`，应用名「Appendo QA」），与日常包隔离。
   - 手机（realme RMX3560）当前已卸载 qa 包，日常包为正式版 1.6.2/15（自定义目录模式，主文件 14 条）。**本批若需真机验证，首次装 qa 包会触发 realme「安装增强防护」，最后一步锁屏密码必须由用户本人输入**（详见 `docs/plans/completed/data-integrity-plan.md` §4 设备通道备忘）。

---

## 2. 批次二范围（以 `docs/plans/debt-tracker.md` 为准）

### 2.1 主范围（架构评审「应补」剩余项）

| TD | 主题 | 批次二具体要做 | 现行源码锚点（`18d82e2`） |
|---|---|---|---|
| **TD-063**（余项）＋ **TD-064** | 写后通知自动补 `mtime`，收口手工 `setFileLastModified` | 按用户已裁定的轻方案：在工厂注入写后回调自动补 `file_last_modified`（2 秒轮询不动），消除调用方漏调风险；清理散落的 `setFileLastModified` 手工调用（注：批次一收口后现存 9 处，设计阶段逐一核对是否都能由写入回调覆盖，区分主文件写 vs 主题文件写） | `data/StorageConfig.kt`、`util/MarkdownFileFactory.kt`、`data/FileRepository.kt:190`；9 处调用点：`MainScreen.kt`（6）、`TopicWorkspaceScreen.kt`（1）、`ArchiveRestore.kt`（1）、`ShareReceiverActivity.kt`（1） |
| **TD-065** | 两宿主镜像接线收口（**只做 ②③，① 明确后置**） | ② `executeMove` 并入 `MoveFlow`（TD-053 的触发条件已由用户裁定提前为现在）；③ 两宿主的「重载后对账」抽共享函数；附带修复 `MultiSelectTopBar.onMoveIn` 必填参数导致工作区传空 lambda `{}` 的问题 | `ui/MainScreen.kt:326`（`executeMove`）↔ `ui/TopicWorkspaceScreen.kt:246`（`executeMove`）；`ui/MoveFlow.kt`；`ui/MultiSelect.kt:58`、`ui/TopicWorkspaceScreen.kt:295` |
| **TD-066**（余项） | 存储双实现的模板方法、接口清理与工厂统一 | ① 双实现共用算法骨架（模板方法＋统一 I/O 缝，消除「逐行对照」的算法重复）；② 清理接口危险默认方法：`appendEntry`（默认丢时间戳）与 `readAllWithStatus`（默认报不出 `failed`）改为抽象方法（`deleteEntry` 是纯委托可留）；③ 评估并收敛 `existsCheckDefinitive` 与 `TopicMoveTransaction` 的 `is FileBasedMarkdownFile` 具体类判断（如以同源判别/能力契约替代）；④ 分享入口回退默认分支改走工厂（当前 SAF 有效分支已走 `openCurrentDocument`，仅第 98 行默认分支仍直接 `FileBasedMarkdownFile(this, config.defaultFile)`）；⑤ 去掉 `FileBasedMarkdownFile` 未使用的 `context` 参数（顺带更新其构造调用点与 `util/CLAUDE.md`） | `util/MarkdownFileOperations.kt:61,130,139`、`util/FileBasedMarkdownFile.kt:10`、`util/SafMarkdownFile.kt`、`util/SafDocumentIo.kt`、`util/TopicMoveTransaction.kt:130,151`、`ShareReceiverActivity.kt:98` |

### 2.2 约定随本批一起收尾的关联低优债

这两条在批次一设计与结项登记里明确约定「随批次二存储重构处理」：

| TD | 主题 | 做法 | 现行源码锚点 |
|---|---|---|---|
| **TD-084** | 写失败注入只在 Windows 成立 | 借助 TD-066 的 FileBased I/O 缝提供跨平台写失败注入，替换 4 个测试文件里共 **8 处** `file.setWritable(false)`（POSIX 上不阻断 rename，Linux/macOS 会空转） | `FileBasedMarkdownFileTest.kt`（5 处）、`FileBasedMarkdownFileIntegrityTest.kt`（1）、`ArchiveRestoreDeduplicationTest.kt`（1）、`TopicMoveTransactionTest.kt`（1） |
| **TD-090** | SAF 恢复件文件名哈希碰撞未防护 | `SafRecoveryFiles` 从 `uri.hashCode()` 改用 URI 完整摘要（如 SHA-256 前 16 位）；设计须考虑**升级兼容**（先消费或清理旧名恢复件，不让升级瞬间的未消费 `.pending` 变成孤儿） | `util/SafDocumentIo.kt`（`SafRecoveryFiles`） |

### 2.3 本批不做（明确划出，防范围蔓延）

以下低优债不在批次二默认范围内；若用户立项时明确要求顺带处理，再按需评估并入：

- **TD-065 ①**（每宿主状态收成一个类、6 枚 Saver 并成 2 枚）：**已裁定后置**——重开 TD-051 验收面而无功能收益。
- **ViewModel 引入**：**已裁定不上**（见 §3 触发条件）。
- **TD-008**（主线程 I/O 其余写点）：维持现状。
- **TD-082**（归档详情路由绝对路径）、**TD-083**（存储根解析 4 处重复与自愈不一致）、**TD-086**（`data` 反向依赖 `ui.theme.ThemeMode`、`util` 职责混居）、**TD-087**（`EntryKey` 内嵌全文致 Saver 100k 守卫）：独立低优债，设计时可顺手看一眼 TD-086 是否自然解耦，默认不扩大重构面。
- **TD-005 / TD-093**（SAF PoC 云盘描述符 `sync` 语义）：属真机/第三方 provider 调研，不属重构。

---

## 3. 已裁定、勿重议的决策与触发条件

1. **「当前文档」归属走架构师轻方案**（2026-11-25 裁定）：只保留单点取用（`data/StorageConfig.kt` 顶层函数）＋工厂注入回调补 `mtime`；2 秒轮询不动；不引入 ViewModel。
2. **重度重构的三条触发条件**（满足任一才升级方案）：① 出现第三个同权宿主；② 出现无法从现状反推结局的长操作；③ 出现跨屏共享状态。
3. **本批不改需求，不改对外行为**：
   - 时间戳单调策略保留（不改「只记真实时间」）；「末条」按文件位置取最后一条。
   - ZWSP 两条不变量与出口干净度不得破坏（`ExportFormatTest` 守底）。
   - 全局锁 `FileOperationLock`、原子写、SAF 写入协议（备份落盘→带字节数标记落盘→写主文件→删标记）、读失败 `ReadResult.failed` 契约全部原样保持。
   - TD-088②（FileProvider 路径收窄）评估后不做；specs 103「清空成功 toast 指路」已作废。
   - **测试红线**：覆盖生产路径的用例必须直调生产逻辑，不写镜像算法腿。

---

## 4. 工程纪律与执行流程

### 4.1 SDLC 路径（从阶段 2 起步）

本批为纯重构，无需求变更（不改 `docs/specs.md`）：

1. **设计（阶段 2）**：新建 `docs/design/batch2-refactor-design.md`（或由新会话按内容命名），覆盖：
   - 模板方法＋双实现 I/O 缝的接口与类图（含 `FileBasedDocumentIo` / `SafDocumentIo` 对齐、`existsCheckDefinitive` 与 `SameDocument` 判别收敛、TD-084 注入点、TD-090 旧名恢复件升级兼容）；
   - 写后回调补 `mtime` 的边界——**关键核对点**：只有主文件写入需要触发 `setFileLastModified`，主题文件/归档文件的 `FileBasedMarkdownFile` 写入不应误刷主列表（或由回调是否传入区分），以及移出方向（写主文件）的回调是否自然覆盖 `TopicWorkspaceScreen.kt:274`；
   - `executeMove` 并入 `MoveFlow` 与重载后对账抽共享函数的接口签名，确认不触碰 `StateSavers`（不重开 TD-051）；
   - 分步提交顺序与回归验证矩阵。
   - 按 `CLAUDE.md` 规范：设计初稿后执行多角色评审（架构师＋资深工程师＋资深测试；**注意速率限制：一次只跑 1 个子评审员且主会话静默**），收敛后提交用户确认。
2. **计划（阶段 3）**：设计确认后写 `docs/plans/active/batch2-refactor-plan.md`，经用户确认（或明确委托）后开分支（例如 `batch2-refactor`）编码。
3. **编码（阶段 4）——强制提交纪律**（`docs/test-cases.md` §0.3.1 第 2 条）：
   - **重构类批次：抽取提交独立合入、先绿后进**——每一步抽取/重构单独成 commit，每步提交前跑全量 JVM `--rerun` 全绿，不把多个不相关的抽取混在同一个大提交里。
   - 保持每步行为等价；`FileBasedMarkdownFile` 去 `context` 参数等签名改动与调用方同步。
4. **测试与收尾（阶段 5~6）**：
   - JVM 全量 `--rerun`（需 ≥ 382 例且新增 TD-084 / TD-090 / 模板骨架 / 写后回调 / MoveFlow 编排覆盖）；
   - 真机冒烟/回归按 `docs/test-cases.md` §0.3.1 / §0.3.2 评估受影响面（至少覆盖主列表增删改＋轮询刷新、移入/移出/转移、分享接收含 SAF 正常与回退、归档恢复、SAF 软恢复回归）；
   - 同步更新 `docs/architecture.md`、`docs/plans/debt-tracker.md`、`docs/test-cases.md`、各包 `CLAUDE.md`（**任何 `CLAUDE.md` 修改需经用户同意**）、`CHANGELOG.md`；
   - 归档批次计划到 `docs/plans/completed/` 并删除本交接件。

### 4.2 环境与工具备忘

- **JVM 单测**：`./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1`（先看 `BUILD SUCCESSFUL` 再读用例数）。
- **包构建**：`./gradlew :Appendo:assembleDebug` / `assembleQa`（个人项目无 release 构建）。
- **发布约定**：发版/版本号/合并 `main`/推送均需用户发话；不建 GitHub Release 页。
- **防待机**：这台 Windows 机器空闲几分钟进现代待机会冻结后台任务与子评审员；跑长任务或子评审前先检查并启动 `D:\tmp\appendo-keepawake.ps1`。

---

## 5. 权威参考文档索引

| 文档 | 看什么 |
|---|---|
| `CLAUDE.md` / `CODINGRULES.md` | SDLC 变更门、多角色评审规则、编码规范 |
| `docs/architecture.md` | 系统级架构权威源（§4 存储协议与全局锁、§6 刷新机制与写点清单、§12 测试现状） |
| `docs/plans/debt-tracker.md` | TD-063~066、TD-084、TD-090 及全部债务的唯一状态源（重点读第 195~296 行） |
| `docs/plans/completed/arch-review-handoff.md` | 2026-11-25 评审记录（§3.2 发现证据、§4 轻方案细节、§10.4~10.6 用户裁定） |
| `docs/design/data-integrity-design.md` | 批次一设计（§2.1 I/O 缝、§2.7 `StorageConfig`、§5 不做与留批次二项） |
| `docs/plans/completed/data-integrity-plan.md` | 批次一计划（§4 含真机设备通道与 realme 踩坑备忘） |
| `docs/test-cases.md` | 双门槛 §0.3.1 / §0.3.2 与全量用例 |

---

## 6. 新会话开局建议

新会话开启后，直接按以下顺序推进：

1. 读本文件、`docs/plans/debt-tracker.md`（TD-063~066 / 084 / 090）与 `docs/architecture.md` §4 / §6；
2. 核对用户是否确认按 §2.1 + §2.2 的范围立项（以及要不要顺带看 §2.3 里的低优债如 TD-086）；
3. 确认范围后，直接进入 **SDLC 阶段 2**：精读相关源码（`MarkdownFileOperations` / `FileBasedMarkdownFile` / `SafMarkdownFile` / `SafDocumentIo` / `MarkdownFileFactory` / `StorageConfig` / `TopicMoveTransaction` / `ShareReceiverActivity` / `MoveFlow` / `MainScreen` / `TopicWorkspaceScreen` / `MultiSelect`），起草设计文档 → 串行跑多角色评审（每次 1 个子评审员＋开保活）→ 汇总收敛请用户确认设计。

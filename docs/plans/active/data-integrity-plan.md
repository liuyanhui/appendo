# 数据完整性修缮（架构评审批次一）执行计划

> **修订记录**
> | 日期 | 变更人 | 摘要 |
> |---|---|---|
> | 2026-11-26 | Yiyue + Claude | 首次创建（设计 `docs/design/data-integrity-design.md` 同批）。用户 2026-11-26「You can move ahead」＝设计、计划、编码自行推进，发布与推送前回报 |
> | 2026-11-26 | Yiyue + Claude | **评审修订后执行启动**：单路子评审 10 项全部采纳（设计修订记录同日第二条）。计划侧改动：D-03 改为「只加重载不删旧版」，删旧版并入 D-07，保证每个提交可编译；D-04 增写入协议（断电安全）；D-06 增「源读失败」；D-08 按修订后的触发点与层叠方式 |
> | 2026-11-27 | Yiyue + Claude | **编码与文档随动完成**（§4、§5 已填）：D-01~D-12 落码并提交，JVM 366 / 0 / 0；真机验收（D-13）未执行。两处偏离原计划：评审交接文档未归档（批次二仍以它为输入，留 `active/` 并加进度注）；D-12 之外顺带删了已无调用方的 `EntryParser.decideRecovery` |
> | 2026-11-27 | Yiyue + Claude | **文档清理**（用户指示「先更新相关文档，清理过期文档和内容。最后再真机验收」）：包级 `CLAUDE.md` 重写、两份过期计划归档、历史设计文档加修订指针、specs 两条就地注转正、TD-093 新登记——见 §4 同日第二条。真机验收（D-13）仍待设备 |

> **_resume_**：新会话读本文件＋`docs/design/data-integrity-design.md` 即可续接。判据唯一源＝`docs/test-cases.md`；债务＝`docs/plans/debt-tracker.md`；需求修订＝`docs/specs.md` 第 17 章。工作分支 `batch1-data-integrity`。

## 0. 现状基线

- 代码：v1.6.1 `4b82650`（main）。JVM 单测 **270 / 0 失败 / 0 跳过**（`./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1`）。
- 发布形态：debug APK；真机验收此前直接打在真实笔记上（TD-069）。
- 未决设计点 3 个（设计 §6）：失效面板放不放「回退默认」（设计选放）、TD-088② 不做、目录说明 `CLAUDE.md` 随动待请示。**按设计所选先行**，用户另有裁定再调。

## 1. 任务清单（按依赖排序）

| # | 任务 | 来源 | 类型 | 需真机 | 需新设计 | 优先级 |
|---|---|---|---|---|---|---|
| D-01 | `qa` 构建类型（`applicationIdSuffix`、应用名「Appendo QA」）＋删 `release` 死配置 | TD-069、TD-089 | 构建 | 装机冒烟（TC-120） | 否 | 高（排首） |
| D-02 | `EntryParser`：`ISOLATION_MARKER` 转义、时区每次读取、毫秒截断；新增 `findEntrySpan`、`AppendBatchResult`、`buildContentWithAppendedMissing`；删 `findEntryBounds`／`buildDeletedLines` | TD-088①、077、034、062、059 | 修复 | 否 | 设计 §3.2 | 高 |
| D-03 | 接口：**新增** `deleteEntry(key)`／`updateEntry(key, …)` 重载、`appendMissingEntries`（时间戳版暂留）；`FileBasedMarkdownFile`：实现新成员、临时件命名与精确清理、`initHeader` 包异常、`createTempFile` 入 try | TD-062、059、074、076 | 修复＋重构 | 否 | 设计 §3.3／3.4 | 高 |
| D-04 | `SafMarkdownFile`：I/O 缝、写入协议（备份先落盘、标记记字节数、目录落盘钩子）、恢复判定、`clear` 走软恢复、`releaseRecoveryFiles`、新成员；`SafMarkdownFileTest` | TD-057、058、062、059、091 | 修复 | 增强 | 设计 §3.5 | 高 |
| D-05 | `FileRepository`：`saveFileUri` 先校验后切换、`clearFileUri` 先消费恢复件；`StorageConfig` 取用点 | TD-058、080、072 | 修复 | 增强 | 设计 §3.6 | 高 |
| D-06 | `ArchiveTransaction` 单锁函数（含「源读失败」）；`runArchive` 改调；`restoreFromFile`＋`restoreToast`，恢复下放 IO；删 `selectRestoreAdditions` | TD-067②、059、075 | 修复 | 回归 TC-020／022／034／097／099 | 设计 §3.7 | 高 |
| D-07 | 按 key 寻址接线：`EntryListScreen` 回调、`tryEditSave`、两宿主三处状态、`NullableEntryKeySaver`、删除确认框注明重复条数；**同一提交内删时间戳版重载、`count`、`readAllForExternal`** 并修正 `SecondLevelEquivalenceTest`、`TopicMoveTransactionTest`；`EntryDeletionIntegrationTest` 重写 | specs 110、TD-062、070、085 | 修复＋重构 | TC-005／006／007／090／090b／093 | 设计 §3.10 | 高 |
| D-08 | 主界面失效态：决策表、`refreshEntryCount`、启动路径、前台重判、追加失败重弹、失效面板、文件切换入口与二选一、文案、首启引导；`copyContent`／`shareContent` 读失败反馈 | specs 108／111、TD-060、061、071、072、075 | 修复 | TC-110~112、119、124 | 设计 §3.8／3.9／3.11／3.14 | 高 |
| D-09 | 分享接收：`ShareIntake` 纯函数、仅文件拒绝、重建不重复追加、畸形 Intent 不崩溃 | specs 109、TD-078、079、081 | 修复 | TC-116、123 | 设计 §3.12 | 中 |
| D-10 | 小修：导航接收侧去二次解码；死 import | TD-073、085 | 修复 | TC-125 | 否 | 低 |
| D-11 | 出口干净度字符级检查（`ExportFormatTest`） | TD-068 | 测试 | 否 | 否 | 中 |
| D-12 | 文档随动：`architecture.md`、README、CHANGELOG、test-cases（新增 11x 段＋改写）、debt-tracker 状态、源码注释、specs 需求 11 就地注；评审交接文档归档 | TD-089、068 | 文档 | — | — | 中 |
| D-13 | 真机验收（qa 包）与收尾；目录说明 `CLAUDE.md` 请示 | — | 验收 | 是 | — | 用户协同 |

依赖：D-02 → D-03 → D-04（D-04 用到 D-02 的纯函数与 D-03 的接口）；D-05 依赖 D-04 的 `releaseRecoveryFiles`；D-06 依赖 D-03 的接口；D-07 依赖 D-03（并在其中完成接口收口）；D-08 依赖 D-05、D-06、D-07。D-01、D-09、D-10、D-11 相对独立。每个提交全量 JVM 绿、主源集可编译。

## 2. 执行纪律

- 每个任务：先写复现或覆盖测试 → 改代码 → 全量 JVM 绿 → 独立提交（提交信息含 TD-ID）。
- D-03 改接口签名属重构：与 D-02 分开提交，先绿后进 D-04。
- 范围冻结：只做设计 §3 列出的改动。设计 §5 的「不做」项不因顺手而做；新发现的问题按同链顺手／登记二分，后者写入 debt-tracker。
- 主线程 I/O 维持现状（TD-008），只下放恢复路径；调试日志里的全文件读一并去掉。
- 不新增依赖；新文案入 `Microcopy`；颜色、格式沿既有常量源。
- 目录说明 `CLAUDE.md` 不自行修改（项目规则），D-13 请示。
- 发布、推送、合并 main 均待用户。

## 3. 验收

**批次门槛**（test-cases §0.3.1）

1. 全量 JVM 单测 0 失败 0 错误，基线 270 之上只增不减（被改写的用例在其修订记录里有对应）。
2. 本批新增 P0 全过：TC-110、111、112、113、115、117、121。
3. **受影响面**（任务拆分时钉死）：TC-001、002、005、006、007、012、013、014、020、022、034、050、051、053、054、055、057、090、090b、093、097、099b、099c、100~105。
4. `assembleDebug` 与 `assembleQa` 成功；qa 包装机冷启冒烟（TC-120）。

**真机清单（qa 包）**

| TC | 步骤要点 | 通过判据 |
|---|---|---|
| 120 | 安装 qa 包；桌面出现「Appendo QA」，与日常包并存 | 日常包数据不变；`run-as com.yiyue31.android.appendo.qa` 可读其文件 |
| 110(a)(b)(f)(g) | 自定义目录选一文件→使其不可访问→冷启 | 弹「数据文件访问已失效」；配置仍在。重选原文件→数据完整；回退默认→显示默认文件；关闭对话框→面板可见、无「已收集 0 条」、无「暂无收集内容」；手动输入追加→toast「追加失败」、输入框收起、对话框重弹；重开输入框→草稿仍在 |
| 110(c)(d) | 主界面先打开→后台触发分享回退 | 主界面切到默认文件、不弹失效对话框；TC-057 三断言不变 |
| 110(h) | 失效态下恢复访问→回前台 | 无需重启即恢复列表 |
| 110(i)(j) | 重选时选只读文件；回退默认后经菜单选回原文件 | toast「该文件不可写，未切换」、不崩溃；选回后列表为原文件内容 |
| 111(e) | 重选既有同名文件前后取文件字节比对 | 逐字节不变 |
| 116 | 分享一个文件（无文本） | toast「不支持接收文件，未追加」，文件不动 |
| 117 | 构造同时间戳两条（只归档→编辑一条→恢复该归档），主界面与工作区各做 | 编辑／删除作用于所点那条，另一条逐字节不变；两条间切换编辑草稿不串 |
| 119 | 清数据冷启 | 首启引导首句为 specs 111 字面 |
| 123 | 分享到达后在窗口存活期切换深浅模式 | 只追加一条 |
| 124 | 失效态下点复制全部／分享全部／归档／菜单「打开文件」 | 前三者与「打开文件」均 toast「读取失败」，不报「暂无内容」，不拉起查看器 |
| 125 | 新建名含 `%` 的主题并进入 | 可正常进入工作区 |

授权失效与文件移走两种触发各做一遍 110(a)(f)；配方沿 TC-012 既有做法（覆盖安装／文件管理器移动或重命名该文件）。

## 4. 进度记录（执行时追加）

- **2026-11-26 启动**：设计初稿＋本计划写出，待评审。
- **2026-11-26 编码完成**（分支 `batch1-data-integrity`；每个提交全量 JVM 绿、主源集可编译）：

  | 任务 | 提交 | 要点 |
  |---|---|---|
  | D-01 | `65bb61e` | `qa` 构建类型；删 release 死配置。`assembleQa` 产物包名 `com.yiyue31.android.appendo.qa`、versionName `1.6.1-qa`、应用名「Appendo QA」 |
  | D-02 | `535a936` | `EntryParser`：按 key 定位区间、批量追加规划、时区每次读取、毫秒截断、隔离标记转义 |
  | D-03、D-04 | `7a1903c` | 接口加 key 版重载与批量追加；`FileBasedMarkdownFile` 临时件命名与精确清理；`SafMarkdownFile` 重写（I/O 缝、写入协议、恢复判定） |
  | D-05 | `a04b1b0` | `FileRepository` 切换先校验后提交、恢复件先消费；`StorageConfig` 取用点 |
  | D-06 | `0a2541b` | `ArchiveTransaction` 单锁；恢复改一次写入并下放 IO |
  | D-07 | `09a9baa` | 按 key 寻址接线；接口收口删时间戳版 |
  | D-08 | `ebd5353` | 主界面失效态、切换入口、读失败反馈 |
  | D-09 | `f32e9ea` | 分享判定纯函数；仅文件不写入；重建不重复追加；畸形 Intent 不崩溃 |
  | D-10 | `fd8533b` | 导航接收侧去二次解码；死 import 清零 |
  | D-11 | `fbd0c12` | 出口干净度字符级检查 |
  | D-12（源码部分） | `15b0468`、`5e41560` | 过期注释修正；删已无调用方的 `EntryParser.decideRecovery`；存储层以外的读取一律 `readAllWithStatus` |
  | 收尾 | `1e49faf` | 刷新前在主线程取好「此前是否已失效」；`--rerun-tasks` 全量重跑（测试＋两个 APK）通过 |

  JVM 用例 270 → 366（净增 96：新增 9 个测试类共 92 例，`ExportFormatTest` 增 5 例，`EntryDeletionIntegrationTest` 与 `ArchiveRestoreDeduplicationTest` 重写为直调生产路径，删 3 例死函数用例）。实施与设计的出入见设计 §7。
- **2026-11-27 文档随动**：`architecture.md`（§1~§4、§6~§12）、README、CHANGELOG（未发布段）、`test-cases.md` v1.3（11x 段 TC-110~126＋随动改写）、`debt-tracker.md` 结项登记（TD-057~089 状态、新登记 TD-090~092）、`specs.md` 两条就地注（需求 7、11——待用户确认）、设计 §7、本计划 §4/§5。
- **偏离原计划**：① 评审交接文档 `arch-review-handoff.md` **未归档**——批次二（TD-063~066）尚未立项，仍是它的输入；已加进度注，留 `active/`。② 设计 §5 的「不做」项未做（TD-088② FileProvider 收窄）。③ 新发现并顺手处理：`EntryParser.decideRecovery` 在软恢复重写后已无调用方（连同 3 个只测它自己的用例删除）。
- **未完成**：D-13 真机验收（2026-11-26、27 均无设备连接）；包级 `CLAUDE.md` 随动待用户同意。
- **2026-11-27 文档清理**（用户指示「先更新相关文档，清理过期文档和内容。最后再真机验收」）：① 包级 `CLAUDE.md` 五份按该指示重写（主包、util、data、ui、test；根 `CLAUDE.md` 未动）——上条「待用户同意」自此了结；② 归档两份计划：`docs/plans/PLANS.md` → `completed/initial-scaffold-milestones-plan.md`，`active/topic-move-handoff.md` → `completed/topic-move-handoff.md`（其待办转入 debt-tracker）；③ 历史设计文档加修订指针或注（`design.md`、`topic-move`、`workspace-completion`、`note-detail-edit`、`export-format`、`td-015`、`td-051` 七份），`background/saf-poc-spike.md` 的代码描述按现行实现更新；④ specs 需求 7、11 两条就地注按该指示转正；⑤ `debt-tracker.md` 存量条目复核表；⑥ 源码过期注释修正（`TopicMoveDialogs.kt`、`Microcopy.kt`、`MainScreen.kt`）；⑦ README 构建要求与主包 README 随动。清理中登记 TD-093（SAF 写入协议断电安全的前提未验证：只补文档，不改代码）。

## 5. 门禁台账（证据＝提交短哈希＋测试类或真机证据位置）

> 状态口径（2026-11-27）：JVM 主通道随套件全绿即「通过」；真机腿一律**未执行**。本批新增 P0 的门禁因此只走完 JVM 一半，**批次门槛尚未满足**。

| TC-ID | 任务 | 通道 | 状态 | 证据 |
|---|---|---|---|---|
| TC-110 | D-04、D-05、D-08 | JVM 主＋真机 | JVM ✅ 通过／真机 ⛔ 未执行 | `StorageAccessDecisionTest`（5）、`FileRepositoryStorageTest` 的句柄随配置走 3 例；界面腿待真机 |
| TC-111 | D-05、D-08 | JVM＋真机 | JVM ✅ 通过／真机 ⛔ 未执行 | `FileRepositorySwitchTest`（5）、`FileRepositoryStorageTest.saveFileUri_*`（3）；只读文件与重选同名文件待真机 |
| TC-112 | D-04 | JVM | ✅ 通过 | `SafMarkdownFileTest`（24，提交 `7a1903c`） |
| TC-113 | D-04、D-05 | JVM | ✅ 通过 | `SafMarkdownFileTest.releaseRecoveryFiles_*`（3）、`FileRepositoryStorageTest.clearFileUri_keepsRecoveryFiles…`／`saveFileUri_oldRecoveryFiles…` |
| TC-114 | D-03、D-04、D-06 | JVM 主＋真机增强 | JVM ✅ 通过／真机 ⛔ 未执行 | `ArchiveRestoreDeduplicationTest`（11）、`SafMarkdownFileTest.appendMissingEntries_*`（3）、`FileBasedMarkdownFileIntegrityTest.appendMissingEntries_*`（4） |
| TC-115 | D-06 | JVM | ✅ 通过 | `ArchiveTransactionTest`（10，提交 `0a2541b`） |
| TC-116 | D-09 | JVM＋真机 | JVM ✅ 通过／真机 ⛔ 未执行 | `ShareIntakeTest`（7）；仅文件的真机腿待执行 |
| TC-117 | D-02~D-04、D-07 | JVM 主＋真机增强 | JVM ✅ 通过／真机 ⛔ 未执行 | `FileBasedMarkdownFileIntegrityTest`（同时间戳与未命中 6 例）、`SafMarkdownFileTest.keyAddressing…`、`EntryParserIntegrityTest.findEntrySpan_*`（3）、`EntryDeletionIntegrationTest`（6）、`EntryKeySaverTest`（4） |
| TC-118 | D-02 | JVM | ✅ 通过 | `EntryParserIntegrityTest.timestampZone…`、`nextTimestamp_consecutiveAppendsWithinSameMillis_areUnique` |
| TC-119 | D-08 | 真机 | ⛔ 未执行 | 字面在 `Microcopy.SETUP_GUIDE_LEAD`（提交 `ebd5353`） |
| TC-120 | D-01 | 构建＋真机 | 构建 ✅／装机 ⛔ 未执行 | `assembleQa` 成功；`aapt2 dump badging` 核对包名、版本名与应用名（2026-11-26） |
| TC-121 | D-11 | JVM | ✅ 通过 | `ExportFormatTest`（11，其中字符级 5 例；提交 `fbd0c12`） |
| TC-122 | D-03 | JVM | ✅ 通过 | `FileBasedMarkdownFileIntegrityTest.tempFile_*`（2）、`atomicWrite_cleansOwnOrphan_only…`；`FileBasedMarkdownFileTest` |
| TC-123 | D-09 | 真机 | ⛔ 未执行 | 代码核对：`savedInstanceState` 非空即 `finish()`（提交 `f32e9ea`） |
| TC-124 | D-06、D-08 | 真机 | JVM 段 ✅／真机 ⛔ 未执行 | `ArchiveTransactionTest.sourceReadFailed_neverArchivesNorClears`；复制／分享／打开文件三者待真机 |
| TC-125 | D-10 | 真机 | ⛔ 未执行 | 代码核对：接收侧已去掉 `Uri.decode`（提交 `fd8533b`）；`NavDeepLink` 字节码核实只解码一次 |
| TC-126 | D-03 | JVM 主＋真机增强 | JVM ✅ 通过／真机 ⛔ 未执行 | `FileBasedMarkdownFileIntegrityTest.initHeader_cannotCreateFile_returnsFalseInsteadOfThrowing` |

**批次门槛对照**

| 门槛 | 状态 |
|---|---|
| 1. 全量 JVM 0 失败 0 错误，基线 270 之上只增不减 | ✅ 366 / 0 / 0（2026-11-27，提交 `1e49faf`，`--rerun-tasks` 从零重跑） |
| 2. 本批新增 P0：TC-110、111、112、113、115、117、121 | JVM 主通道全部通过；TC-110／111／117 的真机腿未执行——**未满足** |
| 3. 受影响面：TC-001、002、005、006、007、012、013、014、020、022、034、050、051、053、054、055、057、090、090b、093、097、099b、099c、100~105 | ⛔ 未执行（TC-034 已随 v1.6.0 退役，2026-11-27 登记，不计） |
| 4. `assembleDebug` 与 `assembleQa` 成功；qa 包装机冷启冒烟（TC-120） | 构建 ✅（2026-11-26）；装机 ⛔ 未执行 |

**真机执行须知**：装 `Appendo/build/outputs/apk/qa/Appendo-qa.apk`；文件级断言用 `run-as com.yiyue31.android.appendo.qa`（配方见 test-cases §0.2）；toast 以 logcat 的 `APPENDO_TOAST` 为事实源（TD-024）。

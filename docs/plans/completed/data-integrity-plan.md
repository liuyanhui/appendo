# 数据完整性修缮（架构评审批次一）执行计划

> **修订记录**
> | 日期 | 变更人 | 摘要 |
> |---|---|---|
> | 2026-11-26 | Yiyue + Claude | 首次创建（设计 `docs/design/data-integrity-design.md` 同批）。用户 2026-11-26「You can move ahead」＝设计、计划、编码自行推进，发布与推送前回报 |
> | 2026-11-26 | Yiyue + Claude | **评审修订后执行启动**：单路子评审 10 项全部采纳（设计修订记录同日第二条）。计划侧改动：D-03 改为「只加重载不删旧版」，删旧版并入 D-07，保证每个提交可编译；D-04 增写入协议（断电安全）；D-06 增「源读失败」；D-08 按修订后的触发点与层叠方式 |
> | 2026-11-27 | Yiyue + Claude | **编码与文档随动完成**（§4、§5 已填）：D-01~D-12 落码并提交，JVM 366 / 0 / 0；真机验收（D-13）未执行。两处偏离原计划：评审交接文档未归档（批次二仍以它为输入，留 `active/` 并加进度注）；D-12 之外顺带删了已无调用方的 `EntryParser.decideRecovery` |
> | 2026-11-27 | Yiyue + Claude | **文档清理**（用户指示「先更新相关文档，清理过期文档和内容。最后再真机验收」）：包级 `CLAUDE.md` 重写、两份过期计划归档、历史设计文档加修订指针、specs 两条就地注转正、TD-093 新登记——见 §4 同日第二条。真机验收（D-13）仍待设备 |
> | 2026-11-30 | Yiyue + Claude | **真机验收（D-13）执行完毕**（11-27、11-30 两天，RMX3560／qa 包）：批次门槛四条按主通道全部满足；真机腿执行到本机可构造的全部，例外与不可构造项如实记在 §4／§5。新登记 TD-094（「移入主题」目标列表经重建后为空）、TD-095（软恢复提示在冷启动时可能丢失）、TD-096（主题归档文案设计／实现／用例三处不一致），**均未修，待用户裁定是否并入本批次**；设备通道备忘（run-as 读不了外部目录、adb backup、系统选择器走法）记入 §4 |
> | 2026-12-01 | Yiyue + Claude | **验收缺陷修复（D-14）**：用户裁定「按照你的建议修复」后，TD-094／095／096 各一个提交（`607eb15`、`174a284`、`cc25407`），每条先写复现用例；JVM 366 → 382 / 0 / 0。**三条的真机回归未做**（修复时手机未连接），待补后回填 §4／§5 |
> | 2026-12-02 | Yiyue + Claude | **D-14 真机回归通过**：装 `8308214` 构建的 qa 包，TD-094（8 条腿）、TD-095（回滚与提示 12/12）、TD-096 全过；§4／§5 回填，三条修复自此有真机依据 |
> | 2026-12-02 | Yiyue + Claude | **归档＋文档清理**（用户指示「按你的建议执行。移除过期和无用的文档和内容」）：本计划与评审记录 `arch-review-handoff.md` 移入 `completed/`；specs 103 的「清空成功 toast 指路」配套加注作废；五份过期交接件与计划校验报告删除——见 §4 同日第二条 |
> **已归档（2026-12-02 自 `active/` 移入 `completed/`）**：D-01~D-14 全部完成——编码与文档随动（2026-11-26、27）、真机验收 D-13（11-27、11-30）、验收缺陷修复 D-14 与真机回归（12-01、12-02），JVM 382 / 0 / 0。推送、版本号与合并 main 由用户决定，不属于本计划的任务。批次二（TD-063~066「当前文档单点归属」）未立项，入口是 `docs/plans/debt-tracker.md`；判据唯一源＝`docs/test-cases.md`；设计＝`docs/design/data-integrity-design.md`。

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
| D-14 | 验收缺陷修复：TD-094（流程步恢复后补目标列表与同名对象）、TD-095（回滚提示的归属）、TD-096（主题归档二选一框两路各一句）＋文档随动＋真机回归 | TD-094、095、096 | 修复 | 是（2026-12-02 回归通过） | 否（TD-096 按既有设计落码） | 高（合并 main 前） |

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
- **偏离原计划**：① 评审交接文档 `arch-review-handoff.md` **未归档**——批次二（TD-063~066）尚未立项，仍是它的输入；已加进度注，留 `active/`（2026-12-02 已归档到 `completed/`，批次二的入口改为 `debt-tracker.md`）。② 设计 §5 的「不做」项未做（TD-088② FileProvider 收窄）。③ 新发现并顺手处理：`EntryParser.decideRecovery` 在软恢复重写后已无调用方（连同 3 个只测它自己的用例删除）。
- **未完成**：D-13 真机验收（2026-11-26、27 均无设备连接）——**已于 2026-11-27、11-30 执行，见本节末条**；包级 `CLAUDE.md` 随动待用户同意（已随下条文档清理了结）。
- **2026-11-27 文档清理**（用户指示「先更新相关文档，清理过期文档和内容。最后再真机验收」）：① 包级 `CLAUDE.md` 五份按该指示重写（主包、util、data、ui、test；根 `CLAUDE.md` 未动）——上条「待用户同意」自此了结；② 归档两份计划：`docs/plans/PLANS.md` → `completed/initial-scaffold-milestones-plan.md`，`active/topic-move-handoff.md` → `completed/topic-move-handoff.md`（其待办转入 debt-tracker；该快照 2026-12-02 删除）；③ 历史设计文档加修订指针或注（`design.md`、`topic-move`、`workspace-completion`、`note-detail-edit`、`export-format`、`td-015`、`td-051` 七份），`background/saf-poc-spike.md` 的代码描述按现行实现更新；④ specs 需求 7、11 两条就地注按该指示转正；⑤ `debt-tracker.md` 存量条目复核表；⑥ 源码过期注释修正（`TopicMoveDialogs.kt`、`Microcopy.kt`、`MainScreen.kt`）；⑦ README 构建要求与主包 README 随动。清理中登记 TD-093（SAF 写入协议断电安全的前提未验证：只补文档，不改代码）。
- **2026-11-27、11-30 真机验收（D-13）**：设备 RMX3560（Android 14，`14.0.0.932(CN01)`），全程用 qa 包；被测包＝2026-11-27 09:26 构建的 `Appendo-qa.apk`（含 `1e49faf`；其后触及源码的提交只有 `e54fbc0` 的纯注释改动，功能与 HEAD 相同）。证据在开发机 `D:/tmp/qa/out/evidence-log.md`（约 500 条，每条带时间；含脚本自身出错后的订正条），截图与备份件同目录；驱动脚本在 `D:/tmp/qa/`。结果：
  - **通过**：TC-001~009、012（冷启动腿）、014、020~022、044、050~057（055 已作废重写后的字面）、090、090b、093、093b、094、097、098、099b、099c、100~102（TC-102 的确认步两宿主都过；目标选择步经重建后对话框与流程步都在，但目标列表是空的——TD-094）、104（主界面与工作区的进程死亡腿）、105、110（界面腿①~⑤＋对话框「重选文件」「回退默认」两个出口）、111（③④⑤）、114（正常路径）、116（④⑤⑥）、117（双宿主，逐字节比对）、119、120（含日常包数据前后比对）、123、124、125。
  - **部分通过**：TC-013（真机增强腿）——回滚 18/18 次把主文件恢复到写前字节（含主文件被截成 0 字节的情形）；「已从备份恢复」提示 18 次只出现 4 次 → TD-095。
  - **本机不可构造，未执行**：TC-103（输入框是模态框，叠不出「输入框＋删除确认框」）；TC-104 的「不保留活动」腿（`always_finish_activities` 被 ROM 拒改，Activity 重建由 TC-100~102 覆盖）；TC-111①（共享存储经 FUSE 忽略 `chmod`，造不出只读文档；本机没有只读的文档提供器）；TC-116⑦（畸形 Intent 只能靠 JVM）；TC-110 的「撤销授权」触发（同包 `adb install -r` 后授权仍在）；TC-126 的真机增强腿。
  - **新发现**（登记在 `debt-tracker.md` 文末）：TD-094、TD-095、TD-096——当时均未修，2026-12-01 已修，见下条。
  - **复现的既有观察项**（不新增登记）：编辑文件末条会裁掉它的尾部空行与分隔线、删除靠后的条目会留双 `---` 尾——v1.6.1 的 F1 观察项／TD-002，写侧算法与 main 逐字节相同，解析不受影响。
  - **设备通道备忘**（下次真机验收直接用）：
    - `run-as` 读不了外部私有目录（`Android/data/<pkg>/files`：Permission denied），test-cases §0.2 与 architecture §12 原先的读法在这台 ROM 上不可用（两处已加注）；默认文件、主题文档、归档件的字节级证据改走 `adb backup -noapk -f <文件> <qa 包名>`（qa 包 debuggable；系统确认框自动点「备份我的数据」；约 20 秒；备份后应用进程被杀）。`run-as` 对内部目录（`files/`、`shared_prefs/`）仍可读写。`pm clear` 被 ROM 拒，清数据只能卸载重装。
    - 自定义目录测试文件用 `adb push` 放到 `/sdcard/Download/appendo-qa/`；系统选择器里**不能走「下载」根**（只列下载表里的文件，推上去的文件进去是「无任何文件」），要走抽屉里的内部存储根，再用选择器搜索目录名直达。「最近」根里会列出用户自己的近期文档（含日常包的数据文件），不要在那里点选。
    - 文件移走＝进入失效态，移回＝恢复访问；失效对话框里才有「回退默认」，菜单里没有。
    - 写入窗口内中断的配方：同 uid 的看门狗（`run-as <qa 包> sh -c '…'`）在应用数据目录轮询 `.pending`，一有内容就 `kill -9`；大文件（约 6MB）能把窗口拉长到十几毫秒。这台 ROM **不会**在前台进程被杀后自动重拉应用。
    - 进程死亡用 `run-as <qa 包> kill -9 <pid>` 可行（此前记录的「被 ROM 拒」指的是 `am kill`）；杀之前先按 HOME——系统只在 Activity 停下时保存状态，前台直接杀掉后重拉没有已保存状态。
    - 拉起应用用 `am start -W`，不要用 `monkey`；toast 证据仍以 logcat 的 `APPENDO_TOAST` 为准，主缓冲区轮转很快，读取标记要打在动作之前；`content read --uri` 读出的字节流不是文件原文，核对文件用 `cat`／`sha256sum`。

- **2026-12-01 验收缺陷修复（D-14）**：用户裁定「按照你的建议修复」。三条各一个提交，每条先写能复现的用例、再改代码：

  | 缺陷 | 提交 | 落地 | 用例 |
  |---|---|---|---|
  | TD-094 | `607eb15` | `MoveFlowRestore`（纯函数）＋`MoveFlowRestoreEffect`（两宿主在对话框栈之前调用）：流程步恢复时重载目标列表、按命名草稿重推导同名对象；`SameNameDialog` 只在同名对象非空时弹，重推导不出则回命名步 | `MoveRestoreDecisionTest` +8（374 / 0 / 0，在该提交的树上全量重跑） |
  | TD-095 | `174a284` | 回滚完成时于进程内记一笔；列表刷新经 `ReadResult.takeRecoveryNotice()` 取提示，取到即清 | `SafMarkdownFileTest` +5（379 / 0 / 0） |
  | TD-096 | `cc25407` | 主题侧归档二选一框两路各一句说明（工作区补全设计 §5.2／§7 字面），`topicArchiveBody` 定哪句配哪个按钮；删死常量 `TOAST_TOPIC_CLEAR_GUIDE` | `ArchiveOutcomeMappingTest` +3（382 / 0 / 0） |

  `assembleDebug`／`assembleQa` 2026-12-01 在 `cc25407` 上重跑成功。
  - **真机回归未做**——修复时手机未连接（2026-12-02 已补，见下条）。当时待补的腿：TC-102 的目标选择步与同名指路步（两宿主 × uiMode 重建与进程死亡重拉）、TC-013 的提示（摆状态重拉、写入窗口内杀进程各若干次，期望每次都提示）、TC-097 主题侧归档框的布局。
  - **TD-096 取「按设计恢复两条正文」**：specs 102(g)／103 明文要求正文写明清空，另一个选项（在设计文档追加注、认可共用的中性正文）等于改需求。
  - **遗留**：specs 103 的「清空成功 toast 指路」配套从未实现，补或作废待用户裁定（`debt-tracker.md` 文末）——2026-12-02 用户裁定作废，specs 103 已加就地注。
  - **评审**（2026-12-01 18:12–18:18，单路子评审——代码评审角色；它所在的环境没有 shell，读的是四个提交触及的现行文件而不是 diff；其余视角由主会话对照代码自查）：三个问题（TD-094 恢复路径有无卡死／过期写回／正常流程行为变化，TD-095 有无仍会丢报或重报的路径与 `notice_*` 的顺序无关性，TD-096 的残留引用／主界面框回归／字面与文档一致性）均无必修项。一条低危观察：一个主题都没有时正常打开目标选择框会二次读盘（`MoveFlowRestoreEffect` 按空列表判定「列表不在」，读回的仍为空、不写回）——无界面影响，不改代码，已在 KDoc 记为已知取舍。

- **2026-12-02 真机回归（D-14）**：手机连上后执行（RMX3560／Android 14，全程 qa 包）。装 `8308214` 构建的 `Appendo-qa.apk`（`adb install -r`，装机字节与本地 APK 的 sha256 相同；默认文件模式与 10 条测试数据保持）。结果三条全过：

  | 缺陷 | 腿 | 结果 |
  |---|---|---|
  | TD-094 | TC-102 目标选择步、同名指路步：两宿主 × uiMode 重建／进程死亡重拉 | ✅ 8/8。恢复后目标列表补齐（工作区仍排除当前主题）；指路框主题名完整——草稿用大小写不同的名字（`qa%topic2`、`QA%TOPIC2`），重推导出的都是已有的 `QA%Topic2`；重建后第一眼（不等稳定）列表已就位 |
  | TD-096 | TC-097 确认框 | ✅ 工作区框自上而下＝归档／将备份并清空主题「X」的 N 条。／归档并清空／将备份主题「X」的 N 条（条目保留）。／只归档，保留列表／取消；点「只归档」toast「已备份主题「X」」、条目不变；主界面框不变 |
  | TD-095 | TC-013 提示腿 | ✅ 写入窗口内杀进程 3 次（落点：新内容已整份写入／主文件被截成 0 字节／还没动），每次回滚并提示；摆出「主文件截成一半＋标记在＋备份在」冷启动 6 次，每次回滚并提示；分享接收走写路径完成回滚 3 次——回执「Appendo已收到」时不出恢复提示、进主界面时出。合计回滚 12/12、提示 12/12（修复前提示 4/18） |

  - 过程注：用户当场在用手机（08:59 微信、09:15 短信在前台），脚本随即中止、没有读它们的界面；此后脚本等连续 60 秒无触摸才接管屏幕，`drv.dump()` 改为前台不是 qa 包就不读界面树。两次「❌」是脚本期望串抄错（主界面归档框的「已收集的」、分享回执字面），按源码码点核对后改正复跑通过，证据日志有订正条。
  - 收尾：qa 包回到默认文件模式，测试目录与界面树临时文件已删，夜间模式 `custom_schedule`；日常包回归前后内部文件 5 项逐项相同、数据文件大小／哈希／修改时间不变。qa 包里新增的测试数据：空主题 `QA%Topic2`、`QA%Topic` 的一份额外归档。

- **2026-12-02 文档清理**（用户指示「按你的建议执行。移除过期和无用的文档和内容」）：① specs 103 的「清空成功 toast 指路」配套加注作废（修订记录同步）；② 归档——本计划与评审记录 `arch-review-handoff.md`（删去已执行完毕的待办与失效的文件指引，保留发现、收敛表与裁定）移入 `completed/`；③ 删除五份过期件（git 有档）：`completed/topic-move-handoff.md`（2026-11-24 的会话快照，续接入口早已被取代、仍有效的两项已转录到 `debt-tracker.md`）、`completed/v1.3.x-microcopy-handoff.md`（批次 2026-11-11 豁免结案）、`completed/note-detail-edit-progress.md`（v1.0.1 的进度报告，功能 2026-06-03 已发布）、`completed/v1.2.1-techdebt-batch-report.md` 与 `completed/v1.2.2-review-fix-batch-report.md`（计划校验报告，任务清单 YAML 保留）；④ 过期状态订正：`background/saf-poc-spike.md` 的「本环境无设备」、`completed/note-detail-edit-plan.md` 与 `completed/reminder-plan.md` 补归档注、test-cases §9 两条已修复缺口压缩、`debt-tracker.md` 文末的遗留项回填；⑤ 被移动／删除文件的路径引用全部改指向现行位置。

## 5. 门禁台账（证据＝提交短哈希＋测试类或真机证据位置）

> 状态口径（2026-11-30）：JVM 主通道随套件全绿即「通过」；真机腿以 2026-11-27、11-30 两天的执行为准，「不可构造」如实标注、不计未执行。真机证据位置＝开发机 `D:/tmp/qa/out/evidence-log.md`（下表只写结论）。

| TC-ID | 任务 | 通道 | 状态 | 证据 |
|---|---|---|---|---|
| TC-110 | D-04、D-05、D-08 | JVM 主＋真机 | JVM ✅／真机 ✅（11-30） | `StorageAccessDecisionTest`（5）、`FileRepositoryStorageTest` 的句柄随配置走 3 例；真机界面腿①~⑤ 全过（移走文件触发），失效对话框的「重选文件」「回退默认」两个出口各过一遍；「撤销授权」触发本机造不出（见 §4） |
| TC-111 | D-05、D-08 | JVM＋真机 | JVM ✅／真机 ③④⑤ ✅、① 不可构造 | `FileRepositorySwitchTest`（5）、`FileRepositoryStorageTest.saveFileUri_*`（3）；真机 ③ 切换成功且文件字节不变、④ 重选同一文件逐字节不变、⑤ 回退默认后选回原文件；① 只读文档本机造不出（见 §4），由 JVM 覆盖 |
| TC-112 | D-04 | JVM | ✅ 通过 | `SafMarkdownFileTest`（24，提交 `7a1903c`） |
| TC-113 | D-04、D-05 | JVM | ✅ 通过 | `SafMarkdownFileTest.releaseRecoveryFiles_*`（3）、`FileRepositoryStorageTest.clearFileUri_keepsRecoveryFiles…`／`saveFileUri_oldRecoveryFiles…` |
| TC-114 | D-03、D-04、D-06 | JVM 主＋真机增强 | JVM ✅／真机 ✅（11-27，正常路径） | `ArchiveRestoreDeduplicationTest`（11）、`SafMarkdownFileTest.appendMissingEntries_*`（3）、`FileBasedMarkdownFileIntegrityTest.appendMissingEntries_*`（4）；真机：归档 5 条、已在当前文档 4 条 → toast「已追加 1 条（跳过 4 条已存在）」 |
| TC-115 | D-06 | JVM | ✅ 通过 | `ArchiveTransactionTest`（10，提交 `0a2541b`） |
| TC-116 | D-09 | JVM＋真机 | JVM ✅／真机 ④⑤⑥ ✅、⑦ 未执行 | `ShareIntakeTest`（7）；真机：仅文件 →「不支持接收文件，未追加」、文本＋文件以文本为准、非 SEND 动作不追加；⑦ 畸形 Intent 只能经 JVM 构造 |
| TC-117 | D-02~D-04、D-07 | JVM 主＋真机增强 | JVM ✅／真机 ✅（11-27） | `FileBasedMarkdownFileIntegrityTest`（同时间戳与未命中 6 例）、`SafMarkdownFileTest.keyAddressing…`、`EntryParserIntegrityTest.findEntrySpan_*`（3）、`EntryDeletionIntegrationTest`（6）、`EntryKeySaverTest`（4）；真机：主界面与工作区各做一遍，所点那条生效、另一条与其余条目逐字节不变；完全相同的重复条目一并删除（11-30 在自定义目录文件上补做） |
| TC-118 | D-02 | JVM | ✅ 通过 | `EntryParserIntegrityTest.timestampZone…`、`nextTimestamp_consecutiveAppendsWithinSameMillis_areUnique` |
| TC-119 | D-08 | 真机 | ✅ 通过（11-27） | 首句字面在 `Microcopy.SETUP_GUIDE_LEAD`（提交 `ebd5353`）；真机首启引导逐字一致 |
| TC-120 | D-01 | 构建＋真机 | 构建 ✅／装机 ✅（11-27）／日常包不变 ✅（11-30） | `assembleQa` 成功；`aapt2 dump badging` 核对包名、版本名与应用名（2026-11-26）；真机：`install -r` Success、两包并存、桌面「Appendo QA」、versionName `1.6.1-qa`；验收前后日常包内部文件与数据文件的大小、sha256、修改时间均不变 |
| TC-121 | D-11 | JVM | ✅ 通过 | `ExportFormatTest`（11，其中字符级 5 例；提交 `fbd0c12`） |
| TC-122 | D-03 | JVM | ✅ 通过 | `FileBasedMarkdownFileIntegrityTest.tempFile_*`（2）、`atomicWrite_cleansOwnOrphan_only…`；`FileBasedMarkdownFileTest` |
| TC-123 | D-09 | 真机 | ✅ 通过（11-30） | 代码核对：`savedInstanceState` 非空即 `finish()`（提交 `f32e9ea`）；真机：分享后 0.05 秒切系统深色，events 日志确认接收 Activity 被重建，回执 toast 1 次，只追加 1 条 |
| TC-124 | D-06、D-08 | JVM＋真机 | JVM 段 ✅／真机 ✅（11-30） | `ArchiveTransactionTest.sourceReadFailed_neverArchivesNorClears`；真机：失效态下复制全部／分享全部／归档／菜单「打开文件」四者均 toast「读取失败」，没开归档框、没拉起别的界面 |
| TC-125 | D-10 | 真机 | ✅ 通过（11-27） | 代码核对：接收侧已去掉 `Uri.decode`（提交 `fd8533b`）；真机：名含 `%` 的主题可进工作区、名含 `%` 的归档可打开 |
| TC-126 | D-03 | JVM 主＋真机增强 | JVM ✅／真机未执行（增强） | `FileBasedMarkdownFileIntegrityTest.initHeader_cannotCreateFile_returnsFalseInsteadOfThrowing`；真机腿需要不可写或已满的外部存储，本机造不出 |
| TC-013（提示腿） | D-14、TD-095 | JVM 主＋真机增强 | JVM ✅／真机 ✅（12-02） | `SafMarkdownFileTest.notice_*`（5，提交 `174a284`）：本次读完成回滚提示一次；回滚由另一次读完成时下一次刷新仍提示；写路径上的回滚同样提示；无回滚不提示；拒绝回滚／回写失败不记提示。真机：2026-11-30 实测 18 次只提示 4 次；2026-12-02 复验 ✅——写入窗口内杀进程 3 次（新内容已整份写入／主文件被截成 0 字节／还没动）、摆状态冷启动 6 次（主文件截成一半＋标记在＋备份在）、分享接收写路径 3 次，回滚 12/12、提示 12/12 |
| TC-097（确认框字面） | D-14、TD-096 | JVM＋真机 | JVM ✅／真机 ✅（12-02） | `ArchiveOutcomeMappingTest.topicArchiveBody_*`、`topicArchiveSuccessToasts_*`（3，提交 `cc25407`）：两路各一句说明，哪句配哪个按钮只由 `topicArchiveBody` 定。真机 ✅ 2026-12-02：工作区框自上而下＝归档／将备份并清空主题「X」的 3 条。／归档并清空／将备份主题「X」的 3 条（条目保留）。／只归档，保留列表／取消；点「只归档」toast「已备份主题「X」」、条目不变；主界面框不变 |
| TC-102（目标选择步、同名指路步） | D-14、TD-094 | JVM 主＋真机 | JVM ✅／真机 ✅（12-02） | `MoveRestoreDecisionTest`（+8，提交 `607eb15`）：恢复到目标选择步要主题列表；恢复到同名指路步按草稿重推导同名对象（去首尾空白＋忽略大小写，与创建时的同名检测同口径）；重推导不出回命名步；宿主已持有同名对象时不换实例。真机 ✅ 2026-12-02：两宿主 × 两步 × uiMode 重建／进程死亡重拉共 8 条腿全过；同名草稿用大小写不同的名字，恢复后显示的都是已有主题 |

**批次门槛对照**

| 门槛 | 状态 |
|---|---|
| 1. 全量 JVM 0 失败 0 错误，基线 270 之上只增不减 | ✅ 366 / 0 / 0（2026-11-27，提交 `1e49faf`，`--rerun-tasks` 从零重跑） |
| 2. 本批新增 P0：TC-110、111、112、113、115、117、121 | ✅ 满足（2026-11-30）：主通道全部通过；真机腿 TC-110、117 全过，TC-111 的 ③④⑤ 过、① 本机不可构造 |
| 3. 受影响面：TC-001、002、005、006、007、012、013、014、020、022、034、050、051、053、054、055、057、090、090b、093、097、099b、099c、100~105 | ✅ 满足（2026-11-30）：主通道全部通过，真机腿除 TC-103、TC-111① 之外全部执行；TC-013 的真机增强腿回滚通过、提示有缺陷（TD-095——2026-12-01 已修，2026-12-02 复验提示 12/12）；TC-034 已随 v1.6.0 退役，不计 |
| 4. `assembleDebug` 与 `assembleQa` 成功；qa 包装机冷启冒烟（TC-120） | ✅ 满足：构建（2026-11-26）；装机冷启冒烟（2026-11-27） |

**门槛之外的待裁定项**（不挡门槛，但合并 main 前应给结论）：TD-094、TD-095、TD-096 已于 2026-12-01 修复（D-14），2026-12-02 真机回归通过；specs 103「清空成功 toast 指路」的配套已于 2026-12-02 裁定作废（specs 103 就地注）；仍待用户裁定的只剩此前那两条真实笔记是否回写（见 `debt-tracker.md`「自 `topic-move-handoff.md` 转入的待办」）。

**真机执行须知**：装 `Appendo/build/outputs/apk/qa/Appendo-qa.apk`；设备通道见 §4 的「设备通道备忘」（RMX3560 上 `run-as` 读不了外部私有目录，字节级证据走 `adb backup`；一般配方见 test-cases §0.2）；toast 以 logcat 的 `APPENDO_TOAST` 为事实源（TD-024）。

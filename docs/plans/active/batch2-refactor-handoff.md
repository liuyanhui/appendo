# 交接：测试子项目收尾与架构评审批次二（支持换机＋冷启动）

| 项 | 值 |
|---|---|
| 更新日期 | 2026-12-08 |
| 主线基线 | `main` @ `befbbea`（v1.6.2 代码在 `18d82e2`，tag `v1.6.2`，versionCode 15；批次二计划在其上）——2026-12-07 起 `qa/` 测试子项目、架构地图、批次二设计 v0.2 与裁定落地已全部快进合入 `main` 并推送远端 |
| 当前工作分支 | `batch2-refactor` @ `57f695e`（已推送远端；S1~S9 十二笔提交＋文档同步，台账见计划 §4） |
| JVM 测试基线 | **433 用例 / 0 失败 / 0 跳过**（37 个测试类，`--rerun`） |
| 批次二性质 | **纯重构（行为等价）**——不改 `docs/specs.md`，不引入新功能，与现状的 6 条细微差异见设计文档 §11（Δ2 经用户裁定接受为顺带修复） |
| 当前所处门禁 | **SDLC 阶段 5 测试——S10 真机受影响面回归进行中**（S1~S9 已完成于 2026-12-07；38 例门禁清单见计划 §3，逐组进度见本文 §1） |

> **给冷启动新会话**：本文自包含，不依赖旧机器的本地临时目录或私人记忆文件。换机 clone 仓库并切到 `batch2-refactor` 分支后，按 §6 剧本即可无损接续。S10 的真机脚本与证据日志只在本机 `qa/out/`（不入库；换机后已完成项以计划 §3 回填为准、脚本按 §1 用例清单重写）。批次二收尾归档时按本仓库清理口径删除本交接件。

---

## 1. 当前进度快照（2026-12-08）

**S1~S9 编码与文档同步已全部完成（2026-12-07）**：提交链 `c1aaa8c`(S1)→`bb883f5`(S2)→`09da6e9`(S3)→`d961b1c`(S4)→`9e0c72a`(S5)→`9c2e219`(S6)→`5dd081b`(S7)→`865aeb5`(S8)→`a2cbbfc`(S8 补遗)→`95cf903`(S9)→`de9dc9b`(设计勘误)→`57f695e`(五份包级 CLAUDE.md，经用户裁定)；JVM 382→**433 用例 / 0 失败 / 0 跳过（37 类）**；每步台账见计划 §4；验收口径两条机检已过（生产面 `setFileLastModified` 只剩注入点、测试面 `setWritable` 清零）。

**S10 真机受影响面回归进行中（2026-12-08 起；设备 RMX3560，序列号 `DEPRVOW8FYBIY59X`，只碰 qa 包）**：

- 装机与环境：保活脚本在跑（`D:\tmp\appendo-keepawake.ps1`，落笔时 PID 26468，新会话先查进程再续用）；`assembleQa` 产物已装（`1.6.2-qa/15`）；**本次 adb install 未触发 realme 安装防护**（如实记录；后续重装可能触发，触发则锁屏密码只能用户本人输）。
- 已证（证据＝`qa/out/evidence-log.md`，不入库）：TC-001 冷启冒烟 ✅（MainActivity 前台）；TC-119 首启引导文案＝specs 111 屏上核对 ✅。
- **A 组**＝`qa/out/b2_a.py`（调试期放 `qa/out/`，不入库；跑绿后按批次一惯例收进 `qa/suites/batch2-refactor/`＋索引 README 入库，收编提交前请用户确认）。覆盖 TC-002/005/007/051/052/054/055/053/116④⑤⑥/123/056/015＋TC-080 旁证。脚本经 5 轮脚本侧修正：①首启引导宽容处理；②`ev.input_type_fresh` **不开框**——正确模式＝`ns = tap('手动输入'); guard_ui(ns, '手动输入内容'); type_into(...)`（`qa/lib/ev.py` 帮手语义如此）；③补 `type_into`／`hide_ime`／`field` 导入（`lint.py` 门禁在真机前拦下）；⑤TC-005 编辑后缀 ASCII 化＋TC-015 外部编辑行翻底核对（`drv` `input text` 只支持 ASCII——批次一同限；外部编辑行时间戳最旧按降序排列表最底，首屏看不到）；④**前台漂移自愈 `back()`**（`ensure_app` 内置等用户空闲再拉回的护栏，不抢前台）＋mtime 键值显示改 regex 提取＋**脚本内置复位**（shell 通道 `rm` 数据文件后冷启 initHeader 重建，每次从「已收集 0 条」起步——无须卸载重装 qa 包，彻底可重跑）。**A 组结论（2026-12-08 10:42 首轮全程，脚本 v3）**：**16 腿中 12 腿全绿**——TC-119 旁证、TC-002、TC-051、**TC-056（S7 真机腿硬证据：刷新键 file_last_modified 1796697794918 → 1796697808046，由句柄 onWritten 自动触碰、全程无手工补调）**、TC-052（toast「Appendo已收到（已有相同内容 1 条）」）、TC-054 三种全拒、TC-055＝TC-116④（仅文件分享不接收，数据与配置都不动）、TC-116⑤（文本＋文件以文本为准）、TC-116⑥（非 SEND 动作不追加）、TC-053 两腿（恰 10000 过；10001 拒、不截断不落盘）——证据在 `qa/out/evidence-log.md` 2026-12-08 10:42–10:45 段。中止于 TC-005＝**脚本侧 bug**（编辑后缀用了中文字「改」，撞 `drv` `input text` 的 ASCII-only 限制；非产品缺陷——编辑对话框本身开着、条目寻址正常，fail 截图 out/fail-104515.png 在档）。TC-005/007/123/015 四腿未及跑。**脚本已修至 v5（ASCII 后缀＋翻底核对）待重跑**：脚本自带复位（每次从「已收集 0 条」起步），**新会话第一步＝`python -u -I qa/out/b2_a.py` 重跑全程**（约 3 分钟，12 腿判据不变），随后进 M 组。
- 待写待跑：**M 组**（归档/恢复：TC-020/021/022/014/097/099b/099c）、**T/W 组**（主题与工作区：TC-050/044/045/047/048/090/093/094/102/105）、**S 组**（SAF：TC-012/013/110/111/124/126/057）。优先翻 `qa/suites/batch1-data-integrity/` 索引按 TC-ID 找既有脚本适配复用；新写脚本先过 `python -I qa/lib/lint.py`。两处特别标注：TC-047 按 S9 落地后的新步骤（Δ2＝移出重试成功后主列表也刷新）；TC-013 旧名兼容腿至少走一遍「旧版本留下恢复件→升级→首次读回滚并提示」（legacy 前缀＝`uri.hashCode()` 旧命名，脚本内按 Java String.hashCode 复算即可）。
- S10 期间问题处理口径：数据安全类失败＝阻断，停下回报用户（不私自改码）；脚本/驾驶毛病修脚本；疑似产品缺陷按「同链顺手修（标 Δ）／登记债务」二分并征求用户裁定。
- 真机通道事实（本批实测）：adb 全路径 `D:/liuyh/code/Android/Sdk/platform-tools/adb.exe`；MSYS/Git Bash 会改写 `/sdcard` 等设备路径——设备操作一律经 `qa/lib/drv.py`；`pm clear` 被 ROM 拒（SecurityException）；**`run-as` 读外部私有目录（EXT=`/storage/emulated/0/Android/data/<pkg>/files`）报 Permission denied（2026-12-08 实测）**——`drv.py` 的 `rd/put/read_md/tree_hash` 的 EXT 路径在本机不可用（内部 `files/`、`shared_prefs/` 可用，`runas('cat shared_prefs/appendo.xml')` 即核 S7 刷新键的通道）；**adb shell 直达 EXT 可用**（ls/cat/rm/printf 实测都过）——TC-015 外部编辑腿与脚本复位都走 shell 通道；连续分享（第 6 次 `am start` 起）realme 清主任务→前台落桌面（系统性行为，脚本用 `back()` 自愈）。

---

## 2. 用户裁定记录（2026-12-07，已落盘，勿重议）

以下裁定全部按建议执行，冷启动会话无须再问（勿重议）：

| # | 裁定 | 落地位置 |
|---|---|---|
| A | 设计 v0.2 **定稿**；§13 Q1~Q6 全按建议——Q1 接受 Δ2 顺带修复并给 TC-047 补一步＋一句判据；Q2 `FileBasedDocumentIo` 按 9 原语切（顺带闭 TD-020 ④）；Q3 TD-090 旧名恢复件按 URI 两阶段惰性消费；Q4 删两参 `openCurrentDocument` 重载＋`MarkdownFileFactory` 收窄 `internal`；Q5 `executeMove` 做成 `ui/MoveFlow.kt` 顶层函数（返 `Job?`）；Q6 新增 `WriteNotifyTest`／`BaseMarkdownFileTest`／`MoveExecutionTest`／`ReloadReconcileTest` 并挂 TC-ID | `docs/design/batch2-refactor-design.md` 修订记录（2026-12-07 行） |
| B1 | `CLAUDE.md` 三处改动（根 `CLAUDE.md` 路径随动、测试目录 `CLAUDE.md` 路径随动、新建 `qa/CLAUDE.md`）**确认保留** | 已随 `a713b75` 入库 |
| B2 | `qa-and-batch2-design` 分支提交**合入 `main`**（含 2026-12-07 裁定落地提交），`main` 快进并推送 | 本仓库 git 历史 |
| B3 | 用例目录口径：①总数以 `tc_index.py check` 实数为准（当前 103 条表行）；②TC-051 标 **P0**；③`qa/README.md` 7 条红线认可 | `qa/test-cases.md` 修订记录 v1.3.8 |
| E | 五份包级 `CLAUDE.md` 按已发布清单更新（用户原话「CLAUDE.md 按清单改」，2026-12-07）：主包／data／ui／util／test 五个目录说明 | 提交 `57f695e` |

TC-047 的步骤与判据补充（A/Q1 已确认）已随 S9 落进 `qa/test-cases.md`（v1.4.0 批次二同步修订）。

---

## 3. 换机＋冷启动环境清单

### 3.1 仓库外资产：哪些必须带走、哪些无需搬运

- **必须离线随人带走（绝不入 git）——`~/.android/debug.keystore`**：
  - 手机上现存日常正式包 `com.yiyue31.android.appendo`（1.6.2/15）是以旧机的 `~/.android/debug.keystore` 签名的（本项目以 `debug` 构建发布）。
  - 批次二验收只装 `qa` 包（2026-12-08 已装 1.6.2-qa/15），新机新生成的 `debug.keystore` 不影响跑验收；**但后续要覆盖升级手机上的日常正式包时，签名不一致会报 `INSTALL_FAILED_UPDATE_INCOMPATIBLE`**，且绝不能卸载日常包（会清空私有目录的主题、归档件与 SAF 授权）。换机时务必将旧机 `~/.android/debug.keystore` 拷贝到新机同路径。
- **无需搬运**：
  - `qa/out/` 已在 `.gitignore` 中，新机 clone 后为空（批次一 177 份历史截图、`.ab` 备份与证据日志留在旧机；**批次二 S10 的调试脚本与证据日志同样只在本机 `qa/out/`**——换机后已完成项以计划 §3 回填为准、脚本按 §1 用例清单重写；脚本会自动建 `qa/out/`）。
  - 旧机上的 v1.6.2 升级前正式包只读备份留旧盘，与批次二无关。
  - 旧机上的临时脚本与防待机脚本均不在仓库内，不需要。

### 3.2 工具链硬版本要求与新机起步自检

**工具链硬要求**（对照 `Appendo/build.gradle.kts` 与 `gradle/wrapper/gradle-wrapper.properties`）：

| 组件 | 要求 | 说明 |
|---|---|---|
| JDK | **17+** | `sourceCompatibility` / `jvmTarget = 17`；Gradle 9.3.1 运行亦要求 JDK ≥ 17 |
| Gradle | Wrapper 固定 **9.3.1** | `gradle-wrapper.properties` 走华为云镜像 `repo.huaweicloud.com`，新机首次跑需通网下载 wrapper 与依赖缓存 |
| Android SDK | `platforms;android-34`、`build-tools;34.0.0`、`platform-tools`（adb） | 需与 `compileSdk = 34`、`buildToolsVersion = "34.0.0"` 匹配；在仓库根建 `local.properties` 写 `sdk.dir=<SDK 路径>`（或设环境变量 `ADB`） |
| Python | **3.10+**（仅标准库） | **零第三方 `pip` 依赖**，无需建 venv 或 `pip install` |

**按顺序跑一遍确认环境就绪**：

```bash
# 1. 拉取并切到当前工作分支
git fetch origin
git checkout batch2-refactor
git log -12 --oneline

# 2. 验证 JVM 单测基线（须先看 BUILD SUCCESSFUL，再核对 433 用例全绿）
./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1

# 3. 验证测试子项目门禁与驾驭库（免真机）
python -I qa/tools/tc_index.py check
python -I qa/lib/selftest.py
bash -n qa/lib/seed-topics.sh qa/lib/waitidle.sh
```

> **平台与工具注意事项**：
> - Windows 下请用 Git Bash，Python 命令统一加 `-I`（真机脚本加 `-u -I`）；**`python -I` 会忽略 `PYTHONIOENCODING`**，重定向/管道输出中文时脚本内须调 `sys.stdout.reconfigure(encoding='utf-8')`；Bash heredoc 里不要写反斜杠。
> - `.gitattributes` 已固定 `qa/**/*.sh` 为 LF，如旧缓存导致 CRLF 请 `git checkout -- qa/lib/*.sh`。
> - 若新机是启用现代待机的 Windows 笔记本，跑长构建或并发多角色评审前请保持系统唤醒，避免待机冻结后台任务。
> - 历史上 Robolectric 不可用（无 `src/androidTest`），测试策略沿用纯 JVM＋I/O 缝＋`qa` 包真机验证。

### 3.3 真机设备状态、通道事实与验收红线（全文见 `qa/README.md`）

- 现有测试机（realme RMX3560，序列号 `DEPRVOW8FYBIY59X`）上日常包为正式版 **1.6.2/15**（自定义目录模式，存有用户真实笔记——只读红线）；**qa 包已于 2026-12-08 装好**（`1.6.2-qa/15`，应用名「Appendo QA」，包名 `com.yiyue31.android.appendo.qa`）——本次 adb install 未触发 realme 安装防护（如实记录；批次一为手机端手动安装曾触发，后续重装仍可能触发，触发则锁屏密码只能用户本人输）。
- 本批实测通道事实：adb 全路径 `D:/liuyh/code/Android/Sdk/platform-tools/adb.exe`；MSYS/Git Bash 会改写 `/sdcard` 等设备路径——设备操作一律经 `qa/lib/drv.py`；`pm clear` 被 ROM 拒（SecurityException）；**`run-as` 读外部私有目录（EXT=`/storage/emulated/0/Android/data/<pkg>/files`）报 Permission denied（2026-12-08 实测）**——`drv.py` 的 `rd/put/read_md/tree_hash` 的 EXT 路径在本机不可用（内部 `files/`、`shared_prefs/` 可用，`runas('cat shared_prefs/appendo.xml')` 即核 S7 刷新键的通道）；**adb shell 直达 EXT 可用**（ls/cat/rm/printf 实测都过）——TC-015 外部编辑腿与脚本复位都走 shell 通道；连续分享（第 6 次 `am start` 起）realme 清主任务→前台落桌面（系统性行为，脚本用 `back()` 自愈）。；证据日志＝`qa/out/evidence-log.md`、截图落 `qa/out/`（均不入库）。
- **新机首次连手机**：新电脑的 ADB RSA 密钥是全新的，插上手机会弹「允许 USB 调试」授权框，需用户点击允许并用 `adb devices` 确认状态为 `device`（非 `unauthorized`）。
- **RMX3560 通道实操事实**（详载 `docs/plans/completed/data-integrity-plan.md` §4 与 `qa/README.md`）：
  - 首次安装 `./gradlew :Appendo:assembleQa` 产物（包名 `com.yiyue31.android.appendo.qa`，应用名「Appendo QA」）会触发 realme「安装增强防护」，**锁屏密码只能由用户本人输入**；
  - RMX3560 上 `run-as` 读不到外部私有目录，字节级核对须经 `qa/lib/abk.py` 走 `adb backup`；
  - SystemUI 浮层挡住前台时用状态栏收起（collapse）或 `HOME` 清场。
- **核心红线（不可违反）**：
  1. 验收只碰 `qa` 包，绝不写入/清空/覆盖安装/卸载日常包；
  2. 日常包只许只读核对，其文件名、路径、内容**绝不打印、绝不入库**；
  3. 不对系统页面（锁屏、安装防护密码页等）截图；
  4. 用户在用手机时不抢前台；
  5. `qa/out/` 绝不入库；
  6. 与界面比对的字面一律从源码取；
  7. 验收脚本必须可重跑。

---

## 4. 批次二范围与已裁定红线（勿重议）

详细技术方案全部以 `docs/design/batch2-refactor-design.md` v0.2 为准，此处只保留换机冷启动时**必须守住、不要再翻案**的边界：

1. **纳入范围**（已于 2026-12-03 获用户同意）：TD-063 余项＋TD-064（单点取用注入 `onWritten`，拆除 4 个入口共 9 处手工 `setFileLastModified`）；TD-065 仅②③（`executeMove` 与重载后对账收口到 `MoveFlow.kt`，附修 `MultiSelectTopBar.onMoveIn`）；TD-066 余项（`BaseMarkdownFile` 模板基类＋`FileBasedDocumentIo` 缝＋接口清理＋中性契约＋分享回退合流＋去未用 `context`）；随批低优债 TD-084（8 处 `setWritable(false)` 跨平台化，顺带闭 TD-020 ④）与 TD-090（SAF 恢复件 SHA-256 前 16 位＋旧名两阶段兼容）。
2. **明确不做**（范围冻结，防蔓延）：TD-065 ①（状态收类合并 Saver，会重开 TD-051）、ViewModel 引入（未触发三条升级条件：第三同权宿主／不可反推的长操作／跨屏共享状态）、TD-008、TD-082/083/086/087、轮询机制与 `file_last_modified` 键语义、时间戳单调策略、「末条」按文件位置取、TD-088② FileProvider 路径收窄、引入 `kotlinx-coroutines-test` 或任何新依赖。
3. **关键不变量**：ZWSP 两条不变量与出口干净度（`ExportFormatTest`）、全局锁 `FileOperationLock`、默认模式原子写、SAF 写入协议四步与恢复判定表、读失败 `ReadResult.failed` 契约、`MoveFlowHolder` 快照格式与六枚 `StateSavers`、TD-051 重建重推导。
4. **流程、协作习惯与发布纪律**（含旧机记忆里不在 `CLAUDE.md` 中的跨会话约定）：
   - **完善优先于成本**：讨论技术方案时不以「工作量大／省事」作妥协论据，同时严格范围冻结、不向不做清单发散。
   - **自主推进与评审自动执行**：发问前先判断是否真需用户拍板；SDLC 多角色评审（架构师／资深工程师／资深测试）视为流程组件自动执行、不必请示，只在产物确认门禁与开放点裁定时停下请用户定夺；用户已于 2026-12-03 明确允许在合适场景下并发多个子任务。
   - **SDLC 变更门**：设计确认 → 写计划并获确认 → 编码（重构类批次须遵守 `qa/test-cases.md` §0.3.1 第 2 条：**S1–S9 每步抽取独立提交、每步全量 JVM `--rerun` 先绿后进**）→ 测试（JVM＋qa 包真机受影响面回归）→ 文档同步与归档。
   - **权限与发布**：任何 `CLAUDE.md` 修改需经用户同意；提交、推送、版本号升位、合并 `main` 均需用户发话；不建 GitHub Release 页；构建统一用 `assembleDebug` / `assembleQa`（无 release 签名配置）。若批次二完成后发版，照 `18d82e2` 先例：版本升位＋CHANGELOG 定稿＋README 版本行＋发布门槛证据入计划 → `git fetch . 分支:main` 快进 → 附注标签 → 推 `main` 与标签。

---

## 5. 权威参考文档索引

| 文档 | 看什么 |
|---|---|
| `CLAUDE.md` / `CODINGRULES.md` | SDLC 变更门、多角色评审规范、编码纪律 |
| `docs/design/batch2-refactor-design.md` | **批次二设计文档 v0.2（已定稿，S1~S9 已落地）**——读码实证、D1–D9、写后回调表、TD-090 两阶段状态表、测试设计、S1–S9 提交顺序、Δ1–Δ6、§13 裁定记录 |
| `docs/plans/active/batch2-refactor-plan.md` | **执行计划**——§1 任务清单、§3 真机门禁 38 例与执行备忘（S10 的执行清单）、§4 进度台账（S1~S9 已回填） |
| `docs/architecture.md` ＋ `docs/architecture-map.html` | 系统级架构权威源（§4 存储协议与全局锁、§6 刷新与写点、§7 测试清单）＋离线交互式可视化附图 |
| `docs/plans/debt-tracker.md` | TD-063~066、TD-084、TD-090、TD-020 ④ 及全部债务唯一状态源 |
| `qa/README.md` ＋ `qa/test-cases.md` | 测试子项目操作手册（7 条红线、命令）＋用例与双门槛（§0.3.1 / §0.3.2）唯一权威源 |
| `docs/plans/completed/arch-review-handoff.md` | 2026-11-25 评审记录与用户五项原始裁定 |
| `docs/plans/completed/data-integrity-plan.md` | 批次一计划（§4 含真机设备通道与 realme 安装防护备忘） |

---

## 6. 冷启动续接剧本（当前任务＝续完 S10）

新会话（同机续跑或换机重建）按以下顺序推进：

1. **读文档**：本文件 → `CLAUDE.md` → `docs/plans/active/batch2-refactor-plan.md`（§1 清单、§3 门禁 38 例与执行备忘、§4 台账）→ `qa/README.md`（红线与通道）→ `docs/design/batch2-refactor-design.md` §9.4（真机面分组）与 §11（Δ1~Δ6——真机判据以批次二后的新行为为准）。
2. **验环境**：同机只需 `python -I qa/tools/tc_index.py check`＋`python -I qa/lib/selftest.py`＋确认 adb 设备在列且已授权；换机跑 §3.2 全套自检（JVM 基线 433）。
3. **防待机**：真机马拉松前确认保活在跑——同机查 `D:\tmp\appendo-keepawake.ps1` 进程（落笔时 PID 26468），查无则重启；换机用 PowerShell `SetThreadExecutionState` 自建等价物（防「空闲几分钟即现代待机冻结后台任务」）。
4. **A 组**：`python -u -I qa/out/b2_a.py`（同机现存；换机按 §1 用例清单重写）。起点要求主列表 0 条；残留数据先卸载重装 qa 包（`./gradlew :Appendo:assembleQa` 后 adb 安装；重装可能触发 realme 安装防护→请用户本人输锁屏密码）。结论以 `qa/out/evidence-log.md` 为准（含每条 ✅ 行与失败中止点）。
5. **M/T/W/S 组**：按 §1 所列分组逐组「写/适配脚本 → `python -I qa/lib/lint.py` 预检 → `python -u -I qa/out/b2_<组名>.py` 跑 → 核证据」。用例判据唯一源 `qa/test-cases.md`（脚本只引用 TC-ID 不复制判据）；既有脚本优先复用（`qa/suites/batch1-data-integrity/` 索引按 TC-ID 查）。
6. **回填与收尾**：38 例全过 → 计划 §3 表逐行改「待执行」为结论＋证据位置、§4 S10 行结项；`qa/test-cases.md` 执行状态同步（§0.3.1 批次门槛）；脚本收进 `qa/suites/batch2-refactor/`＋索引后随分支提交（提交请用户确认）；向用户呈交批次二完成报告——合并 `main`／版本升位／发版（照 `18d82e2` 先例）**均待用户发话**；归档计划到 `docs/plans/completed/`（文件内记完成日期）；按清理口径删除本交接件；停保活脚本；qa 包是否从手机卸载问用户后再动。

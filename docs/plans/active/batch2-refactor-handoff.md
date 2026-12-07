# 交接：测试子项目收尾与架构评审批次二（支持换机＋冷启动）

| 项 | 值 |
|---|---|
| 更新日期 | 2026-12-07 |
| 主线基线 | `main`（v1.6.2 代码在 `18d82e2`，tag `v1.6.2`，versionCode 15）——2026-12-07 起 `qa/` 测试子项目、架构地图、批次二设计 v0.2 与裁定落地已全部快进合入 `main` 并推送远端 |
| 当前工作分支 | 编码分支 `batch2-refactor`（计划确认后从 `main` 切出；`qa-and-batch2-design` 已完成使命，删否待定） |
| JVM 测试基线 | 382 用例 / 0 失败 / 0 跳过（33 个测试类，`--rerun`） |
| 批次二性质 | **纯重构（行为等价）**——不改 `docs/specs.md`，不引入新功能，与现状的 6 条细微差异见设计文档 §11（Δ2 经用户裁定接受为顺带修复） |
| 当前所处门禁 | **SDLC 阶段 3 计划确认门**——设计 v0.2 已定稿、§2 四项裁定已落（2026-12-07）；`docs/plans/active/batch2-refactor-plan.md` 待用户确认后开分支编码 |

> **给冷启动新会话**：本文自包含，不依赖旧机器的本地临时目录或私人记忆文件。换机 clone 仓库并切到 `qa-and-batch2-design` 分支后，按 §6 剧本即可无损接续。批次二收尾归档时按本仓库清理口径删除本交接件。

---

## 1. 当前进度快照（2026-12-04）

以下提交于 2026-12-04 起在 `qa-and-batch2-design` 分支上积累、2026-12-07 经用户裁定（§2 B2）全部快进合入 `main` 并推送远端；`main` 即当前完整状态：

1. **提交 1（`a713b75`）— 独立测试子项目 `qa/` 落地＋交互式架构地图**（未动应用源码）：
   - 建立 `qa/` 测试子项目：`docs/test-cases.md` → `qa/test-cases.md`、`scripts/t27-seed-topics.sh` → `qa/lib/seed-topics.sh`（均 `git mv` 保留历史），收编真机驾驭库 `qa/lib/`、批次一脚本 64 份 `qa/suites/batch1-data-integrity/`、发布核对脚本 3 份 `qa/release/`、门禁工具 `qa/tools/tc_index.py`、手册 `qa/README.md`、目录说明 `qa/CLAUDE.md`、`.gitattributes`（`qa/**/*.sh text eol=lf`）与全仓库路径随动。
   - 已完成独立审计并修复 1 个真 bug（`qa/release/*.py` bootstrap 深度错误，顺带为 `lint.py` 增检查 ③「bootstrap 自洽」、为 `selftest.py` 增全量 lint 与发布脚本守卫）及 8 项鲁棒性/文档问题。
   - 静态校验全绿：`tc_index.py check` 0 悬空引用、`selftest.py` 17/17、`lint.py` 75/75、`bash -n` 通过、34 条 Markdown 相对链接 0 断链、0 本机痕迹。**收编后尚未在真机重跑**（当时无设备连接；首次仓库版真机实跑随批次二验收进行）。
   - 新增单文件离线交互式架构地图 `docs/architecture-map.html`（概览／44 组件全景／8 条链路／批次二 17 改＋2 新影响图与 17 条连线／测试子项目／测试影响／维护说明，浅深双色、CVD 色板校验通过、无头 Edge 逐节截图核验），并在 `docs/architecture.md` 头部加附图指针（权威源仍是 `docs/architecture.md`）。
   - **单合注意**：若后续按 B2 只把 `a713b75` 单独 cherry-pick 进 `main`，该提交里旧版 `batch2-refactor-handoff.md` 仍保留 1 处指向已移走 `docs/test-cases.md` 的链接（合入提交 2 或批次二收尾删交接件时自然消除）。
2. **提交 2（`44aa13b` 及本交接补充提交）— 批次二设计文档草案 v0.2＋本交接文档**：
   - `docs/design/batch2-refactor-design.md`（**草案 v0.2**，788 行）已完成起草，并经**架构师／资深工程师／资深测试**三角色并行独立读码评审与收敛修订：
     - TD-090 双前缀恢复改「只读预检→单次回写」两阶段判定，补齐删除顺序、异常隔离、UTF-8 前 8 字节 16 位小写 hex、`releaseRecoveryFiles` 双前缀契约；
     - `BaseMarkdownFile` 明确 `public abstract class`，统一收口 `FileOperationLock` 模板方法与 `runCatching` 隔离的 `notifyWritten()`；
     - `SafMarkdownFile` 次构造补 `documentIdentity`，两后端加 `file:`/`saf:` 命名空间前缀；
     - `FileBasedDocumentIo` 按 9 原语切（含 `createTemp`＋`writeAndSync` 拆分，消除对 `FileBasedMarkdownFile` 常量的反向依赖，连临时件写失败自删与存量 TD-020 ④ 一并覆盖），`FlakyFileIo` 拆独立开关并记调用计数防假绿；
     - `ui/MoveFlow.kt#executeMove` 返回 `Job?`、同步防重入、隔离 `firstMoveGuide` 异常、**严禁在 `CancellationException` / `finally` 中复位 `executing`**（守住 TD-051 状态保全重推导）；`MoveOutcomeMapping` 对齐 Δ2；
     - `MarkdownFileFactory` 收窄为 `internal` 且 `onWritten` 不给默认值；`ShareReceiverActivity` 回退分支显式传默认 `StorageConfig` 消除并发漂移竞态；
     - 真机受影响面补齐数据安全类 TC-053/055/116/124/126/099c 及 TC-054；Δ2 配对修正为给 TC-047 补一步＋一句判据；验收口径 5 改为 `setWritable` 为空＋`assumeTrue` 仅剩 `TopicRepositoryTest` 1 处；新测试类 `BaseMarkdownFileTest` 改名并把 4 个新类全部挂到对应 TC-ID 方式列。
   - **尚未进入阶段 3**：未写批次计划，未动任何应用代码。

---

## 2. 用户裁定记录（2026-12-07，已落盘，勿重议）

四项裁定全部按建议执行，冷启动会话无须再问：

| # | 裁定 | 落地位置 |
|---|---|---|
| A | 设计 v0.2 **定稿**；§13 Q1~Q6 全按建议——Q1 接受 Δ2 顺带修复并给 TC-047 补一步＋一句判据；Q2 `FileBasedDocumentIo` 按 9 原语切（顺带闭 TD-020 ④）；Q3 TD-090 旧名恢复件按 URI 两阶段惰性消费；Q4 删两参 `openCurrentDocument` 重载＋`MarkdownFileFactory` 收窄 `internal`；Q5 `executeMove` 做成 `ui/MoveFlow.kt` 顶层函数（返 `Job?`）；Q6 新增 `WriteNotifyTest`／`BaseMarkdownFileTest`／`MoveExecutionTest`／`ReloadReconcileTest` 并挂 TC-ID | `docs/design/batch2-refactor-design.md` 修订记录（2026-12-07 行） |
| B1 | `CLAUDE.md` 三处改动（根 `CLAUDE.md` 路径随动、测试目录 `CLAUDE.md` 路径随动、新建 `qa/CLAUDE.md`）**确认保留** | 已随 `a713b75` 入库 |
| B2 | `qa-and-batch2-design` 分支提交**合入 `main`**（含 2026-12-07 裁定落地提交），`main` 快进并推送 | 本仓库 git 历史 |
| B3 | 用例目录口径：①总数以 `tc_index.py check` 实数为准（当前 103 条表行）；②TC-051 标 **P0**；③`qa/README.md` 7 条红线认可 | `qa/test-cases.md` 修订记录 v1.3.8 |

TC-047 的步骤与判据补充（A/Q1 已确认的内容）按设计 §12 在批次编码 S9 的用例目录同步时落进 `qa/test-cases.md`。

---

## 3. 换机＋冷启动环境清单

### 3.1 仓库外资产：哪些必须带走、哪些无需搬运

- **必须离线随人带走（绝不入 git）——`~/.android/debug.keystore`**：
  - 手机上现存日常正式包 `com.yiyue31.android.appendo`（1.6.2/15）是以旧机的 `~/.android/debug.keystore` 签名的（本项目以 `debug` 构建发布）。
  - 批次二验收只装 `qa` 包（手机上已卸载），新机新生成的 `debug.keystore` 不影响跑验收；**但后续要覆盖升级手机上的日常正式包时，签名不一致会报 `INSTALL_FAILED_UPDATE_INCOMPATIBLE`**，且绝不能卸载日常包（会清空私有目录的主题、归档件与 SAF 授权）。换机时务必将旧机 `~/.android/debug.keystore` 拷贝到新机同路径。
- **无需搬运**：
  - `qa/out/` 已在 `.gitignore` 中，新机 clone 后为空（批次一 177 份历史截图、`.ab` 备份与证据日志留在旧机，不影响批次二开发与新跑验收；脚本会自动建 `qa/out/`）。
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
git checkout qa-and-batch2-design
git log -4 --oneline

# 2. 验证 JVM 单测基线（须先看 BUILD SUCCESSFUL，再核对 382 用例全绿）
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

- 现有测试机（realme RMX3560）上日常包为正式版 **1.6.2/15**（自定义目录模式，存有用户真实笔记）；`qa` 包已卸载。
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
| `docs/design/batch2-refactor-design.md` | **批次二设计文档 v0.2（当前待确认产物）**——读码实证、D1–D9、写后回调表、TD-090 两阶段状态表、测试设计、S1–S9 提交顺序、Δ1–Δ6、§13 开放问题 |
| `docs/architecture.md` ＋ `docs/architecture-map.html` | 系统级架构权威源（§4 存储协议与全局锁、§6 刷新与写点、§7 测试清单）＋离线交互式可视化附图 |
| `docs/plans/debt-tracker.md` | TD-063~066、TD-084、TD-090、TD-020 ④ 及全部债务唯一状态源 |
| `qa/README.md` ＋ `qa/test-cases.md` | 测试子项目操作手册（7 条红线、命令）＋用例与双门槛（§0.3.1 / §0.3.2）唯一权威源 |
| `docs/plans/completed/arch-review-handoff.md` | 2026-11-25 评审记录与用户五项原始裁定 |
| `docs/plans/completed/data-integrity-plan.md` | 批次一计划（§4 含真机设备通道与 realme 安装防护备忘） |

---

## 6. 冷启动续接剧本

新机器开新会话后，按以下顺序推进：

1. **读文档**：读本文件、`CLAUDE.md`、`docs/design/batch2-refactor-design.md`（v0.2）。
2. **验环境**：跑 §3.2 的自检命令，确认新机 JDK/SDK/Python/Gradle 基线全绿。
3. **过门禁**：设计定稿与 §2 四项裁定均已完成（2026-12-07）——向用户呈交 `docs/plans/active/batch2-refactor-plan.md`，等计划确认。
4. **进执行**：计划确认后从 `main` 切分支 `batch2-refactor`，按设计 §10 的 **S1–S9** 逐提交落地、每步全量 JVM `--rerun` 先绿后进；S9 完成后装 `qa` 包执行 §3 真机受影响面回归（装机触发 realme 安装防护时锁屏密码由用户输入）；随后同步设计 §12 文档与债务、归档计划到 `docs/plans/completed/` 并删除本交接件。

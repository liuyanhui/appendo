# 批次二「当前文档单点归属与存储重构」执行计划

> **修订记录**
> | 日期 | 变更人 | 摘要 |
> |---|---|---|
> | 2026-12-07 | Yiyue + Claude | 首次创建。设计 `docs/design/batch2-refactor-design.md` **v0.2 已于同日经用户定稿确认**（§13 Q1~Q6 全按建议）；本计划按设计 §10 的 S1~S9 落任务门禁与验收口径，待用户确认后从 `main` 切分支 `batch2-refactor` 编码 |

## 0. 现状基线

- 代码：`main` @ `9d96a01`（v1.6.2，versionCode 15；应用源码与 `18d82e2` 相同，其后合入的均为文档与测试子项目 `qa/`）。
- JVM 单测：**382 用例 / 0 失败 / 0 跳过**（33 个测试类，`./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1`）。
- 设计：`docs/design/batch2-refactor-design.md` **v0.2 定稿**（2026-12-07）——本计划的技术唯一依据；判据唯一源 `qa/test-cases.md` v1.3.8（103 条表行，TC-051 已定级 P0）。
- 设备：RMX3560 上日常包 1.6.2/15（用户真实数据，只读红线），`qa` 包已卸载——本批装机会触发 realme 安装增强防护，锁屏密码须用户本人输入。
- 红线与驾驭库：`qa/README.md`（7 条红线，2026-12-07 用户认可）；收编脚本尚未在真机重跑过，本批真机回归即首次仓库版实跑。

## 1. 任务清单（按设计 §10，每步独立提交、先绿后进）

| 步 | 任务 | 来源 | 类型 | 需真机 | 要点（细节以设计章节为准） |
|---|---|---|---|---|---|
| S1 | 接口清理：`appendEntry`、`readAllWithStatus` 改抽象 | TD-066② | 重构 | 否 | 两实现早已覆写；`by real` 委托与 `SafLikeTarget` 不受影响（三方评审已核实） |
| S2 | 默认模式 I/O 缝：新增 `FileBasedDocumentIo`（9 原语）＋生产实现；`atomicWrite` 改调原语；8 处 `setWritable(false)` 注入替换；新增退化覆写与临时件写入失败自删用例 | TD-066⑤、TD-084、TD-020④ | 重构＋测试 | 否 | 设计 D5／§9.3：`FlakyFileIo` 三独立开关＋调用计数防假绿 |
| S3 | 去 `context`：设计 §8 全部调用点（主源码＋8 个测试文件 28 处） | TD-066⑤ | 重构 | 否 | `TopicWorkspaceScreen` 行 259/256 的区分见设计 §8.1 |
| S4 | 模板基类：`BaseMarkdownFile`（本步无构造参数）收口 `FileOperationLock` 模板方法，迁 5 个算法体＋`append`/`readAll`；**不带回调** | TD-066① | 重构 | 否 | 含 `readAll` 委托路径统一（I/O 等价，非纯搬运，设计 §10 注） |
| S5 | 中性契约：`documentIdentity`（`file:`/`saf:` 前缀）、`readExistingOrNull`；事务步骤 ⓪③ 改写；删 `existsCheckDefinitive` | TD-066③ | 重构 | 否 | `SafMarkdownFile` 次构造补 `documentIdentity`（设计 D6） |
| S6 | 恢复件摘要：新旧命名（UTF-8 SHA-256 前 8 字节 16 位小写 hex）；两阶段双前缀判定与清理；`SafMarkdownFileTest`／`FileRepositoryStorageTest`／`ArchiveTransactionTest` 夹具适配 | TD-090 | 重构＋测试 | 否 | 两阶段状态表＝设计 §6；不做启动期全局清扫（Q3 已裁定） |
| S7 | 写后通知：基类加 `onWritten`＋`runCatching` 隔离的 `notifyWritten()`；取用点注入并删两参重载（显式同步 `MainScreen#refreshEntryCount`）；删 9 处手工调用；分享入口去竞态合流；`MoveOutcomeMapping` 对齐 Δ2；`MarkdownFileFactory` 收窄 `internal` | TD-063余项、TD-064、TD-066④ | 重构＋测试 | 否 | 设计 D1／D9；`WriteNotifyTest`、`FileRepositoryStorageTest` 增例 |
| S8 | 两宿主收口：`CoroutineScope.executeMove`（返 `Job?`、防重入、取消不复位 `executing`、隔离 `firstMoveGuide`）＋`reconcileAfterReload`；两宿主接线；`MultiSelectTopBar` | TD-065②③ | 重构＋测试 | 否 | 设计 §7；`MoveExecutionTest`、`ReloadReconcileTest`（事务内回调采集 `executing`） |
| S9 | 文档与债务同步：设计 §12 全部同步项——含 `qa/test-cases.md` 的 TC-047 补一步＋一句判据（Q1 已确认）、TC-048／TC-014 观察点、4 个新测试类挂 TC-ID 方式列、TD-084「约 6 处」订正为 8 处 | — | 文档 | — | 五份包级 `CLAUDE.md` 内容行按规则请示用户（B1 已确认的路径随动不在本批再动） |
| S10 | 真机受影响面回归（`qa` 包）与收尾 | §9.4 | 验收 | 是 | 门禁清单见 §3；装机须用户配合；执行后回填本计划 §4 与 `qa/test-cases.md` 执行状态 |

**依赖与顺序**：S1→S8 严格串行（设计 §10 已论证无倒置）：S2 先于 S4（写失败注入先变确定性，搬运才可验收）；S4 与 S7 分开（骨架 diff 不混通知行为）；S9 在全部代码步之后；S10 在 S9 之后。

## 2. 执行纪律

- **每步**：先写能变红的用例或先改夹具 → 改代码 → 全量 JVM `--rerun` 全绿（基线 382 只增不减）→ 独立提交（提交信息含步号与 TD-ID）。
- **范围冻结**：只做设计 §3／§4 列出的改动；设计 §14「不做」不因顺手而做；新发现按「同链顺手修（标 Δ）／登记债务」二分处理。
- **行为差异只允许**设计 §11 的 Δ1~Δ6；Δ2（用户已裁定接受）随 S7 代码、S9 用例目录落地。
- 不新增依赖（不加 `kotlinx-coroutines-test`）；新文案入 `Microcopy`；日志 tag 沿 `javaClass.simpleName`。
- 推送、合并 `main`、版本号升位、发版均待用户发话；收尾时归档本计划到 `docs/plans/completed/`（文件内记录完成日期）并删除交接件 `batch2-refactor-handoff.md`。

## 3. 验收

**批次门槛（`qa/test-cases.md` §0.3.1）**

1. 每步全量 JVM 0 失败 0 错误 0 跳过；最终 ≥ 382＋新增（4 个新测试类：`util/WriteNotifyTest`、`util/BaseMarkdownFileTest`、`ui/MoveExecutionTest`、`ui/ReloadReconcileTest`）。
2. 验收口径 1~8（设计 §1.3）逐条满足，含两条机检：`git grep -n "setFileLastModified(" -- Appendo/src/main` 只剩 `data/StorageConfig.kt` 一处；`git grep -n "setWritable" -- Appendo/src/test` 为空且 `assumeTrue` 只剩 `TopicRepositoryTest` 一处。
3. 受影响面（下表 38 例）全部执行并回填；数据安全类 17 例零容忍、不适用抽查。
4. `assembleDebug` 与 `assembleQa` 成功；`qa` 包装机冷启冒烟（TC-001 腿）。

**真机门禁清单（`qa` 包；`tc_index.py gate` 生成于 2026-12-07，执行后逐条改「待执行」为结论并填证据位置）**

| TC | 级 | 类 | 主通道 | 用例 | 执行状态 | 证据 |
|---|---|---|---|---|---|---|
| TC-001 | P0 | 功能 | 真机 | 冷启动加载 | 待执行 | — |
| TC-002 | P0 | 功能 | JVM | 手动输入追加 | 待执行 | — |
| TC-005 | P0 | 功能 | JVM | 编辑条目 | 待执行 | — |
| TC-007 | P0 | 功能 | JVM | 右滑删除 | 待执行 | — |
| TC-012 | P0 | 数据安全 | 真机 | 自定义目录访问失效引导 | 待执行 | — |
| TC-013 | P0 | 数据安全 | JVM | SAF 软恢复 | 待执行 | — |
| TC-014 | P0 | 数据安全 | JVM | 清空与切换 | 待执行 | — |
| TC-015 | P1 | 功能 | 真机 | 外部编辑不触发轮询 | 待执行 | — |
| TC-020 | P0 | 功能 | JVM | 归档二选一 | 待执行 | — |
| TC-021 | P1 | 功能 | JVM | 0 条归档拦截 | 待执行 | — |
| TC-022 | P0 | 数据安全 | JVM | 归档恢复去重 | 待执行 | — |
| TC-044 | P0 | 功能 | JVM | 移出闭环 | 待执行 | — |
| TC-045 | P0 | 功能 | JVM | 转移闭环 | 待执行 | — |
| TC-047 | P0 | 数据安全 | JVM | 移出失败重试（源删段打断） | 待执行 | — |
| TC-048 | P0 | 功能 | JVM | 移出 N=0 | 待执行 | — |
| TC-050 | P0 | 功能 | 真机 | 主列表移入主题（段A 迁移回归） | 待执行 | — |
| TC-051 | P0 | 功能 | 真机 | 分享文本成功 | 待执行 | — |
| TC-052 | P1 | 功能 | 真机 | 分享重复内容 | 待执行 | — |
| TC-053 | P0 | 数据安全 | JVM | 超长边界 | 待执行 | — |
| TC-054 | P1 | 功能 | JVM | 无有效内容 | 待执行 | — |
| TC-055 | P1 | 数据安全 | JVM | 仅文件分享不接收 | 待执行 | — |
| TC-056 | P0 | 功能 | 真机 | 分享后前台轮询可见 | 待执行 | — |
| TC-057 | P0 | 数据安全 | 真机 | 分享遇 SAF 失效回退默认文件 | 待执行 | — |
| TC-080 | P1 | 性能 | 真机 | 2s 轮询无可感知卡顿 | 待执行 | — |
| TC-090 | P0 | 功能 | 真机 | 编辑等价 | 待执行 | — |
| TC-093 | P0 | 功能 | 真机 | 单条删除＋105 | 待执行 | — |
| TC-094 | P0 | 功能 | 真机 | 新增宿主侧 | 待执行 | — |
| TC-097 | P0 | 功能 | 真机 | 归档二选一（工作区） | 待执行 | — |
| TC-099b | P0 | 数据安全 | 真机 | 主题归档件恢复目的地 | 待执行 | — |
| TC-099c | P0 | 数据安全 | 真机 | 只归档端到端链 | 待执行 | — |
| TC-102 | P0 | 功能 | JVM | uiMode×moveFlow 保全 | 待执行 | — |
| TC-105 | P0 | 数据安全 | 真机 | 陈旧目标校验 | 待执行 | — |
| TC-110 | P0 | 数据安全 | JVM | 数据文件访问判定（决策表＋界面腿） | 待执行 | — |
| TC-111 | P0 | 数据安全 | JVM | 切换数据文件先校验后提交 | 待执行 | — |
| TC-116 | P0 | 数据安全 | JVM | 分享接收分支 | 待执行 | — |
| TC-123 | P1 | 数据安全 | 真机 | 分享到达后配置变更不重复追加 | 待执行 | — |
| TC-124 | P0 | 数据安全 | JVM | 读失败反馈 | 待执行 | — |
| TC-126 | P0 | 数据安全 | JVM | 启动期建文件失败不崩溃 | 待执行 | — |

共 38 例：P0 31、P1 7；数据安全／出口干净类 17 例（§0.3.1-3：零容忍，不适用抽查）。按面分组与纳入理由见设计 §9.4；JVM 主通道用例的回归腿随各步提交执行，真机腿集中在本表。

**真机执行备忘**

- 首次装 `assembleQa` 产物触发 realme 安装增强防护——锁屏密码只能用户输入。
- RMX3560：`run-as` 读不了外部私有目录，字节级证据走 `qa/lib/abk.py`（`adb backup`）；SystemUI 浮层挡前台用 collapse／HOME；通道细节见 `qa/README.md` 与 `docs/plans/completed/data-integrity-plan.md` §4。
- 红线七条（`qa/README.md`）：验收只碰 `qa` 包；日常包只读、文件名路径内容不打印不入库；不对系统页面截图；用户用机时不抢前台；`qa/out/` 不入库；比对字面从源码取；脚本可重跑。
- TC-047 按 S9 落地后的新步骤执行（「先红」以设计 §11 Δ2 记录的现状为据）；TC-013 旧名兼容腿至少走一遍「旧版本留下恢复件 → 升级 → 首次读回滚并提示」。

## 4. 进度台账

| 步 | 提交 | JVM | 状态 | 备注 |
|---|---|---|---|---|
| S1 | `c1aaa8c` | 382/0/0 | ✅ 完成（2026-12-07） | 接口两危险默认实现改抽象 |
| S2 | `bb883f5` | 384/0/0 | ✅ 完成（2026-12-07） | I/O 缝 9 原语＋8 处注入替换＋TD-020 ④ 关闭＋2 新例 |
| S3 | `09da6e9` | 384/0/0 | ✅ 完成（2026-12-07） | 主源 16 处＋测试 29 处去 context；ArchiveTransactionTest 拆分实为 3 构造＋11 run（合计 14 不变，设计 §8.2 待订正） |
| S4 | `d961b1c` | 384/0/0 | ✅ 完成（2026-12-07） | 模板基类纯搬运（无回调）；SAF readForWrite 恢复不了短路 |
| S5 | `9e0c72a` | 387/0/0 | ✅ 完成（2026-12-07） | 中性契约＋3 个身份契约新例 |
| S6 | `9c2e219` | 399/0/0 | ✅ 完成（2026-12-07） | 摘要命名＋两阶段双前缀＋9 新例＋3 新名变体 |
| S7 | `5dd081b` | 411/0/0 | ✅ 完成（2026-12-07） | 9 处手工调用拆除；验收口径 1 机检过；WriteNotifyTest＋3 通知落点例 |
| S8 | `865aeb5` | 428/0/0 | ✅ 完成（2026-12-07） | 共享编排＋对账纯函数；取消不复位 executing（取消腿测试须手动排空派发队列再 join——派发块不跑完挂起方永不恢复）；MoveExecutionTest 9 例＋ReloadReconcileTest 8 例 |
| S8 补遗 | `a2cbbfc` | 433/0/0 | ✅ 完成（2026-12-07） | BaseMarkdownFileTest 双后端等价契约 5 例（设计 §9.1/Q6 四类齐了） |
| S9 | 本次提交 | 433/0/0 | ✅ 完成（2026-12-07） | architecture.md／test-cases v1.4.0／debt-tracker／CHANGELOG／架构地图落地标注随动；五份包级 CLAUDE.md 已按用户同意的清单更新（2026-12-07 用户裁定「CLAUDE.md 按清单改」） |
| S10 | — | — | 待执行 | 需用户配合（装 qa 包触发 realme 安装防护）；门禁清单见 §3 |

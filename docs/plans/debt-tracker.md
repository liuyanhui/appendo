# 技术债务追踪

> 记录项目中已知的技术债务，包括来源、影响和计划处理方式。

---

## TD-001: updateEntry/deleteEntry 条目定位逻辑重复

- **来源**: 笔记详情编辑功能（2026-06-03）
- **描述**: `FileBasedMarkdownFile`、`SafMarkdownFile` 以及测试辅助类中的 `updateEntry` 和 `deleteEntry` 共享约 35 行完全相同的条目定位算法（逐行扫描，时间戳正则匹配，以下一个 `## timestamp` 为边界）。
- **影响**: 三处代码需要同步维护，新增存储后端时需复制相同逻辑
- **建议修复**: 将条目定位逻辑提取到 `MarkdownFormatter` 或新建辅助类中，作为共享方法供所有实现调用
- **优先级**: 低（功能正确，不影响用户体验）

## TD-002: updateEntry 后条目间 `---` 分隔符丢失

- **来源**: 笔记详情编辑功能（2026-06-03）
- **描述**: 更新条目后，被更新条目与下一个条目之间的 `---` 分隔符会丢失。虽然 `parseMarkdownEntries` 跳过 `---` 行，功能不受影响，但文件格式与 `MarkdownFormatter.formatEntry()` 生成的原始格式略有偏差。
- **影响**: 多次编辑后文件格式与原始格式不一致，但解析完全正确
- **建议修复**: 在内容重建时保留原有的 `---` 分隔符结构
- **优先级**: 低（功能正确，仅外观差异）

---

## v1.1 数据完整性增强 — 遗留与更新（2026-07-21）

**已解决**：
- ✅ **TD-001**：updateEntry/deleteEntry 条目定位逻辑重复 → v1.1 由 `EntryParser`（findEntryBounds / buildDeleted / buildUpdated）收敛，4 份重复消除。

**需复核**：
- **TD-002**：updateEntry 后 `---` 分隔符——v1.1 改用 `EntryParser.buildUpdatedLines` 重建，行为可能与旧实现不同，需复核（低优先）。

**新增技术债**：
- **TD-003 Robolectric 不可用**：本环境 SSL 握手失败，无法下载 android-all jar。FileBased 测试改纯 JVM + `mock<Context>()`；SAF/UI 测试须 instrumented（真机）。影响：SAF 路径无 JVM 单测，依赖真机验证。
- **TD-004 CRLF/LF 混合**：用户既有数据为 CRLF、v1.1 新写入为 LF。delete/update 的 read-modify-write 会逐步规范化为 LF（`String.lines()` 兼容，无功能影响）；若要一次性统一可在 Phase B 处理。
- **TD-005 SAF PoC 待填**：`docs/background/saf-poc-spike.md` 的 provider `fd.sync()` 行为结论待真机填写（代码已防御性实现，不依赖结论）。
- **TD-006 SAF instrumented 测试待补**：需 FileProvider 造 `content://` URI 才能在 androidTest 测 SafMarkdownFile；当前依赖手动真机验证（已验写入 + 恢复）。
- **TD-007 parseMarkdownEntries 包装器**：MainScreen 的 `parseMarkdownEntries`（薄委托 EntryParser.parse）待移除，调用方迁直调，随 Phase B ViewModel 重构。
- **TD-008 onClick 主线程 I/O**：MainScreen 的 append/delete/update/clear/archive 等仍主线程同步 I/O（一次性用户操作，可容忍）；全量下放 `Dispatchers.IO` 随 Phase B。仅 refreshEntryCount（2s 轮询）已下放。
- **TD-009 .bak 文件驻留**：SafMarkdownFile.safAtomicWrite 每次写覆写 .bak 但不主动清理；私有目录常驻 1 个 .bak（被覆写，不累积多个）。低影响。

---

## v1.2.0 后架构梳理 — 新增（2026-08-31，整理 architecture.md 时核实代码发现）

- **TD-010 归档条目计数用严格秒级正则**：`ArchiveRepository.countEntries` 用 `MarkdownFormatter.getTimestampRegex()`（严格、不匹配毫秒），`MainActivity.countEntries` 内联同款正则——v1.1 起创建的归档在归档列表与恢复确认框显示"0 条"（恢复功能本身按 `EntryParser.parse` 宽松解析去重，不受影响，仅计数显示错）。修法：两处改用 `EntryParser.getTimestampRegex()`。v1.1 设计曾要求消灭全部 7 处内联严格正则，此处为残留。优先级：中（用户可见的错误显示）。
- **TD-011 MarkdownFormatter.formatEntry 死代码**：生产代码无调用方（仅 `EntryDeletionIntegrationTest` 当内容构造器用）；KDoc 仍称"仅 SafMarkdownFile 过渡期使用"（SafMarkdownFile v1.1 重写后已不调用）。可删方法并迁移测试构造，或至少修正注释。优先级：低。

---

## architecture.md 三角色评审 — 新增（2026-08-31，评审揭示的代码级风险，已如实记录进 architecture.md §8.1 K6–K9）

- **TD-012 读失败=空串的破坏链（K7，架构师发现）**：两实现读失败均吞为 `""` 且 `ReadResult` 无失败标志，上层把空当空文件——① `exists()` 吞异常→`initHeader` 用 FILE_HEADER 覆写已有文件；② `append` 见空→全量重写为 header+新条目（瞬时读失败即清空整库）；③ `refreshEntryCount` 解析空得 0 条→对账把**全部提醒判为孤儿 cancel+remove**（启动时 SAF 未挂载即抹光提醒）。修法方向：`ReadResult` 加失败标志 / 对账前对"空结果但文件应非空"加守卫。优先级：**高**。
- **TD-013 SAF 写路径绕过软恢复（K8，架构师发现）**：`append/appendEntry/deleteEntry/updateEntry/writeAll` 直读主文件（`readMainOnly`）不先 `ensureConsistent`，且 `safAtomicWrite` 把可能脏的 current 写进 `.bak` 销毁唯一好备份——崩溃后若下一个操作是写入（典型：分享追加），脏状态被固化。修法方向：写路径开头也调 `ensureConsistent`，或 `.bak` 只在上次确认成功后更新。优先级：中。
- **TD-014 应用更新丢闹钟（K9，架构师发现）**：manifest 仅 `BOOT_COMPLETED`、无 `MY_PACKAGE_REPLACED`；覆盖安装后闹钟全丢，`MainActivity` 启动只清孤儿不重注册——不重启提醒一直哑。`ReminderBootReceiver` KDoc 声称"app 更新后"重注册，与事实不符（注释待修）。修法方向：manifest 加 `MY_PACKAGE_REPLACED`，或启动时按 sidecar 重注册未 fired 项。优先级：中。
- **TD-015 解析层静默丢内容（K6，架构师+新程序员收敛）**：`EntryParser.parse` 跳过恰为 `---` / 以 `# Appendo` 开头的内容行、丢弃无内容条目、整段 `trim()`（分享入口亦 trim）——这些行写进了文件但视图里没有，**编辑保存（updateEntry）会把缺行版本写回，永久丢失**；「复制全部」与视图出口内容不一致。修法方向：`isolateLine` 的隔离范围扩展到这两类形态（写侧隔离+读侧还原），评估对既有文件的兼容；短期至少在 README 已知约束中声明。优先级：中-高（违背"格式保留"核心承诺）。

---

## v1.2.1 技术债批次 — 全部已解决（2026-08-31）

TD-010 ~ TD-015 全部修复并随 v1.2.1 发布（详见 CHANGELOG 1.2.1、`task-list.yaml` 各任务验收记录、`docs/architecture.md` §8.1）：

| TD | 修复方式 |
|----|---------|
| TD-010 | `ArchiveRepository`/`MainActivity` 计数改 `EntryParser.getTimestampRegex()`（宽松正则） |
| TD-011 | 删除 `MarkdownFormatter.formatEntry`/`TIMESTAMP_FORMAT`/严格正则；集成测试迁移至 `EntryParser.format` |
| TD-012 | `ReadResult` 增 `failed` 标志；两实现 initHeader/append 族读失败中止；`MainScreen.refreshEntryCount` 对账守卫 |
| TD-013 | `SafMarkdownFile` 写路径统一 `readMainForWrite`（先 `ensureConsistent` 再读） |
| TD-014 | manifest 增 `MY_PACKAGE_REPLACED`；新增 `reminder.rescheduleAll`（开机/更新/启动三入口共用，幂等） |
| TD-015 | 隔离谓词与解析跳过谓词共用 `EntryParser.isSkippableLine`（含 `---`/`# Appendo` 前缀形态）；旧条目不可回溯（README 已声明限制） |

**真机验收清单（用户执行，对应 architecture.md §12）**：
1. SAF 模式：写入/读回正常；杀进程模拟崩溃后重进 → 出现恢复提示且内容为上次良好状态（TD-012/013）
2. 覆盖安装更新（不重启）→ 等一条临近提醒 → 应正常响（TD-014）
3. 重启手机 → 错过提醒补发正常（回归验证 BOOT 路径）+ 提醒自检测试按钮正常
4. 追加含 `---` 与 `# Appendo` 行的内容 → 列表可见、编辑保存后不丢行（TD-015）
5. 复制全部/复制单条、分享、日历预填 → 粘贴到其他编辑器检查无零宽字符（TD-015 出口）
6. 归档后归档列表条数显示正确（TD-010）

**真机验收结果（2026-08-31，realme，v1.2.1）**：
- ✅ 覆盖更新（1.2.0 → 1.2.1）及后续两次 `adb install -r` 重装：应用启动正常、无崩溃（logcat 干净）、旧数据保留
- ✅ 分享接收写入正常；TD-015：新写入条目中 `---` / `# Appendo` 行在视图可见、编辑保存不丢行（用户确认）
- ✅ 提醒路径验证通过（用户确认；sidecar 无测试残留，符合设计）
- ✅ 归档详情文件名重复显示已修复（顶栏标题行内弱化展示一次，用户确认）——该问题为 v1.0 起遗留，非本批次回归
- ⛔ 未覆盖（**按四角色评审意见升格为待定向验收**，勿再"日常观察"）：重启后 BOOT 补发回归；SAF 模式崩溃恢复（须在写入窗口内 `adb shell am crash` 模拟，"限制后台杀进程"造不出窗口）

---

## architecture.md 四角色评审 — 新增（2026-08-31，架构师/工程师/测试/产品经理并行评审）

- **TD-016 删至 0 条 UI 滞留回归（K10，架构师发现，高优先）**：TD-012 的对账守卫 `newEntries.isEmpty() && entries.isNotEmpty()` 把"删除最后一条条目"也拦下——删除成功后读到合法空文件而内存仍非空，已删条目滞留列表直至重启（文件正确，与"已删除"Toast 矛盾）。修法：守卫改用"文件内容判据"（读失败/内容空白才跳过，header-only 是合法空），并把该决策抽成纯函数加单测（同时满足测试工程师"对账守卫纯函数化"建议）。附 §12 验收行"删除最后一条"。
- **TD-017 清空前归档兜底不设防（K11，架构师发现，中优先，待决策）**：`MainScreen.archiveFile` 忽略 `writeAll` 返回值，归档失败仍执行 `clear()` 且提示"已归档"——用户可能在无备份情况下清空。修法方向：clear 以归档成功为前置（阻塞式）or 文档降级承诺；涉及 UX 变更需产品确认。
- **TD-018 decideRecovery.shouldShowToast 三方矛盾（测试+架构师收敛，中优先）**：`EntryParser.decideRecovery` 的 `shouldShowToast` 字段无消费方（`ensureConsistent` 只用 `useBackup`），但 `EntryParserTest` 断言它为 true、KDoc 亦写"仅提示"——测试在保护不存在的规格。修法二选一：删字段+改测试+改 KDoc，或真接线 Toast。
- **TD-019 贪睡导致重复提醒系列漂移（架构师发现，低优先，待产品定位）**：重复提醒以 `effectiveTrigger` 排下一次，贪睡后整个系列永久后移（每天 9:00 贪睡 1h → 此后每天 10:00）。定位为有意取舍（文档+README 声明）或缺陷（改为锚定原 `triggerAt` 时刻），需拍板。
- **TD-020 测试盲区批次（测试工程师发现，中优先）**：① 全局锁零并发测试（纯 JVM 可行：双线程并发 append，断言条目数与时间戳无交错）；② 重复时间戳语义零覆盖（findEntryBounds 首条命中 + 不判孤儿）；③ `ReminderLogic.findMissed`/`advanceToBooted` 为死函数（生产走 bootDecide）但有 3 个测试供着——删函数或标注；④ atomicWrite rename 失败 fallback 分支无测试；⑤ 分享超长（>10k）Toast 文案为笼统"写入失败"，应改"内容过长"。优先级 ①>②，③④⑤ 顺手。

---

## v1.2.2 批次 — 结项（2026-09-02）

- ✅ **TD-016** 删至 0 条 UI 滞留 → `RefreshGuard` 纯函数（header-only 合法空放行）+ 5 用例；真机验收通过
- ✅ **TD-017** 清空兜底 → 归档失败阻止清空 +「已取消清空」提示
- ✅ **TD-018** decideRecovery 死规格 → 删 `shouldShowToast`，三方对齐
- ✅ **TD-019** 贪睡漂移 → 决策定位有意取舍（2026-09-01④），§5.2/README 声明
- ✅ **TD-020** 测试盲区 → ①并发回归 ②重复时间戳语义 ③死函数删除 ⑤超长文案 完成；④ atomicWrite fallback 注入式测试记 backlog（成本高于收益）
- ✅ **TD-021** SAF 授权失效静默空列表 → **受控复现确立根因**（realme 上 `takePersistableUriPermission` 未持久化 + 覆盖安装清授权；临时授权扛进程死亡）→ 修复：读失败+SAF 弹「数据文件访问已失效」对话框（重选/回退）+ 分享路径明示；**真机活体验收通过**（install -r 后弹窗、重选恢复）
- ✅ 归档详情残留提醒徽标（评审外真机发现，K13）→ readOnly 视图不渲染

**真机验收（2026-09-02，realme，v1.2.2）**：删至 0 条 ✅ / BOOT 重启补发 ✅ / 覆盖安装到点响 ✅（dumpsys + 锁屏通知双证据）/ 归档恢复去重 ✅ / SAF 失效对话框 ✅（活体）/ 出口干净度字符级检查 ⛔（唯一未做项，日常使用可补）

## 待决策（新登记）

- **TD-022 重启后提醒延迟、解锁后才补发（2026-09-02 用户报告）**：根因为 Android 架构边界——闹钟不跨重启（靠 BOOT 广播重注册），CE 加密使 `BOOT_COMPLETED` 在首次解锁后才送达（§5.3/自检页/README 均已声明，非回归）。改进选项：**A**. `LOCKED_BOOT_COMPLETED` + `directBootAware` 接收器 + 下次触发时间镜像到设备加密（DE）存储，锁屏期即可重注册（标准闹钟 App 做法，中成本：sidecar 需双写或提取最小快照）；**B**. 维持现状 + 现有披露。
  **决策（2026-09-02，用户拍板）：维持现状（B）。** 评估要点：① 完整方案不是加广播——锁屏期触发路径会连坐（读 Markdown 文件与写 sidecar 均在 CE 不可用，且读不到内容会触发"条目不存在"自愈**误删提醒**），须做 DE 镜像（含通知标题快照）+ `ReminderStore` 5 个写方法双写 + 解锁后 CE/DE 合并对账，约 200–300 行改动，估 0.5–1 天编码 + 半天真机锁屏重启验证（慢且本机重启即断 USB）；② 两个**不可控点**：realme 对 `LOCKED_BOOT_COMPLETED` 的送达时机、锁屏期通知可用性——本机已有非标准行为先例（SAF 授权持久化静默失败），投入后可能仍不达标；③ CE/DE 双写引入新的一致性债务。收益仅覆盖"重启且提醒落在锁屏窗口"的低频场景，现状有兜底（**不丢只延迟**：解锁补发 + 打开应用补发）。若未来重启使用模式变化，先做半小时 spike（只加广播打日志验证送达时机）再决策。

- **TD-023 浅色强调色对比度低于 WCAG AA 正文标准（2026-09-17，v1.3 主题设计评审发现）**：实测 `Primary #2196F3` 对白底约 3.1:1（白字对蓝底同）——作按钮底色/组件边界达 AA 组件级 3:1，但作小号文字不达正文级 4.5:1。**决策（2026-09-17，用户拍板，设计 D1 方案 A）**：v1.3 深色新配色强制达标，浅色现状不动（避免主题版本被动变成浅色换色版本）；浅色文字用途若需达标，须引入文字专用深蓝（如 `#1976D2`，4.6:1）与容器蓝两档。优先级：低（组件级达标，仅小号文字偏弱）。
- **TD-024 realme 真机 adb 自动化验收基础不可靠（2026-09-17，v1.3 主题真机验收发现）**：①`screencap` 偶发返回旧帧（Activity 重建后截图仍显示重建前画面，与 uiautomator 树矛盾）——截图不能作为界面现状证据；②`uiautomator dump` 的控件 bounds 与屏幕实际像素疑似存在 ~140px 纵向偏移（菜单树内 y=288 起 vs 截图 y=430 起），`input tap` 实测与截图坐标系一致；③`SharedPreferences.apply()` 异步落盘在该机被延迟冻结（写入后 7 分钟不落盘、进程死即丢），`commit()` 同步落盘正常——主题偏好已改用 commit()（见 ThemePreferences KDoc），项目其他 apply() 路径历史验证正常、暂不跟随改动。**影响**：该机自动化验收（截图比对、脚本点击）不可依赖，交互验收应以人工为准、日志与 SP 文件为事实源。优先级：低（测试基建约束，已知即可）。

- **TD-025 对话框误关闭丢失未保存修改无确认（2026-10-06，第 15 章多角色评审·用户视角发现）——✅ 已解决关闭（2026-11-11，v1.4.0 换机验证第 7/8 轮「关窗不丢字」）**：手动输入/编辑/主题页命名/移入命名四框草稿保全（点外/取消/返回仅关窗、保存成功才清空、编辑框同条目重开沿用草稿）——优于原设想的「放弃修改？」确认框（零新增交互即消除丢失路径；「追加失败丢输入」同路径一并覆盖；需求 75 时序协同顾虑随之不适用）。原文存档：编辑对话框存在未保存修改、或手动输入对话框存在非空内容时，误触对话框外/点"取消"直接丢弃输入，无确认、无暂存（删除/清空均有确认，唯独用户亲手输入的丢失不需要确认）。改进方向：关闭前弹"放弃修改？"确认。登记为债务不在本期做的原因：新增确认交互超出 v1.3.x 微文案批次范围（该批次只改既有文案与按钮语义）。优先级：中（真实痛点，"地铁上单手误触、几分钟白打"场景）。注意：若实现，须与需求 75"次级动作先落盘"的对话框关闭时序协同设计。

- **TD-026 specs 文档微债三条（2026-10-06，第 15 章复核评审遗留，低优先，合并处理）**：① 需求编号重复——第 4 章"24. 点击编辑"与第 5 章"24. 归档列表"同为 24，25 起编号错位 1（历史遗留，不重编号以免破坏历史引用，仅在条目处可加区分注记）；② 需求 43"跳过 N 条已存在条目"与第 15 章术语表"跳过 M 条已存在"存在"条目"二字的字面微差（语义一致）；③ 术语表仅固化"后缀附注"规则，前缀文案（如"Appendo已收到"）以个例豁免、无一般性规则——后续新增前缀文案时补规则即可。

---

## 第 16 章「移入主题」多角色评审 — 新增（2026-10-30，可后置项登记）

- **TD-027 主题文档重命名**：本期不支持（specs 需求 85 修订 a 登记，用户裁定配套）。影响：自由命名后无法改名，误命名只能删空重建。优先级：低。
- **TD-028 主题内单条移出/条目管理**：主题文档只读、无法删除或移出单条（需求 85 修订 d 已知限制，README 声明）；且"恢复→主列表编辑→再移入"会产生同时间戳新旧两版并存（去重键 timestamp|content 判不等，无法清理）。后续批次评估主题文档条目级管理。优先级：中。
- **TD-029 多选全选与按时间/关键词筛选**：多选无全选/筛选，大批量分拣（如数十条）逐条勾选成本高（用户视角评审 F12）。优先级：低。

---

## 「移入主题」两批次收尾 — 集中登记（2026-11-06，甲计划 T-19 文档收尾；原批次 T-11 义务由 T-19 全量吸收）

### 原批次遗留（12 条，TD-030~041）

- **TD-030 `count()` 与 `countEntries` 表达式重复**（来源：原批次 T-01 评估建议）：`FileBasedMarkdownFile`/`SafMarkdownFile` 的 `count()` 与 `EntryParser.countEntries` 逐字同式，可收敛改调（当时按 R11「不扩大改动面」未动）。优先级：低。
- **TD-031 「全删 × 空内容区域」组合边界无专门用例**（来源：T-02 建议、T-09 缺口三宗之一）：行为与设计 §6.3 归一化条款一致（非缺陷），缺专门钉死用例。优先级：低。
- **TD-032 并发终态用例区分度变体**（来源：T-03 建议、T-09 缺口）：`TopicMoveTransactionTest` ⑦ 可加「并发 `updateEntry` 所选键」变体增强互斥证明的区分度。优先级：低。
- **TD-033 设计文档行号漂移（§6.4）**（来源：T-03 建议「T-11 顺手更正」→按 T-19 口径改登记）：design §6.4 引用 `FileBasedMarkdownFile.kt:143`（createTempFile 未捕获分支）实际已漂移至 :161；**design/specs 已定稿不改动**，登备查——引用行号一律以源码为准。优先级：低（文档备查）。
- **TD-034 `nextTimestamp` 亚毫秒重复 ts flake**（来源：T-04 发现）：既有 flake `appendReturningTimestamp_consecutiveCalls_uniqueTimestamps`——根因＝`EntryParser.nextTimestamp` 全精度比较 vs 毫秒截断显示，同毫秒连续 append 可能重复 ts（T-01~T-04 零触碰确证既有缺陷；本机 0/4 复现，负载相关）。修法方向＝按截断串比较＋`now` 参数注入做确定性钉死用例。执行口径（T-09 定）：遇此类 flake 复跑确认，仅确定性失败阻断。优先级：低。
- **TD-035 `concurrentAppend` flake 补列**（来源：T-06 建议④）：`concurrentAppend_allEntriesPreserved_noInterleaving` 与 TD-034 同属既有负载相关 flake 家族（T-06 当轮定向＋全量复跑均绿）。优先级：低。
- **TD-036 ui/CLAUDE.md 导航清单陈旧**（来源：T-07 建议①）：**已自解**——原登记时菜单/页标题已更名「归档与主题」，甲批次 T-16 回名「归档管理」后与现状一致；T-19 ⑤ 已同步清理其余陈旧项（补 `topics` 路由、移除菜单「归档」行、「外观」更名、新文件清单、归档二选一交互）。状态：✅ 关闭（2026-11-06）。
- **TD-037 空主题详情「此归档为空」文案**（来源：T-07 建议②）：主题详情页（复用归档详情）空态文案沿用「此归档为空」，名词与主题语境不符；涉 `ArchiveDetailScreen` 空态字面。优先级：低（观感）。
- **TD-038 空源 toast「归档为空」名词偏**（来源：T-07 建议③）：恢复空主题时共用路径的空源 toast 沿用「归档为空」（`ArchiveRestore` 按原样迁移红线未动字面，需动归档侧字面才能收敛）。优先级：低。
- **TD-039 legacy「已删除/复制失败」内联直写家族**（来源：T-07 建议④）：`ArchiveListScreen`/`ArchiveRestore` 链路的「已删除」「已删除·复制失败」等内联字面未入 `Microcopy`（v1.3.x 收敛范围之外）。优先级：低。
- **TD-040 `TopicMoveDialogs:108` 副文案内联收敛**（来源：T-08 建议）：:108 副文案「N 条 · 时间」仍内联直写（CODINGRULES:28 轻微偏离，含现成改法）。**E-2 后重估**：甲批次已按内联形态换序为「N 条 · 创建时间」（与 `topicCardSubtitle` 同序同形），收敛为常量的收益缩小，可缓。优先级：低。
- **TD-041 test 目录 CLAUDE.md 清单滞后**（来源：T-09 缺口）：`src/test/` 各级 CLAUDE.md/README 未收录移入主题与甲批次新增测试文件（两批新增 71 个用例所在的 8 个测试文件）。优先级：低（文档）。

### 甲批次新债（6 条，TD-042~047）

- **TD-042 `EntryListScreen` 恒真 AnimatedVisibility 死包装＋阈值常量重复**（来源：T-13 评估建议）：`EntryListScreen.kt:254` 仍有恒真 `AnimatedVisibility(visible = true)` 死包装（与 ArchiveCard 旧包装同款，T-13 抽取时该文件不在边界）；其私有 `SWIPE_THRESHOLD_DP = 120f`（:65）与 `SwipeCard.kt:45` 同值重复——待 `EntryCard` 未来收敛进 SwipeCard 时一并清理。优先级：低。
- **TD-043 `ArchiveCard` `swipeToDeleteEnabled` 死参**（来源：T-16 评估建议，新发现）：`ArchiveListScreen.kt:299` 的 `ArchiveCard.swipeToDeleteEnabled` 参数仅以默认值 true 透传 `SwipeCard`，无调用方传 false（归档卡恒可删；钳 0 语义现仅 `TopicListScreen` 按空主题条件传入）——接口面可收窄。优先级：低。
- **TD-044 设计文档行号漂移（§15.4）**（来源：T-15 评估建议）：design §15.4 引用 MainScreen `topicRepository`（:193）实际现位于 :185；与 TD-033 同政策——**design/specs 已定稿不改动**，登备查。优先级：低（文档备查）。
- **TD-045 `TopicMoveDialogs:75` KDoc 旧序失真**（来源：T-16 评估建议②「:75 KDoc 旧序失真顺手修」）：:72~75 KDoc 仍写「yyyy-MM-dd HH:mm · N 条」（时间在前），实际 :108 已按 E-2 换序为「N 条 · 创建时间」；源码注释不在 T-19 文件边界，未动。优先级：低（注释失真）。
- **TD-046 A8 相关注释措辞校准**（来源：T-16 评估建议③）：`SwipeCard.kt:48`/`ArchiveListScreen.kt:291`/`TopicListScreen.kt:384` 引用「A8 裁定」的 KDoc 措辞可再校准（裁定表述为「抽公共骨架共用＋薄包装」的取舍记录，注释引用可更自包含）；源码注释不在 T-19 边界，未动。优先级：低（注释）。
- **TD-047 主包 CLAUDE.md 路由清单陈旧**（T-19 收尾新发现）：`Appendo/src/main/java/com/yiyue31/android/appendo/CLAUDE.md` 仍写「三个页面路由」且路由树缺 `topics` 与 `archive_detail?kind`（不在 T-19 文件边界——"其他 CLAUDE.md"红线，未动）。优先级：低（文档）。

### 戊批次 T-20~T-22 code-review 补做新债（2026-11-13，3 条，TD-048~050）

- **TD-048 SameDocument 护栏混合形态盲区**（来源：code-review #3）：FileBased＋SAF 混合形态下「SAF uri 解析到同一物理文件」不可判定（uri 不透明、跨 provider 无可靠路径比对）。触发前提＝用户把 topics/ 内文件经 SAF 选为主文档（系统 picker 正常不暴露应用私有目录，属病态配置）。已在 `MoveResult.SameDocument` KDoc 注明局限（设计 §21.1 修订注）；若需硬防护，落点＝SAF 选文件入口做路径排除，非事务层。优先级：低。
- **TD-049 locate/buildIndex 路径每文件双读**（✅ 随模块退役关闭 2026-11-16——EntryLocator 已删，specs 16.C）：`readLibraryLocked` 中 `listTopics()`（entryCount 计数读全文件）后 `readText()` 再读同批文件＝2N 次读/fire 与补发。设计 §20.1 分工裁定（锁内实读全量、不消费缓存）的既知代价；优化方向＝TopicRepository 提供 (file, content) 单遍 API。随 T-29 或戊批次收尾重估。优先级：低（低频路径）。
- **TD-050 ts 缓存 mtime 毫秒粒度指纹窗口**（✅ 随模块退役关闭 2026-11-16——ts 缓存已删，specs 16.C）：同毫秒（或粗粒度 mtime 文件系统）两次内容变更会被缓存判「新鲜」供出陈旧 ts 集。设计 §20.2 边界注已披露（topics/ 恒私有目录＋atomicWrite 恒产新 mtime，实际风险面闭合）；`invalidateTopic` 生产调用方在 T-23 落地后第一道防线生效。优先级：低（既知既治）。

### 己批次（v1.6.0）收尾登记（2026-11-18）

- **同秒归档覆盖已修复**：getArchiveFile 单点 `_n` 后缀（上限 100 不覆盖），主/题双消费方统一（test-cases §9 该条改「已修复」，TC-098b 验收）。
- **TD-042/039/040/043 维持**：单消费方重复，不满足 107 准入门槛③，未随批抽象（范围冻结）。
- **新登记 TD-051 uiMode 重建丢草稿/多选态**：系统深浅切换触发 Activity 重建，remember 级草稿/多选/moveFlow 丢失（与「关窗不丢字」精神冲突的边界）；test-cases §9 已声明，待立批次（ViewModel 提升）。优先级：中。→ **代码完成（2026-11-20，v1.6.1 N-4）**：rememberSaveable 分立式（3 自定义 Saver＋MoveFlowHolder 快照/恢复＋executing 重推导）双宿主＋主题页接线；设计 td-051-state-hoisting-design.md 定稿（三视角 26 项）；JVM 新增 24 用例全绿（270 基线）；真机 10x 段（TC-100~106）待设备稳定后验证。→ **真机验收（2026-11-23）✅ 关闭**：TC-100（三宿主腿）/101/102 过＋C-1 恢复帧崩溃修复（SafeFocus 四站点）装机实证；TC-104/105/106 设备配方受限降级（ROM 拒＋§6.3 约束——JVM＋机制论证在案）。
- **新登记 TD-052 默认模式「打开文件」FileUriExposedException**：targetSdk34 下 Uri.fromFile 抛异常→误导性 toast；低频场景（SAF 模式正常），test-cases §9 已声明。优先级：低。→ **代码完成（2026-11-20，v1.6.1 N-5 案 a）**：FileProvider content:// URI（manifest provider＋file_paths.xml 双路径＋ClipData 授权传播）＋catch 分流诚实 toast（无查看器/通用失败分离，Microcopy 常量化）；零新依赖。真机验证（默认模式打开）待设备稳定。→ **真机验收（2026-11-23）✅ 关闭**：SP 注入切默认模式→打开文件→Chooser 拉起（content:// 接受）＋零 FileUriExposedException＋误导 toast 分支消失（logcat 在案）。

### 己批次复审登记（2026-11-18，可后置）

- **TD-053 executeMove 双宿主编排重复**：MainScreen 与 TopicWorkspaceScreen 各持 ~40 行同构编排（设计承认的"编排两步走'过渡态）。第三 Move 消费方出现时统一迁入 MoveFlow。优先级：低。
- **TD-054 chooseAppendToast 主题变体**：✅ 已解决（/simplify：tryAppend 共享核心＋baseToast 参数，两宿主收拢 EntrySaveOps.kt）。
- **TD-055 archiveActionFor 参数微胖**：archiveName 在 NothingToArchive/Failed 分支未使用。无功能影响，记录不修。优先级：低。
- **TD-056 归档恢复去重镜像腿**：✅ 已解决（selectRestoreAdditions 纯函数抽取，测试直调生产＋补归档内部去重用例；顺带修正镜像与生产的内部去重语义差）。

---

## 架构设计评审 — 新增（2026-11-25，四角色：主评审员＋架构师／资深工程师／资深测试；评审对象 v1.6.1 `b6ac160`）

> 发现、证据与收敛度见 `docs/plans/completed/arch-review-handoff.md`（评审记录，2026-12-02 归档）§3、§10。用户 2026-11-25 裁定：最终收敛表全表同意；B5 升为应修、时间戳单调策略保留、分享「文件」改为拒绝并提示、「当前文档」采纳架构师轻方案、SAF 启动期失效改弹框。需求条文修订见 specs 第 17 章（2026-11-25 三视角评审修订后提交）；落地批次见该记录 §4「建议的落地顺序」（批次一＝数据完整性修缮，2026-12-02 完成；批次二＝当前文档单点归属，未立项）。下文源码路径相对 `Appendo/src/main/java/com/yiyue31/android/appendo/`。

### 应修（批次一）

- **TD-057 SAF 软恢复回写失败被当作成功，随后 `.bak` 被半写内容覆盖**（来源：架构评审 A1；测＋工收敛，主复核）：`SafMarkdownFile.ensureConsistent`（`util/SafMarkdownFile.kt:108-125`）丢弃 `writeMain` 返回值（该方法吞异常返 false，`:252-274`），恢复写失败仍删 `.pending` 并返回 `recovered=true`；主文件保持半写状态却被当良好状态读出，下一次写入经 `safAtomicWrite`（`:235-246`）把半写内容写进 `.bak`，唯一好副本丢失。违背需求 39「不损坏文件」；`architecture.md` §4.2（:340）对该失败分支的描述与代码不符。修法方向：检查回写结果；失败时保留 `.pending`、本次读按读失败上报（RefreshGuard 跳过刷新）；配套可注入 I/O 与 `SafMarkdownFileTest`（TD-003 约束下经模板方法缝进 JVM）。优先级：**高**。
- **TD-058 `clearFileUri()` 无条件删除恢复件**（A1b；测发现，主复核）：`data/FileRepository.kt:99` 起无条件清该 URI 的 `.bak/.pending`（`:122-128`）；`saveFileUri` 切到另一文件时同样无条件清旧 URI 的恢复件（`:74`，架构师评审补充）。同一 URI 的失效回退——启动期（`ui/MainScreen.kt:422`）、对话框「回退默认」（`:1026`）、分享前（`ShareReceiverActivity.kt:65`）——会删掉尚未消费的恢复件，主文件的半写状态再无恢复入口。修法方向：仅在无未消费 `.pending` 时清理恢复件，或清理前先消费恢复。优先级：**高**（与 TD-057 同链）。
- **TD-059 归档／主题恢复循环丢弃 `appendEntry` 返回值，且在主线程逐条整文件重写**（A2；主＋测＋工三方收敛）：`ui/ArchiveRestore.kt:82-85`——写入失败仍提示「已追加 N 条」并刷新；N 条 ×（整文件读＋写＋fsync）同步跑在 `onClick`（`:66`）。违背需求 43 的透明提示语义。修法方向：存储接口加批量追加（单次持锁：一次读、去重、一次写，返回实写条数），下放 IO，按实追加数出 toast、部分失败明示「已追加 k/N」可重试（字面设计定稿）。优先级：**高**。
- **TD-060 SAF 启动期一次失效即静默永久回退默认文件**（A4；主＋测＋架三方收敛）：`ui/MainScreen.kt:419-426`——`isFileUriValid()` 一次为假即 `clearFileUri()`（清配置、释放授权、删恢复件），主界面无任何提示；换机云备份恢复后必现（文件授权不随备份恢复，manifest 无 `dataExtractionRules`）。分享路径同型，但已由 TC-057 钉为明示。**用户裁定（2026-11-25）**：主界面路径改为弹 TD-021 既有对话框（重选／回退默认），不再自动清配置；分享路径维持——需求修订见 specs 108。优先级：**高**。
- **TD-061 失效对话框「重选文件」复用新建文档契约，重选原文件不可靠**（存疑，未实测；主评审员补，资深测试在 handoff §5 点名未能确认）：`ui/MainScreen.kt:371-373` 的 `changeFileLauncher` 用 `ActivityResultContracts.CreateDocument`，`:1018` 用它执行「重选原文件恢复授权」（「自定义目录」同一启动器）。新建语义只能新建文档：AOSP 上得到的是一个新的空文件并被切换过去（列表变空，看似数据丢失）；部分厂商选择器对同名文件要求确认覆盖，确认后原文件可能被清空（架构师评审补充，未联网核对、未实测）。两种结局都让「重选原文件」不可靠。realme 上 TD-021 验收记录为重选后数据完整，未复现。修法方向：重选走 `OpenDocument` 契约（`:384-395`「打开已有文件」先例）；真机定向验证一次。优先级：**高（若成立）**，实测后定级。
- **TD-062 单条编辑／删除按时间戳命中首条，同时间戳两条并存时改错／删错条**（B5；主＋架＋工三方收敛）：`util/EntryParser.kt:340-354`；调用点 `ui/EntrySaveOps.kt:33`、`ui/MainScreen.kt:783`；工作区按时间戳在列表里取靠前一条（`ui/TopicWorkspaceScreen.kt:629-631`）。最小复现：只归档 → 编辑其中一条（时间戳不变）→ 恢复该归档（去重键 `timestamp|content` 判不等，`ui/ArchiveRestore.kt:128-134`）→ 两条同时间戳异内容 → 对后一条编辑或删除，实际作用于前一条，编辑过的内容丢失。与 TD-028 登记的「同时间戳新旧两版并存」同根，但后果未登记；README 现将其列为已知约束。**用户裁定（2026-11-25）**：升为应修、并入批次一——需求修订见 specs 110。修法方向：单条操作改按 `EntryKey`＋`scanEntriesWithSpans` 定位区间。优先级：**高**。

### 应补（架构级；批次二，或随批次一顺带）

- **TD-063 「当前文档」无唯一归属**（B1；主＋架收敛）：四处各自构造主文件句柄（`ui/MainScreen.kt:134-136,201-203`、`ui/TopicWorkspaceScreen.kt:128-130,255`、`ui/ArchiveRestore.kt:71-76`、`ShareReceiverActivity.kt:45-47,59-68`），SP 与主界面状态是两份真相，手工回写 6 处（`MainScreen.kt:339-341,376-377,389-390,403-404,423-425,1027-1029`）；TD-072 是其表征之一。**用户裁定（2026-11-25）：采纳架构师轻方案**——只加 `FileRepository.currentDocument()` 一个取用点，删三个 `remember` 与工作区快照；写后通知先只做「工厂注入回调补 mtime」，轮询不动。整改触发条件：出现第三个同权宿主／无法从现状反推结局的长操作／跨屏共享状态。优先级：中。
- **TD-064 刷新靶 14 处手工维护**（B1b；主＋架收敛）：`file_last_modified` 是持久化键，实际只当进程内信号用，冷启动无消费者；写点漏调即列表不刷新（当前无漏调）。修法随 TD-063（写后通知）。优先级：低。
- **TD-065 两宿主约 220 行镜像接线**（B1c；主＋架收敛）：`executeMove`、重载后对账、新建主题六分支、移入对话框栈、输入／编辑对话框接线、状态声明等（`MainScreen.kt:139-177,243-264,285-335,966-1002,1045-1077,1081-1156` ↔ `TopicWorkspaceScreen.kt:103-125,152-172,177-196,246-283,479-561,564-618`）；「无 ViewModel」这条决策的理由（单屏小应用）已失效。**用户裁定（2026-11-25）**：② `executeMove` 并入 `MoveFlow`（TD-053 的触发条件由「第三消费方出现」提前为现在）；③ 重载后对账抽共享函数；① 每宿主状态收成一个类（6 枚 Saver 并成 2 枚）后置——重开 TD-051 验收面而无功能收益。附带：`MultiSelectTopBar.onMoveIn` 是必填参数，工作区只能传空 lambda 再走 `action` 槽（`TopicWorkspaceScreen.kt:293`）。优先级：中。
- **TD-066 存储双实现的接口与骨架问题**（B2；主＋测＋架三方收敛；工佐证移入事务行为正确）：算法骨架逐行重复（注释自述「逐行对照」）；接口默认方法是陷阱——`appendEntry` 默认实现丢弃时间戳（`util/MarkdownFileOperations.kt:134`）、`readAllWithStatus` 默认实现报不出失败（`:151`）；`existsCheckDefinitive` 把实现能力泄漏给消费者（`:60`）；事务靶 `is FileBasedMarkdownFile` 判具体类（`util/TopicMoveTransaction.kt:132`）；分享入口绕过工厂（`ShareReceiverActivity.kt:60,68`）；`FileBasedMarkdownFile` 的 `context` 参数未使用。修法方向：模板方法＋I/O 缝（两实现共用算法骨架，SAF 进 JVM 测试——同时服务 TD-057 的测试）；删默认实现或改抽象；分享入口走工厂。优先级：中。
- **TD-067 复合操作的事务边界留在 UI 层**（B3；主＋测＋工三方收敛）：① 归档恢复（`ui/ArchiveRestore.kt:66-104`）；② 归档并清空——读源、写归档、清空三次独立持锁（`ui/ArchiveFlow.kt:114-131,146`），「归档失败绝不清空」只有决策映射被测试，生产编排无测试；③ 旧数据迁移读与写跨两次持锁，且每次主界面进入组合都会重跑，并非「首启一次性」（`ui/MainScreen.kt:447-448`）。窗口均为毫秒级且需并发分享插入，现实难达。修法方向：归档清空改 util 级单锁函数并补编排测试；恢复随 TD-059 的批量接口；迁移收敛为真正的首启一次性。优先级：中。
- **TD-068 发布门槛「P0 全过」不可追溯**（B4①；测发现）：`architecture.md:554` 写「出口干净度：未做字符级检查」，`docs/plans/completed/v1.6.1-quality-plan.md:71-82` 却记「P0 全过✓」；TC-003/008/012/013/014/053/056/057/063 在 test-cases.md 之外零执行记录。修法方向：批次计划的任务门禁逐条落 TC-ID 执行状态与证据；出口干净度字符级检查补做一次。优先级：中。批次一。
- **TD-069 真机验收包与日常包是同一个 applicationId**（B4②；测发现）：验收直接打在真实笔记上（v1.6.1 计划记录了勾选打偏命中真实条目、脏草稿落盘等事故）。修法方向：`qa` 构建类型（`applicationIdSuffix`）隔离验收包与日常包。优先级：中。批次一（排首）。
- **TD-070 `EntryDeletionIntegrationTest` 空转却被列为 TC-007 的 JVM 主通道**（B4③；测发现）：`Appendo/src/test/.../integration/EntryDeletionIntegrationTest.kt:57-76` 三个用例都不调用生产删除逻辑。修法方向：改调生产 `deleteEntries`／`buildContentWithoutEntries`，或撤出 TC-007 的映射。优先级：中。批次一。
- **TD-071 首启引导文案承诺过宽**（B6；架发现）：`ui/MainScreen.kt:838`「这样重装应用后数据不会丢失」，但 v1.4 起移入主题的条目与全部归档在应用私有目录，卸载即清除（README「换机与备份」表述正确）。需求修订见 specs 111。优先级：低。批次一。
- **TD-072 分享回退后主界面的误导链**（B7；架发现；工佐证分享路径自身无误）：`ShareReceiverActivity.kt:63-67` 判 SAF 失效后清配置并写默认文件，主界面仍持旧 URI 的内存态；随后弹出的对话框（`ui/MainScreen.kt:1013`）说「数据仍在原文件中」，用户照提示重选原文件后，刚分享的笔记（在默认文件里）看不到了。违背 TC-057 第三断言。修法方向：主界面刷新时以 SP 为准对账存储模式，分享路径回退后同步切到默认文件、不弹失效对话框（与 TD-060 一并设计；需求条文见 specs 108「技术前提」）。优先级：中。批次一。

### 可后置

- **TD-073 导航参数二次解码**（主；字节码核实）：主题名含 `%XX` 时打不开（`MainActivity.kt:103,116,136,153`）。优先级：低。批次一（几行级）。
- **TD-074 崩溃残留的临时文件成幽灵主题；前缀清理可误删同前缀主题**（主＋工收敛）：`util/FileBasedMarkdownFile.kt:164-165` 临时文件以 `.md` 结尾，`data/TopicRepository.kt:165` 只按后缀识别，非空的删不掉；命名规则（`:82-93`）允许 `X.md.tmp` 作主题名，此时每次写主题 `X` 都会删掉它的整文件（需病态命名）。修法方向：临时文件不带 `.md` 后缀（或放独立子目录）＋清理用精确匹配。优先级：低。批次一（几行级）。
- **TD-075 `readAll()` 吞读失败的形态在 UI 层复发**（架构师发现；`refreshEntryCount` 一处为主＋测收敛）：`ui/MainScreen.kt:265-271` 外层 catch 把异常吞成空列表；`ui/ArchiveFlow.kt:146` 归档时误报「暂无可归档」；`ui/MainScreen.kt:1247,1267`、`ui/EntrySaveOps.kt:64` 复制／分享／查重时读失败误报「暂无内容」。违反 architecture.md §4.4 纪律（4 处反例）。修法方向：改 `readAllWithStatus`，读失败时出「读取失败」类反馈。优先级：中。批次一。
- **TD-076 启动路径 `initHeader` 未包异常**（主＋测＋工三方收敛）：`ui/MainScreen.kt:430-434` 在启动 Effect 里无 try；`util/FileBasedMarkdownFile.kt:96` 的 `createNewFile()` 无 try、`:165` 的 `createTempFile` 在 `return try` 之外——外部存储不可写或已满时首启即闪退（`data/TopicRepository.kt:242` 的创建主题已用 runCatching 规避同一隐患）。修法方向：启动 Effect 包异常并如实提示。优先级：低。批次一（几行级）。
- **TD-077 时区进程内冻结；时钟回拨或西向换时区后的时间戳接续**（主＋架＋工三方收敛）：`util/EntryParser.kt:43` 的 `timestampZone` 在类加载时冻结（换时区后须重启应用才生效，两行可修）；`nextTimestamp`（`:257-265`）取「当前时间」与「末条＋1ms」的较大者，时钟被误设到未来或向西换时区后，后续条目全部接续末条时间，直到真实时间追上。**用户裁定（2026-11-25）：单调策略保留**——界面列表按时间戳降序排（`ui/EntryListScreen.kt:124`），改「时间诚实」会使新条目掉到列表中部；只修冻结与 TD-034 截断，接续现象登记为已知约束（README）。优先级：低。批次一（冻结两行）。
- **TD-078 分享接收在配置变更重建时重复追加**（测＋工收敛；代码路径已核实、真机未实测）：`ShareReceiverActivity.kt:37-43` 不判 `savedInstanceState`，manifest 无 `configChanges`；存活窗口内（IO＋500ms）旋转／切深色／分屏会追加两次。修法方向：实例态旗标经 `onSaveInstanceState` 传递，重建时直接 finish。优先级：低。批次一（几行级）。
- **TD-079 畸形 Intent 致分享入口崩溃**（工；主复核）：`ShareReceiverActivity.kt:49` 的 `resolveIntentContent` 在 try（`:56`）之外；`EXTRA_TEXT` 放了无法反序列化的 Parcelable 时异常逃出 `lifecycleScope.launch`，进程崩溃（无数据影响）。修法方向：移入 try 或整体 runCatching。优先级：低。批次一（几行级）。
- **TD-080 `saveFileUri` 的 `takePersistableUriPermission` 无异常路径，且排在 `apply()` 之后**（工；主复核）：`data/FileRepository.kt:76-86`；调用点 `ui/MainScreen.kt:375/388/402` 均无 try。provider 不支持持久化授权或授权数超限时 SecurityException 直接崩溃，且 SP 已置 SAF 模式，重启后走 TD-060 的静默回退。修法方向：先取授权再写 SP，失败回滚并提示。优先级：低。批次一（几行级）。
- **TD-081 分享「文件」（仅 `EXTRA_STREAM`）写入的是 URI 字符串**（工在探查第 5 题附带；主复核）：`ShareReceiverActivity.kt:157-164`；specs 需求 1 只覆盖「文本或链接」，TC-055 把现行为钉为 P2。**用户裁定（2026-11-25）：改为拒绝并明确提示**——需求修订见 specs 109（TC-055 随动）。优先级：低。随批次一顺手。
- **TD-082 归档详情页路由参数为绝对路径**（主＋架收敛）：`MainActivity.kt:155-173`——文件不存在时整页空白（无 else 分支）；元数据靠组合期主线程整文件读重建。优先级：低。
- **TD-083 存储根解析重复且自愈不一致**（架）：`data/FileRepository.kt:31-39,159`、`data/ArchiveRepository.kt:40-60`、`data/TopicRepository.kt:142-174` 四处各自解析存储根；外部目录不可得时，主题有双目录合并自愈、归档只扫当前根、主文件静默换文件。优先级：低。
- **TD-084 写失败注入只在 Windows 成立**（测）：`Appendo/src/test/.../util/FileBasedMarkdownFileTest.kt:300` 等约 6 处用 `file.setWritable(false)`，POSIX 上不阻断 rename，用例在 Linux／macOS 上空转。优先级：低。批次一（测试修正）。
- **TD-085 死代码与死 import**（架）：`util/MarkdownFileOperations.kt:142` 的 `readAllForExternal` 无调用方；`count()` 只出现在调试日志；`ui/MainScreen.kt:94,102` 等 8 个死 import。优先级：低。批次一（顺手）。
- **TD-086 包依赖方向与职责混居**（主＋架收敛）：`data` 反向依赖 `ui`（`data/ThemePreferences.kt:8` 引 `ui.theme.ThemeMode`）；`util` 混居纯协议、文件 I/O、事务编排、Intent 启动器。优先级：低。
- **TD-087 `EntryKey` 内嵌全文导致选中集 Saver 需要容量守卫**（主）：`ui/StateSavers.kt:70` 起，100k 字符守卫并静默截断。优先级：低。
- **TD-088 源码与配置卫生两则**（工；主复核）：`util/EntryParser.kt:34` 的 `ISOLATION_MARKER` 是不可见字面量（建议写成 Kotlin 转义 `"\u200B"`；测试侧已有护栏）；`Appendo/src/main/res/xml/file_paths.xml:5-6` 把整个外部私有目录与 filesDir 都映射给 FileProvider，而唯一消费方只需要 `Appendo.md`。优先级：低。批次一（顺手）。
- **TD-089 文档与注释漂移批次**（主＋架＋测＋工）：
  - `architecture.md`：§2／§3.5／§6.3 仍写主题「左滑恢复」（v1.6.0 退役为改名）；§4.2（:340）恢复失败分支与代码不符、:338「文件不会损坏」；§7「androidTest 未写」与 TD-006 的阻塞前提已不成立（FileProvider 已有，`src/androidTest` 源集不存在）；§12 状态列滞后（移入／移出／转移、主题工作区仍标「未定向」；「最近全量实跑 2026-11-05」过期）；§6.1 称归档列表加载在 IO 线程（实际只有首次）；§4.4 纪律有 4 处反例；:318 句柄构造点清单漏 2 处；未注明发布形态是 debug 包。
  - `ui/CLAUDE.md`：「复制全部＝复制完整文件内容」、LinkEntry「timestamp 条目唯一 key」、「EntryListScreen 复用设计」缺工作区、`TopicListScreen` 行仍写左滑恢复。
  - `test-cases.md`：TC-034、TC-022「镜像算法腿」、§9「打开文件抛 FileUriExposedException」（TD-052 已修）、§0.2 文件级断言配方指向内部目录、TC-054 预期文案「无有效内容」与实际「未找到可追加的内容」不一致。
  - 源码注释：`util/MarkdownFileOperations.kt:77-79,131`、`util/EntryParser.kt:283,338`、`util/EntryKey.kt:7-8`、`util/SafMarkdownFile.kt:16-17`、`ui/MainScreen.kt:1246/1266`。
  - specs：需求 11「SAF `MODE_APPEND` 追加降级」已无对应实现（v1.1 起追加为整文件读改写）。
  - `Appendo/build.gradle.kts:21-24` 引用从未入库的 `proguard-rules.pro`（release 死配置，用户裁定删）＋`architecture.md` §7 注明发布形态。
  - 文档缺口：启动迁移会改写所选第三方 Markdown 文件（补隔离标记、换行归一），specs／README 未声明。
  - 优先级：低。批次一。

### 既有条目的关联注（不改原文）

- **TD-034 复核**：是确定性缺陷而非 flake——`nextTimestamp`（`util/EntryParser.kt:262-264`）用全精度 `now` 比较、按毫秒截断输出，同一毫秒内第二次追加必然得到相同时间戳；真机上单次追加超过 1 毫秒，实际影响主要在开发机。执行口径由「遇 flake 复跑」改为「随批次一修复（毫秒截断后比较）」。
- **TD-028 关联**：「同时间戳新旧两版并存」的后果（改错／删错条）由 TD-062 登记；并存本身（去重键 `timestamp|content`）维持现状。
- **TD-053 关联**：其触发条件（第三 Move 消费方出现）经 TD-065 的用户裁定提前为现在执行。
- **TD-006 关联**：阻塞前提（需 FileProvider）在 v1.6.1 已不成立；SAF 的 JVM 测试路径改经 TD-057／TD-066 的 I/O 缝方案重估。
- **TD-008 关联**：维持现状；工程师补工作区批删一处（`ui/TopicWorkspaceScreen.kt:215`），恢复路径随 TD-059 下放 IO。

---

## 架构评审批次一（数据完整性修缮）— 结项登记（2026-11-27）

> 编码完成于分支 `batch1-data-integrity`：JVM 366 / 0 失败 / 0 跳过，`assembleDebug` 与 `assembleQa` 成功。设计与计划见 `docs/design/data-integrity-design.md`、`docs/plans/completed/data-integrity-plan.md`。**真机验收尚未执行**——下表的「已修复」指代码落地＋JVM 覆盖，真机项的台账在计划 §3／§5。上文各条原文不改，状态以本节为准。（2026-11-30 更新：真机验收已执行，见文末「架构评审批次一 — 真机验收登记」。）

**已修复（代码落地＋JVM 覆盖）**

| TD | 落地 | 提交 |
|---|---|---|
| TD-057 | 回写失败不再报成功：恢复不了时标记保留、读按失败上报、写入中止、`.bak` 不被半写内容污染。全类改经 I/O 缝（`SafDocumentIo`），可在 JVM 上测 | 7a1903c |
| TD-058 | `SafMarkdownFile.releaseRecoveryFiles()` 先消费 `.pending`，恢复不了不删；`clearFileUri`／`saveFileUri` 改调它，消费不了也不中止切换 | 7a1903c、a04b1b0 |
| TD-059 | 接口新增 `appendMissingEntries`（单次持锁：一次读、按 key 去重、一次写，全有或全无）；`restoreFromFile` 在 IO 线程调用，按实追加数出 toast。「已追加 k/N」字面因全有或全无而不再需要 | 7a1903c、0a2541b |
| TD-060 | 主界面不再自动回退：失效态＋对话框，由用户选出口（specs 108） | ebd5353 |
| TD-061 | 「重选文件」改 `OpenDocument` 契约。真机定向验证（TC-110、TC-111④）待执行 | ebd5353 |
| TD-062 | 单条编辑／删除按 `EntryKey` 寻址（specs 110）；按 key 未命中＝失败，不降级 | 535a936、09a9baa |
| TD-067 | ① 恢复随 TD-059 下放；② 归档并清空改 `util.ArchiveTransaction` 单次持锁，生产编排有 JVM 测试；③ 迁移的读与写并入同一次持锁——「每次进入主界面重跑」维持（以当前文件是否需要为准；一次性旗标会让之后换入的旧格式文件失去迁移） | 0a2541b、ebd5353 |
| TD-068 | 出口干净度字符级检查落地（`ExportFormatTest`）；本批门禁逐条落 TC-ID 与证据（计划 §5）。历史批次的执行记录不追补 | fbd0c12 |
| TD-069 | `qa` 构建类型（包名 `.qa` 后缀、应用名「Appendo QA」）。装机冒烟 TC-120 待执行 | 65bb61e |
| TD-070 | `EntryDeletionIntegrationTest` 重写为直调生产 `deleteEntry` | 09a9baa |
| TD-071 | 首启引导首句按 specs 111 | ebd5353 |
| TD-072 | 主界面不缓存存储模式：`storageConfig()`／`openCurrentDocument` 取用点；分享回退后读成功即解除失效态、不弹框 | a04b1b0、ebd5353 |
| TD-073 | 导航接收侧去掉二次解码 | fd8533b |
| TD-074 | 临时件改 `<名>.tmp_<n>.tmp`，清理改精确匹配 | 7a1903c |
| TD-075 | 复制／分享／归档／列表刷新／重复计数／迁移读取一律 `readAllWithStatus`；读失败反馈「读取失败」或进失效态 | 0a2541b、ebd5353、5e41560 |
| TD-076 | `initHeader` 失败返 false、启动路径不再抛出；建临时件已在内部 try | 7a1903c、ebd5353 |
| TD-077 | 时区每次写入时读取；时钟回拨后的接续登记为已知约束（specs 112、README） | 535a936 |
| TD-078 | `savedInstanceState` 非空即收尾，不重复追加；回执经主线程 Handler 投递，重建不丢 | f32e9ea |
| TD-079 | 读 Intent 兜异常，按「未找到可追加的内容」处置 | f32e9ea |
| TD-080 | `saveFileUri` 先校验后提交（`switchFileGuarded`），失败回滚授权并提示 | a04b1b0 |
| TD-081 | 仅文件分享不接收（specs 109） | f32e9ea |
| TD-085 | 删 `readAllForExternal`、`count()`、时间戳版重载、`findEntryBounds`／`buildDeletedLines`、`decideRecovery`；主源码树的死 import 清零 | 09a9baa、ebd5353、fd8533b、15b0468 |
| TD-088① | `ISOLATION_MARKER` 写成 Kotlin 转义 | 535a936 |
| TD-089 | 文档与注释漂移：`architecture.md`、README、CHANGELOG、test-cases、源码注释已随批修订；specs 需求 7、11 加就地注；包级 `CLAUDE.md`（主包／util／data／ui／test）于 2026-11-27 经用户同意后重写（根 `CLAUDE.md` 无需改动）；包级 `README.md`、`CODINGRULES.md`、`saf-poc-spike.md` 与历史设计文档的替代指针同日补齐 | ce500a9 及 2026-11-27 的文档清理提交 |

**部分落地**

- **TD-063「当前文档」无唯一归属**：批次一顺带落了轻方案的取用点（`data/StorageConfig.kt` 的 `storageConfig()` 与 `openCurrentDocument`），删掉主界面三个 `remember` 与工作区快照。「写后通知补 mtime」与 `executeMove` 并入 `MoveFlow` 留批次二。
- **TD-066 存储双实现的接口与骨架问题**：SAF 的 I/O 缝是模板方法的第一块砖，`SafMarkdownFile` 已可在 JVM 上测；接口默认方法、`existsCheckDefinitive`、分享入口绕过工厂、事务靶判具体类、`FileBasedMarkdownFile` 未用的 `context` 参数均未动。

**评估后不做**

- **TD-088② FileProvider 路径收窄到 `Appendo.md`**：`<paths>` 的 `path` 语义是目录，把单个文件当根会生成 `…/<文件名>/` 形态的 URI、失去文件名段；而暴露面本身很小（provider 不导出、只对显式授予的单个 URI 放行、无前缀授权）。理由记在 `architecture.md` §8.3 与设计 §5。

**未动（不在批次一范围）**：TD-064、TD-065（批次二）；TD-082、TD-083、TD-086、TD-087；TD-084（跨平台注入点应落在 I/O 缝上，随批次二）。

**新登记**

- **TD-090 恢复件文件名的哈希碰撞未防护**（批次一设计评审发现）：`.bak`／`.pending` 按 `uri.hashCode()` 命名，两个不同 URI 同哈希且其一留有未消费恢复件时，恢复件互串（概率约 10⁻⁹ 量级）。修法方向：文件名改用 URI 的完整摘要（如 SHA-256 前 16 位），升级时清理旧名恢复件。优先级：低。随批次二存储重构处理。
- **TD-091 SAF 软恢复不具备断电安全**（批次一设计评审发现；**已修**，残余如下）：此前 `.bak` 不 fsync、不记字节数，断电可能留下「标记在、备份没落盘」，下次启动把空或半截备份盖回主文件。现按「备份落盘 → 带字节数的标记落盘 → 写主文件 → 删标记」写入，回滚前核对字节数（提交 7a1903c）。残余：① 断电与内核崩溃无法实测，正确性靠状态论证（`architecture.md` §4.2）与 `SafMarkdownFileTest`；② 目录项落盘失败（`Os.fsync` 报错被忽略）时仍有「标记没留住、主文件写到一半」的窗口，没有更底层的手段；③ 恢复不了的失效态不自愈。优先级：低（已知边界，README 已声明）。
- **TD-092 旧版本残留的 `.tmp_<随机>.md` 孤儿临时件不按新规则清理**：新命名是 `.tmp_<n>.tmp`；旧形态恰是合法主题名的形态（如 `X.md.tmp`），不能按前缀清。仅升级前发生过写中断才存在，用户可手动删。优先级：低。
- **TD-093 SAF 写入协议的断电安全有一个未验证的前提**（2026-11-27 文档清理时发现）：协议按「备份落盘 → 标记落盘 → 写主文档 → 删标记」执行，三态论证默认第 3 步主文档的写入已经落盘；而 `AndroidSafDocumentIo.write` 对 `sync` 失败一律忽略。本机存储类 provider 上 `sync` 生效，前提成立。`sync` 不生效的 provider（经管道或代理描述符承接写入的云盘）上，标记删除后断电，主文档可能停在旧内容或半写状态，且没有标记可回滚；进程被杀不受影响（写入中途标记还在）。未实测，取决于 provider 行为——由 TD-005 的 PoC 回答（已补问「描述符是普通文件还是管道」）。修法方向：描述符是普通文件而 `sync` 失败时按写失败处理（保留标记）；是管道则维持现状，由 provider 自行保证。优先级：低（当前使用场景为本机存储；README 已补前提）。

### 存量条目复核（2026-11-27，文档清理时逐条对照代码；原文不改，状态以本表为准）

| TD | 现状 |
|---|---|
| TD-003 Robolectric 不可用 | 环境限制不变，影响已减半：SAF 存储逻辑经 I/O 缝在 JVM 上测（`SafMarkdownFileTest`），界面与真实 provider 的行为仍靠 qa 包真机验证 |
| TD-005 SAF PoC 待填 | 未动：`docs/background/saf-poc-spike.md` 的代码描述一节 2026-11-27 已按现行实现更新，并补问「写入描述符是普通文件还是管道」；结论仍待真机。它同时决定 TD-093 的前提在哪些 provider 上成立 |
| TD-006 SAF instrumented 测试待补 | ✅ 关闭：阻塞前提（FileProvider）早已不成立；存储逻辑的测试需求由 I/O 缝＋JVM 覆盖满足，`src/androidTest` 源集未建，也不再需要为 SAF 存储逻辑而建 |
| TD-008 onClick 主线程 I/O | 范围缩小：归档恢复、归档并清空、旧数据迁移已下放 IO；仍在主线程的是追加／删除／更新／复制／分享（两宿主）与归档页操作后的重载 |
| TD-009 .bak 文件驻留 | 维持，已有出口：切换数据文件或回退默认且恢复件可消费时清理（`releaseRecoveryFiles`）；消费不了的最多每个 URI 两件 |
| TD-020 ② 重复时间戳语义零覆盖 | ✅ 关闭：按 `EntryKey` 寻址后有专门用例（`FileBasedMarkdownFileIntegrityTest`、`EntryDeletionIntegrationTest`）。同条 ④（rename 失败退化分支的注入式测试）仍无 |
| TD-030 `count()` 与 `countEntries` 重复 | ✅ 关闭：接口的 `count()` 已删（无调用方），计数只用 `EntryParser.countEntries` |
| TD-031 「全删 × 空内容区域」无专门用例 | ✅ 关闭：`EntryDeletionIntegrationTest.deleteLastRemainingEntry_leavesHeaderOnlyFile`（全删归一化为纯文件头） |
| TD-034 `nextTimestamp` 亚毫秒重复 | ✅ 已修（2026-11-26）：比较前截断到毫秒，`EntryParserIntegrityTest` 钉死 |
| TD-035 `concurrentAppend` flake | 未动（负载相关，遇 flake 复跑） |
| TD-037 空主题详情「此归档为空」文案 | 失效：主题详情页已由工作区承接（v1.5），不再有这条路径 |
| TD-038 空源 toast「归档为空」名词偏 | 失效：主题页左滑恢复已退役（v1.6.0），「归档为空，无需追加」只在归档恢复出现，名词相符 |
| TD-041 test 目录 CLAUDE.md 清单滞后 | ✅ 关闭：2026-11-27 重写，收录全部 33 个测试类 |
| TD-045 `TopicMoveDialogs` KDoc 旧序失真 | ✅ 关闭：2026-11-27 改为「N 条 · 创建时间」 |
| TD-046 A8 相关注释措辞校准 | 未动（低优先） |
| TD-047 主包 CLAUDE.md 路由清单陈旧 | ✅ 关闭：2026-11-27 重写 |
| TD-056 归档恢复去重镜像腿 | 补注：当时以 `selectRestoreAdditions` 纯函数收口，测试仍不触达生产写入；2026-11-26 起测试直调 `appendMissingEntries`／`restoreFromFile`，`selectRestoreAdditions` 已删 |

**自 `topic-move-handoff.md` 转入的待办**（该快照 2026-11-24 写于 v1.6.1 发布后，2026-11-27 归档到 `completed/`，2026-12-02 删除——续接入口早已被取代，git 有档）

- **用户数据裁定（2026-11-24 起，仍待裁定）**：主文件原有 4 条真实笔记，其中两条（11-17 addyosmani、11-20 poteto 链接）于 2026-11-23 夜经应用内路径被删（疑为用户手动），现存 2 条。完整 4 条的备份在开发机 `D:/tmp/main-before.md`（2026-11-27 核对仍在）。是否恢复待用户裁定，**勿擅自回写**。（**已裁定，2026-12-03 结案**：不回写，旧备份 `D:/tmp/main-before.md` 已删。）
- **真机降级腿**（JVM 主判／论证在案，配方受限）：TC-043b（并发注入）、TC-104／105（进程死亡配方被 ROM 拒）、TC-106、TC-095b、TC-098b；TC-097b 自 2026-11-26 起有 JVM 主通道（`ArchiveTransactionTest`）。目检项：振动触感、深色标题行可读性、长按复制粘贴核对无隐形字符、首字标颜色观感、「不保留活动」下草稿恢复。（2026-11-30 更新：TC-104／105 已在本机执行并通过，见文末。）

---

## 架构评审批次一 — 真机验收登记（2026-11-27、2026-11-30）

> 真机验收已于 2026-11-27、11-30 执行（RMX3560／Android 14，全程 qa 包）。逐例结论与证据位置在 `docs/plans/completed/data-integrity-plan.md` §4／§5。本节登记验收中新发现的问题，**均未修**——按「先方案、经确认再编码」的规矩，是否并入本批次待用户裁定；上文「待执行」「待真机」「配方受限」的字样以本节为准。（2026-12-01 更新：本节新登记的三条已修——代码落地＋JVM 回归通过；2026-12-02 真机回归通过；见文末「架构评审批次一 — 验收缺陷修复」。）

**真机验收补齐的条目**（上文结项登记原文不改，状态以本节为准）

| TD | 真机结论 |
|---|---|
| TD-060、TD-072、TD-075（主界面失效态与读失败反馈） | ✅ 界面腿①~⑤全过（文件移走触发）：冷启动弹框、配置保留；关闭后面板可见、无假空态；失效态下追加失败并重弹、草稿保留；恢复访问后回前台即恢复；流程在途时进入失效态自动退出多选并关流程。失效对话框的「重选文件」「回退默认」两个出口均过；TC-124 四个读类动作均「读取失败」 |
| TD-061（「重选文件」改 `OpenDocument` 契约） | ✅ 重选同一文件逐字节不变（菜单路径 TC-111④、失效对话框路径各过一遍）；回退默认后经菜单选回原文件（TC-111⑤） |
| TD-069（qa 构建类型） | ✅ 装机冒烟过；验收前后日常包内部文件与数据文件的大小、sha256、修改时间逐项不变 |
| TD-078（配置变更不重复追加） | ✅ 分享后 0.05 秒切系统深色：接收 Activity 被重建，回执 1 次、只追加 1 条（窗口可稳定命中，不再算「难以命中」） |
| TD-059、TD-067（归档恢复与归档事务） | ✅ 正常路径真机过（「已追加 1 条（跳过 4 条已存在）」、归档并清空、只归档）；失败分支仍由 JVM 覆盖 |
| TD-062、TD-070（按 key 寻址） | ✅ 主界面与工作区：所点那条生效、另一条与其余条目逐字节不变；完全相同的重复条目一并删除（含自定义目录文件） |

「真机降级腿」清单更新：TC-104／105 已在本机执行并通过（`run-as <qa 包> kill -9 <pid>` 可行——此前「被 ROM 拒」说的是 `am kill` 与 `WRITE_SECURE_SETTINGS`）；仍是降级的只剩 TC-043b、TC-106、TC-095b、TC-098b，以及本机构造不出的 TC-103 与 TC-104「不保留活动」腿。

**新登记**

- **TD-094 「移入主题」目标选择框经 Activity 重建后目标列表为空**（2026-11-30 真机发现；存量缺陷，main 同样存在，非本批次引入）：多选后点「移入」，目标选择框开着时切系统深浅（Activity 重建），对话框与流程步都恢复，但列表里只剩「新建主题…」，不自愈，取消重开后恢复。原因：`MainScreen.moveTopics` 是普通 `remember`，只在 `openMoveFlow()` 里加载一次（`ui/MainScreen.kt`）；td-051 设计 §3.3 把它列在「不保存（重载/重推导）」，却没有对应的重载。与 v1.6.1「移入流程过重建不丢」的承诺有一处缺口（`architecture.md` §6.4 已注）。影响：TC-102 的目标选择步只验到「对话框恢复」。修法方向：目标选择步进入组合且列表为空时重载（`LaunchedEffect` 调 `topicRepository.listTopics()`），不动 Saver。优先级：中（有绕行：取消重开）。**待用户确认后修**。
- **TD-095 SAF 软恢复的提示在冷启动时可能丢失**（2026-11-30 真机发现；存量缺陷，main 结构相同，非本批次引入）：回滚本身每次都发生——写入窗口内杀进程 8 次（主文件没动／被截成 0 字节／已整份写入新内容三种落点）＋摆出「标记在、备份在」状态重拉 10 次，主文件都回到写前字节、`.pending` 删除、之后追加正常；但提示「检测到上次异常退出，已从备份恢复，请检查近期改动」18 次只出现 4 次。原因（读码结论，未加日志实证）：启动期 `MainScreen` 的 `LaunchedEffect` 里有两个并发读数据文件的协程——列表刷新 `refreshEntryCount()`（读到 `recovered` 才提示）与旧数据隔离迁移（紧跟着 `launch`，经 `readAllWithStatus()` 同样会触发回滚，但不看 `recovered`）；谁先持 `FileOperationLock` 完成回滚不确定，迁移先读到时提示被吞。影响：TC-013 真机腿的「提示」判据未通过（JVM 主通道不受影响——`SafMarkdownFileTest` 只钉恢复逻辑，不钉界面映射）；丢的是「最近一次写入已回滚」的告知（specs 46 的承诺）。修法方向（二选一，倾向前者）：① 提示与「谁完成回滚」解耦——回滚成功时置一个待提示标志（进程内即可），列表刷新时见到就提示并清除；② 串行化启动期读取——迁移等首次刷新完成后再跑。两者都应补一条用例钉住「迁移先读到也提示」。优先级：中。**待用户确认后修**。
- **TD-096 主题归档文案在设计、实现、用例三处不一致**（2026-11-27 真机发现，2026-11-30 核对）：① toast——specs 103 说「字面设计定」，设计 §7 定的是「已备份并清空主题「X」，可在归档管理查看」，实现一致；用例 TC-097 原写「已清空，可删除空主题」，已于 2026-11-30 订正。② 确认框正文——设计词条表是两条（「将备份并清空主题『X』的 N 条」／「将备份主题『X』的 N 条（条目保留）」），实现自 v1.6.0（`6fc695a`）起两路共用「将备份主题「X」的 N 条。」，「归档并清空」那一路的正文看不出会清空。③ `Microcopy.TOAST_TOPIC_CLEAR_GUIDE` 自 `6fc695a` 起没有调用方。**待用户裁定**：按设计恢复两条正文并删掉死常量，或在设计文档追加注认可现状（用例字面随之再订正）。优先级：低（文案）。

**复现的既有观察项（不新增登记）**：编辑文件末条会裁掉它的尾部空行与分隔线、删除靠后的条目会留双 `---` 尾（v1.6.1 的 F1 观察项／TD-002；写侧算法与 main 逐字节相同，解析不受影响）。

---

## 架构评审批次一 — 验收缺陷修复（2026-12-01）

> 用户 2026-12-01 裁定「按照你的建议修复」后，在同一分支 `batch1-data-integrity` 上修复上一节新登记的三条；每条先写能复现的用例、再改代码，一条一个提交。JVM 回归 2026-12-01 通过；**真机回归 2026-12-02 通过**（RMX3560／Android 14，qa 包＝`8308214` 构建；逐条证据在计划 §4／§5）。上一节三条原文不改，状态以本节为准。

**已修（代码落地＋JVM 覆盖＋真机回归）**

| TD | 落地 | 提交 |
|---|---|---|
| TD-094 | 流程步恢复后补「不保存」的两样数据：`MoveFlowRestore`（纯函数——`needsTopics`／`settle`／`sameNameTopic`，同名判定直接走创建时的 `TopicNameRules.validate`）＋`MoveFlowRestoreEffect`（两宿主在对话框栈之前调用：列表不在就重载、同名指路步缺同名对象就按命名草稿重推导）。连带修掉同一根因的另一个表现——恢复到同名指路步时指路框显示「已存在同名主题“”」：`SameNameDialog` 改收可空的同名对象，为空不弹；重推导不出（主题已不在）则流程回命名步，草稿保留。不动 Saver | 607eb15 |
| TD-095 | 提示与「哪次读完成了回滚」解耦（当时列的两个方向里的前者）：`SafMarkdownFile` 在回滚完成时于进程内记一笔，`ReadResult.takeRecoveryNotice()` 供列表刷新取用——本次读完成了回滚、或此前有一次回滚没被带走 → 提示，取到即清（一次回滚只提示一次）。拒绝回滚／回写失败不记提示。标志按进程记、不分数据文件：切换文件或回退默认的瞬间恰好由 `releaseRecoveryFiles` 完成回滚时，提示落在切换后的那次刷新上（如实——确有一次回滚，提示语本就不点名文件） | 174a284 |
| TD-096 | 按当时列的两个选项里的第一个——恢复设计的两条正文：主题侧归档二选一框两路各带一句说明、紧贴各自的按钮，「归档并清空」上方「将备份并清空主题「X」的 N 条。」、「只归档，保留列表」上方「将备份主题「X」的 N 条（条目保留）。」；哪一句配哪个按钮只由 `topicArchiveBody` 定。`dlgTopicArchiveBody` 拆成设计里的两个函数；删 `TOAST_TOPIC_CLEAR_GUIDE`（落码起就没有调用方）。主界面侧的二选一框不变 | cc25407 |

JVM 366 → 382 / 0 失败 / 0 跳过（TD-094 ＋8、TD-095 ＋5、TD-096 ＋3；三个提交各自的树上全量重跑 374／379／382）。

**真机回归（2026-12-02）**

| TD | 真机结论 |
|---|---|
| TD-094 | ✅ 两宿主（主界面「移入」、工作区「移入其他主题」）× 两步（目标选择、同名指路）× 两种恢复（uiMode 重建、进程死亡重拉）共 8 条腿全过：恢复后目标列表补齐、指路框主题名完整；同名草稿用大小写不同的名字，重推导出的也是已有主题 |
| TD-095 | ✅ 写入窗口内杀进程 3 次（新内容已整份写入／主文件被截成 0 字节／还没动三种落点）、人为摆出中断状态冷启动 6 次、分享接收走写路径 3 次：回滚 12/12、提示 12/12（修复前提示 4/18） |
| TD-096 | ✅ 工作区归档框两路各一句、紧贴各自的按钮；「只归档」的结果与 toast 不变；主界面归档框不变 |

**TD-096 为什么按「恢复设计两条正文」修**：验收报告里确认框正文的取舍是留给用户的（「这条需要你定按哪边走」），用户随后的指示只有一句「按照你的建议修复」三条。于是按「冲突时以需求文档为准」定：specs 102(g) 与 103 明文要求二选一框正文写明清空（「确认框明示『将清空 N 条』」）；另一个选项——在设计文档追加注、认可共用的中性正文「将备份主题「X」的 N 条。」——等于改需求，要走需求变更确认，不能借那一句指示带过。若用户本意是后者，改回去只需一个提交加一条 specs 修订。

**TD-095 的连带（可感知）**：写路径（分享接收等）读前完成的回滚此前完全无人提示，现在由之后的下一次列表刷新提示（2026-12-02 真机验过：分享接收的回执时不出恢复提示，进主界面时出）。

**遗留（未动，待用户裁定）**：specs 103 把「清空成功 toast 指路（『已清空，可删除空主题』类）」列为批量清理的配套，工作区补全设计 §7 也列了这条常量，但它从未接线——主题侧「归档并清空」的成功反馈只有归并的一条「已备份并清空主题「X」，可在归档管理查看」，不提示空主题可删（主题页上空主题的副文案「空」承担这处可发现性）。本次只删了死常量；补这条指路、还是在 specs 加注作废，是产品取舍。建议后者（单条 toast 原则，且已有「空」副文案）。

**裁定（2026-12-02）**：用户指示「按你的建议执行」——作废。specs 103 已加就地注，工作区补全设计 §7 词条表加注；不补这条 toast，成功反馈仍只有「已备份并清空主题「X」，可在归档管理查看」一条。

---

## 架构评审批次二「当前文档单点归属与存储重构」 — 结项登记（2026-12-07）

> 设计 `docs/design/batch2-refactor-design.md`（v0.2，2026-12-04 三方评审修订、2026-12-07 用户定稿——§13 Q1~Q6 全按建议）；计划 `docs/plans/completed/batch2-refactor-plan.md`；分支 `batch2-refactor`，S1~S8 每步独立提交、全量 JVM 先绿后进（382 → 433 / 0 / 0 / 37 类）。真机受影响面回归（计划 S10）待执行——本节只登记代码与 JVM 落地；上文各条原文不改，状态以本节为准。

**已修（代码落地＋JVM 覆盖）**

| TD | 落地 | 提交 |
|---|---|---|
| TD-063（余项）＋TD-064 | 写后通知收口到句柄：`BaseMarkdownFile` 构造参数 `onWritten`＋单点 `notifyWritten()`（runCatching 隔离，回调异常不逆转写结果）；`openCurrentDocument(context, repository, config)` 成唯一取用点并注入 `setFileLastModified`——主源码该键的调用方只剩取用点一处；9 处手工刷新调用全拆（MainScreen 6、工作区 1、归档恢复 1、分享 1），三处「清键＋显式刷新」保持不动 |`5dd081b`（S7） |
| TD-065 ②③ | `CoroutineScope.executeMove` 返 `Job?`（launch 前同步防重入与动词校验、发起时捕获 useSaf 与 targetName（Δ3）、**取消不复位 executing** 守 TD-051、firstMoveGuide 异常隔离）＋`reconcileAfterReload` 四步对账纯函数（含 KEEP_RETRY 格）；两宿主接线；`MultiSelectTopBar.onMoveIn` 改可空缺省。①（状态收类）维持后置裁定 |`865aeb5`（S8） |
| TD-066 ① | `BaseMarkdownFile` 模板基类：5 个读—改—写算法＋append/readAll 只写一遍，锁收口 final 模板方法，子类只剩 `*Locked` 协议钩子；SAF `readForWrite` 恢复不了时短路（不多调一次主文件读） |`d961b1c`（S4） |
| TD-066 ② | `appendEntry`／`readAllWithStatus` 的危险默认实现删除、改抽象成员 |`c1aaa8c`（S1） |
| TD-066 ③ | `existsCheckDefinitive` 删除；`documentIdentity`（`file:`/`saf:` 命名空间）＋`readExistingOrNull` 中性契约；事务步骤 ⓪③ 改写——护栏多认「两个 SAF 句柄同 URI」（Δ5 防御） |`9e0c72a`（S5） |
| TD-066 ④ | 分享入口失效分支合流到唯一取用点＋显式传默认 `StorageConfig`（消除清配置后并发切换的目标漂移竞态）；`MarkdownFileFactory` 收窄 `internal` 且 `onWritten` 无缺省值 |`5dd081b`（S7） |
| TD-066 ⑤ | `FileBasedDocumentIo` 9 原语（`createTemp`＋`writeAndSync` 拆分，缝对实现类零反向依赖）；`FileBasedMarkdownFile` 与 `ArchiveTransaction.run` 去 `context`（归档事务自此不依赖 Android） |`bb883f5`（S2）、`09da6e9`（S3） |
| TD-084 | 8 处 `setWritable(false)` 全部换 `FlakyFileIo` 确定性注入（拒 rename＋拒退化覆写＋计数防假绿，三平台一致）；测试源码 `setWritable` 清零、`assumeTrue` 仅剩 `TopicRepositoryTest` 一处 |`bb883f5`（S2） |
| TD-090 | 新名＝URI 字符串 SHA-256 前 8 字节 16 位小写 hex；`legacyPrefixFor` 兼容；`ensureConsistent` 两阶段判定（只读预检→清理→**至多一次**主文件回写，杜绝串联回写覆写成旧版）；`releaseRecoveryFiles` 双前缀契约；写成功后 `runCatching` 清旧名孤立 `.bak` |`9c2e219`（S6） |
| TD-020 ④ | rename 失败退化覆写成功：首个确定性用例（此前任何平台无覆盖） |`bb883f5`（S2） |

**顺带修复（Δ2，2026-12-07 用户裁定接受）**：移出方向「目标已写全、源删除失败」时主列表随即出现刚移出的条目——此前主文件变了却不刷新，要等下一次写入或冷启动。`MoveOutcomeMapping` 对 `SourceDeleteFailed` 两方向 `refreshMain` 均为 true；TC-047 已补步骤＋判据（`qa/test-cases.md` v1.4.0）。 **订正（2026-12-10 真机新旧对照）**：重构前包回到主列表同样立即可见移出的条目（主列表回栈时重新组合并重读文件），「要等下一次写入或冷启动」不成立；Δ2 的内部差异（这一支现在也触碰刷新键）属实但用户不能感觉到，定性改为等价。详见设计 §11 勘误。

**残余**：升级前用过、升级后不再访问的自定义目录，其旧名孤立 `.bak` 留在私有目录（不参与判定）；FileBased＋SAF 混合指向同一物理文件的同文档判定仍是既有局限（SAF URI 不透明）；宿主侧删除的 9 处手工调用无 JVM 用例，靠设计 §5 对照表与真机受影响面回归守底；写临时件中途失败的自清理已有确定性用例，生产实现内部 fsync 失败仍靠代码审读（设计 §14）。


## 架构评审批次二 — 真机验收登记（2026-12-08 ～ 2026-12-14）

> 受影响面 38 例在 RMX3560／qa 包上全部执行：37 例通过，TC-080（P1 性能）只有机检旁证、人眼走查未做；逐例结论与证据位置、过程注见 `docs/plans/completed/batch2-refactor-plan.md` §3／§5；脚本在 `qa/suites/batch2-refactor/`（收编说明见 `qa/README.md`）。验收期间没有发现产品缺陷——中止与订正都在脚本侧与环境侧。Δ2 的订正（顺带修复→等价）已记在上文批次二结项登记里。

**随验收新增（可后置）**

| TD | 内容 | 处置 |
|---|---|---|
| TD-097 | 断点续跑的恢复函数只经 `--restore-only` 演练验证，而演练从「上一腿刚过」的起点态出发；真实中断几乎都落在腿的中途。七份脚本已按「腿内被中断」逐份走查补强（配置变更组撤回 K1、S 组换回被换成目录的数据文件等）；真实续跑发生过四次（配置变更组、归档组（一）、自定义目录两组各一次），都接上了 | 可后置：做一轮「中断演练」（每腿中途杀进程再续跑）后结案 |
| TD-098 | `qa/lib` 的条目块正则（`entries_of`）会把应用删除靠后条目后留下的双 `---` 尾（TD-002）算进上一条的内容；批次二脚本改用应用解析器口径（`qa/suites/batch2-refactor/common.py` 的 `app_entries`）绕开 | 可后置：给 `qa/lib` 补应用口径的解析器并加一条能变红的自检 |
| TD-099 | `TopicMoveTransaction.move` 步骤 0 读 `source.documentIdentity`／`target.documentIdentity` 未包 `runCatching`，且 `FileBasedMarkdownFile.documentIdentity` 只 `catch (IOException)`——理论上 `File.canonicalPath` 抛非 `IOException`（如 `SecurityException`）会逃出 `move()`（旧版用 `runCatching { … }.getOrDefault(false)` 兜全部异常）。2026-12-14 `/code-review` 发现；私有目录触发概率极低，未为它打破已验收构建 | 可后置：下批在 `TopicMoveTransaction` 步骤 0 改为 `runCatching { … }.getOrNull()`（或 `documentIdentity` 兜 `Exception`）并补单测 |
| TD-100 | 批次二 S7 拆除手工刷新后残留 2 处过期 KDoc：`ui/TopicWorkspaceScreen.kt` 顶注释仍提「移出方向 setFileLastModified」、`ui/MainScreen.kt#runArchiveAction` 注释仍写「主文件 mtime 键仅主界面触碰」（另 `ui/ArchiveFlow.kt#runArchive` 可补注「主题归档不写主文件」防误读）。2026-12-14 `/code-review` 发现 | 可后置：下批顺手更新注释（`src/main` 本批保持与已验收构建逐字一致） |

**环境事实（换机、换 ROM 先核对；详见套件 README「这台 ROM 上的环境事实」）**：`cmd uimode night` 之后切回 `custom_schedule` 不重算（两步还原）；`screenrecord` 段错误（连拍＋帧计数代替）；`uiautomator dump` 一份约 3 秒（「第一眼」读数天然滞后十几秒）；手机自动来消息可能把别的应用顶到前台——护栏会中止，等空闲后从断点续跑。

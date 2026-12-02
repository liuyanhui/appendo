# 数据完整性修缮设计（架构评审落地·批次一）

> **状态**：已实施（2026-11-27 编码完成；2026-11-30 真机验收已执行——逐例结论见计划 §5，与本设计直接相关的结论见 §7.1；验收发现的三条缺陷 2026-12-01 修复、2026-12-02 真机回归通过，见 §7.2）——评审修订稿的十条修订已全部落码，设计所写与实际落地的出入见 §7。按用户委托进入编码
> **归属**：2026-11-25 四角色架构设计评审的落地批次一。评审记录 `docs/plans/completed/arch-review-handoff.md`（§4 落地顺序、§10 收敛表；2026-12-02 归档）；债务 `docs/plans/debt-tracker.md` TD-057~089；需求修订 `docs/specs.md` 第 17 章（108~112）。
> **计划**：`docs/plans/completed/data-integrity-plan.md`（与本设计同批制定，2026-12-02 归档）。
> **代码基线**：v1.6.1 `4b82650`（下文行号均指该提交）。

| 日期 | 变更人 | 摘要 |
|---|---|---|
| 2026-11-26 | Yiyue + Claude | 初稿（读码实证＋方案选型＋设计细节＋测试设计） |
| 2026-11-26 | Yiyue + Claude | **评审修订**（单路子评审，10 项全部采纳，逐条经主评审员对照代码复核）：①SAF 写入协议补断电安全（`.bak` 先落盘、标记记备份字节数、回滚前核对）②接口签名改 key 改为「先加重载、后删旧版」，保证每个提交可编译 ③归档事务增「源读失败」并反馈「读取失败」④追加失败重弹回到 specs 108(c)(ii) 字面（含「添加到日历」路径），层叠方式定为收起输入框 ⑤切换时旧文件恢复件消费不了不中止切换 ⑥⑦⑧⑨MainScreen 漏列的三处（「打开文件」与移入映射的配置读点、失效时退出多选并关闭移入流程、刷新前建文件）补入 ⑩完全重复条目删除时确认框注明条数 |
| 2026-11-27 | Yiyue + Claude | **编码完成，追加 §7 实施记录**（不改前文）：设计所写与实际落地的九处出入，以代码为准；状态改「已实施，真机验收待执行」 |
| 2026-11-30 | Yiyue + Claude | **真机验收回填**（不改前文）：追加 §7.1 记与本设计直接相关的三条结论；状态改「已实施，真机验收已执行」。验收新发现的三条问题登记在 `debt-tracker.md` 文末（TD-094／095／096），均未修、待裁定 |
| 2026-12-01 | Yiyue + Claude | **验收缺陷修复随记**（不改前文）：追加 §7.2——§7.1 所记「设计没覆盖的一处」（TD-095）已按「提示与谁完成回滚解耦」修复；TD-094、TD-096 的修复不属本设计，见 `debt-tracker.md` 文末 |
| 2026-12-02 | Yiyue + Claude | **归档随记（不改前文）**：批次一计划与评审记录归档到 `completed/`，状态行补验收缺陷修复的真机回归（2026-12-02 通过）；路径指针随动 |

**权威输入**：specs 第 17 章（需求）＞ `debt-tracker.md` TD-057~089（缺陷事实）＞ `docs/architecture.md` §3/§4（现状）＞ `docs/test-cases.md` v1.2.2（判据）＞ `CODINGRULES.md`（编码纪律）。

**范围冻结**：只覆盖 handoff §4「批次一」清单 1~8。批次二（TD-063~066「当前文档单点归属」）与 TD-082/083/086/087 不进本设计。设计中新发现的问题二分处理：与在改模块同链且不改需求的，顺手修并标「顺带」；其余登记不修（§5）。

---

## 1. 问题与机理（读码实证）

### 1.1 SAF 软恢复链（TD-057、TD-058）

`util/SafMarkdownFile.kt` 的恢复件是 `filesDir/appendo_saf_<URI哈希>_bak|pending`。

| # | 证据 | 后果 |
|---|---|---|
| a | `ensureConsistent()` `:108-125` 丢弃 `writeMain` 返回值，`writeMain` `:252-274` 吞异常返 false；回写失败仍在 `:118` 删 `.pending` | 半写的主文件被当「已恢复」读出；下一次写入 `safAtomicWrite` `:235-246` 把半写内容写进 `.bak`，唯一好副本丢失 |
| b | `clear()` `:213-215` 不消费 `.pending`，直接写文件头 | 残留 `.pending` 时清空后的下次读会从 `.bak` 把已清空的内容恢复回来 |
| c | `FileRepository.clearFileUri()` `:99`、`saveFileUri()` `:74` 无条件删恢复件 | 回退默认／改选文件／分享前回退都会删掉尚未消费的恢复件，半写状态再无恢复入口 |
| d | `safAtomicWrite` `:240` 写成功后 `pendingFile.delete()` 失败不处理 | 调用方被告知成功，下次读却回滚到 `.bak` |
| e | 全类直接依赖 `ContentResolver`／`DocumentFile`，无 JVM 测试 | a~d 的失败分支在 JVM 上无法验证（TD-003：Robolectric 不可用） |
| f | `:237` 写 `.bak` 不落盘，`:240` 删 `.pending` 也不落盘，恢复时不核对 `.bak` 是否完整（评审新增） | **断电或内核崩溃**后，标记可能先于备份内容留存；下次启动把空或半截的 `.bak` 写回完好的主文件，整份文件被清空且无法恢复。进程被杀不触发（页缓存还在），真机测试暴露不了 |

### 1.2 恢复循环与归档清空（TD-059、TD-067②）

| # | 证据 | 后果 |
|---|---|---|
| a | `ui/ArchiveRestore.kt:82-85` 循环丢弃 `appendEntry` 返回值，`:85` 直接用 `toAdd.size` 报「已追加 N 条」 | 写失败仍报成功；N 条 ×（整文件读＋写＋fsync）跑在 `onClick` 主线程（`:66`） |
| b | `ui/ArchiveFlow.kt:114-131`：读源写归档一次持锁，`sourceMd.clear()` 另一次持锁 | 两段之间分享入口可插入一条，随后被清空且不在归档件里；「归档失败绝不清空」只有决策映射被测试，生产编排无测试 |
| c | `archiveFile` `:146` 用 `readAll()`（吞读失败返空串） | 读失败被报成「暂无可归档的内容」 |

### 1.3 启动期 SAF 失效与配置真相（TD-060、061、072、080）

| # | 证据 | 后果 |
|---|---|---|
| a | `ui/MainScreen.kt:419-426` `isFileUriValid()` 一次为假即 `clearFileUri()` | 无提示永久回退默认文件；换机云备份恢复后必现 |
| b | 对话框「重选文件」`:1018` 与菜单「自定义目录」`:555` 共用 `CreateDocument` 启动器 `:371-381` | 新建契约：重选原文件得到新空文件，或被同名确认覆盖 |
| c | `useSAF`／`fileUri`／`defaultFile` 是 `remember` 缓存（`:134-136`），`getCurrentMarkdownFile()` `:201-203` 据此建句柄；分享路径回退后不清这份缓存 | 主界面继续拿旧 URI 建句柄，读失败后弹「数据仍在原文件中」的误导对话框（TD-072） |
| d | `FileRepository.saveFileUri()` `:71-87` 先 `apply()` 写配置、后 `takePersistableUriPermission` 且无 try；三个调用点 `:375/388/402` 均无 try | 选到只读文档时 `SecurityException` 直接崩溃，且配置已置 SAF 模式 |
| e | 读失败时 `RefreshGuard` 跳过刷新（`:220-236`），`entries` 保持初值空 | 失效态主界面呈「已收集 0 条／暂无收集内容」假空态 |

**顺带发现（同路径）**：切换到空文件后列表滞留旧内容。`createExternalFileLauncher` `:407-410` 只在 `!exists()` 时调 `initHeader()`，而新建的 SAF 文档 `exists()` 恒为 true，文件保持 0 字节；随后的刷新读到空白内容，被 `RefreshGuard`「空白且上轮非空→跳过」拦下，旧文件的条目一直显示到首次写入。选一个已有的空文件同理。

### 1.4 单条编辑与删除寻址（TD-062）

`EntryParser.findEntryBounds` `:340-354` 按时间戳命中首条；调用点 `ui/EntrySaveOps.kt:33`、`ui/MainScreen.kt:783`；工作区 `ui/TopicWorkspaceScreen.kt:629` 按时间戳在列表里取首条作删除目标。两处草稿归属 `lastEditedTs`（`MainScreen.kt:153`、`TopicWorkspaceScreen.kt:110`）与陈旧校验（`MainScreen.kt:246-252`、`TopicWorkspaceScreen.kt:155-160`）也按时间戳。最小复现见 specs 110。

### 1.5 读失败被吞（TD-075）

`ui/MainScreen.kt:1247/1267` 复制／分享用 `readAll()`，读失败报「暂无内容」；`:265-271` 外层 catch 把异常吞成空列表；1.2c 的归档误报。违反 architecture.md §4.4 纪律。

### 1.6 分享入口（TD-081、078、079）

`ShareReceiverActivity.kt:157-164` 把 `EXTRA_STREAM` 的 URI 字符串当内容写入；`:49` `resolveIntentContent` 在 try 之外，畸形 Intent 崩溃；`:37-43` 不判 `savedInstanceState`，配置变更重建追加两次。

### 1.7 小项

| TD | 证据 | 修法 |
|---|---|---|
| 073 | `MainActivity.kt:103,116`（`:136,153` 同型）`Uri.encode` 后又在接收侧 `Uri.decode` | 删接收侧解码 |
| 074 | `FileBasedMarkdownFile.kt:164-165` 临时件 `<名>.tmp_<随机>.md` 以 `.md` 结尾；清理按 `<名>.tmp` 前缀扫删 | 临时件后缀改 `.tmp`，清理改精确匹配 |
| 076 | `FileBasedMarkdownFile.kt:96` `createNewFile()` 无 try；`MainScreen.kt:433` 调用处无 try | 捕获返 false，由读失败面板如实呈现 |
| 077 | `EntryParser.kt:43` `timestampZone` 类加载时冻结 | 每次写入读取 |
| 034 | `EntryParser.kt:262-264` 全精度 `now` 比较、毫秒截断输出 | 先截断再比较 |
| 071 | `MainScreen.kt:838` 承诺过宽 | specs 111 字面 |
| 085 | `MarkdownFileOperations.readAllForExternal` 无调用方；`count()` 只出现在调试日志；MainScreen 8 个死 import | 删除 |
| 088① | `EntryParser.kt:34` `ISOLATION_MARKER` 是不可见字面量 | 写成 `"\u200B"` |
| 089 | 文档与注释漂移（清单见 debt-tracker） | 随批修订 |

### 1.8 测试与构建（TD-068、069、070）

发布包与验收包同一个 `applicationId`；`EntryDeletionIntegrationTest` 三个用例不调生产删除逻辑；出口干净度缺字符级自动断言。

---

## 2. 方案对比与选型

| 议题 | 备选 | 选型与理由 |
|---|---|---|
| 2.1 SAF 如何进 JVM 测试 | A 注入式 I/O 缝（只抽出「读／写／存在」三个动作）；B 模板方法（两实现共用算法骨架，TD-066 的方向）；C instrumented | **A**。A 只改 `SafMarkdownFile` 一个类即可覆盖 TD-057/058 全部失败分支；B 牵动两实现与全部调用点，属批次二；C 本环境不可跑且失败分支难构造。A 的缝正是 B 的第一块砖，不返工 |
| 2.2 切换／回退时恢复件怎么处置 | A 无条件删（现状）；B 永不删；C 先消费再删，消费不了就保留 | **C**。A 丢恢复入口；B 的 `.bak` 可达整份笔记体量，长期堆积不可控；C 的文件名按 URI 派生，保留下来的恢复件在重新选回该文件时由下次读取自愈，有自然出口 |
| 2.3 批量恢复的失败语义 | A 逐条写、失败报「已追加 k/N」；B 单次持锁一次写，全有或全无 | **B**。归档恢复本就是一次逻辑动作，拆成 N 次整文件写只制造中间态；B 下「部分失败」不存在，失败即一条未追加，可原样重试。TD-059 的「k/N」字面因而不需要 |
| 2.4 归档并清空的事务边界 | A 保持 UI 层两段；B util 级单锁函数，UI 只做映射与善后 | **B**。B 让「归档失败绝不清空」第一次可被生产路径的测试钉住 |
| 2.5「重选文件」契约 | A `CreateDocument`（现状）；B `OpenDocument` | **B**。只有 B 满足 specs 108(a)「只选、不新建、不覆盖」 |
| 2.6「来路可回」形态 | A 菜单新增「打开已有文件」项；B 「自定义目录」改为二选一（打开已有文件／新建文件） | **B**。菜单不多一项；「自定义目录」现在的行为（直接新建）对用户不可预期，改成先选方式 |
| 2.7 存储配置的真相来源 | A 保留三个 `remember` 镜像并在每个写点回写；B 每次取用重读持久化配置，删掉三个 `remember` | **B**。specs 108 技术前提要求「界面缓存不得作为判定依据」；A 的回写点正是 TD-063 数出的六处手工维护。B 是批次二轻方案的取用点本身，先落不返工 |
| 2.8 读失败的界面处置 | A 只给 SAF 模式做失效面板；B 默认模式读失败也走面板（文案与出口不同） | **B**。「读失败不得呈空态」是既有原则（16.D 修订注一②、TC-041），默认模式没有理由例外；多出的只是一句文案和一个重试按钮 |
| 2.9 单条寻址的接口形态 | A 新增 `deleteEntryByKey`／`updateEntryByKey`，保留旧方法；B 原签名改按 `EntryKey` | **B，分两步落**。A 把有缺陷的入口留在接口上，迟早有人再调；B 让全部调用点与测试在编译期暴露。为让每个提交都能编译，先加 key 版重载，调用点切完的同一个提交里删时间戳版。`deleteEntries` 已按 key 寻址，单条删除直接委托给它 |
| 2.10 SAF 写入怎么落盘（评审新增） | A 维持现状，只有主文件 fsync；B 备份、标记、主文件按序落盘，标记记备份字节数，回滚前核对；C 标记文件常驻、翻转内容表示状态（免目录 fsync） | **B**。C 省掉目录 fsync，但与旧标记「存在即待恢复」的语义并存要维护两套判定；B 改动最小，旧标记也能安全处理（备份为空不回滚），目录 fsync 只多一个可注入的钩子 |

---

## 3. 设计细节

### 3.1 构建：qa 验收包（TD-069）

`Appendo/build.gradle.kts` 新增构建类型 `qa`：`initWith(debug)`、`applicationIdSuffix = ".qa"`、`versionNameSuffix = "-qa"`、`resValue("string", "app_name", "Appendo QA")`（桌面与分享面板上与日常包区分；manifest 已用 `@string/app_name`）。`FileProvider` authority 是 `${applicationId}.fileprovider`，随 applicationId 自动隔离。

验收一律装 qa 包，日常包的真实笔记不被触碰。文件级断言配方相应改为 `run-as com.yiyue31.android.appendo.qa`。

同文件删除从未可用的 `release { isMinifyEnabled … proguard-rules.pro }` 块（引用的文件从未入库；发布形态是 debug 包，见 memory 与 architecture.md §7）。

### 3.2 `EntryParser`（TD-088①、077、034、062、059）

| 改动 | 细节 |
|---|---|
| `ISOLATION_MARKER` | 写成 Kotlin 转义 `"\u200B"`（落盘后以字节核对，避免再写入不可见字符） |
| 时区 | `timestampZone` 常量改 `currentZone()` 函数，`formatTimestamp`／`parseTimestampToInstant` 每次调用读取 `ZoneId.systemDefault()` |
| 毫秒截断 | `nextTimestamp` 先把 `now` 截断到毫秒再与末条比较：`next = max(nowMs, 末条+1ms)`。「末条」仍是文件位置上最后一条时间戳行（specs 112，不改） |
| `findEntrySpan(content, key): IntRange?` | 新增。取 `scanEntriesWithSpans` 中**首个** key 相等的条目行区间；未命中返 null |
| `AppendBatchResult(added, skipped)` | 新增纯数据 |
| `buildContentWithAppendedMissing(current, entries)` | 新增纯函数。按顺序遍历：key 已在目标或本批已追加则计入 `skipped`，否则追加；`added == 0` 返回原文（不写）。空白文档以 `FILE_HEADER` 起步，与 `appendEntry` 一致 |
| 删除 | `findEntryBounds`、`buildDeletedLines` 无调用方后删除；相关测试改写为 `findEntrySpan` |

### 3.3 `MarkdownFileOperations` 接口

| 成员 | 变化 |
|---|---|
| `deleteEntry(key: EntryKey): Boolean` | **新增重载**，按 key。接口内默认实现＝`deleteEntries(setOf(key)) > 0`：**同 key 多条全删**（specs 110、102(b)）；未命中返 false |
| `updateEntry(key: EntryKey, newContent)` | **新增重载**，按 key。作用于**首个** key 相等的条目（完全相同的重复条目编辑其中第一条，specs 110）；未命中或读写失败返 false，**不降级为按时间戳命中** |
| `appendMissingEntries(entries: List<ParsedEntry>): AppendBatchResult?` | 新增，抽象。单次持锁：一次读、按 key 去重、一次写；返回实追加数与跳过数；读失败或写失败返 **null ⟺ 操作未发生**。保留原时间戳（与 `appendEntry` 同） |
| `deleteEntry(timestamp: String)`、`updateEntry(timestamp: String, …)` | 待调用点全部切到 key 版后**删除**（与 `count()`、`readAllForExternal()` 一起）。两版并存只为让每个提交都能编译，不走出批次 |

**落地顺序**：先在接口与两实现里加 key 版重载与批量追加（旧版照旧可用，调用点不动）；界面切换到 key 版的同一个提交里删掉时间戳版、`count()`、`readAllForExternal()`，并修正仍在用它们的测试（`SecondLevelEquivalenceTest`、`TopicMoveTransactionTest` 的假实现）。`deleteEntries`、`appendEntry`、`readAllWithStatus` 等不变。接口默认方法的整体清理（TD-066）留给批次二；`deleteEntry` 的新默认实现是对 `deleteEntries` 的纯委托，不引入第二份算法。

### 3.4 `FileBasedMarkdownFile`（TD-074、076、062、059）

- **临时件命名**：`createTempFile(file.name + ".tmp_", ".tmp", parent)`。临时件不再以 `.md` 结尾，崩溃残留不会被当成主题或归档。
- **清理改精确匹配**：正则 `^<文件名>\.tmp_-?\d+\.tmp$`（文件名部分 `Regex.escape`）。不再按 `<文件名>.tmp` 前缀扫删，名为 `X.md.tmp…` 的合法主题不会被误删。
- **`createTempFile` 移入 try**：失败返 false 而非抛出。`TopicMoveTransaction` 步骤 5 的 `!written → TargetWriteFailed` 映射不受影响，其 KDoc 中「勿改既有异常边界」的注记随之修订。
- **`initHeader`**：`createNewFile()` 包进 try，失败返 false。
- `deleteEntry`／`updateEntry`／`appendMissingEntries` 按 3.3 实现；`updateEntry` 改用 `readForStatus()`，读失败中止。
- 旧版本残留的 `<名>.tmp_<随机>.md` 不按新规则清理（它是合法主题名的形态），登记 §5。

### 3.5 `SafMarkdownFile`：I/O 缝与软恢复（TD-057、058）

**I/O 缝**

```kotlin
internal interface SafDocumentIo {
    fun read(): String?        // 失败（异常／流不可开）返回 null
    fun write(content: String): Boolean
    fun exists(): Boolean      // 授权失效也返回 false
}
```

`SafMarkdownFile` 主构造接收 `(io, recoveryDir, uriHash, syncDirectory)`，算法骨架不再接触 Android；`syncDirectory` 是目录落盘钩子（JVM 测试注入空操作）。次构造 `(context, uri)` 注入生产实现 `AndroidSafDocumentIo`（现有 `openInputStream`／`openFileDescriptor("wt")`＋回退 `openOutputStream`／`DocumentFile.exists` 原样迁入）与 `Os.fsync` 版目录落盘。恢复件命名规则不变，收敛到 `SafRecoveryFiles`（`SafMarkdownFile` 与 `FileRepository` 共用）。

**写入协议**（调用方持锁；1.1f 的修法）

```
1. 写 .bak，fsync
2. 写 .pending（内容＝.bak 的字节数），fsync；fsync 恢复件所在目录
3. 写主文件（尽力 fsync）
4. 删 .pending；fsync 恢复件所在目录
```

任一时刻断电，磁盘上只会是三种状态之一：写前（无标记）、写中（有标记，且标记里的备份一定已完整落盘）、写后。第 4 步的目录落盘失败，最多少回滚一次已成功的写；第 2 步的目录落盘失败则留下「标记没留住、主文件写到一半」的窗口——目录 fsync 在 Android 上经 `android.system.Os` 实现，失败时忽略，登记 §5。

**恢复判定**（调用方持锁）

```
无 .pending                                  → NONE
有 .pending、无 .bak                         → 删 .pending → NONE
标记记了备份字节数，且与 .bak 实际长度不符      → FAILED（两件都保留，不碰主文件）
.bak 为空（0 字节）                          → 删 .pending → NONE
有 .bak（完整、非空）                         → 用 .bak 回写主文件
    回写成功 → 删 .pending → RECOVERED
    回写失败 → 保留 .pending → FAILED
```

字节数核对挡住的是「标记在、备份没落盘」；`.bak` 为空时不回滚，是因为空备份对应的写前状态本就是空文档，而主文件至少不比它差——旧版本留下的标记（内容为空、没有字节数记录）因此也安全。两种 `FAILED` 的出路不同：回写失败的在访问恢复后自愈（下次读写先完成回滚）；字节数不符的不会自愈，备份不可信时没有安全的自动出口，由用户经失效面板的出口处置。

- `readAllWithStatus()`：`FAILED` 时直接返回 `ReadResult("", recovered=false, failed=true)`，不读主文件。主文件此刻不可信，按读失败上报（`RefreshGuard` 据此跳过刷新）。
- 写路径的读（`readMainForWrite`）：`FAILED` 等同读失败，写入中止——半写内容不会经 `.bak` 固化。
- 恢复回写失败后的状态持续到下次访问：访问权限或存储恢复后，下次读写先完成回滚，再正常进行。期间读写一律如实报失败，主界面进入 3.8 的失效态。

**写入**

- `safAtomicWrite` 按上面的写入协议执行。主文件写失败返回 false，`.pending` 保留给下次读回滚。写成功但 `.pending` 删不掉也算失败：下次读会回滚，向调用方如实报告。
- `clear()` 改走 `readMainForWrite` ＋ `safAtomicWrite`。原来的「不走 `.bak`」在 `wt` 模式下有窗口：provider 先截断后写，中途崩溃会留下空文档；走软恢复后最坏结局是「已清空的内容回来、归档件已在」，可重做。

**释放恢复件**

`releaseRecoveryFiles(): Boolean`（持锁）：先执行上面的恢复判定；`FAILED` 返 false 并原样保留两件；否则删 `.bak` 返 true。供 `FileRepository` 在切换或回退时调用。

### 3.6 `FileRepository`：切换校验、恢复件处置、配置取用点（TD-058、080、072）

**切换数据文件**：`saveFileUri(uri): Boolean`，先校验后切换，任何一步失败则配置与授权均不变。

1. 写探针：以**不截断**的写模式 `"w"` 打开文档并立即关闭。不可写即失败。
2. `takePersistableUriPermission(uri, READ|WRITE)`。
3. 提交：旧 URI 存在且与新 URI 不同时，先对旧 URI 调 `releaseRecoveryFiles()`；再写 SP。**旧文件的恢复件消费不了不中止切换**——恢复件原样保留，日后选回该文件时自愈；若在这一步中止，失效态下改选别的文件会被永远挡住。

第 1、2 步任一失败则配置与授权均不变（已取到的授权立即释放）。三步的编排查错抽成纯函数 `switchFileGuarded(target, probeWritable, persistPermission, commit, releasePermission)`，网关以 lambda 注入，JVM 直测。

`clearFileUri()`：对该 URI 调 `releaseRecoveryFiles()`（消费不了则保留），再清 SP、释放授权。

**配置取用点**

```kotlin
data class StorageConfig(val useSaf: Boolean, val uri: Uri?, val defaultFile: File)
fun FileRepository.storageConfig(): StorageConfig          // 每次重读 SP；useSaf = 配置为 SAF 且 URI 非空
fun openCurrentDocument(context, config): MarkdownFileOperations
fun openCurrentDocument(context, repository) = openCurrentDocument(context, repository.storageConfig())
```

新文件 `data/StorageConfig.kt`。消费方：`MainScreen`（全部句柄）、`TopicWorkspaceScreen`（移出目标）、`ArchiveRestore`（恢复目标）。分享入口保持直接构造（走工厂属 TD-066）。

### 3.7 归档事务与恢复编排（TD-067②、059、075）

**归档事务** `util/ArchiveTransaction.kt`

```kotlin
run(source, target: File?, context, clearSource: Boolean): ArchiveTxResult = synchronized(FileOperationLock) {
    target 为空                               → ArchiveFailed
    source.readAllWithStatus() 抛异常或 failed → SourceReadFailed      // 读失败 ≠ 无内容；不清空、不产归档件
    内容空白或不含 "## "                       → NothingToArchive
    写归档件失败                               → ArchiveFailed        // 源未动
    clearSource 且 source.clear() 失败          → ClearFailed          // 归档件已写成
    否则                                       → Archived(file, cleared)
}
```

读源、写归档、清空在同一次持锁内完成。`runArchive`（`ui/ArchiveFlow.kt`）改为调用它：`SourceReadFailed` → toast「读取失败」；其余结果照旧映射为 `ArchiveOutcome`，决策映射 `archiveActionFor` 与既有测试不动；`ClearFailed` 沿用「清空失败（归档已保存）」。

**恢复编排** `ui/ArchiveRestore.kt`

```kotlin
restoreFromFile(source: File, target: MarkdownFileOperations): RestoreResult
// Appended(added, skipped) | SourceEmpty | Failed
restoreToast(result): String?
```

- `Failed` → 「追加失败」（一条未追加，可原样重试）；`SourceEmpty` → 「归档为空，无需追加」；其余沿 `toastAppendedCount`／`toastAppendedCountSkipped`。
- `RestoreConfirmDialog` 的 `onClick` 改到 `Dispatchers.IO` 执行，执行期间按钮禁用、不可关闭；完成后 toast 并回调 `onConfirmed`。对话框签名不变，三个调用方不动。
- `selectRestoreAdditions` 删除：去重已内聚到 `appendMissingEntries`，原测试改测生产路径。
- 写入成功后 `setFileLastModified`（原行为）。

### 3.8 主界面失效态（specs 108、TD-060、061、072、075）

**决策表** `ui/StorageAccess.kt`（纯函数，JVM 直测）

```kotlin
evaluateStorageAccess(useSaf, readFailed, failedBefore): StorageAccess
// Readable(useSaf) | DefaultUnreadable | SafUnreadable
```

| 持久化配置 | 本次读 | 此前已失效 | 判定 | 界面动作 |
|---|---|---|---|---|
| 任意 | 成功 | 否 | `Readable` | 正常 |
| 任意 | 成功 | 是 | `Readable` | **解除失效态**，刷新；在显示的失效对话框一并关闭 |
| 默认 | 失败 | 任意 | `DefaultUnreadable` | 失效面板（重试）；退出多选、关闭移入流程；不弹框 |
| 自定义目录 | 失败 | 否 | `SafUnreadable` | 失效面板；退出多选、关闭移入流程；**弹框** |
| 自定义目录 | 失败 | 是 | `SafUnreadable` | 保持失效态；退出多选、关闭移入流程；**不重复弹框** |
| 分享已回退（配置现为默认） | 成功 | 是 | `Readable` | 切到默认文件，不弹框（TD-072） |

退出多选与关闭移入流程沿现状（`MainScreen.kt:228-233`）：源不可读时选中集与确认框条数都不可信。

**状态**：`accessFailed`（失效态）与 `showSafInvalidDialog` 均为 `rememberSaveable`。Activity 重建与进程死亡恢复时对话框开态保持；冷启动必然重判，失效即重弹（specs 108(c)(iv)）。

**`refreshEntryCount`（唯一读入口）**，顺序固定：

1. 重读持久化配置（`storageConfig()`）。
2. 按配置建句柄。
3. 文件不存在则 `initHeader()`——默认模式下即建文件，失败才判不可读；自定义目录下读不到时它不写。
4. 读文件，过决策表。

读成功即清 `accessFailed`（无论刷新守卫是否跳过）。`RefreshGuard` 的空白跳过规则不变。

**触发点**

| 场景 | 处置 |
|---|---|
| 冷启动 | 删除原「`isFileUriValid()` 为假即 `clearFileUri()`」；启动 Effect 只调 `refreshEntryCount()` |
| 回到前台 | `ON_RESUME` 且处于失效态时 `refreshEntryCount()`；恢复即解除，仍失败不重弹 |
| 手动输入追加失败（含「添加到日历」），配置为自定义目录，输入内容非空 | toast「追加失败」照旧；**收起输入框（草稿保留）并重弹对话框**（specs 108(c)(ii) 字面，不区分读失败与写失败——只读文档同样靠这个对话框的两条出口解决）。空内容校验不触发 |
| 任一读写成功后的刷新 | 同上表第 2 行 |

两个对话框不层叠：失效对话框与输入框各是独立窗口，重建后按组合顺序叠放，层叠关系在重建前后不一致。收起输入框后草稿仍在（`inputContent` 已过重建保全），解除失效或回退默认后重开输入框即可再次追加。

**失效态界面**（`accessFailed = true`）

- 内容区由「失效面板」取代列表与空态；`entries` 保留旧值不清空，供恢复后过渡。
- 顶栏不显示「已收集 N 条」，多选入口隐藏。
- 自定义目录：一行「自定义目录的数据文件暂时无法访问」＋「重新选择文件」（打开系统选择器）＋「回退默认」。
- 默认模式：一行「读取数据文件失败」＋「重试」。
- 「归档」按钮在失效态下提示「读取失败」，不报「暂无内容可归档」；事务内读失败同样反馈「读取失败」（3.7）。
- 菜单「打开文件」在失效态下提示「读取失败」，不拉起查看器（失效的 URI 拉起后查看器同样打不开）。

**启动期 `initHeader` 失败**（TD-076）：不再抛异常，读失败进入默认模式失效面板。

### 3.9 文件切换入口

| 启动器 | 契约 | 使用处 |
|---|---|---|
| `openExistingFileLauncher` | `OpenDocument` | 对话框「重选文件」、面板「重新选择文件」、菜单「自定义目录→打开已有文件」、首启引导「打开已有文件」 |
| `createNewFileLauncher` | `CreateDocument` | 菜单「自定义目录→新建文件」、首启引导「新建文件」 |

两个启动器共用 `applySelectedFile(uri)`：IO 线程调 `saveFileUri(uri)` → 成功则对该文档无条件调一次 `initHeader()`（非空文档为空操作；空文档补文件头，修复 1.3 的顺带发现）→ 刷新；失败则 toast「该文件不可写，未切换」，配置不变。在选择器里取消不做任何事。

菜单「自定义目录」改为先弹二选一：「打开已有文件」／「新建文件」／取消。

### 3.10 按 key 寻址的接线（specs 110）

| 位置 | 改动 |
|---|---|
| `EntryListScreen.onEntrySwipeToDelete` | 参数由 `(String) -> Unit` 改为 `(LinkEntry) -> Unit`；过时的「时间戳是唯一标识」注记改写 |
| `tryEditSave` | 第二参数由时间戳改为 `EntryKey`，内部调 `updateEntry(key, draft)` |
| `MainScreen` | `lastEditedTs` → `lastEditedKey: EntryKey?`；删除目标由时间戳串改为 `EntryKey?`；陈旧校验、草稿归属按 key |
| `TopicWorkspaceScreen` | 同上三处 |
| `StateSavers.kt` | 新增 `NullableEntryKeySaver`（复用 `StateCodec`，字段序同 `LinkEntrySaver`） |
| `MainScreen` 的另三处配置读点 | 菜单「打开文件」（`:548` 与 `openFile` `:1289`）改用 `storageConfig()`；移入结果映射的 `useSAF`（`:314`）改为执行时读 `isUsingSAF()`；三个 `remember` 删除 |
| 删除确认框文案 | 所点条目的 key 在当前列表中出现多次时，正文改为「有 N 条相同内容，将全部删除。此操作无法撤销。」（两宿主共用）。完全重复的条目按 specs 110 全删，原文案「这条」不实 |

对话框恢复后的绑定靠 `editEntry`／`selectedEntry` 已保存的完整条目，其 key 即寻址依据。未命中（条目已被外部改动）＝保存或删除失败并提示，草稿保留。`ArchiveDetailScreen`（只读）传的空回调随参数类型变更原样可用，不动。

单条删除仍在主线程同步执行（handoff §4：TD-008 除恢复路径外维持现状）。

### 3.11 读失败反馈（TD-075）

`copyContent`／`shareContent` 改用 `readAllWithStatus()`：`failed` → toast「读取失败」；读成功且无条目才报「暂无内容」。归档见 3.7。`refreshEntryCount` 的外层 catch 不再清空列表，按读失败处置。

### 3.12 分享接收（specs 109、TD-078、079、081）

**解析抽纯函数** `util/ShareIntake.kt`

```kotlin
resolveShareContent(action: String?, text: String?, hasStream: Boolean): ShareContent
// Valid(text) | Invalid | TooLong | FileOnly
```

判定顺序：action 不是 SEND → `Invalid`；`EXTRA_TEXT` 非空白 → 按长度给 `Valid`／`TooLong`；否则有 `EXTRA_STREAM` → `FileOnly`；否则 `Invalid`。`EXTRA_TEXT` 可读时以它为准，不论是否同时带 `EXTRA_STREAM`。

**Activity**

- `FileOnly` → 不触碰任何文件，toast「不支持接收文件，未追加」。
- `savedInstanceState != null`（配置变更重建）→ 直接 `finish()`：首个实例的写入已完成或在途（持锁直到写完），不重复追加。
- 读 Intent 一律包在 `runCatching` 里，异常按 `Invalid` 处置。

### 3.13 小修

- **TD-073**：`MainActivity` 两个路由的接收侧去掉 `Uri.decode`（Navigation 2.7.7 已对路径参数解码一次）。
- **TD-071**：首启引导首句换 specs 111 字面。

### 3.14 文案定稿（`Microcopy` 新增）

| 常量 | 字面 | 用处 |
|---|---|---|
| `DLG_SAF_INVALID_TITLE` | 数据文件访问已失效 | 沿用 |
| `DLG_SAF_INVALID_BODY` | 自定义目录的数据文件暂时无法访问。常见原因：应用更新、重装或更换设备后访问授权失效，或文件已被移动、删除。\n\n重新选择原来的文件即可恢复访问；也可以改用应用默认文件。 | 覆盖三种触发，对「文件确实不存在」措辞两可，无术语 |
| `BTN_RESELECT_FILE`／`BTN_FALLBACK_DEFAULT` | 重选文件／回退默认 | 对话框 |
| `PANEL_SAF_UNAVAILABLE`／`BTN_PICK_FILE` | 自定义目录的数据文件暂时无法访问／重新选择文件 | 失效面板 |
| `PANEL_READ_FAILED`／`TOAST_READ_FAILED` | 读取数据文件失败／读取失败 | 默认模式面板；读类动作失败 |
| `TOAST_FILE_NOT_WRITABLE` | 该文件不可写，未切换 | specs 108(a) |
| `DLG_STORAGE_CHOOSER_BODY` | 选择已有的数据文件，或新建一个。切换后主列表显示所选文件的内容。 | 菜单二选一 |
| `BTN_OPEN_EXISTING_FILE`／`BTN_CREATE_NEW_FILE` | 打开已有文件／新建文件 | 二选一与首启引导共用 |
| `TOAST_FILE_NOT_SUPPORTED` | 不支持接收文件，未追加 | specs 109 |
| `TOAST_RECEIVED`／`toastReceivedWithDuplicates(n)` | Appendo已收到／Appendo已收到（已有相同内容 N 条） | 分享回执（现有字面入常量） |
| `TOAST_RESTORE_SOURCE_EMPTY` | 归档为空，无需追加 | 现有字面入常量 |
| `dlgEntryDeleteBody(duplicates)` | duplicates ≤ 1：确定要删除这条内容吗？此操作无法撤销。<br>duplicates > 1：有 N 条相同内容，将全部删除。此操作无法撤销。 | 删除确认框（两宿主）；前半为现有字面 |
| 复制／分享四则 | 暂无内容可复制／复制失败／暂无内容可分享／分享失败 | 现有字面入常量 |

---

## 4. 测试设计

**JVM（主通道，随套件全绿）**

| 测试类 | 覆盖 | TC |
|---|---|---|
| `util/SafMarkdownFileTest`（新） | 内存 I/O 缝＋临时目录恢复件：正常写的 `.bak`／`.pending` 生命周期；残留 `.pending` 回滚；**回写失败不删 `.pending`、读报失败、后续写入被拒且 `.bak` 字节不变**；存储恢复后自愈；无 `.bak` 只清标记；主文件写失败的回滚；`clear` 不复活已清空内容；`releaseRecoveryFiles` 两分支；读失败不写；批量追加；同时间戳按 key 编辑删除。**写入协议**：`.pending` 记录 `.bak` 字节数；备份被截短 → `FAILED` 且主文件未被触碰、两件保留；空备份 → 只清标记、主文件不动；旧版空标记＋完整备份 → 回滚 | 112、113、117、114、110（决策表以外的存储侧） |
| `util/ArchiveTransactionTest`（新） | 两路径成功；源读失败 → `SourceReadFailed`，不清空不产归档件；归档件写失败源原样；清空失败归档件已在；无可归档内容；**并发追加被锁挡住、条目不丢** | 115、124 |
| `util/ShareIntakeTest`（新） | 文本／空白／超长边界 10000 与 10001／仅文件／文本＋流以文本为准／非 SEND | 116 |
| `ui/StorageAccessDecisionTest`（新） | 3.8 决策表逐行 | 110 |
| `data/StorageConfigTest`（新） | 句柄随持久化配置走：自定义目录 → SAF 句柄；回退后 → 默认句柄 | 110(c) |
| `data/FileRepositorySwitchTest`（新） | `switchFileGuarded`：探针失败不提交；取授权失败不提交并释放；成功提交一次 | 111 |
| `util/FileBasedMarkdownFileTest`（改） | key 化的删除与编辑；同时间戳异内容两条各删各的；完全重复全删／编辑首条；批量追加；临时件命名与精确清理；`initHeader` 失败返 false；TD-034 同毫秒；TD-077 时区重读 | 117、122、126、118 |
| `util/EntryParserTest`（改） | `findEntrySpan`；`buildContentWithAppendedMissing`；上述两项 | 117、114、118 |
| `util/SecondLevelEquivalenceTest`、`util/TopicMoveTransactionTest`（改） | 秒级条目编辑与同时间戳删除改按 key（「删靠前」用例反转为「删所点那条」）；SAF 语义假目标补 `appendMissingEntries`、去 `count` | 117 |
| `integration/EntryDeletionIntegrationTest`（重写） | 调生产 `deleteEntry`：删末条、删中间、同时间戳删所点那条、其余条目逐字节不变 | 007、117 |
| `ui/ArchiveRestoreDeduplicationTest`（重写） | 调生产 `appendMissingEntries` 与 `restoreFromFile`；toast 映射 | 022、114 |
| `util/ExportFormatTest`（补） | 出口文本逐字符检查：无 U+200B、无结构标记（对抗性内容） | 121、009、063 |
| `ui/StateSaversTest`（补） | `NullableEntryKeySaver` 往返与损坏输入 | 117 |

缺陷修复类用例先写复现测试（在旧代码上失败），再改代码。

**真机（qa 包，需用户执行）**：TC-110 验收点 a~j、111、116（仅文件 toast）、117（两宿主）、119、120、123、124、125，及受影响面回归（TC-001／002／005／006／007／012／013／014／020／022／034／050／051／053／054／055／057／090／090b／093／097／099b／099c／100~105）。清单与步骤见计划 §3。

---

## 5. 不做、残余与登记

| 项 | 处置与理由 |
|---|---|
| 断电安全无法实测 | 断电与内核崩溃在 JVM 和真机上都复现不了。写入协议的正确性靠 3.5 的状态论证，状态机各分支靠 `SafMarkdownFileTest`；目录 fsync 钩子是 Android 专有调用，JVM 测试里是空操作 |
| 写入协议第 2 步目录落盘失败 | 仍有「标记没留住、主文件写到一半」的窗口。`Os.fsync` 失败时只能忽略（没有更底层的手段），发生概率远低于修前的敞口 |
| 字节数不符的失效态不会自愈 | 备份不可信时没有安全的自动出口，面板保持「重新选择文件／回退默认」，用户也可经文件管理器自行处置原文件。只在存储本身损坏时出现 |
| TD-088② FileProvider 路径收窄到 `Appendo.md` | **评估后不做**。`<paths>` 的 `path` 语义是目录；把单个文件当根，生成的 URI 是 `…/<name>/`，失去文件名段，靠 URI 末段推断文件名的查看器会受影响。而暴露面本身很小：FileProvider 不导出、只对显式授予的单个 URI 放行、无前缀授权。改动风险大于收益。如仍要收窄，需另配真机验证 |
| 恢复件按 URI 哈希命名，哈希碰撞未防护 | 概率约 10⁻⁹ 量级（需两个不同 URI 同哈希且其一留有未消费恢复件）。登记新债务，随批次二存储重构处理 |
| 旧版残留的 `<名>.tmp_<随机>.md` 孤儿件 | 新清理规则不匹配它（那是合法主题名的形态）。仅升级前发生过写中断才存在，用户可手动删；登记 |
| TD-067③ 旧数据迁移每次进入主界面重跑 | 不在本批。迁移以「当前文件是否需要」为准，改成一次性旗标会让之后换入的旧格式文件失去迁移；读改写跨锁的窗口为毫秒级。维持现状 |
| TD-084 写失败注入只在 Windows 成立 | 不在本批。跨平台的注入点应落在 I/O 缝上，与批次二的模板方法一并做 |
| 消费不了的恢复件长期留在 `filesDir` | 只在「写中断＋该文件失去访问权＋之后从未选回」时发生，每个 URI 至多两件。接受 |
| 失效态下复制／分享／归档仍可点 | 反馈是「读取失败」，不隐藏入口（specs 108(c)(iii) 只要求不报「暂无内容」） |
| 分享路径的已知残余 | 换机后若分享先于主界面发生，仍回退并清配置、仅 toast 明示（specs 108 已声明）。README 换机段随动 |
| 目录说明 `CLAUDE.md` ×5 | 代码落地后需要随动（接口成员、`SafMarkdownFile`、`FileRepository`、测试清单）。按项目规则须经用户同意，本批不自行修改，收尾时汇总请示 |

---

## 6. 待用户确认点

1. **失效面板上是否放「回退默认」**（3.8）。放了：关掉对话框后仍能一步回退，不必重启应用；代价是面板上多一个会清配置的按钮，误触后可经菜单「自定义目录→打开已有文件」选回。不放：面板只有「重新选择文件」，回退默认只在对话框出现时可选。本设计选择放。
2. **TD-088② 不做**（§5 首行）。如要收窄，需要真机验证「打开文件」。
3. 目录说明 `CLAUDE.md` 的随动更新，收尾时单独请示。

---

## 7. 实施记录（2026-11-27 追加；不改前文）

编码在分支 `batch1-data-integrity` 完成：JVM 270 → 366（0 失败 0 跳过），`assembleDebug` 与 `assembleQa` 成功，真机验收未执行。与上文设计的出入如下——均已落码，以代码为准：

| 处 | 设计所写 | 实际落地 | 原因 |
|---|---|---|---|
| §3.5 恢复判定 | 「`.bak` 为空 → 删 `.pending` → NONE」无条件 | 只对**旧版标记**（未记字节数）且备份为空时清标记；标记记了 0 字节且与备份相符的，照常回滚到空白 | 核对过的空备份是可信的写前状态，回滚才是如实；旧版空备份不可信，而它对应的写前状态本就是空文档，主文件不比它差 |
| §3.8 `refreshEntryCount` | 切换后无条件 `initHeader()` → 刷新 | 另加 `fileSwitched` 参数：切换数据文件或回退默认后的首次刷新不走 `RefreshGuard` 的「空白跳过」 | 补文件头也可能写不进（文档空且 provider 拒写）；此时界面上的列表属于上一个文件，不能留着 |
| §3.12 Activity | `FileOnly` → 不触碰任何文件；重建实例直接 `finish()` | 没有可追加的正文时（无效、超长、仅文件）一律不碰文件与配置；回执与收尾经主线程 Handler 投递 | 此前无效分享也会走「判定失效就清配置回退默认」而回执只字不提；重建时 `lifecycleScope` 已取消，沿用 `withContext` 会丢回执 |
| §3.12 读 Intent | —（计划侧曾记 `hasParcelableExtra`） | `extras?.containsKey(EXTRA_STREAM)`，且只在正文不可读时才探 `EXTRA_STREAM` | `Intent` 上没有公开的 `hasParcelableExtra`；正文可读时不碰可能读不了的附件对象 |
| §3.2 | — | 删除 `EntryParser.decideRecovery`／`RecoveryAction` 及其 3 个用例 | 软恢复判定整体落在 `SafMarkdownFile.ensureConsistent` 之后，这个纯函数已无生产调用方，只剩测它自己的用例 |
| §3.11 | `copyContent`／`shareContent` 改 `readAllWithStatus()` | 另加三处：追加前的重复计数、分享回执的重复计数、迁移的读取 | `architecture.md` §4.4 纪律——存储层以外不直接用 `readAll()` |
| §4 测试设计 | `data/StorageConfigTest`（新）；`ui/StateSaversTest`（补） | 并入 `data/FileRepositoryStorageTest`（3 例）；另立 `ui/EntryKeySaverTest`（4 例） | 不为同一套内存 SharedPreferences 替身再建一个测试类 |
| §4 测试设计 | 在既有 `FileBasedMarkdownFileTest`／`EntryParserTest` 里补 | 另立 `util/FileBasedMarkdownFileIntegrityTest`（15 例）与 `util/EntryParserIntegrityTest`（13 例） | 本批新增用例独立成类，原测试类只做随 API 变更的修改 |
| §5 TD-067③ 行 | 「迁移读改写跨锁的窗口为毫秒级……维持现状」 | 读与写已并入同一次持锁；「每次进入主界面重跑」维持 | 顺手可修，无副作用 |
| §3.5 写入协议 | 「写主文件（尽力 fsync）」；三态的说法没写前提 | 落码与设计一致（`sync` 失败被忽略）。2026-11-27 文档清理时补记前提与残余 | 三态论证默认第 3 步主文档已落盘。`sync` 不生效的 provider（经管道或代理描述符承接写入）上，标记删除后断电，主文档可能停在旧内容或半写状态，且没有标记可回滚；进程被杀不受影响。登记 TD-093，`background/saf-poc-spike.md` 补问 |
| §6 第 3 点 | 目录说明 `CLAUDE.md` 的随动更新，收尾时单独请示 | 2026-11-27 经用户同意后重写主包、util、data、ui、test 五份；根 `CLAUDE.md` 未动 | — |

各 TC-ID 与测试类的对应见 `docs/test-cases.md` v1.3 §8d；执行台账见计划 §5。

### 7.1 真机验收结果（2026-11-30 追加；不改前文）

真机验收（RMX3560／Android 14，qa 包）已于 2026-11-27、11-30 执行，逐例结论与证据位置在计划 §4／§5。与本设计直接相关的结论三条：

- **§3.5 写入协议与恢复判定在真实 provider 上成立**：自定义目录文件约 6MB 时，写入窗口（`.pending` 存在期）只有十几毫秒，定时 `am crash` 命中不了；改用同 uid 的看门狗在标记出现后立即 `kill -9`，8 次都杀进窗口，落点覆盖「主文件没动」「被截成 0 字节」「已整份写入新内容」三种——重拉后每次都回滚到写前字节、标记删除、之后追加正常。
- **设计没覆盖的一处**：回滚发生后的提示（specs 46）靠界面层映射 `recovered`，而 §3.8 的启动路径里列表刷新与旧数据隔离迁移是两个并发读——回滚由先持锁的那个完成，提示约半数丢失。§4 的测试设计只钉了存储层的恢复逻辑，没钉「界面一定提示」。登记 TD-095，修法待裁定。
- **§3.6／§3.8／§3.11 的界面腿全部通过**：失效对话框与面板、失效态下追加失败并重弹、恢复访问后回前台即恢复、流程在途时自动退出多选、切换到空文件显示空态、重选同一文件逐字节不变、回退默认后选回原文件、四个读类动作「读取失败」。**未验**：只读文档（本机共享存储忽略 `chmod`，造不出），§3.6 切换校验的失败分支仍只有 JVM 覆盖。

### 7.2 验收缺陷修复（2026-12-01 追加；不改前文）

- **TD-095（回滚提示的归属）**：取 §7.1 所列两个方向里的前者。`SafMarkdownFile` 在回滚完成时于进程内记一笔「有回滚没告知」（`unreportedRecovery`），新增 `ReadResult.takeRecoveryNotice()`——列表刷新经它取提示：本次读完成了回滚、或此前有一次没被带走 → 提示，取到即清。§3.8 里 `refreshEntryCount` 只看 `result.recovered` 的写法随之改掉。与设计的出入补记一条：§4 的测试设计只钉存储层的恢复逻辑、没钉「界面一定提示」，这次补的 5 例（`SafMarkdownFileTest.notice_*`）钉在同一个进程内标志上，覆盖「回滚由另一次读完成」「写路径上的回滚」「拒绝回滚／回写失败不记提示」；界面那一行映射（`refreshEntryCount` 经 `takeRecoveryNotice()` 取）仍是读码核对。提交 `174a284`；修复后的真机回归待补（计划 §5）。
- **2026-12-02 真机回归**：写入窗口内杀进程 3 次、人为摆出中断状态冷启动 6 次、分享接收走写路径 3 次，回滚与提示均 12/12（计划 §4／§5）。上条「待补」自此了结。

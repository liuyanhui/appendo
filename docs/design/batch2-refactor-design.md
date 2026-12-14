# 当前文档单点归属与存储重构设计（架构评审落地·批次二）

> **状态**：**定稿 v0.2（2026-12-04 三方评审修订，2026-12-07 经用户确认）**——§13 开放问题 Q1~Q6 全部按建议裁定（见修订记录）。未开分支，未动应用代码；进入 SDLC 阶段 3 制定计划。
> **归属**：2026-11-25 四角色架构设计评审的落地批次二。评审记录 `docs/plans/completed/arch-review-handoff.md`；债务 `docs/plans/debt-tracker.md` TD-063～066、TD-084、TD-090；续接入口 `docs/plans/active/batch2-refactor-handoff.md`（§2 范围、§3 已裁定事项；已随 2026-12-14 收尾删除）。
> **性质**：纯重构，行为等价。不改需求（`docs/specs.md` 不动），不改对外判据；与现状有出入的地方逐条列在 §11，经用户确认才算数。
> **计划**：设计确认后制定，已执行完毕并归档——`docs/plans/completed/batch2-refactor-plan.md`（2026-12-14；路径随动）。
> **代码基线**：v1.6.2 `18d82e2`（`main @ 22e579b`，其后只多了文档与测试子项目 `qa/`）。JVM 基线 382 用例／33 个测试类。本文引用一律写 `文件#符号`，不写行号。

| 日期 | 变更人 | 摘要 |
|---|---|---|
| 2026-12-03 | Claude | v0.1 初稿：读码实证（9 处手工刷新调用逐处定位、8 处平台相关注入逐处清点）、9 项设计决策、写后回调对照表、TD-090 升级兼容状态表、两宿主收口、测试设计、分步提交顺序、行为差异清单、开放问题 |
| 2026-12-04 | Claude ＋ 三方评审 | v0.2 评审修订（架构师／资深工程师／资深测试并行读码评审）：① TD-090 双前缀恢复改两阶段判定（只读预检→单次回写），补齐清理顺序、异常隔离、UTF-8 小写 hex 编码与 `releaseRecoveryFiles` 返回契约；② `BaseMarkdownFile` 统一收口 `FileOperationLock` 模板方法与 `runCatching` 隔离的 `notifyWritten()`，明确 `public abstract class` 可见性；③ `SafMarkdownFile` 次构造补 `documentIdentity` 并为两后端加命名空间前缀（`file:`/`saf:`）；④ `FileBasedDocumentIo` 消除对 `FileBasedMarkdownFile` 常量的反向依赖，并拆 `createTemp`＋`writeAndSync`（9 原语）消除最后一条不可测清理路径，`FlakyFileIo` 拆独立开关并记调用计数；⑤ `executeMove` 明确返回 `Job?`、防重入、**禁在取消路径复位 `executing`**（守 TD-051）、隔离 `firstMoveGuide` 异常，并同步 `MoveOutcomeMapping` 对 Δ2 的 `refreshMain`；⑥ 收窄 `MarkdownFileFactory` 为 `internal`、消除分享回退分支的并发重读竞态；⑦ 补齐 §9.4 真机面数据安全用例、修正 Δ2 在 TC-047 的步骤补法、校准 §1.3 口径 5 机检命令、§8/§9.2/§10/§12 漏项与测试类改名 `BaseMarkdownFileTest` |
| 2026-12-07 | Yiyue | **定稿确认**：§13 Q1~Q6 全部按建议裁定——Q1 接受 Δ2 顺带修复并给 TC-047 补一步＋一句判据；Q2 `FileBasedDocumentIo` 按 9 原语切（顺带闭 TD-020 ④）；Q3 TD-090 旧名恢复件按 URI 两阶段惰性消费、不做启动期全局清扫；Q4 删两参 `openCurrentDocument` 重载并把 `MarkdownFileFactory` 收窄为 `internal`；Q5 `executeMove` 做成 `ui/MoveFlow.kt` 顶层函数（返 `Job?`）；Q6 四个新测试类按 §9.1 命名落位并挂 TC-ID。进入阶段 3 计划 |
| 2026-12-07 | Claude | 落地勘误（S3）：§8.2 的 ArchiveTransactionTest 实为 **3 处构造＋11 处 `ArchiveTransaction.run`**（合计 14 与设计一致，拆分口径以代码为准）；S1~S8 已按 §10 逐步落地于分支 `batch2-refactor`（JVM 382→433），真机受影响面回归（S10）待执行 |
| 2026-12-10 | Yiyue + Claude | **Δ2 勘误**（S10 真机新旧对照，经用户确认）：§11 追加勘误——「目标已写全、源删除失败」这一支现在也经句柄触碰刷新键，内部差异属实；但重构前包回到主列表同样立即可见移出的条目（`MainScreen` 回栈时重新组合、`LaunchedEffect(Unit)` 无条件重读文件），Δ2 的定性由「顺带修复」改为「等价（内部信号对齐）」；TC-047 补的那一步与判据保留作回归判据，「先红」没有出现 |

**权威输入**：`debt-tracker.md` TD-063～066／084／090（缺陷事实与用户裁定）＞ `docs/architecture.md` §3／§4／§6（现状）＞ `qa/test-cases.md` v1.3.7（判据与门槛）＞ handoff §3（已裁定勿重议）＞ `CODINGRULES.md`（编码纪律）。

**范围冻结**：只做 handoff §2.1 的 TD-063 余项、TD-064、TD-065 ②③、TD-066 余项，以及 §2.2 约定随批的 TD-084、TD-090。§14 列出明确不做的事项。设计中新发现的问题二分处理：与在改模块同链、不改需求的，顺手修并标「顺带」（§11 Δ2）；其余登记不修。

**一页看懂**

1. 「写完文件要通知界面刷新」这件事，从四个入口的 9 处手工调用，收回到「当前文档」的句柄里：只有经 `data/StorageConfig.kt#openCurrentDocument` 取到的句柄带通知，主题文档与归档件的句柄在类型上就不带。
2. 两个存储实现里逐行重复的 5 个算法体收进抽象基类 `BaseMarkdownFile`；`writeAll`、`clear`、`initHeader` 的真实协议差异留在子类，不硬拧。
3. 默认文件模式补一条与 `SafDocumentIo` 对称的 I/O 缝 `FileBasedDocumentIo`，原子写算法留在实现类；8 处「把文件置只读」的写失败注入改成确定性的，三个平台都真正执行。
4. 移入事务不再判断具体类：同文档判定与目标读改走接口上的两个中性契约。
5. SAF 恢复件改用 SHA-256 前 16 位小写十六进制命名；旧名恢复件在首次访问时经两阶段判定（先只读预检、再单次回写）安全消费并清理。
6. 两个宿主的移入编排与重载后对账各收成「一次调用」；状态保全（`StateSavers`）一个字不动。

---

## 1. 背景与目标

### 1.1 这个批次解决什么

| 问题 | 表现 | 出处 |
|---|---|---|
| 「当前文档」没有唯一归属 | 句柄在四个入口各自构造；写完文件后要手工通知界面刷新，9 处各写各的，漏一处列表就不刷新 | TD-063、TD-064 |
| 两个存储实现各维护一份同样的算法 | 7 个成员逐行重复（注释自述「逐行对照」），改一条写入规则要同步改两处；接口上还有会静默降级的默认实现 | TD-066 |
| 两个宿主各维护一份同样的移入编排 | `executeMove` 与重载后对账是两份镜像 | TD-065 |

TD-063 的「取用点」已在批次一落地（`data/StorageConfig.kt` 的 `storageConfig()` 与 `openCurrentDocument()`），SAF 的 I/O 缝（`SafDocumentIo`）也已落地。本批在这两块地基上把余项做完。

### 1.2 什么叫「行为等价」

**定义**：用户可见的一切——界面、toast 字面、数据文件与恢复件的字节、每一条失败路径的处置——重构前后相同。允许的出入只有 §11 列出的六条：五条是日志、异常防御或取值时点，用户感觉不到；一条是补上现状的一次漏刷。

**不变量**（handoff §3.3，原样保持）：时间戳单调策略；ZWSP 两条不变量与出口干净度（`ExportFormatTest` 守底）；全局锁 `FileOperationLock`；默认模式的原子写；SAF 写入协议四步与恢复判定表；读失败的 `ReadResult.failed` 契约；2 秒轮询与 SP 键 `file_last_modified` 的语义；`MoveFlowHolder` 的快照格式；`StateSavers` 六枚 Saver。

### 1.3 做完是什么样（验收口径）

| # | 口径 | 怎么量 |
|---|---|---|
| 1 | 手工刷新调用清零 | 主源码里 `setFileLastModified(` 的调用方只剩 `data/StorageConfig.kt` 一处 |
| 2 | 分享入口不再绕过工厂 | `ShareReceiverActivity.kt` 不再 import `FileBasedMarkdownFile` |
| 3 | 算法只有一份 | `FileBasedMarkdownFile` 与 `SafMarkdownFile` 里不再有 `appendReturningTimestamp`、`appendEntry`、`appendMissingEntries`、`deleteEntries`、`updateEntry` 的方法体 |
| 4 | 接口没有会静默降级的默认实现 | `appendEntry`、`readAllWithStatus` 为抽象成员；`existsCheckDefinitive` 已删 |
| 5 | 写失败注入跨平台 | 测试源码里 `setWritable`（含 `false`/`true` 及过时注释）为 0；`assumeTrue` 只剩 `TopicRepositoryTest` 的 POSIX unlink 用例 1 处（与本批无关）；8 个用例在 Windows、Linux、macOS 上都真正执行 |
| 6 | 恢复件不再靠 32 位哈希区分 | 新名 16 位十六进制摘要；旧名恢复件有兼容矩阵用例 |
| 7 | 两宿主只剩接线 | 每个宿主的 `executeMove` 是「取句柄＋一次调用」，对账是「算一次＋写回状态」 |
| 8 | 测试不减只增 | JVM ≥ 382＋新增，`--rerun` 全绿；真机受影响面全过（§9.4） |

---

## 2. 现状（读码实证）

### 2.1 写后刷新：9 处手工调用、3 处清键

主界面每 2 秒比对 SP 键 `file_last_modified`（应用自己维护的逻辑时间戳），变了就重读（`ui/MainScreen.kt` 的轮询 `LaunchedEffect` 与 `refreshEntryCount`）。这个键目前完全靠写点手工维护：

| # | 调用点（`文件#符号`） | 何时调用 | 实际写的是 | 旁边有没有显式刷新 |
|---|---|---|---|---|
| 1 | `ShareReceiverActivity.kt#receiveShare` | `append` 返回 true | 当前文档 | 无，靠轮询 |
| 2 | `ui/MainScreen.kt#deleteEntry` | `deleteEntry(key)` 返回 true | 当前文档 | 有 |
| 3 | `ui/MainScreen.kt#executeMove` | `outcome.refreshMain`（移入成功，或移入时源删失败） | 当前文档（事务步骤 6 删源） | 有 |
| 4 | `ui/MainScreen.kt` 启动段 `LaunchedEffect(Unit)` | 旧数据隔离迁移的 `writeAll(migrated)` 返回 true | 当前文档 | 无，靠轮询 |
| 5 | `ui/MainScreen.kt#performEditSaveCore` | `tryEditSave` 的 onSaved | 当前文档 | 有 |
| 6 | `ui/MainScreen.kt#performAppendSave` | `tryAppend` 的 onSaved | 当前文档 | 有 |
| 7 | `ui/MainScreen.kt#performAppendForCalendar` | `tryAppend` 的 onSaved | 当前文档 | 有 |
| 8 | `ui/TopicWorkspaceScreen.kt#executeMove` | 移出成功且 `outcome.refreshMain` | 当前文档（事务步骤 5 写目标） | 无，回到主界面后靠轮询 |
| 9 | `ui/ArchiveRestore.kt#RestoreConfirmDialog` 的确认回调 | `Appended` 且 `added > 0` | 当前文档 | 无，靠轮询 |

另有三类相关调用，它们**不是**写点，本批原样保留：

- **清键 3 处**：`ui/MainScreen.kt#runArchiveAction` 的 onCompleted（归档并清空成功后）、`#applySelectedFile`（切换数据文件后）、`#fallbackToDefault`（回退默认后）。三处都紧跟一次显式的 `refreshEntryCount()`。
- **读 2 处**：`lastModified` 状态的初值，与轮询里的比较。
- **主题文档与归档件的写入从不通知**：它们是另外的文件，工作区与主题页各自重载。

两个值得记下的细节（设计据此定边界）：

- 第 8 处所在分支只在移出**成功**时进入。移出时「目标已写全、源删除失败」（`MoveResult.SourceDeleteFailed`）由 `MoveOutcomeMapping` 给出的 `refreshMain` 是 false，主文件确实变了却没有任何刷新信号——现状的一次漏刷（§11 Δ2）。
- `refreshEntryCount` 在文件不存在时会调 `initHeader()` 建文件，`applySelectedFile` 切换后也无条件调它；两处都不通知，也不需要通知。

### 2.2 存储双实现

| # | 事实 | 后果 |
|---|---|---|
| a | `append`、`readAll`、`appendReturningTimestamp`、`appendEntry`、`appendMissingEntries`、`deleteEntries`、`updateEntry` 七个成员在两个实现里各有一份；其中后五个带算法体，差别只在「读一次」「写一次」调的是哪两个原语（`readForStatus`／`atomicWrite` 对 `readMainForWrite`／`safAtomicWrite`）与日志文案 | 改一条写入规则要同步改两处；日志文案已经各写各的 |
| b | 接口的 `appendEntry` 有默认实现 `= append(content)`，丢掉调用方指定的时间戳 | 新实现漏覆写＝写错时间戳而不报错 |
| c | 接口的 `readAllWithStatus` 有默认实现 `ReadResult(readAll(), recovered = false)` | 新实现漏覆写＝永远报不出 `failed`，读失败被当成空文件 |
| d | `existsCheckDefinitive` 把「`exists()` 可不可信」这个实现能力暴露在接口上；主源码里唯一的消费者是 `TopicMoveTransaction.move` 步骤 3 | 接口随实现细节长出成员 |
| e | `TopicMoveTransaction.move` 步骤 0 写 `is FileBasedMarkdownFile` 并读 `file.canonicalPath` | util 内部的事务依赖具体类；两个自定义目录句柄指向同一文件时判不出来 |
| f | `ShareReceiverActivity#receiveShare` 的回退默认分支直接构造 `FileBasedMarkdownFile(this, config.defaultFile)` | 绕过工厂与取用点；新增存储模式时这里会被漏掉，包级说明里为此专门写了提醒 |
| g | `FileBasedMarkdownFile` 的 `context` 构造参数从未使用 | 调用方为它传 Activity 或 `mock()`；测试要用 `mock<Context>()` 占位 |
| h | `FileBasedMarkdownFile#atomicWrite` 直接调 `java.io`，写失败只能靠把文件置只读来造 | 8 处 `assumeTrue(file.setWritable(false))`：只读挡不住 POSIX 上的 rename，用例在 Linux／macOS 上空转（TD-084） |
| i | `SafRecoveryFiles` 用 `uri.hashCode()`（32 位整数）命名恢复件 | 两个 URI 同哈希且其一留有未消费恢复件时互串（TD-090） |

### 2.3 两宿主的镜像编排

| 环节 | `ui/MainScreen.kt#executeMove` | `ui/TopicWorkspaceScreen.kt#executeMove` |
|---|---|---|
| 动词 | 恒为移入 | `moveFlow.verb`（移出或转移） |
| 源、目标句柄 | 源＝当前文档，目标＝主题文档 | 源＝主题文档；目标＝当前文档（移出）或另一主题（转移） |
| 事务 | `withContext(Dispatchers.IO)` 里调 `TopicMoveTransaction.move`；移入且 `moved > 0` 时消费首次移入指路旗标 | 同左，不消费旗标 |
| 失败文案用的存储模式 | 事务**前**取（`fileRepository.isUsingSAF()`） | 事务**后**取（注释写的是「确认那一刻」） |
| 成功善后 | 关全部对话框、退多选 | 关流程、退多选、`reloadKey++` |
| 收尾 | `refreshMain` 时手工刷新＋`refreshEntryCount()`；toast | 移出时手工刷新；toast |

重载后对账：`MainScreen#refreshEntryCount` 与工作区的 `LaunchedEffect(filePath, reloadKey)` 各写一遍同样顺序的四步——选中集过滤、编辑目标陈旧校验、删除目标陈旧校验、`restoredFromExecuting` 重推导。

附带：`MultiSelectTopBar` 的 `onMoveIn` 是必填参数，工作区用不到「移入」钮，只能传 `onMoveIn = {}` 再经 `action` 槽注入自己的按钮。

### 2.4 测试与恢复件

- 写失败注入共 **8 处**，分布在 4 个测试文件：`FileBasedMarkdownFileTest` 5 处、`FileBasedMarkdownFileIntegrityTest` 1 处、`ArchiveRestoreDeduplicationTest` 1 处、`TopicMoveTransactionTest` 1 处（`qa/test-cases.md` §10 与 debt-tracker 记的是「约 6 处」，以本次清点为准）。
- 恢复件命名的全部触点：`SafMarkdownFile` 的两个 `getter`（`bakFile`、`pendingFile`）与次构造里的 `uriHash = uri.hashCode()`；`SafRecoveryFiles.prefixFor`、`backup`、`pending`；测试侧 `SafMarkdownFileTest`（夹具与命名断言）和 `FileRepositoryStorageTest.seedUnconsumedRecoveryFiles` 等 3 处造数。
- 直接实现 `MarkdownFileOperations` 的测试假实现只有 1 个显式的（`TopicMoveTransactionTest` 的 `SafLikeTarget`），另有 2 处 `by real` 委托（`ArchiveTransactionTest`）。

---

## 3. 目标结构

### 3.1 类图

```mermaid
classDiagram
    direction TB
    class MarkdownFileOperations {
        <<interface>>
        +append(content)
        +appendReturningTimestamp(content)
        +readAll()
        +readAllWithStatus()
        +clear()
        +exists()
        +initHeader()
        +deleteEntry(key)
        +deleteEntries(keys)
        +updateEntry(key, newContent)
        +appendMissingEntries(entries)
        +writeAll(content)
        +appendEntry(timestamp, content)
        +documentIdentity
        +readExistingOrNull()
    }
    class BaseMarkdownFile {
        <<abstract>>
        #onWritten
        +append(content)
        +readAll()
        +readAllWithStatus()
        +exists()
        +initHeader()
        +writeAll(content)
        +clear()
        +readExistingOrNull()
        +appendEntry(timestamp, content)
        +appendReturningTimestamp(content)
        +appendMissingEntries(entries)
        +deleteEntries(keys)
        +updateEntry(key, newContent)
        #readForWrite()*
        #writeWhole(newContent, current)*
        #readAllWithStatusLocked()*
        #writeAllLocked(content)*
        #clearLocked()*
        #initHeaderLocked()*
        #existsLocked()*
        #readExistingOrNullLocked()
    }
    class FileBasedMarkdownFile {
        +file
        +documentIdentity
        #readAllWithStatusLocked()
        #writeAllLocked(content)
        #clearLocked()
        #initHeaderLocked()
        #existsLocked()
        #readExistingOrNullLocked()
    }
    class SafMarkdownFile {
        +documentIdentity
        #readAllWithStatusLocked()
        #writeAllLocked(content)
        #clearLocked()
        #initHeaderLocked()
        #existsLocked()
        +releaseRecoveryFiles()
    }
    class FileBasedDocumentIo {
        <<interface>>
        +read(file)
        +exists(file)
        +createNewFile(file)
        +listSiblings(file)
        +createTemp(dir, prefix, suffix)
        +writeAndSync(temp, content)
        +rename(temp, target)
        +overwrite(target, content)
        +delete(file)
    }
    class SafDocumentIo {
        <<interface>>
        +read()
        +write(content)
        +exists()
    }
    MarkdownFileOperations <|.. BaseMarkdownFile
    BaseMarkdownFile <|-- FileBasedMarkdownFile
    BaseMarkdownFile <|-- SafMarkdownFile
    FileBasedMarkdownFile ..> FileBasedDocumentIo : 原子写算法调用原语
    SafMarkdownFile ..> SafDocumentIo : 写入协议调用原语
```

两个后端从此结构对称：**协议与算法在实现类，缝只提供裸原语**。SAF 这一半批次一已经做对（软恢复协议在 `SafMarkdownFile`，`SafDocumentIo` 只有读、写、存在性），默认模式这一半补齐到同样的形状。

### 3.2 谁带写后通知

```mermaid
flowchart TD
    SRA["ShareReceiverActivity#receiveShare"]
    MS["ui/MainScreen"]
    TWS["ui/TopicWorkspaceScreen"]
    AR["ui/ArchiveRestore"]
    OCD["data/StorageConfig.kt#openCurrentDocument"]
    FR["data/FileRepository#setFileLastModified"]
    FACT["util/MarkdownFileFactory"]
    FB["util/FileBasedMarkdownFile<br/>（继承 BaseMarkdownFile）"]
    SAF["util/SafMarkdownFile<br/>（继承 BaseMarkdownFile）"]
    OTHER["主题文档与归档件的句柄"]
    SRA --> OCD
    MS --> OCD
    TWS --> OCD
    AR --> OCD
    OCD -->|"注入 onWritten"| FR
    OCD --> FACT
    FACT -->|"带通知"| FB
    FACT -->|"带通知"| SAF
    OTHER -->|"直接构造，不带通知"| FB
```

### 3.3 接口成员对照

| 成员 | 现状 | 改后 |
|---|---|---|
| `append` | 两实现各一行 | 基类 final：`appendReturningTimestamp(content) != null` |
| `readAll` | 两实现各一行 | 基类 final：`readAllWithStatus().content` |
| `appendReturningTimestamp`、`appendEntry`、`appendMissingEntries`、`deleteEntries`、`updateEntry` | 两实现各一份算法体 | 基类，只写一遍 |
| `appendEntry` 的默认实现 | `= append(content)`，丢时间戳 | 删；成员改抽象，由基类实现 |
| `readAllWithStatus` 的默认实现 | 报不出 `failed` | 删；成员改抽象，两实现各自实现（SAF 的读带恢复） |
| `deleteEntry` | 接口默认委托 `deleteEntries` | 不变（纯委托，没有降级） |
| `writeAll`、`clear` | 两实现各自实现 | 留在子类；写成功后通知 |
| `initHeader`、`exists` | 两实现各自实现 | 留在子类；`initHeader` 不通知 |
| `existsCheckDefinitive` | 接口属性 | 删 |
| `documentIdentity` | 无 | 新增：`String?`，缺省 null |
| `readExistingOrNull` | 无 | 新增：缺省 `readAllWithStatus()` |

---

## 4. 设计决策

每条含：做法、理由、被否的备选、风险与对策。

### D1 写后通知挂在基类单点，只在取用点注入（TD-063 余项、TD-064）

**做法**

- `BaseMarkdownFile` 声明为 `public abstract class`（与两个 `public` 子类的 Kotlin 可见性一致），带 `internal` 构造参数 `onWritten: () -> Unit`（缺省空实现）。
- **锁与通知一并在基类收口**：基类把 `writeAll`、`clear`（以及 `readAllWithStatus`、`initHeader`、`exists`、`readExistingOrNull`）写成持有 `synchronized(FileOperationLock)` 的 `final` 模板方法，子类只需实现无锁的 `protected abstract fun *Locked(...)`。基类的 5 个共享写方法以及 `writeAll`、`clear` 模板方法，在**写盘成功之后**统一经 `private fun notifyWritten()` 调用回调；读失败中止、写失败、免写均不调用。`initHeader` 模板不调用 `notifyWritten()`。
- **回调异常隔离**：`notifyWritten()` 封装为 `runCatching { onWritten() }.onFailure { Log.w(tag, "onWritten callback failed", it) }`。落盘成功后回调自身抛异常**绝不**逆转已成功的写结果，也不会向外逃逸到事务层误判为 `TargetWriteFailed`/`ClearFailed`。
- `openCurrentDocument(context, repository, config)` 建句柄时注入 `repository.setFileLastModified(System.currentTimeMillis())`。
- 其余构造点一律不带：主题文档（`TopicRepository`、`TopicWorkspaceScreen`）、归档件（`ArchiveTransaction`）、恢复件处置（`FileRepository#releaseSafRecoveryFiles`）。它们写的是别的文件，不该刷新主列表。
- 逐操作的等价性见 §5。

**理由**：通知与加锁都在基类模板里单点收口，既不需要在子类 `writeAll`/`clear` 的多个返回点手工补调，也不存在「基类方法吞异常、子类方法抛异常」的语义分裂；「哪些句柄会通知」由构造路径决定，不靠调用方每次记得传或不传。

**被否的备选**

| 备选 | 为什么不 |
|---|---|
| 接口上加 `notifyWritten()`，由调用方在写后调 | 等于换个名字的手工调用，漏调风险原样保留 |
| 子类各自 `override` `writeAll`/`clear` 并各自加锁、各自调 `onWritten()` | 6 个返回点靠人肉维护，漏一个即静默少通知，且异常语义与基类方法分裂 |
| 轮询改读文件系统 mtime 或用 FileObserver | 用户已裁定轮询不动（TD-063） |
| 用一个装饰器包住句柄，在装饰器里通知 | 接口 15 个成员都要转发；事务拿到的是调用方传入的句柄，装饰器不一定在链路上 |
| 让 `FileRepository` 提供一个「带通知的写入」门面，所有写点改调门面 | 等于给 util 再加一层入口，与「当前文档单点归属」方向相反 |

**风险与对策**

- 回调在持锁内、在发起写入的那个线程上执行（主线程或 IO 线程）。`setFileLastModified` 只做一次 SP `apply()`（同步更新内存缓存并排队异步写盘，轮询立即可见，不反向获取 `FileOperationLock`），无死锁与重入隐患。
- 主题文档的句柄与当前文档的句柄可能指向同一份物理文件吗？正常界面到不了（主题在私有目录，自定义目录选不到那里）；真到了，通知也只是多刷新一次主列表。

### D2 三处「清键＋主动刷新」保持不动

`runArchiveAction` 的善后、`applySelectedFile`、`fallbackToDefault` 三处继续 `clearFileLastModified()` 并显式刷新。

归档并清空时，`ArchiveTransaction.run` 对当前文档的 `clear()` 成功会先触发通知（键被写上时间戳），随后善后把键清掉。两者叠加后键的终值与现状相同（空）。中间窗口只在轮询恰好插在「IO 段结束」与「善后」之间时出现，后果是多一次无害的刷新：现状清键之后，轮询看到键从旧值变成空，本来也会多刷一次。

**理由**：零行为变化。去掉善后里的清键、只靠通知也能工作，但键的终值会从「空」变成「时间戳」，不是纯重构所必需。

**被否的备选**：让 `clear()` 不触发通知。那样「清空是写」这条规则要靠调用方记得补通知，又回到手工维护。

### D3 `initHeader` 与 SAF 读路径的回滚不触发通知

- `initHeader` 做的是建文件或补文件头，不改变任何条目；它被 `refreshEntryCount`（文件不存在时）、`applySelectedFile`、`receiveShare` 调用，三处现状都不通知。**改后也不通知**：否则首次启动会在初始刷新之后多出一次轮询刷新，切换到新建的空文件后也会多一次。另：SAF 的 `initHeaderLocked` 直接调用 `io.write(FILE_HEADER)` 而不经 `safAtomicWrite`，不触发旧名 `.bak` 清理（其前置的 `readMainForWrite` 已消费旧 `.pending`）。
- SAF 的 `readAllWithStatus` 可能先把主文件回滚到 `.bak` 再读。回滚发生在这**次**读里，这次读读到的就是回滚后的内容，界面如实显示；若是别的读者完成的回滚，被回滚掉的只可能是一次**已经报了失败**的写入，界面此前显示的正是回滚后的内容（且失效态回到前台本身会主动刷新）。两种情形都不需要额外通知，**保持现状**。

### D4 模板基类收口算法体与锁边界，真实协议差异留在子类（TD-066 ①）

**基类需要的受保护原语**（均在调用方已持 `FileOperationLock` 状态下由基类调用）：

| 原语 | `FileBasedMarkdownFile` | `SafMarkdownFile` |
|---|---|---|
| `readForWrite(): String?`——写路径用的读，读失败返回 null | `readForStatus()` | `readMainForWrite()`（先让主文件回到一致状态；`ensureConsistent() == Recovery.FAILED` 时直接短路返回 `null`，不再多调一次 `io.read()`） |
| `writeWhole(newContent, current): Boolean`——把全文落盘 | `atomicWrite(newContent.toByteArray())` | `safAtomicWrite(newContent, current)` |

**协议差异留在子类的无锁钩子**（加锁与写后通知统一在基类模板方法完成，见 D1）：

| 子类钩子 | 默认文件模式 | 自定义目录模式 | 为什么不并入同一实现 |
|---|---|---|---|
| `readAllWithStatusLocked` | 直接读，`recovered` 恒为 false | 先判定恢复；恢复不了直接报 `failed`，不读主文件 | SAF 的读带恢复副作用 |
| `writeAllLocked` | 不先读，直接原子写 | 先读；读失败不写，不污染 `.bak` | 新建主题与归档件靠「目标不存在也能写」；SAF 必须先有可信的备份 |
| `clearLocked` | 直接原子写文件头 | 先读，再走写入协议 | SAF 不走协议时 provider 先截断，半途被杀会留下空文档 |
| `initHeaderLocked` | 不存在则建目录建文件；读失败返回 false；空白才写文件头 | 先让主文件一致；空白直接 `io.write` 写文件头 | SAF 文档由系统选择器创建，应用不负责建文件 |
| `existsLocked` | 问文件系统 | 问 provider | 原语不同 |

日志由基类统一打，tag 仍取各自类名（`javaClass.simpleName`），与现状一致。

**理由**：`writeAll`、`clear`、`initHeader` 的差异是协议差异而不是 I/O 差异，并进基类就要在基类里写 `if (是 SAF)`；但加锁和写后通知没有差异，留在基类模板里避免子类多返回点漏调。

**被否的备选**：把 5 个方法继续留在两个实现里，只靠测试保证一致（现状）。改规则仍要改两处，TD-066 不算关闭。

### D5 默认文件模式的 I/O 缝按原语切（TD-066 ⑤、TD-084）

新建 `util/FileBasedDocumentIo.kt`。**原子写算法（含父目录护栏、临时件命名规则 `TEMP_PREFIX`/`TEMP_SUFFIX`、孤儿清扫与失败自删）留在 `FileBasedMarkdownFile#atomicWrite`**，缝只提供 `java.io` 的裸原语，对 `FileBasedMarkdownFile` **零反向依赖**：

| 原语 | 生产实现 `RealFileBasedDocumentIo` | 失败时 | 谁用 |
|---|---|---|---|
| `read(file): String?` | `FileInputStream` 读全部字节，按 UTF-8 解码 | 返回 null | 读路径 |
| `exists(file): Boolean` | `file.exists()` | 即 false | `existsLocked()`、`initHeaderLocked`、`readExistingOrNullLocked` |
| `createNewFile(file)` | 建父目录，`createNewFile()` | 抛异常 | `initHeaderLocked` |
| `listSiblings(file): List<File>` | 父目录下的各项 | 目录不可得返回空表 | 原子写前清扫孤儿临时件 |
| `delete(file): Boolean` | `file.delete()` | 即 false | 清孤儿、失败收尾 |
| `createTemp(dir: File, prefix: String, suffix: String): File` | 父目录不存在则先建，在 `dir` 下按 `prefix`/`suffix` 建临时件 | 抛异常 | 原子写第 1a 步（命名常量由 `FileBasedMarkdownFile` 传入，缝不反向引用实现类） |
| `writeAndSync(temp: File, content: ByteArray)` | 写字节并 `fd.sync()` | 抛异常（`atomicWrite` 负责删掉刚建的 `temp`） | 原子写第 1b 步 |
| `rename(temp: File, target: File): Boolean` | `renameTo` | 即 false | 原子写第 2 步 |
| `overwrite(target: File, content: ByteArray)` | `FileOutputStream` 直接覆写 | 抛异常 | 改名失败时的退化路径 |

`FileBasedMarkdownFile` 的次构造接收 `io`（internal），主构造与现状等价、用生产实现。测试替身 `FlakyFileIo` 以委托方式包住生产实现，暴露三个独立开关 `failTempWrite` / `failRename` / `failOverwrite` 并记录 `tempWrites` / `renames` / `overwrites` / `deletes` 计数：8 处既有用例均显式置 `failRename = true` 且 `failOverwrite = true` 并断言两条路径均被尝试（防止只拒改名时走退化覆写悄悄变绿）。8 处注入的逐处改法见 §9.3。

**理由**：与 `SafDocumentIo` 对称（协议在类里、原语在缝里），且彻底消除 `RealFileBasedDocumentIo` 对 `FileBasedMarkdownFile.Companion` 的双向耦合；把临时件创建与写入拆成 `createTemp` ＋ `writeAndSync` 两个原语，连「写临时件中途失败后的自清理」也一并变成确定性可测路径。

**被否的备选**：缝只有一个 `writeAtomic(target, content)`。注入只能做成「写一律失败」，失败后的临时件清理、「改名失败但退化覆写成功」、「写临时件中途失败自删」三条分支就都测不到了；真文件系统的原子写只能另起炉灶直接测缝本身。

**新覆盖**：「改名失败、退化覆写成功」与「写临时件中途失败、临时件已自删」两条分支现状没有任何平台的用例，改后均可确定性覆盖（§9.1），前者同时关闭 `debt-tracker.md` 存量条目 TD-020 ④。

### D6 两个中性契约替代 `existsCheckDefinitive` 与具体类判断（TD-066 ③）

```kotlin
interface MarkdownFileOperations {
    /**
     * 物理文档身份标识（带后端命名空间前缀，如 "file:..." / "saf:..."）。
     * 同一份物理文档的两个句柄必须相等；不同文档尽量不等；无法判定返回 null（调用方按不同文档处理）。
     */
    val documentIdentity: String? get() = null

    /**
     * 若文档确定不存在返回 null；否则等同 readAllWithStatus()。
     * 无法判定不存在或读取失败时返回 ReadResult("", recovered = false, failed = true)，不抛异常。
     */
    fun readExistingOrNull(): ReadResult? = readAllWithStatus()
}
```

| 成员 | `FileBasedMarkdownFile` | `SafMarkdownFile` | 缺省实现为什么安全 |
|---|---|---|---|
| `documentIdentity` | `"file:${file.canonicalPath}"`（取不到返回 `null`） | `"saf:$uriString"`（主构造传入 `uri.toString()`；internal 次构造显式接收 `documentIdentity: String? = null`，方便 JVM 测试构造同 URI 句柄） | `null`＝不触发同文档护栏；命名空间前缀避免不同后端或测试替身的字符串偶撞 |
| `readExistingOrNull` | 覆写 `readExistingOrNullLocked()`（在基类单次 `synchronized(FileOperationLock)` 内完成 `exists`＋`read`，`exists` 异常时返回 `failed = true` 不抛出） | 用缺省（走 `readAllWithStatus()`，单次持锁） | 缺省直接读并把读失败如实报出，**不会把「读不到」说成「不存在」** |

这两个缺省值与被删掉的两个不同：那两个会静默降级（丢时间戳、吞读失败），这两个是保守取值——新后端什么都不写也得到正确行为。`TopicMoveTransaction.move` 的改写见 §9.1 与下表：

| 步骤 | 现状 | 改后 |
|---|---|---|
| ⓪ 同文档护栏 | `source === target`，或两边都是 `FileBasedMarkdownFile` 且规范路径相同 | `source === target`，或两边的 `documentIdentity` 都非空且相等 |
| ③ 目标读 | 按 `existsCheckDefinitive` 分派：真则先 `exists()` 再读，假则直接读 | `target.readExistingOrNull()`；返回 `null` 或内容空白都以文件头起步；`failed` 即 `TargetReadFailed` |

**行为差异**：护栏多认一种情形——两个自定义目录句柄指向同一文件。现状界面到不了（移入的目标恒为主题文档，移出的源恒为主题文档），纯防御。FileBased 与 SAF 混合指向同一物理文件的既有局限（SAF URI 不透明）不变。

### D7 TD-090：摘要命名，旧名两阶段惰性兼容

**命名与编码**：`SafRecoveryFiles.prefixFor(uriString)`＝`appendo_saf_<SHA-256(uriString.toByteArray(Charsets.UTF_8)) 前 8 字节转 16 位小写十六进制>_`。恢复件名形如 `appendo_saf_3f9a…c21_bak`。摘要固定 16 位小写十六进制，与旧名的「带符号十进制整数」形态不会撞（整数最多 11 个字符且不含 `a-f`）。

**`SafRecoveryFiles` 的接口**：`prefixFor(uriString)`、`legacyPrefixFor(uriHash)`（即现状命名，只供兼容使用）、`backup(dir, prefix)`、`pending(dir, prefix)`。

**`SafMarkdownFile` 的次构造**：把 `uriHash: Int` 换成 `recoveryPrefix: String`，并增加 `legacyRecoveryPrefix: String? = null` 与 `documentIdentity: String? = null`。主构造传入：`recoveryPrefix = SafRecoveryFiles.prefixFor(uri.toString())`、`legacyRecoveryPrefix = SafRecoveryFiles.legacyPrefixFor(uri.hashCode())`（与现状 `uri.hashCode()` 逐比特一致，而非 `uri.toString().hashCode()`）、`documentIdentity = "saf:$uri"`。

**兼容做法（两阶段判定）**：不在升级时做一次性迁移。`ensureConsistent()` 对新名、旧名两套恢复件采用**只读预检 → 清理与单次回写**两阶段（详见 §6）：先只读核对两套元数据，任一套不可信即整体返回 `FAILED`、零副作用；均通过后，若两套均需回写则只用新名 `.bak` 回写主文件**一次**，再顺序删 `.pending`、清理旧名恢复件，最后置 `unreportedRecovery`。彻底杜绝「先新后旧串联回写把较新状态覆写成旧版」与「新名已写盘并记提示后旧名才失败」两种破坏不变量的缺陷。

**旧名孤立备份的清理时机**：任何一次 `safAtomicWrite` 写成功之后（以 `runCatching` 隔离删除，失败不影响写返回值与 `onWritten`）；`releaseRecoveryFiles()` 里两套都消费得了时。读路径与 `initHeader` 直写不触发清扫。

**被否的备选**

| 备选 | 为什么不 |
|---|---|
| 启动时把旧名恢复件改名成新名 | 需要遍历私有目录并反推每个旧文件属于哪个 URI；反推不出的只能搁着，等于没解决 |
| 新旧两套串行各自执行一次完整 `ensureConsistent` | 两套均有 `.pending` 时，旧名后跑会把新名刚回滚的内容覆写成更旧版本；且新名已 `RECOVERED` 并置提示、旧名才 `FAILED` 时会破坏「恢复不了零副作用、不记提示」的不变量 |
| 新名直接用完整的 64 位十六进制 | 文件名无谓地长；16 位已是 64 bit，碰撞概率远低于现状的问题量级 |
| 只改命名、不管旧文件 | 升级时未消费的 `.pending` 会变成孤儿，半写状态失去恢复入口（handoff 明确要求避免） |

**残余**：升级前用过、升级后不再访问的自定义目录，其旧名孤立 `.bak`（没有配套 `.pending` 的那种）会一直留在私有目录里。它不参与任何判定，只是一个很小的文件（§14）。

### D8 两宿主：共享执行编排与对账纯函数（TD-065 ②③）

详见 §7。形态定为 `ui/MoveFlow.kt` 里的顶层函数与纯函数，不新增类、不碰 `StateSavers` 与 `MoveFlowHolder` 的快照格式。

### D9 去 `context`、收紧取用点与工厂边界、分享入口消除竞态合流（TD-066 ④⑤）

- `FileBasedMarkdownFile` 去掉构造参数 `context`；`ArchiveTransaction.run` 的 `context` 形参一并去掉（它只为构造归档件句柄而存在），归档事务从此不依赖 Android。调用点清单见 §8。
- `openCurrentDocument(context, config)` 这个只传配置快照的重载**删除**，只留 `openCurrentDocument(context, repository, config = repository.storageConfig())`。同时将 `MarkdownFileFactory` 收窄为 `internal object` 且 `create` 的 `onWritten` 参数**不提供默认值**，杜绝从工厂侧绕过 `openCurrentDocument` 取出无通知句柄。
- `ShareReceiverActivity#receiveShare` 的两条分支合流：自定义目录有效时 `openCurrentDocument(this, fileRepo, config)`；失效时先 `clearFileUri()`，再显式构造 `StorageConfig(useSaf = false, uri = null, defaultFile = config.defaultFile)` 传给 `openCurrentDocument(this, fileRepo, defaultConfig)`。既走唯一取用点并自带通知，又消除「刚 `clearFileUri()` 就与主界面切换新 SAF 并发、导致写入新 SAF 却提示已追加到默认文件」的状态错位竞态。

**等价性**：回退分支今天构造的是 `FileBasedMarkdownFile(this, config.defaultFile)`；传入明确指向默认文件的 `StorageConfig` 后经工厂得到的仍是同一路径，只是多了通知。

---

## 5. 写后回调对照表

前提：通知只挂在「当前文档」的句柄上。下表「主文档上的调用方」一列只列经 `openCurrentDocument` 取到的句柄；主题文档与归档件上的同名调用不带通知，不在表内。

| 操作 | 落盘条件 | 主文档上的调用方 | 现状的手工刷新 | 免写时 | 改后是否通知 | 等价性 |
|---|---|---|---|---|---|---|
| `append` | 见下一行 | 见下一行 | — | — | — | 委托下一行 |
| `appendReturningTimestamp` | 读成功即写 | `ui/EntrySaveOps.kt#tryAppend`（手动输入、添加到日历两路）；`ShareReceiverActivity#receiveShare` | 成功后调（第 1、6、7 处） | 无此情形 | 写成功通知一次 | 相同 |
| `appendEntry` | 读成功即写 | 无（主源码里没有调用方，只有测试在用） | — | 无此情形 | 写成功通知一次 | 无生产影响 |
| `appendMissingEntries` | `added > 0` 才写 | `ui/ArchiveRestore.kt#restoreFromFile` | `Appended` 且 `added > 0` 才调（第 9 处） | 返回结果，不写，不调 | 写成功通知；免写不通知 | 相同 |
| `deleteEntry` | 委托下一行 | `ui/MainScreen.kt#deleteEntry` | 返回 true 才调（第 2 处） | 同下一行 | 同下一行 | 相同 |
| `deleteEntries` | `deleted > 0` 才写 | `TopicMoveTransaction.move` 步骤 6（移入方向，源＝主文档） | 移入成功即调（第 3 处），无命中也调 | 返回 0，不写 | 写成功通知；无命中不通知 | 列表内容不变，只少一次刷新（Δ1） |
| `updateEntry` | 命中才写 | `ui/EntrySaveOps.kt#tryEditSave` | onSaved 里调（第 5 处） | 未命中返回 false，不写，不调 | 写成功通知；未命中不通知 | 相同（内容未变时 `tryEditSave` 根本不调到本方法） |
| `writeAll` | 读成功即写 | ① `ui/MainScreen.kt` 启动段的旧数据隔离迁移；② `TopicMoveTransaction.move` 步骤 5（移出方向，目标＝主文档，待追加非空才调） | ① 写成功才调（第 4 处）；② 移出成功即调（第 8 处），全部跳过也调；移出时源删失败不调 | 由调用方决定调不调 | 写成功通知一次 | ① 相同；② 全部跳过时不通知（Δ1），源删失败时通知（Δ2，补漏刷） |
| `clear` | 读成功即写 | `ArchiveTransaction.run`（归档并清空） | 善后里**清键**并显式刷新 | 无此情形 | 写成功通知，随后被善后清键 | 键的终值相同（D2） |
| `initHeader` | 不存在则建空文件；存在且空白才写文件头；否则不写 | `ui/MainScreen.kt#refreshEntryCount`、`#applySelectedFile`、`ShareReceiverActivity#receiveShare` | 都不调 | 非空白文件不写 | 不通知（D3） | 相同 |
| SAF 读路径的回滚 | 有未消费的 `.pending` 时回写主文件 | 任何一次读 | 不调 | — | 不通知（D3） | 相同 |

**这张表靠什么保证**：基类的通知点集中在「写成功」那一行，由 §9.1 的通知矩阵用例在两个后端上逐格钉住；宿主侧 9 处手工调用的删除没有 JVM 用例可钉（两个宿主是 Compose 界面），靠本表论证，加 §9.4 的真机受影响面回归。

---

## 6. TD-090 升级兼容状态表

`ensureConsistent()` 对新名、旧名两套恢复件采用**两阶段判定**：先只读预检两套，任一套备份不可信即整体返回 `FAILED`（不碰主文件、不删标记、不记提示）；预检都通过后再清理无效 `.pending`，并至多执行**一次**主文件回写。

### 6.1 第一阶段：只读预检（不修改任何文件）

对单个前缀分类（新名、旧名各算一次）：

| 该前缀下的盘上状态 | 预检分类 |
|---|---|
| 无 `.pending` | `CLEAN`（旧名若有孤立 `.bak`，留到写成功或释放时清） |
| 有 `.pending`、无 `.bak` | `STALE_MARKER`（可删的孤立标记） |
| 标记记录的字节数 ≠ `.bak` 实际长度 | `CORRUPT`（备份不可信） |
| 旧版标记（未记字节数）且 `.bak` 为空 | `STALE_MARKER`（可删的空旧标记） |
| 其余（`.pending` 与 `.bak` 匹配） | `NEEDS_REPLAY`（需要回写该套 `.bak`） |

**预检门禁**：若新名或旧名任一套为 `CORRUPT`，立即整体返回 `Recovery.FAILED`——两套恢复件原样保留，**不碰主文件，不删任何标记，不置 `unreportedRecovery`**。

### 6.2 第二阶段：清理与单次回写（合成表）

两套均通过预检后，先删掉任意处于 `STALE_MARKER` 状态的 `.pending`，再按是否需要回写合成为最多一次主文件回写：

| 新名预检 | 旧名预检 | 动作 | 整体结局 | 何时出现 |
|---|---|---|---|---|
| `CLEAN` / `STALE_MARKER` | `CLEAN` / `STALE_MARKER` | 删无效 `.pending`（若有） | `NONE` | 常态 |
| `CLEAN` / `STALE_MARKER` | `NEEDS_REPLAY` | 用旧名 `.bak` 回写主文件；失败保留旧 `.pending` 返 `FAILED`；成功则**先删旧 `.pending` 再 `runCatching` 删旧 `.bak`**，目录项落盘，置 `unreportedRecovery` | `RECOVERED`（或回写失败 `FAILED`） | **升级时的典型情形**：旧版本写到一半被杀，升级后首次访问 |
| `NEEDS_REPLAY` | `CLEAN` / `STALE_MARKER` | 用新名 `.bak` 回写主文件；失败保留新 `.pending` 返 `FAILED`；成功则删新 `.pending`，目录项落盘，置 `unreportedRecovery` | `RECOVERED`（或回写失败 `FAILED`） | 新版本写到一半被杀 |
| `NEEDS_REPLAY` | `NEEDS_REPLAY` | **只用新名 `.bak` 回写主文件一次**；失败保留两套 `.pending` 返 `FAILED`；成功则先删新 `.pending`，再顺带删旧 `.pending` 与 `runCatching` 删旧 `.bak`，目录项落盘，置 `unreportedRecovery`（只记一次提示） | `RECOVERED`（或回写失败 `FAILED`） | 降级再升级（README 不建议降级） |
| 任一套为 `CORRUPT` | — | 第一阶段已短路返回，零副作用 | `FAILED` | 备份落盘未完成或损坏 |

**顺序与容错要求**：删除顺序一律**先 `.pending` 后 `.bak`**；旧名 `.bak` 删除失败以 `runCatching` 隔离，绝不逆转 `Recovery.RECOVERED` 结局。`unreportedRecovery` 为进程级 `AtomicBoolean`，即便同时消费两套，也只置一次、界面只提示一次。

### 6.3 清理与 `releaseRecoveryFiles()` 契约

| 时机 | 动作 |
|---|---|
| `safAtomicWrite` 写成功之后 | 以 `runCatching` 隔离删旧名 `.bak`（若在）；删除失败只记日志，**不参与 `safAtomicWrite` 返回值，也不压制 `onWritten`**。此时旧名 `.pending` 必已被消费（写路径先经 `ensureConsistent`，`FAILED` 已中止） |
| `releaseRecoveryFiles()`（切换数据文件、回退默认） | 先调两阶段 `ensureConsistent()`；若返 `FAILED`，两套恢复件原样保留并返回 `false`；否则分别删新、旧两套 `.bak`（`val removedNew = bakFile.delete(); val removedLegacy = legacyBakFile?.delete() == true`），任一删掉则 `syncDirectory(recoveryDir)` 并返回 `true`，两套均不存在则返回 `false` |
| 读路径与 `initHeader` 直写 | 不清扫旧名孤立 `.bak`，不增加额外文件操作 |

**不变量保持**：「标记在则备份必完整」「恢复不了不删标记、不碰主文件、不记提示」「切换／回退不删未消费的恢复件」三条在两套合成下原样成立。

---

## 7. TD-065：两宿主收口

### 7.1 共享执行编排（②）

`ui/MoveFlow.kt` 新增：

```kotlin
/** 一次移入／移出／转移的全部输入。句柄与语境由宿主准备好。 */
internal data class MoveRequest(
    val source: MarkdownFileOperations,
    val target: MarkdownFileOperations,
    val keys: Set<EntryKey>,
    val useSaf: Boolean,          // 失败文案用的存储模式，事务发起时取
    val sourceName: String,
    val targetName: String,
    val firstMoveGuide: () -> String? = { null }   // 仅移入且 moved > 0 时在 IO 线程调用，异常隔离
)

/**
 * 三动词共享的执行编排：防重入与动词校验 → 同步置 executing=true → IO 线程跑事务 → 映射结果 →
 * 按结果推进流程状态 → 回调宿主善后。
 * - 若 flow.executing 已为 true 或 flow.verb == null，直接返回 null，不发起协程；
 * - 严禁在 CancellationException / finally 里复位 executing：TD-051 依赖配置变更保存快照时
 *   executing 保持 true 才能在重建后触发 restoredFromExecuting 重推导；
 * - onSuccess 只在事务成功时调用一次（宿主在这里关流程、退多选、重载）；
 * - onSettled 在成败落定后各调用一次（宿主在这里 toast、按 outcome.refreshMain 主动刷新）。
 */
internal fun CoroutineScope.executeMove(
    flow: MoveFlowHolder,
    request: MoveRequest,
    io: CoroutineDispatcher = Dispatchers.IO,
    onSuccess: () -> Unit,
    onSettled: (MoveOutcome) -> Unit
): Job?
```

执行顺序与护栏：

1. 在 `launch` **之前**同步检查：`if (flow.executing) return null`；`val verb = flow.verb ?: return null`；同步调用 `flow.markExecuting(true)`（防双击重入，且立即可被重建快照捕获）。
2. 协程内：`val result = withContext(io) { TopicMoveTransaction.move(request.source, request.target, request.keys) }`；若 `verb == MoveVerb.MOVE_IN && result is MoveResult.Success && result.moved > 0`，以 `runCatching { request.firstMoveGuide() }.getOrNull()` 隔离调用（不因旗标异常中断收尾）。
3. 事务正常返回后复位 `flow.markExecuting(false)`（若外层被协程取消，`CancellationException` 必须直接上抛、**绝不**复位 `executing`，保 TD-051；非取消的 `Exception` 才复位 `executing`）。
4. `MoveOutcomeMapping.map(verb, result, ...)`；成功则 `onSuccess()`，`SameDocument` 不动上下文，其余 `flow.markFailed()`（MainScreen 现状外层的 `if (outcome.keepRetryState)` 是冗余判断——`MoveOutcomeMapping.fail()` 恒置 `keepRetryState = true`，统一去掉）；最后调用 `onSettled(outcome)`。
5. **Δ2 对齐 `MoveOutcomeMapping.map`**：将 `MOVE_OUT + MoveResult.SourceDeleteFailed` 的 `refreshMain` 同步改为 `true`（与 Δ2 语义对齐，工作区不消费、零副作用），并在 `MoveOutcome.refreshMain` 的 KDoc 说明该字段表示「主文档内容已变更，`MainScreen` 据此决定是否立即显式刷新」。

**宿主侧各保留什么**

| | `MainScreen#executeMove` | `TopicWorkspaceScreen#executeMove` |
|---|---|---|
| 前置检查 | 目标为空则返回；选中集为空则关全部对话框（`closeMoveFlow()`） | 选中集为空则关流程（`moveFlow.close()`）；动词为空则返回；转移时目标为空则返回 |
| 取句柄 | 源＝当前文档；目标＝主题文档 | 源＝主题文档；目标＝当前文档（移出）或主题文档（转移） |
| `firstMoveGuide` | 消费旗标，返回指路后缀 | 不传 |
| `onSuccess` | 关全部对话框、退多选 | 关流程、退多选、`reloadKey++` |
| `onSettled` | `refreshMain` 时 `refreshEntryCount()`；toast | toast |

改后两处的手工刷新调用都删掉：主界面那次由句柄的通知替代，显式的 `refreshEntryCount()` 保留；工作区那次完全由通知替代（见 §5 的 `writeAll` 一行）。工作区转移方向的 `targetName` 改为事务发起前取，与主界面一致（事务期间界面被确认框遮挡，无观察差异）。

### 7.2 重载后对账（③）

`ui/MoveFlow.kt` 新增纯函数：

```kotlin
internal data class ReloadReconciliation(
    val selectedKeys: Set<EntryKey>,
    val editingTargetStale: Boolean,
    val deleteTargetStale: Boolean,
    val closeFlowAndExitSelection: Boolean
)

internal fun reconcileAfterReload(
    previousSelection: Set<EntryKey>,
    current: List<LinkEntry>,
    editingKey: EntryKey?,
    deleteKey: EntryKey?,
    restoredFromExecuting: Boolean   // 为 false 时跳过第 4 步，closeFlowAndExitSelection 恒 false
): ReloadReconciliation
```

内部仍调 `retainedSelection` 与 `MoveRestoreDecision.decide`，这两个已有用例的纯函数不动。宿主的四段对账各缩成「算一次＋写回状态」：

- 写回赋值逐条对应现状：主界面删除目标陈旧时多关一个确认框；`closeFlowAndExitSelection == true` 时，主界面调 `moveFlow.close()`（**不**调 `closeMoveFlow()`，保留 `sameNameExisting` 现状行为）＋`exitSelectionMode()`，工作区调 `moveFlow.close()`＋内联退多选；
- **`restoredFromExecuting` 消费规则**：当 `moveFlow.restoredFromExecuting == true` 时，宿主在首次重载对账后**无条件**调用 `moveFlow.consumeRestoredFromExecuting()`（无论 `closeFlowAndExitSelection` 为 true 还是 false，即 `KEEP_RETRY` 分支也要消费一次性标记）。

### 7.3 `MultiSelectTopBar`

`onMoveIn` 改为可空且有缺省（`(() -> Unit)? = null`）；缺省的 `action` 只在 `onMoveIn` 非空时渲染「移入」钮。主界面的调用一字不改，工作区删掉 `onMoveIn = {}`。

### 7.4 不碰的东西

`MoveFlowHolder` 的字段、`snapshot()`／`restored()`、`MoveFlowHolderSaver`、六枚 Saver、`MoveFlowRestoreEffect`——全部原样。TD-065 ①（每宿主状态收成类）维持后置裁定。

---

## 8. 去 `context` 的调用点清单

### 8.1 主源码

| 文件 | 处数 | 改法 |
|---|---|---|
| `ShareReceiverActivity.kt` | 1 | 整处删除（D9 合流后不再直接构造） |
| `data/TopicRepository.kt#createEmptyTopic` | 1 | 去第一个实参（`TopicRepository` 自身持有的 `context` 保留，`topicsDir()` 用） |
| `ui/MainScreen.kt#executeMove` | 1 | 去第一个实参 |
| `ui/TopicWorkspaceScreen.kt` | 10 | 去 `FileBasedMarkdownFile` 构造的第一个实参（读、编辑、追加×2、归档源、批量删除、事务源、转移事务目标、复制全部、分享全部）。注意：同段移出目标调的是 `openCurrentDocument(context, fileRepository)`，其首参是 `Context` 不是 `FileBasedMarkdownFile` 构造参数，**不动** |
| `util/ArchiveTransaction.kt#run` | 1 | 去实参；`run` 的 `context` 形参及 `import android.content.Context` 一并删除 |
| `util/MarkdownFileFactory.kt#create` | 1 | 去实参（`create` 自己的 `context` 保留，SAF 分支要用） |
| `ui/ArchiveFlow.kt#runArchive` | 1 | 调 `ArchiveTransaction.run` 时去实参（`runArchive` 自己的 `context` 保留，toast 要用） |

### 8.2 测试源码（8 个文件、28 处）

| 文件 | 处数 | 改法 |
|---|---|---|
| `util/ArchiveTransactionTest` | 14 | 4 处构造与 10 处 `ArchiveTransaction.run` 调用都去第一个实参 |
| `util/FileBasedMarkdownFileIntegrityTest` | 4 | 去 `context` 实参（`newFile` 夹具一处改完） |
| `util/TopicMoveTransactionTest` | 4 | 同上 |
| `ui/ArchiveRestoreDeduplicationTest` | 2 | 同上 |
| `util/FileBasedMarkdownFileTest`、`integration/EntryDeletionIntegrationTest`、`util/SecondLevelEquivalenceTest`、`util/ExportFormatTest` | 各 1 | 同上；`ExportFormatTest` 里的 `mock()` 一并消失 |

改完后这些测试类里的 `private val context: Context = mock()` 与 `org.mockito.kotlin.mock` 的 import 大多可以删掉——由编译器与 IDE 的未使用提示逐个确认，不预先断言。

---

## 9. 测试设计

纪律不变：覆盖生产路径的用例直调生产逻辑；先写能变红的用例，再改代码。

### 9.1 新增

| 测试类（位置） | 钉住什么 | 对应 |
|---|---|---|
| `util/WriteNotifyTest` | 通知矩阵，在两个后端上各跑一遍：追加、指定时间戳追加、批量追加、批量删除、编辑、`writeAll`、`clear` 写成功各通知一次；读失败中止不通知（含 SAF 的 `writeAll`/`clear` 读失败早退）；写失败不通知（含 `clear()` 写失败）；免写（`added == 0`、无命中、未命中）不通知；`initHeader` 两种落盘都不通知；SAF 读路径回滚不通知；`onWritten` 回调抛异常不逆转写成功返回值；不带回调的句柄一切照常 | D1、D3、§5 |
| `util/BaseMarkdownFileTest` | 双后端经基类的等价契约（按被测类 `BaseMarkdownFile` 命名）：同一组输入下，两个后端在 5 个共享方法上的返回值与**主文档字节**相同；免写格（`added == 0`、`deleted == 0`、`updateEntry` 未命中）零写入（SAF 查 `writes.isEmpty()`，FileBased 查 `tempWrites == 0`）；时间戳单调递增（补齐 SAF 侧缺失）；读失败与写失败的返回语义相同 | D4 |
| `util/FileBasedMarkdownFileTest` 增例 | 改名失败（`failRename = true`、`failOverwrite = false`）、退化覆写成功：返回 true、内容正确、临时件已删、`renames == 1 && overwrites == 1`（同时闭 TD-020 ④）；改名失败且覆写失败：返回 false、内容原样、临时件已删；写临时件中途失败（`failTempWrite = true`）：返回 false、内容原样、刚建的临时件已自删 | D5 |
| `util/SafMarkdownFileTest` 增例 | 命名规则（UTF-8 SHA-256 前 8 字节 16 位小写 hex、确定性、与旧名形态不撞）；§6.2 两阶段合成表的每一格（含双 `NEEDS_REPLAY` 只回写新名一次、新名 `NEEDS_REPLAY`＋旧名 `CORRUPT` 整体 `FAILED` 零副作用零提示、新名孤立 `.bak`＋旧名可恢复对→已恢复且新名 `.bak` 不动）；旧名孤立 `.bak` 在写成功后被清且删除失败不逆转写结果；`releaseRecoveryFiles` 对两套的处置与返回值 | D7、§6 |
| `util/TopicMoveTransactionTest` 增例 | 两个 SAF 句柄同 URI → `SameDocument` 零副作用；`documentIdentity` 为 null 的假实现不触发护栏；假实现覆写与 source 相同的 `documentIdentity` → 触发 `SameDocument`；`SafLikeTarget` 改为验证缺省 `readExistingOrNull` 仍不咨询 `exists()` | D6 |
| `data/FileRepositoryStorageTest` 增例 | 当前文档句柄写成功后 `file_last_modified` 被更新（默认与自定义目录两种模式）；主题文档句柄写成功后不被更新；只传配置快照的旧重载已不存在（编译期） | D1、D9 |
| `ui/MoveExecutionTest` | 共享编排：成功 → `onSuccess` 恰好一次、流程已推进、`executing` 复位；失败 → `failed` 置位、`onSuccess` 不调；`SameDocument` 上下文不动；事务执行期间 `executing` 为 true（由 `source.readAllWithStatus` 假实现在事务内回调采集，而非 `executeMove` 返回后读）；防重入（`executing == true` 返 `null`）；动词为 null 返 `null` 不发起；指路旗标只在移入且 `moved > 0` 时消费且异常隔离不中断收尾；协程被取消（`CancellationException`）时 `executing` 保持 `true`（守 TD-051） | D8 |
| `ui/ReloadReconcileTest` | 对账：选中集过滤、编辑目标陈旧、删除目标陈旧、执行中恢复后（含 `restoredFromExecuting = true` 且选中集非空 → `closeFlowAndExitSelection = false` 即 `KEEP_RETRY` 格，以及 `restoredFromExecuting = false` 格）的四者全组合 | D8 |

`ui/MoveExecutionTest` 需要 `kotlinx.coroutines` 的 `CoroutineScope` 与可注入的调度器：测试用 `runBlocking` 加 `Dispatchers.Unconfined`（取消用例用可控 `CompletableDeferred`＋`cancel()`），只读 `state.value`、不调 Compose snapshot API，编排函数的 `io` 参数就是为此而设。**不引入新依赖**（不加 `kotlinx-coroutines-test`）。

### 9.2 适配（断言不变，只改夹具）

| 测试类 | 改什么 |
|---|---|
| `util/FileBasedMarkdownFileTest`、`util/FileBasedMarkdownFileIntegrityTest`、`ui/ArchiveRestoreDeduplicationTest`、`util/TopicMoveTransactionTest` | §9.3 的 8 处注入（含 `TopicMoveTransactionTest` ⑪ 改名去掉「真实 IO」字样）；§8.2 的去 `context` |
| `util/ArchiveTransactionTest` | §8.2 的去 `context`；S6 时 `SafMarkdownFile(io, tmp.root, 99) {}` 的第三参由 `Int` 改为 `recoveryPrefix: String` |
| `integration/EntryDeletionIntegrationTest`、`util/SecondLevelEquivalenceTest`、`util/ExportFormatTest` | §8.2 的去 `context` |
| `util/TopicMoveTransactionTest` 的 `SafLikeTarget` | 去掉 `existsCheckDefinitive` 覆写；新增的两个成员用缺省实现 |
| `util/SafMarkdownFileTest` | 夹具的 `hash` 换成前缀；命名断言 `recoveryFileNames_areDerivedFromUriHash` 改写为新旧两套命名 |
| `data/FileRepositoryStorageTest` | `openCurrentDocument(context, config)` 改为带仓库的重载；造恢复件的 3 处改用 `legacyPrefixFor`（天然变成旧名兼容用例，并同步更新 `clearFileUri_deletesRecoveryFiles_whenNothingIsPending` 注释），再各补一个新名变体 |

### 9.3 TD-084：8 处注入逐处改法

统一做法：被测句柄用 `FlakyFileIo` 构造，显式置 `failRename = true`、`failOverwrite = true` 并断言 `renames > 0 && overwrites > 0`（防止只拒改名时走退化覆写悄悄变绿），代替「把文件置只读」；去掉 `assumeTrue`、`setWritable(false/true)` 与过时注释，改成开关复位。

| # | 用例 | 被测句柄 | 断言与命名说明 |
|---|---|---|---|
| 1 | `FileBasedMarkdownFileTest.deleteEntries_writeFailure_returnsNull_notZero_thenRetrySucceeds` | `md` | 断言不变＋计数断言 |
| 2 | `FileBasedMarkdownFileTest.append_writeFailure_returnsFalse_contentIntact_thenRetrySucceeds` | `md` | 断言不变＋计数断言。「失败后不残留孤儿 tmp」从碰运气变成对真实清理路径的断言 |
| 3 | `FileBasedMarkdownFileTest.appendReturningTimestamp_writeFailure_returnsNull_contentIntact_thenRetrySucceeds` | `md` | 断言不变＋计数断言 |
| 4 | `FileBasedMarkdownFileTest.appendEntry_writeFailure_returnsFalse_contentIntact_thenRetryPreservesTimestamp` | `md` | 断言不变＋计数断言 |
| 5 | `FileBasedMarkdownFileTest.append_writeFailure_onBlankFile_doesNotRewriteHeader` | `md` | 断言不变＋计数断言；注释标明守的是 `current.isBlank()` 分支，避免与第 2 条混淆 |
| 6 | `FileBasedMarkdownFileIntegrityTest.appendMissingEntries_writeFailure_returnsNull_contentIntact_thenRetrySucceeds` | `md` | 断言不变＋计数断言 |
| 7 | `ArchiveRestoreDeduplicationTest.restore_targetWriteFails_reportsFailed_nothingHalfAppended` | `current`（恢复目标） | 断言不变＋计数断言；注明与第 6 条的覆盖关系：本例多守一层 `restoreFromFile` → `RestoreResult.Failed` 映射 |
| 8 | `TopicMoveTransactionTest.move_realIoFailureOnSourceDeleteEntries_mapsSourceDeleteFailed` → 改名 `move_ioFailureOnSourceDeleteEntries_mapsSourceDeleteFailed` | 源句柄另建一个带 `FlakyFileIo` 的实例；目标句柄仍用生产实现 | 断言不变＋计数断言；标题与段注释去掉「真实 IO」避免 TD-084 结案后误导 |

**真文件系统的原子写与孤儿临时件测试怎么保留**：它们本来就不靠权限注入，一直在生产实现上跑，原样不动——`atomicWrite_cleansOwnOrphan_only_andLeavesPrefixAllyDocuments`、`tempFileMatcher_recognizesOwnTempFilesOnly`、`tempFile_suffixIsNotMarkdown`，以及 `appendMissingEntries_readFailure_returnsNull_nothingWritten`（用一个目录充当文件来造读失败，本来就不依赖平台）。

### 9.4 回归矩阵

**JVM（每一步提交前全量 `--rerun`）**

| 步骤（§10） | 主判据所在的测试类 | 对应用例 |
|---|---|---|
| S1 | `FileBasedMarkdownFileTest`、`SafMarkdownFileTest`、`ArchiveTransactionTest`、`TopicMoveTransactionTest` | TC-010、TC-013、TC-115、TC-049 |
| S2 | `FileBasedMarkdownFileTest`、`FileBasedMarkdownFileIntegrityTest`、`ArchiveRestoreDeduplicationTest`、`TopicMoveTransactionTest` | TC-010、TC-114、TC-122、TC-126 |
| S3 | §8.2 的 8 个类＋`FileRepositoryStorageTest` | TC-014、TC-111、TC-115、TC-117 |
| S4 | `BaseMarkdownFileTest`＋两个后端的全部既有用例 | TC-002、TC-005、TC-007、TC-010、TC-011、TC-013、TC-112、TC-117 |
| S5 | `TopicMoveTransactionTest` | TC-047、TC-049 |
| S6 | `SafMarkdownFileTest`、`FileRepositoryStorageTest`、`ArchiveTransactionTest` | TC-013、TC-112、TC-113 |
| S7 | `WriteNotifyTest`、`FileRepositoryStorageTest`、`ArchiveRestoreDeduplicationTest` | TC-010、TC-022、TC-056、TC-114 |
| S8 | `MoveExecutionTest`、`ReloadReconcileTest`、`MoveOutcomeMappingTest`、`MoveRestoreDecisionTest`、`MoveFlowHolderRestoreTest`、`MultiSelectTest` | TC-102、TC-105、TC-043、TC-043b、TC-050 |

**真机受影响面（在 qa 包上，含数据安全类必跑项与主通道为 JVM 的增强腿；最终清单由计划钉死）**

| 面 | 用例 | 为什么在这个面上 |
|---|---|---|
| 分享接收 | TC-051、TC-052、TC-053、TC-054、TC-055、TC-056、TC-057、TC-116、TC-123 | D9 合流回退默认分支、通知改由句柄发出；TC-053/055/116 属数据安全类（§0.3.1 不适用抽查），尤其 TC-055/116④ 守住「仅文件分享绝不误清 SAF 配置」 |
| 主列表增删改与刷新 | TC-001、TC-002、TC-005、TC-007、TC-015、TC-080、TC-126 | 6 处手工调用被删；TC-015 是否定断言（仅应用内写盘触发）；TC-126 守住启动期建文件失败不崩溃且 `initHeader` 不通知 |
| 移入、移出、转移 | TC-050、TC-044、TC-045、TC-047、TC-048、TC-102、TC-105 | 编排共享；同文档护栏与目标读改写；Δ1（TC-048）、Δ2（TC-047 补步骤）落在这里 |
| 归档与恢复 | TC-014、TC-020、TC-021、TC-022、TC-097、TC-099b、TC-099c | `clear()` 触发通知（TC-014 补观察主列表无异常闪烁）；归档事务去 `context`；TC-099c 属数据安全类，恢复段走第 9 处删除点 |
| 切换、失效态与读失败 | TC-012、TC-110、TC-111、TC-124 | 取用点签名收紧；三处清键保持不动；TC-124 属数据安全 P0，是「读失败中止不通知」在真机上的出口 |
| 自定义目录软恢复 | TC-013 | 恢复件改名；旧名兼容要在真机上至少走一遍「旧版本留下恢复件 → 升级 → 首次读回滚并提示」 |
| 工作区自身 | TC-090、TC-093、TC-094 | 主题句柄去 `context`；主题写入不得误刷主列表 |

TC-ID 均已用 `python -I qa/tools/tc_index.py check` 核对存在。

---

## 10. 分步提交顺序（每步独立合入、先绿后进）

`qa/test-cases.md` §0.3.1 第 2 条：重构类批次的每一步抽取单独成提交，提交前全量 JVM `--rerun` 全绿。顺序遵循「先加后删」：每一步之后代码都可编译、行为不变。

| 步 | 内容 | 主要改动 | 对应 |
|---|---|---|---|
| S1 | 接口清理 | `appendEntry`、`readAllWithStatus` 改抽象（两个实现早已覆写） | TD-066 ② |
| S2 | 默认模式 I/O 缝 | 新增 `FileBasedDocumentIo`（9 原语）与生产实现；`atomicWrite` 改调原语；8 处注入替换；新增退化覆写与临时件写入失败自删用例 | TD-066 ⑤、TD-084、TD-020 ④ |
| S3 | 去 `context` | §8 全部调用点 | TD-066 ⑤ |
| S4 | 模板基类 | 新增 `BaseMarkdownFile`（本步无构造参数），收口 `FileOperationLock` 模板方法，迁入 5 个算法体与 `append`/`readAll`（注：含 `FileBasedMarkdownFile#readAll` 委托路径统一到 `readAllWithStatus().content`，I/O 等价）；本步**不带**回调 | TD-066 ① |
| S5 | 中性契约 | `documentIdentity`（带 `file:`/`saf:` 命名空间前缀，补 `SafMarkdownFile` 次构造参数）、`readExistingOrNull`；事务步骤 ⓪ 与 ③ 改写；删 `existsCheckDefinitive` | TD-066 ③ |
| S6 | 恢复件摘要 | `SafRecoveryFiles` 新旧命名（UTF-8 SHA-256 16 位小写 hex）；`SafMarkdownFile` 两阶段双前缀判定与清理；适配 `SafMarkdownFileTest`、`FileRepositoryStorageTest`、`ArchiveTransactionTest` | TD-090 |
| S7 | 写后通知 | `BaseMarkdownFile` 加 `onWritten` 与 `runCatching` 隔离的 `notifyWritten()`（两子类次构造各加一行）；`MarkdownFileFactory` 收窄为 `internal`；取用点注入并删两参重载（显式同步 `MainScreen#refreshEntryCount` 两参调用）；删 9 处手工调用；分享入口消除竞态合流；`MoveOutcomeMapping` 对齐 Δ2 | TD-063 余项、TD-064、TD-066 ④ |
| S8 | 两宿主收口 | 共享编排（返 `Job?`、防重入、取消不复位 `executing`、隔离 `firstMoveGuide`）与对账；两宿主接线；`MultiSelectTopBar` | TD-065 ②③ |
| S9 | 文档与债务 | §12 的全部同步项 | — |

S2 排在 S4 之前：先把写失败用例变成三个平台都真正执行，后面每一步搬运算法时它们才算数。S4 与 S7 分开：搬运模板骨架的 diff 不混进通知行为改动，评审时一眼能核对。

---

## 11. 与现状的行为差异

| # | 差异 | 用户能不能感觉到 | 定性 |
|---|---|---|---|
| Δ1 | 免写不再触发刷新：移入时源里无命中、移出时全部跳过（前提是源删成功或未执行）。现状这两种情形会把键写成当前时间 | 不能。列表内容没变，只是少一次轮询刷新（TC-048 补观察滚动位置不变） | 等价 |
| Δ2 | 移出时「目标已写全、源删除失败」：现状主文件变了却不通知，回到主界面看不到刚移出的条目，要等下一次写入或冷启动；改后随即出现（`MoveOutcomeMapping` 的 `refreshMain` 同步对齐为 `true`） | **能**。这是一次修复 | 顺带修复，需用户确认 |
| Δ3 | 工作区执行移出／转移时，失败文案用的存储模式改为事务发起时读取（此前是事务结束后），转移 `targetName` 同理改为发起前取 | 极端竞态下（事务期间分享入口恰好回退默认）文案变体可能不同；主界面一直是发起时读取，改后两宿主一致，也与工作区代码注释的本意一致 | 等价 |
| Δ4 | 两个实现各写各的失败日志，改由基类统一（tag 不变） | 不能（只影响 logcat 文案） | 等价 |
| Δ5 | 同文档护栏多认「两个自定义目录句柄指向同一文件」 | 不能（界面到不了） | 防御 |
| Δ6 | 移入时 `firstMoveGuide` 消费异常不再中断 `executeMove` 收尾（`runCatching` 隔离）；`onWritten` 回调异常不再逆转已落盘的写成功结果 | 正常路径无感；异常路径避免 UI 卡在执行态或误报写失败 | 防御 |

Δ2 的建议处置：JVM 侧由 `WriteNotifyTest` 钉住「事务目标写成功即通知」；真机侧 TC-047（移出失败重试）的打断点正是「源删失败、目标已写全」，但现状步骤停留在工作区观察不到主列表——须在 TC-047 **补一步＋一句判据**：「失败态下按返回回到主列表 → 主列表随即出现这些条目（现状不出现，先红后绿）→ 再进工作区 → `chmod 700` → 重试」。修改步骤与判据须经用户确认（§13 Q1）。

**Δ2 勘误（2026-12-10，S10 真机新旧对照，经用户确认）**：上表 Δ2 与上面「Δ2 的建议处置」一段里关于用户可见性的判断（「现状不出现，先红后绿」）不成立。同一份步骤分别装重构前包（`main@befbbea`＝v1.6.2 代码）与批次二包实测：失败态下重构前包不触碰刷新键（前后读数相同），批次二包触碰（1796873073605 → 1796873336119）——**内部差异属实**；但重构前包在失败态下按返回回到主列表，第一眼同样是「已收集 8 条」、移出的两条各 1 处，其后 60 秒读数不变。原因：`MainScreen` 在主题页／工作区叠上来时离开组合树，回栈时重新组合，`LaunchedEffect(Unit)` 无条件重读文件——这一支本就不依赖刷新键。**订正后的 Δ2**：「移出时目标已写全、源删除失败」这一支现在也经句柄触碰刷新键，与文件现状保持一致；**用户不能感觉到**，定性由「顺带修复」改为「等价（内部信号对齐）」。TC-047 补的那一步与判据保留（两版都过，作回归判据），「先红」没有出现；`MoveOutcomeMapping` 的 `refreshMain=true` 对齐不变（工作区不消费该字段）。批次二包按同一份步骤回到主列表的第一眼读数见计划 §3「S10 执行记录」；TC-047 补步在批次二包上的结论见同处。

---

## 12. 文档同步义务

| 文档 | 要改什么 | 何时 |
|---|---|---|
| `docs/architecture.md` | §1.1 依赖规则（`FileBasedMarkdownFile` 不再要求调用方传 `Context`，`ArchiveTransaction` 不再依赖 Android）；§2 模块地图增 `BaseMarkdownFile.kt`、`FileBasedDocumentIo.kt` 两行，并改写 `MarkdownFileFactory`、`FileBasedMarkdownFile`、`SafMarkdownFile`、`SafDocumentIo`（同步修正过时 KDoc）、`TopicMoveTransaction`、`ArchiveTransaction`、`MoveFlow`、`StorageConfig`、`ShareReceiverActivity` 各行；§3.5 时序图的步骤 ⓪ 与 ③；§4.1 删去「`ShareReceiverActivity` 直接实例化两个实现类」一段、「易漏的四个」里的 `existsCheckDefinitive` 换成新契约；§4.2 恢复件摘要命名与两阶段旧名兼容；§6.1 全景图里那条边的标签、§6.3 的写点清单；§7 新增 4 个测试类与用例总数；§8.1 批次二与 TD-090 状态、§8.3 碰撞面改写为已收窄；§11 评审清单里「分享入口直接实例化的路径」与「新增写入路径补调 `setFileLastModified`」两条改写；修订记录 | S9 |
| `qa/test-cases.md` | §9 的「恢复件哈希碰撞未防护（TD-090）」改为已修；§10 的 TD-084 标已落地并把「约 6 处」订正为 8 处，同时给「SAF 基础编辑删除追加回归」注「JVM 侧已由 `BaseMarkdownFileTest` 覆盖，真机腿仍 backlog」；TC-010 方式列补「经 `FileBasedDocumentIo` 缝注入，跨平台」；TC-122 挂入退化覆写与临时件自删确定性用例；TC-049 步骤补「两个自定义目录句柄指向同一文件／同 URI」；TC-047 视 §13 Q1 裁定补一步＋一句判据；TC-048 补主列表无可见刷新观察、TC-014 补归档并清空后无闪烁观察；4 个新测试类挂入对应 TC-ID 方式列（`WriteNotifyTest`→TC-056、`BaseMarkdownFileTest`→TC-117、`MoveExecutionTest`→TC-102/TC-050、`ReloadReconcileTest`→TC-105）；修订记录加一行 | S9 |
| `docs/plans/debt-tracker.md` | TD-063、064、066、084、090 及存量 TD-020 ④ 结项登记；TD-065 记「②③ 完成，① 维持后置」；Δ2 另记一条顺带修复 | S9 |
| 五份包级 `CLAUDE.md`（根包、`util`、`ui`、`data`、`src/test`） | 依赖关系与扩展指南里涉及本批的句子：根包「`ShareReceiverActivity` → `FileBasedMarkdownFile`」；util 的关键文件表、模式速记、扩展指南；ui 的「文件刷新机制」一段与 `MoveFlow` 行；data 的 `StorageConfig` 行；test 目录的测试类清单与类数/用例数。**均需用户同意** | S9 |
| `CHANGELOG.md` | 未发布段：Δ2 记为修复；其余记为内部重构 | S9 |
| `docs/architecture-map.html` | 批次二视图从「改后」变成「现状」 | S9 之后 |
| `docs/plans/active/batch2-refactor-handoff.md` | 批次收尾时按清理口径删除 | 收尾 |

---

## 13. 开放问题（已裁定：2026-12-07 用户确认，Q1~Q6 全按「建议」列）

| # | 问题 | 建议（三方评审后收敛） | 不采纳时的代价 |
|---|---|---|---|
| Q1 | Δ2（移出时源删失败，主列表现在会刷新）接受为顺带修复吗？TC-047 是否补一步「失败态下返回主列表看条目出现」＋对应判据？ | 接受 Δ2，并给 TC-047 **补一步＋一句判据**（现行步骤停在工作区观察不到主列表，只补判据测不到）。先红后绿，同时钉住工作区 `executeMove` 走单点取用 | 不补步骤则 Δ2 与删除第 8 处手工调用都没有真机验收依据 |
| Q2 | 默认模式的 I/O 缝按原语切（9 原语：含 `createTemp`＋`writeAndSync` 拆分），还是只给一个 `writeAtomic`？ | 按 9 原语切：与 `SafDocumentIo` 对称、零反向耦合，且确定性覆盖「退化覆写成功」「失败后临时件清理」「写临时件中途失败自删」全部三条分支（顺带闭 TD-020 ④） | 缝更窄，但三条分支继续没有确定性用例 |
| Q3 | 旧名恢复件只做「按 URI 的两阶段惰性消费与清理」（§6），不在启动时全局清扫，可以吗？ | 可以。启动期反推不出未知 URI；两阶段判定保证零副作用与不变量闭合，残余只是个别很小的不参与判定的 `.bak` | 启动期全扫也无法安全处理未知 URI |
| Q4 | 删掉只传配置快照的 `openCurrentDocument(context, config)` 重载，并把 `MarkdownFileFactory` 收窄为 `internal`？ | 删并收窄。编译器彻底堵住「不经过取用点拿出无通知句柄」的两条绕行口 | 保留绕行口，漏通知的风险仍在 |
| Q5 | 共享编排做成 `ui/MoveFlow.kt` 里的顶层函数（`CoroutineScope.executeMove` 返回 `Job?`），还是并进 `MoveFlowHolder` 类？ | 顶层函数。Holder 保持纯可序列化状态，避免作用域与 `rememberSaveable` 生命周期错配 | 给 Holder 注入作用域，快照语义要重新论证 |
| Q6 | 新增 4 个测试类的命名与落位：`util/WriteNotifyTest`、`util/BaseMarkdownFileTest`（评审后由 `StorageBackendContractTest` 改名，按被测类命名）、`ui/MoveExecutionTest`、`ui/ReloadReconcileTest`，并挂入对应 TC-ID 方式列，可以吗？ | 如表。与项目按被测对象命名的既有惯例一致，且不留无 TC 归属的孤儿测试类 | 仅命名与映射 |

---

## 14. 不做清单与残余

**明确不做**（handoff §2.3 与已裁定事项）

- TD-065 ①：每宿主状态收成类、6 枚 Saver 并成 2 枚——已裁定后置。
- ViewModel——已裁定不上；三条升级触发条件不变。
- TD-008（主线程 I/O 的其余写点）——维持现状。
- TD-082、TD-083、TD-086、TD-087——独立低优债，不扩批。
- 轮询机制、轮询间隔、SP 键 `file_last_modified` 的语义——不动。
- 时间戳单调策略；「末条」的取法——不动。
- SAF 写入协议四步与恢复判定表——不改口径，只是两阶段参数化到两个前缀。
- FileBased 与 SAF 混合指向同一物理文件时的同文档判定——既有局限，不在本批。
- 引入 `kotlinx-coroutines-test` 或任何新依赖——不引入。

**残余**

- 旧名孤立 `.bak`：升级前用过、升级后不再访问的自定义目录，其无配套标记的旧 `.bak` 留在私有目录（D7）。
- 宿主侧删除的 9 处手工调用没有 JVM 用例，靠 §5 的对照表与 §9.4 真机回归守底。

---

## 附：核对命令

```bash
./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1   # 先看 BUILD SUCCESSFUL，再读用例数
python -I qa/tools/tc_index.py check                              # 用例目录：ID 重复、悬空引用
python -I qa/tools/tc_index.py gate TC-051 TC-052 TC-053 TC-055 TC-056 TC-057 TC-116 TC-123 TC-047 TC-048 TC-050 TC-014 TC-022 TC-099c TC-124 TC-126 TC-013   # 生成真机门禁清单，贴进批次计划
git grep -n "setFileLastModified(" -- Appendo/src/main             # 验收口径 1：应只剩 data/StorageConfig.kt 一处
git grep -n "setWritable" -- Appendo/src/test                      # 验收口径 5a：应为空（含 false/true 与过时注释）
git grep -n "assumeTrue" -- Appendo/src/test                       # 验收口径 5b：应只剩 TopicRepositoryTest 一处
```

# 工具层目录说明 (`util/`)

## 目录职责

工具层＝条目与文件协议层：封装文件 I/O 操作和 Markdown 条目格式，采用策略模式＋工厂模式实现双存储后端；「什么是一条条目」的知识收敛在 `EntryParser`（纯函数）。

## 关键文件

| 文件 | 职责 | 设计角色 |
|------|------|---------|
| `EntryParser.kt` | **条目知识唯一收敛点**：parse/format、条目区间定位 `findEntrySpan`（单条编辑用）、单条编辑 `buildUpdatedLines`、批量删除行算法 `buildContentWithoutEntries`、批量追加规划 `buildContentWithAppendedMissing`、时间戳单调、隔离标记与旧数据迁移、出口格式化 `formatForExport`、计数——纯函数，写、读、删三侧共享同一套扫描 | 核心 |
| `ParsedEntry.kt` / `ReadResult.kt` | util 纯数据：解析条目／读结果（含 `recovered` 与 `failed` 标志） | 数据类 |
| `EntryKey.kt` | 条目标识 `timestamp\|content`：单条编辑与删除、批量删除、移入事务、去重、多选勾选都按它寻址；时间戳不保证唯一，不能单独作标识 | 数据类 |
| `MarkdownFileOperations.kt` | 文件操作接口＋全局锁 `FileOperationLock`＋中性契约（`documentIdentity` 物理文档身份、`readExistingOrNull` 事务目标读——均保守缺省）；成员以本文件为准，勿依文档里的散文清单 | 策略接口 |
| `MarkdownFileFactory.kt` | 按存储模式创建实现（`internal`，批次二收窄）；唯一调用方＝`data.openCurrentDocument`，`onWritten` 参数无缺省——不经取用点拿不到无通知句柄 | 工厂 |
| `BaseMarkdownFile.kt` | 模板基类（批次二）：两实现逐行重复的 5 个读—改—写算法＋`append`/`readAll` 包装只写一遍；加锁收口为 final 模板方法（子类只实现无锁 `*Locked` 钩子）；写后通知单点 `notifyWritten()`（构造参数 `onWritten`，runCatching 隔离） | 模板基类 |
| `FileBasedMarkdownFile.kt` | 默认文件存储（继承基类）：真原子写（临时件＋fsync＋rename；临时件不以 `.md` 结尾，残留不会被当成主题或归档）；I/O 经 `FileBasedDocumentIo` 缝 | 具体策略 A |
| `FileBasedDocumentIo.kt` | 默认模式的 I/O 缝（批次二）：read／exists／createNewFile／listSiblings／delete／createTemp／writeAndSync／rename／overwrite 九原语＋生产实现 `RealFileBasedDocumentIo`——JVM 测试注入确定性写失败（`FlakyFileIo`） | I/O 缝 |
| `SafMarkdownFile.kt` | SAF 存储（继承基类）：写入协议（备份落盘→标记落盘→写主文件→删标记）与两阶段双前缀恢复判定（新名摘要＋旧名惰性兼容）；恢复不了时读报失败、写入中止、恢复件不删 | 具体策略 B |
| `SafDocumentIo.kt` | SAF 的 I/O 缝：读／写／存在性三个原语（`SafDocumentIo`／`AndroidSafDocumentIo`）、恢复件命名（`SafRecoveryFiles`——新名＝URI 的 SHA-256 前 16 位小写 hex，`legacyPrefixFor` 旧名兼容）、目录项落盘钩子（`AndroidFs`）。`SafMarkdownFile` 只依赖它，因此可在 JVM 上测 | I/O 缝 |
| `ArchiveTransaction.kt` | 归档事务：单次持锁内读源→写归档件→（按路径）清空源；结果五分类 `ArchiveTxResult`；不依赖 Android（批次二去 context） | 核心（事务） |
| `TopicMoveTransaction.kt` | 移入/移出/转移组合事务：单次持锁先写目标后删源，`MoveResult` 六分类（含 `SameDocument` 防御护栏——步骤⓪走 `documentIdentity`、目标读走 `readExistingOrNull`，不判具体类） | 核心（事务） |
| `ShareIntake.kt` | 分享内容判定纯函数：文本／超长／仅文件／无效（`ShareReceiverActivity` 消费） | 工具 |
| `RefreshGuard.kt` | 列表刷新守卫纯函数：读失败／疑似异常读取跳过刷新、header-only 合法空放行 | 工具 |
| `MarkdownFormatter.kt` | 文件级常量（`FILE_HEADER`、归档文件名格式、分隔形态） | 工具类 |
| `DuplicateHintThrottle.kt` | 重复内容提示 5 秒节流（进程内单例） | 工具 |
| `CalendarEntryMapper.kt` / `CalendarLauncher.kt` | 添加到日历：标题映射纯函数＋`ACTION_INSERT` 拉起日历 | 工具 |

## 系统级机制 → 架构文档

本包涉及的系统级现状**只在 `docs/architecture.md` 维护**（分工规则见其文末），此处不复制，改前必读：

- 接口成员清单与全局锁 `FileOperationLock` → architecture.md §4.1/§4.3（接口成员以 `MarkdownFileOperations.kt` 为准；锁由 `BaseMarkdownFile` 模板方法统一收口，子类勿自行 `synchronized`）
- Markdown 条目格式、ZWSP 隔离两条不变量、出口剥离规则、条目寻址（`EntryKey`） → §3.1~§3.3
- 时间戳排序与单调防碰撞、重复时间戳并存 → §3.2 与 §9 ADR
- 存储双模式、主界面失效态、原子写／SAF 写入协议与软恢复、恢复件处置、写后通知（`onWritten`——仅「当前文档」句柄经取用点注入） → §4.1/§4.2/§6.3
- 读失败契约（`readAllWithStatus`） → §4.4

**模式速记**：策略模式（`MarkdownFileOperations` 双实现，经 `BaseMarkdownFile` 模板基类共享算法与锁——统一接口隔离 I/O 差异，双 Activity 并发入口）＋工厂（`MarkdownFileFactory`）。新增逻辑优先落纯函数（util `object`，纯 JVM 可测——`EntryParser` 存在的直接原因）；碰 Android I/O 的路径把 I/O 抽成可注入的缝（`SafDocumentIo`／`FileBasedDocumentIo`），算法骨架留在 JVM 上测。

## 依赖关系

```
data.openCurrentDocument → MarkdownFileFactory (注入 onWritten 写后通知)
                          → BaseMarkdownFile ← FileBasedMarkdownFile / SafMarkdownFile

BaseMarkdownFile                   → EntryParser (5 个读—改—写算法共用)
FileBasedMarkdownFile              → BaseMarkdownFile、FileBasedDocumentIo (I/O 缝 → java.io)
SafMarkdownFile                    → BaseMarkdownFile、SafDocumentIo (I/O 缝 → ContentResolver / DocumentFile / Os)
ArchiveTransaction                 → MarkdownFileOperations (源)＋FileBasedMarkdownFile (归档件)；不依赖 Android
TopicMoveTransaction               → MarkdownFileOperations (源与目标，可为不同实现；同文档判定走 documentIdentity)
ShareIntake                        → 无（只用到 Intent 的常量）

FileRepository (data层)            → MarkdownFormatter (归档文件名格式)、SafMarkdownFile.releaseRecoveryFiles
ShareReceiverActivity              → data.openCurrentDocument (两条分支合流)、ShareIntake
CalendarEntryMapper                → EntryParser (stripIsolationMarkers 出口剥离)
```

## 扩展指南

- **添加新存储后端**：继承 `BaseMarkdownFile`，实现无锁 `*Locked` 协议钩子与 `readForWrite`/`writeWhole` 两原语（加锁与写后通知由基类模板收口，子类勿自行 `synchronized` 或手工调通知），在 `MarkdownFileFactory.create()` 中添加分支；分享入口已合流到 `data.openCurrentDocument`，无绕过工厂的直连需要检查
- **修改 Markdown 格式**：改 `EntryParser`（parse/format/正则/时间戳全部收敛在此），注意向后兼容（旧秒级文件仍需能解析）；同步修订 `docs/architecture.md` §3
- **添加新文件操作**：在 `MarkdownFileOperations` 接口添加方法，所有实现类需同步更新。读写都持 `FileOperationLock`；跨多个原语的「读—改—写」放在同一次持锁里，中途不放锁；读失败经 `readAllWithStatus` 的 `failed` 上报，不得当成空文件

# 数据层目录说明 (`data/`)

## 目录职责

数据层，管理文件存储偏好设置和归档／主题文件操作。采用 Repository 模式隔离数据访问。

## 关键文件

| 文件 | 职责 |
|------|------|
| `FileRepository.kt` | 文件存储偏好管理、SAF URI 持久化与授权。切换数据文件先校验后提交（`saveFileUri`：写探针→取持久化授权→才写配置）；切换与回退前先消费该文件的恢复件（`clearFileUri`，消费不了不删）；首次启动检测；归档文件名生成 `getArchiveFile(sourceTopic)`（主题名变体＋同秒 `_n` 递增后缀，上限 100 不覆盖，主／题统一）；companion 持有 SP 文件名共享常量 `APPENDO_PREFS` |
| `StorageConfig.kt` | 当前数据文件的**唯一取用点**：`storageConfig()` 每次重读持久化配置生成快照，`openCurrentDocument(context, repository, config)` 按快照建句柄并注入写后通知（写盘成功自动触碰 `file_last_modified`；只留此一个重载——批次二 S7 起，不经这里拿不到带通知的句柄）。界面不缓存存储模式与 URI——要句柄就调它 |
| `ThemePreferences.kt` | 主题三态偏好：`theme_mode` 键读写（缺省／非法回退 SYSTEM）、`applyWindowTheme`（Activity 冷启动 setTheme） |
| `ArchiveRepository.kt` | 归档文件的增删查、时间戳解析（尾部锚定三类形态＋sourceTopic＋`archiveFileFor` 单点）、内容读取（`ArchiveFile` 数据类定义在此文件内，无独立文件） |
| `TopicRepository.kt` | 主题文档管理（`topics/` 目录、命名校验、创建／删除／改名、createdAt 元数据、首次移入指路旗标） |

## 系统级机制 → 架构文档

双存储模式、数据文件访问失效的处置（主界面不自动回退、分享接收路径自动回退）、切换校验、原子写／SAF 写入协议与软恢复、恢复件处置、SharedPreferences 键清单均为系统级现状，**只在 `docs/architecture.md` 维护**（§4.1/§4.2/§3.6，分工规则见其文末），此处不复制。

## 线程安全

- `FileRepository` 和 `ArchiveRepository` 本身不是线程安全的
- 文件并发写入通过 `util/FileOperationLock`（全局锁）保护
- `ShareReceiverActivity` 在 IO 线程执行写入，通过 `FileOperationLock` 与 `MainScreen` 互斥
- `saveFileUri()`／`clearFileUri()` 有文件 I/O（写探针、恢复件回写），须在后台线程调用；`storageConfig()`／`getFileUri()` 只读已载入内存的 SharedPreferences，可在任意线程调用

## 已知问题

- `file_last_modified` 是应用自维护的 SP 逻辑时间戳（非文件系统 mtime），用于 MainScreen 2 秒轮询；批次二起由「当前文档」句柄的写后回调自动维护（仅取用点注入；免写与失败不触碰）——不再靠各写点手工补调；外部编辑不会触发刷新。
- 分享接收路径判定自定义目录失效后仍会自动回退默认文件并清除配置（以 toast 明示）——与主界面「保留配置、进失效态」的处置不同，属 specs 108 声明的已知残余。

## 依赖关系

```
FileRepository → util/MarkdownFormatter (归档文件名格式)
               → util/SafMarkdownFile (切换／回退前消费恢复件)
               → Android SharedPreferences / ContentResolver / DocumentFile API
StorageConfig  → util/MarkdownFileFactory (按配置快照建句柄，注入 onWritten 写后通知)

ArchiveRepository → util/MarkdownFormatter (时间戳正则、格式)
```

## 扩展指南

- **添加新的存储模式**：在 `FileRepository` 添加新模式的状态管理，在 `util/MarkdownFileFactory` 添加对应实现
- **添加新的数据源**：创建新的 Repository 类，遵循现有模式（构造函数接收 Context）
- **修改存储偏好**：所有偏好键定义在 `FileRepository.Companion` 中；界面侧不得缓存存储模式或 URI，一律经 `storageConfig()`／`openCurrentDocument()` 现取

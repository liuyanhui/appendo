# 主包目录说明 (`com.yiyue31.android.appendo`)

## 目录职责

应用的入口层，包含 Activity 定义与 Navigation 路由。不包含业务逻辑。（无 Application 子类——v1.5.0 随提醒子系统退役删除，无 Application 初始化。）

## 关键文件

| 文件 | 职责 |
|------|------|
| `MainActivity.kt` | 主 Activity，初始化 FileRepository 并通过 Navigation Compose 管理页面路由（main/topics/topic_workspace/archive_list/archive_detail） |
| `ShareReceiverActivity.kt` | 独立 Activity，处理外部分享 Intent（ACTION_SEND）。只接收 `EXTRA_TEXT` 里的文本：分享的是文件（只有 `EXTRA_STREAM`）不写入，toast「不支持接收文件，未追加」；判定经 `util/ShareIntake`；IO 协程写入后回执并自动关闭；配置变更重建出的实例直接收尾，不重复追加 |

## 架构要点

### 双 Activity 与导航

- **MainActivity**：主界面入口，经 `AppendoNavHost` 管理 Compose Navigation 路由（持有主题三态 State、冷启动窗口主题）
- **ShareReceiverActivity**：接收分享内容，后台线程写入后 `finish()`；读 Intent 兜住异常（畸形 Intent 不致崩溃）；回执 toast 与收尾经主线程 Handler 投递

为什么是两个 Activity、完整路由图、路径参数约定、归档命名与解析规则：见 `docs/architecture.md` §1.2/§3.5（系统级现状只在该文档维护——分工规则见其文末）。

### 业务子包

`data/`（存储偏好与归档／主题管理）、`ui/`（Compose 界面）、`util/`（纯逻辑核心与文件协议）。提醒子系统已随 v1.5.0 退役（specs 16.C，系统日历承接）；各子包详见各自 CLAUDE.md；跨模块协作与数据协议见 `docs/architecture.md`。

## 依赖关系

```
MainActivity → data/FileRepository (创建实例并传入 Compose)
             → data/ThemePreferences (主题三态读写)
             → data/ArchiveRepository (归档元数据解析)
             → ui/MainScreen, ui/TopicListScreen, ui/TopicWorkspaceScreen,
               ui/ArchiveListScreen, ui/ArchiveDetailScreen
             → ui/theme/AppendoTheme, ui/theme/ThemeMode
             → util/EntryParser (归档条目计数)

ShareReceiverActivity → data/FileRepository (存储配置与切换)
                      → data/openCurrentDocument (两条分支合流：自定义目录有效按配置快照取句柄；失效时清配置后显式传默认 StorageConfig——句柄自带写后通知，批次二起不再直接实例化实现类)
                      → util/ShareIntake (分享内容判定)

（无 Application 子类——v1.5.0 随提醒子系统退役删除）
```

## 扩展指南

- **添加新页面**：在 `AppendoNavHost` 中添加新的 `composable` 路由
- **添加新的 Intent 入口**：创建新 Activity 并在 AndroidManifest.xml 注册 intent-filter；读 Intent 一律兜异常
- **添加导航参数**：使用 `navArgument` 定义。路径参数发送侧 `Uri.encode` 一次，Navigation 对 String 类型的路径参数解码一次——接收侧不要再解（多解一次会把名字里的字面「%」解坏）

# 测试目录说明 (`test/`)

## 目录职责

单元测试和集成测试。按被测模块组织目录结构，与源码目录一一对应。

## 目录结构

```
test/java/com/yiyue31/android/appendo/
├── data/
│   ├── ArchiveNameParseTest.kt                 — 归档命名/解析（尾部锚定、同秒 _n 不覆盖）
│   ├── FileRepositoryFirstLaunchTest.kt        — FileRepository 首次启动逻辑
│   ├── FileRepositoryStorageTest.kt            — 存储配置取用点、切换先校验后提交、切换/回退不删未消费的恢复件
│   ├── FileRepositorySwitchTest.kt             — switchFileGuarded 编排（探针失败/取授权失败/提交失败）
│   ├── ThemePreferencesTest.kt                 — 主题三态偏好（缺省/非法回退 SYSTEM）
│   └── TopicRepositoryTest.kt                  — 主题文档管理（topics/ 增删改名）
├── integration/
│   └── EntryDeletionIntegrationTest.kt         — 条目删除端到端（真文件，直调生产 deleteEntry）
├── ui/
│   ├── ArchiveOutcomeMappingTest.kt            — 归档二选一决策映射全组合＋主题侧确认框与成功提示文案
│   ├── ArchiveRestoreDeduplicationTest.kt      — 归档恢复去重（直调生产 appendMissingEntries/restoreFromFile）
│   ├── ChooseAppendToastTest.kt                — 重复内容追加 toast 旁注（防硬编码漂移）
│   ├── EntryKeySaverTest.kt                    — EntryKey Saver round-trip（按 key 保全草稿归属与待删除条目）
│   ├── MarkdownParserTest.kt                   — parseMarkdownEntries 包装器
│   ├── MoveExecutionTest.kt                   — 共享执行编排（防重入、取消不复位 executing、旗标三边界）
│   ├── MoveFlowHolderRestoreTest.kt            — 移入流程快照恢复
│   ├── MoveOutcomeMappingTest.kt               — 移入/移出/转移决策映射全组合
│   ├── MoveRestoreDecisionTest.kt              — 事务中断后恢复重推导＋流程步过重建后的补数决策
│   ├── MultiSelectTest.kt                      — 多选选中集维护纯函数
│   ├── ReloadReconcileTest.kt                — 重载后对账纯函数全组合（含 KEEP_RETRY 格）
│   ├── StateSaversTest.kt                      — Saver round-trip/损坏穷举
│   ├── StorageAccessDecisionTest.kt            — 数据文件访问判定的决策表
│   ├── TopicBadgeTest.kt                       — 主题首字标色板（对比度独立复算）
│   └── theme/
│       └── ThemeModeTest.kt                    — resolveDarkTheme 纯函数（模式×系统深浅）
└── util/
    ├── ArchiveTransactionTest.kt               — 归档事务（五分类；并发追加不丢）
    ├── BaseMarkdownFileTest.kt                — 双后端经基类的等价契约（返回值与主文档字节、免写零写入、单调）
    ├── CalendarEntryMapperTest.kt              — 添加到日历标题映射
    ├── DuplicateHintThrottleTest.kt            — 重复提示节流
    ├── EntryParserIntegrityTest.kt             — 条目区间定位、批量追加规划、时间戳单调与时区、隔离标记
    ├── EntryParserTest.kt                      — EntryParser 全量（读/写/边界/旧数据迁移）
    ├── ExportFormatTest.kt                     — 出口格式化 formatForExport＋字符级出口干净度
    ├── FileBasedMarkdownFileIntegrityTest.kt   — 按 key 的编辑/删除、批量追加、临时件命名与清理、initHeader 失败
    ├── FileBasedMarkdownFileTest.kt            — FileBasedMarkdownFile 真类（真 FS＋I/O 缝写失败注入）
    ├── RefreshGuardTest.kt                     — 列表刷新守卫
    ├── SafMarkdownFileTest.kt                  — SAF 写入协议、两阶段双前缀恢复判定（经 I/O 缝＋临时目录恢复件）；回滚提示归属
    ├── SecondLevelEquivalenceTest.kt           — 秒级旧条目等价类（v1.4 前无 .SSS）
    ├── ShareIntakeTest.kt                      — 分享内容判定（文本/超长/仅文件/无效）
    ├── TopicMoveTransactionTest.kt             — 组合事务六步编排/失败态矩阵、身份契约三态
    └── WriteNotifyTest.kt                     — 写后通知矩阵（两后端各一遍：写成功通知、失败/免写不通知、回调异常隔离）
```

（当前 37 个测试类、433 个用例，2026-12-07；清单随批次增长，权威口径见 `docs/architecture.md` §7 与 §12。）

## 测试分类

| 目录 | 测试类型 | 说明 |
|------|---------|------|
| `data/` | 单元测试 | Repository 逻辑，需要 Mock Android Context |
| `integration/` | 集成测试 | 多模块协作场景，验证端到端流程 |
| `ui/` | 单元测试 | UI 逻辑（解析、去重、判定），纯 JVM 可执行 |
| `util/` | 单元测试 | 文件操作逻辑 |

## 运行测试

```bash
./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1   # JVM 单测（全量约 433 例）
./gradlew :Appendo:assembleDebug :Appendo:assembleQa            # 日常包与验收包
```

> 本环境 Robolectric 不可用（SSL 无法下载 android-all jar），`src/androidTest` 源集也没有建。做法：FileBased 路径用纯 JVM＋真实临时文件（I/O 经 `util/FileBasedDocumentIo` 缝，写失败注入用 `FlakyFileIo`——三平台确定性执行）；SAF 路径经可注入的 I/O 缝（`util/SafDocumentIo`）在 JVM 上测算法与失败分支；界面与真实 provider 的行为（授权失效、各家文档选择器差异）靠 **qa 包真机手动验证**（`assembleQa`，包名加 `.qa` 后缀，不碰日常数据；清单见 `qa/test-cases.md` 与批次计划）。

## 编码规范

- 测试覆盖率要求参见项目根目录 `CODINGRULES.md`
- Bug 修复必须附带回归测试
- 新功能开发应编写对应单元测试
- **覆盖生产路径的用例必须直调生产逻辑**——不得只测一份与生产镜像的算法（`EntryDeletionIntegrationTest` 曾因此空转，见 debt-tracker TD-070；`ArchiveRestoreDeduplicationTest` 曾只测镜像算法，见 test-cases TC-022）
- 读不了 Android 的路径，把 I/O 抽成可注入的缝再测，不要为了测试去改生产边界

## 扩展指南

- **添加新测试**：按被测模块放入对应子目录，并更新上面的目录结构清单
- **新模块的测试**：创建与源码相同的包路径目录
- **Mock 使用**：Android Context／ContentResolver 等 API 手动 Mock（`mock<Context>()`——仅 data 层 Repository 测试仍需要，见 `FileRepositoryStorageTest`；存储实现类自批次二起无 Android 依赖，util 测试不再 mock）；Robolectric 在本环境不可用，不要新增依赖它的用例

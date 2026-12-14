# 发布核对脚本（操作的是正式包）

`rel.py` 是 v1.6.2 发布时用的正式包核对工具：发布门槛 §0.3.2 第 4 项（装机冷启冒烟，TC-001）与「升级前后用户数据逐字节不变」的证据由它产出。

> **它操作的是正式包——用户手机上真实在用的那份应用和真实笔记**，不是 qa 包。跑之前先读下面的「红线」。

## 流程

```bash
python -u -I qa/release/rel.py before     # 只读基线：数据文件原文、外部与内部目录 tar、基线 json 落到备份目录；记大小／sha256／修改时间／条数
python -u -I qa/release/rel.py install     # adb install -r 覆盖安装正式包；核对版本号与装机字节
python -u -I qa/release/rel.py smoke       # TC-001 冷启冒烟：两次读到稳定的「已收集 N 条」且与数据文件条数一致、无崩溃日志；结束发 HOME
python -u -I qa/release/rel.py after       # 与基线比对：数据文件（sha256／大小／修改时间）与外部私有目录（逐文件字节）任何一项变了即失败
```

`after` **不**对内部目录（应用私有的 `files` 与 `shared_prefs`）判失败，只记「相同／变了／少了／新增」几个数：首次冷启时 AndroidX 的 profileInstaller 会重写自己的标记文件（v1.6.2 那次是 5 个里变了 1 个），做不成零容忍。这一项要人看一眼数字。

`before` **不覆盖已有的备份**：目录里已经有基线时，先把整个备份目录挪到带时间戳的旁边目录（`daily-backup-prev-<时间>`）。所以清理 `qa/out/` 之前，先把 `daily-backup*` 挪到别处——那是升级前唯一一份原文备份。

辅助：`rel_probe.py`（只读探查，只出数量与是否）、`rel_diag.py`（冷启冒烟中止后的只读诊断，打印前把共享存储路径抹掉）。
上一次的发布记录见 [`docs/plans/completed/data-integrity-plan.md`](../../docs/plans/completed/data-integrity-plan.md) §4。

## 版本号来源

2026-12-14 起，`rel.py` 通过 `app_version()` 自动从 `Appendo/build.gradle.kts` 读取 `versionName` 与 `versionCode`，不再在脚本里硬编码，发版前只需更新 `build.gradle.kts`。

## 红线

- `before` 写出的备份件**含用户内容**，只落在不入库的目录：缺省 `qa/out/daily-backup`，可用环境变量 `APPENDO_DAILY_BACKUP_DIR` 改。
- 不打印正式包任何文件的名字、路径与内容。证据里只有结构性信息：数量、大小、条数、是否，以及用来比对「前后相同」的哈希前缀与修改时间。界面树只取「已收集 N 条」与若干已知文案是否出现，取完即弃、不落盘；失败时的异常文本先抹掉数据文件路径再记。
- 正式包在前台、且最近 60 秒内有触摸时不装（认定用户正在用）；其余情况等用户放下手机（10 秒无触摸，最多等 300 秒）。锁屏开着做不了冒烟（会先点亮屏幕，不解锁）。
- 只处理数据文件在本机共享存储上的情形——自定义目录不是 primary 文档时拒绝执行。
- `install` 是覆盖安装（`adb install -r`），不清数据；在这台 realme 上不触发「安装增强防护」。

## 收编时做过的改动

- 开头两行 bootstrap（定位 `qa/lib`），取代写死的本机目录。收编时这里多写了一级（照搬了套件脚本的写法），三份脚本导不进来；独立审计后的复查里发现并改正。
- 备份目录由写死的路径改为「环境变量 `APPENDO_DAILY_BACKUP_DIR`，缺省 `qa/out/daily-backup`」，统一用正斜杠；APK 路径取 `drv.APK_DEBUG`。
- `before` 不再覆盖已有的备份（见上）；不带参数、参数多了或子命令不认识时打印用法并退出 2，不再抛异常。
- 机械改写经 AST 差分核对；用法守卫与备份不覆盖这两段有免设备的检查（`qa/lib/selftest.py` 的第 17 项，全程不碰设备和正式包）。**收编后未在真机重跑**。

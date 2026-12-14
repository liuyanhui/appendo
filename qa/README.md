# qa/ — 测试子项目

> **定位**：Appendo 的测试子项目，与应用源码（`Appendo/`）并列、独立管理。它管三件事：
>
> 1. **测试用例与验收标准**——[`test-cases.md`](./test-cases.md) 是全项目用例与判据的唯一权威源；
> 2. **真机验收资产**——驾驭库 `lib/`、按批次归档的验收脚本 `suites/`、发布核对脚本 `release/`；
> 3. **门禁工具**——用例目录校验与批次门禁清单 `tools/`。
>
> JVM 单元测试**不在这里**：它们直测应用内部逻辑（大量 `internal` 成员），必须与应用同模块编译，留在 `Appendo/src/test/`。
> 系统级测试策略的权威描述在 [`docs/architecture.md`](../docs/architecture.md) §7；本文件是操作手册，两者不一致以那里为准。
> 建立于 2026-12-03，来历见文末「收编说明」。

## 目录

| 路径 | 内容 |
|---|---|
| `test-cases.md` | 用例与判据唯一权威源（103 条表行）。批次计划只引用 TC-ID，不复制判据 |
| `lib/` | 真机驾驭库，见下表 |
| `suites/<批次>/` | 真机回归套件（现行唯一套件为 `suites/batch2-refactor/`，各有索引；早期的 `batch1-data-integrity/` 已于 2026-12-14 移除，历史见 git tag `v1.6.3`） |
| `release/` | 发布门槛里操作**正式包**的核对脚本（备份、覆盖安装、冷启冒烟、前后核对） |
| `tools/tc_index.py` | 用例目录工具：校验、按级别／类别／通道筛选、生成批次门禁清单 |
| `out/` | 本地产物：证据截图、`.ab` 备份、证据日志、状态文件、SAF 测试数据。**不入库**（已写进 `.gitignore`） |

`lib/` 一览：

| 文件 | 职责 |
|---|---|
| `drv.py` | adb 驾驶：界面树 dump／解析／定位、点按／打字／滑动、toast（logcat 为事实源）、qa 包文件读写、前台与「用户在用手机」护栏；全部路径由这里推导 |
| `ev.py` | 证据日志（每条一行追加到 `out/evidence-log.md`）、驾驶前核卡、回主界面、分享拉起、条目块逐字节比对、脚本外壳 `run()` |
| `pk.py` | 系统文件选择器（DocumentsUI）驾驶——只进 `/sdcard/Download/appendo-qa/`；qa 包存储配置与恢复件的读取 |
| `abk.py` | 经 `adb backup` 取 qa 包的文件字节（这台 ROM 上 `run-as` 读不了外部私有目录）与 `.ab` 解码 |
| `oplus.py` | realme「安装增强防护」引导页的分步驾驶（只认安装／安全类系统界面） |
| `lint.py` | 脚本预检：未定义的名字、导入的目标模块里不存在的名字、开头的 bootstrap 指不到 `qa/lib` |
| `selftest.py` | 免真机自检（18 项）：驾驭库与用例工具里不碰 adb 的部分、`qa/` 下全部脚本过一遍预检、发布脚本不上设备也能验的两件事、夜间模式还原 |
| `waitidle.sh` | 等用户放下手机（只读 `dumpsys`，不碰前台） |
| `seed-topics.sh` | 造数：往 qa 包内部 `files/topics/` 注入「N 主题 × M 条」（TC-080／081、TC-041／047 的前置） |

## 三条通道怎么分工

| 通道 | 在哪 | 测什么 | 怎么跑 |
|---|---|---|---|
| JVM 单元测试 | `Appendo/src/test/` | 条目协议、存储双实现（经 I/O 缝）、事务、决策映射等纯逻辑 | `./gradlew :Appendo:testDebugUnitTest --rerun --max-workers=1` |
| 真机验收（qa 包） | `qa/lib` ＋ `qa/suites` | 界面、系统选择器、真实 provider 的授权失效、软恢复、进程死亡——只有在设备上才成立的判据 | 见下文 |
| 正式包核对 | `qa/release` | 发布门槛：覆盖安装、TC-001 冷启冒烟、升级前后数据逐字节不变 | 见 [`release/README.md`](./release/README.md) |

## 用例与验收标准怎么管

- **新增／改级／退役用例**只改 `test-cases.md`，并在文首修订记录加一行（版本号＋日期＋摘要）。ID 分段、分级（P0／P1／P2）、状态词表见该文件 §0.1。
- **批次计划的受影响面用 TC-ID 列表钉死**；门禁表用工具生成，不手抄：

  ```bash
  python -I qa/tools/tc_index.py gate TC-001 TC-056 TC-110      # 贴进批次计划，逐条把「待执行」改成结论并填证据
  ```

- **提交前自检**：

  ```bash
  python -I qa/tools/tc_index.py check      # ID 重复、表列不齐、仓库里引用了不存在的 TC-ID → 报错
  python -I qa/lib/selftest.py              # 改过 qa/lib 或 qa/tools 之后必跑
  python -I qa/lib/lint.py <脚本.py> …       # 新写或改过的验收脚本
  ```

- 门槛规则（批次 §0.3.1、发布 §0.3.2）在 `test-cases.md` §0.3，这里不重复。数据安全类与出口干净类不适用抽查。

## 真机验收怎么跑

**前置**

1. 构建并安装 qa 包：`./gradlew :Appendo:assembleQa`，再 `adb install -r Appendo/build/outputs/apk/qa/Appendo-qa.apk`。
   同包覆盖安装不触发防护；**全新安装**在 realme 上会进「安装增强防护」，用 `python -I qa/lib/oplus.py start <apk>` 分步点，最后一步的锁屏密码只能由用户本人输。
2. 手机解锁、停在桌面。驾驭库按 RMX3560（Android 14）调试，换机先跑自检与 `drv.py ui`，再核对写死坐标与系统界面文案（见「设备相关假设」）。
3. 设备上的测试文件只放 `/sdcard/Download/appendo-qa/`（由 `pk.py` 驾驶的选择器只进这个目录）。

**环境变量**（都有缺省，一般不用设）

| 变量 | 作用 | 缺省 |
|---|---|---|
| `ADB` | adb 可执行文件。设了就原样使用（可以是 `PATH` 上的命令名）；驾驭库与两个 `.sh` 用的是同一个值 | `ANDROID_HOME`／`ANDROID_SDK_ROOT` → 仓库 `local.properties` 的 `sdk.dir` → `PATH` 上的 `adb`（两个 `.sh` 向 `drv.py` 要） |
| `APPENDO_QA_OUT` | 证据与中间文件目录 | `<仓库>/qa/out` |
| `APPENDO_QA_ROOT_LABEL` | 选择器抽屉里「内部存储根」的名字（设备相关） | 本机验收机的 |
| `APPENDO_DAILY_BACKUP_DIR` | 发布核对的备份目录（含用户内容） | `qa/out/daily-backup` |

**常用命令**

```bash
python -I qa/lib/drv.py ui                 # 看当前界面（前台不是 qa 包时不读）
python -I qa/lib/drv.py tap '手动输入'      # 按文字点按；多义会报错不点
python -I qa/lib/drv.py md                 # 读默认数据文件（RMX3560 上改用 abk.py）
bash qa/suites/batch2-refactor/run_all.sh [脚本名 …]   # 现行真机回归套件：一键跑全套或指定几份（自成一体、可重跑、断点续跑，见该目录 README）
bash qa/lib/waitidle.sh                    # 等用户放下手机
```

长脚本加 `-u`（输出不按块缓冲）；一律用 `-I`（隔离模式，脚本自己定位 `qa/lib`，不受当前目录与 `PYTHONPATH` 影响）。

## 红线

1. **验收只碰 qa 包**（`com.yiyue31.android.appendo.qa`）。日常包是用户的真实数据。
2. **日常包只许只读核对**——验收与回归不装、不点、不写日常包。核对它的脚本只出结构性信息：数量、大小、是否，以及比对用的哈希前缀与修改时间。**文件名、路径、内容不打印、不入库**（文件名里可能有用户自己起的主题名）；路径与哈希清单只落 `qa/out/`。内容只有发布核对的备份件会留存，落在不入库的目录。指纹不写进入库的脚本——收编时因此没收 `z_daily_*.py`。
3. **不对系统页面截图**。要定位系统界面就用 `uiautomator dump /dev/tty`，按包名过滤后只打印该页面自己的文字。
4. **用户在用手机时不抢前台**：脚本开头 `wait_user_idle(...)`；`drv.dump()` 的前台护栏（前台不是 qa 包也不是放行的系统界面就不读不点）不可拆。收尾时若 qa 包在前台，发 HOME 把手机还回桌面。
5. **`qa/out/` 不入库**；脚本里不写真实笔记内容、设备上的个人路径。
6. **要跟界面比对的字面从源码里取**，不凭印象抄（`common.mc()` / `src_pin()` / `m3_archive_delete.py` 的做法）；真机脚本的期望值同理。
7. **脚本要能重跑**：每一步从「当前状态」判断接着做，不假设上一步干净收尾。

## 新增用例与脚本的流程

1. 先在 `test-cases.md` 登记（ID、级、类、方式）。
2. 脚本放 `qa/suites/<批次>/`。文件头 docstring 写明：对应的 TC-ID、起点状态、子命令。开头两行 bootstrap 照抄现有脚本（把 `qa/lib` 与本目录加进 `sys.path`）。
3. 过 `lint.py`；动过 `qa/lib` 或 `qa/tools` 的，先在 `selftest.py` 补用例并跑通。
4. 执行状态与证据台账记在批次计划（`docs/plans/…`），这里不另建台账；原始证据落 `qa/out/`。

## 设备相关假设

驾驭库与套件脚本按 RMX3560（realme GT Neo 3，Android 14）调试，下列地方换机要重新核对：

- 写死坐标：`ev.close_shade`（`input tap 540 2276`）、`ev.tap_outside_dialog`（缺省 `(540, 2100)`）、`ev.swipe_right_at`（`150 → 930`），以及套件脚本里个别桌面翻页滑动；
- 系统界面文案与 resource-id：选择器（`pk.py`）、备份确认框（`abk.py`）、安装防护页（`oplus.py`，含按比例点「继续安装」的算法）；
- 夜间模式：`ev.NIGHT_ORIG = 'custom_schedule'` 是这台 ROM 的日程夜间模式名，`restore_night()` 会还原成它。**这台 ROM 上 `cmd uimode night yes|no` 之后直接切回日程模式，系统服务不重算**（整机停在改后的深浅直到下一个日程边界，2026-12-08 踩到）——所以 `restore_night()` 先显式设成日程此刻的值、再切回日程模式，并核对 `dumpsys uimode` 的深浅位；读不到日程时只切设置并记一行；
- 通道：这台 ROM 上 `run-as` 读不了外部私有目录（改走 `adb backup`，或 `adb shell cat`／`adb push` 直达——2026-12-08 实测可用，设备路径要经 Python 发，写在 Git Bash 命令行上会被 MSYS 改写），`am kill` 与「不保留活动」被拒（`run-as … kill -9` 可行），`screenrecord` 段错误。通道备忘见 `docs/plans/completed/data-integrity-plan.md` §4 与 `qa/suites/batch2-refactor/README.md`。

## 收编说明（2026-12-03）

**来历**。真机验收资产自 2026-11-26 起一直放在仓库外的本机临时目录（无版本管理、随时可能被清）；用例文件在 `docs/test-cases.md`。2026-12-03 建立本子项目，把两者收进 `qa/`。

**收进来的**

| 内容 | 数量 | 去向 |
|---|---|---|
| 用例与判据 | `docs/test-cases.md` → `qa/test-cases.md`（`git mv`，历史保留） | 全仓库指向它的路径引用全部随动（含 `architecture.md` 的相对链接与两份 `CLAUDE.md`）；已发布版本的 `CHANGELOG` 条目不改写 |
| 驾驭库 | 6 个 Python 模块＋`waitidle.sh` | `lib/`；`lint.py` 增「导入的名字是否存在」检查，新增 `selftest.py` |
| 批次一「数据完整性修缮」的验收、回归脚本 | 64 份，5,480 行 | `suites/batch1-data-integrity/`（2026-12-14 移除——不可开箱重跑，历史留存于 git tag `v1.6.3`；其中 TC-023 归档删除脚本改造并入 `suites/batch2-refactor/m3_archive_delete.py`） |
| 发布核对脚本（v1.6.2） | 3 份，332 行 | `release/` |
| 造数脚本 | `scripts/t27-seed-topics.sh` → `lib/seed-topics.sh` | 改名；缺省只注入 qa 包，日常包默认拒绝 |

**没收进来的**（仍只在原临时目录，可能丢失）：`z_daily_check.py`、`z_daily_probe.py`、`z_cleanup.py`——内嵌日常包数据文件的哈希前缀、字节数与修改时间；诊断探针（`diag_*.py`、`d_same.py`、`peek_root.py`、`peek_sysui.py`、`probe_share_timing.py`、`night_exp.py`、`sim_edit.py` 等）；无说明的探索片段（`arch_*.py`、`chk2.py`、`w2a.py`、`w3a.py` 等）；往证据日志补记的片段（`note_tc*.py`、`r_notes.py`）；文档／会话／git 工具（`job_*.py`、`doc_*.py`、`stage_split.py`、`swap_tree.py`、`watch.sh` 等）——它们不是测试资产。原始证据不入库：批次一的证据日志、截图、`.ab` 备份与基线清单（177 个文件）已从原处**复制**到 `qa/out/`（原件未动），之后的证据继续追加到 `qa/out/evidence-log.md`。

**收编时做过的改动**（脚本逐份列在 `suites/…/README.md` 与 `release/README.md`）

- 驾驭库：本机路径全部改为推导，可用环境变量覆盖；逻辑未动。另修了两处原有的小毛病——`abk.backup()` 在没取到界面树时报的是 `UnboundLocalError` 而不是预期的 `Fail`；`oplus.py` 不带参数时抛 `IndexError` 而不是打印用法。
- 套件脚本：只做机械改写（定位 `qa/lib` 的两行 bootstrap、11 处路径字面量换成驾驭库导出的名字；`release/rel.py` 另有 1 处），外加 3 份补漏导入、3 份隐私加固（不再打印日常包文件清单）。
- 脚本的行尾统一为 LF。

**核对到什么程度**

- 67 份脚本：机械改写前后做 AST 差分——除路径表达式与 bootstrap 外逐节点相同，全部通过。差分只证明「改写符合规则」，规则本身另用独立事实核对：收编时就查出前缀替换丢了路径分隔符（5 处），已修，并在自检里加了「路径拼接不丢分隔符」一项。
- `lint.py` 75／75 通过；`selftest.py` 17／17 通过（设了 `APPENDO_QA_OUT` 时同样通过）；`tc_index.py check` 通过（103 条、零悬空引用）。
- **提交前做过一次独立审计**（2026-12-03 晚，由不带收编者结论的子智能体读代码；它报的 8 条逐条复现后处理）：
  - 两个 `.sh` 与 `drv.py` 会落到两只不同的 adb（前者 PATH → 系统默认位置，后者仓库 `local.properties`）——改成向 `drv.py` 要同一个值；
  - 设了 `APPENDO_QA_OUT` 之后自检失败；`APPENDO_QA_OUT` 给相对路径时不转绝对——都改了；
  - 造数脚本的个数参数不校验，`seed abc` 会静默空转还报成功——加了校验；
  - 正式包的备份落在 `qa/out/` 里，一次清理就能删掉，下一次 `before` 还会覆盖——`before` 改成先把已有备份挪到带时间戳的旁边目录；
  - 用例工具把用例文件自己也算进「被引用」，那项检查等于没做——改了；
  - `rel.py` 不带参数会抛异常、`local.properties` 里的 `\uXXXX` 不解码、一处计数写错——都改了。没改的一条：环境变量 `ADB` 的值不校验文件是否存在（显式指定就原样用，已在环境变量表写明）。
- **审计带出的一个真问题**：`qa/release/` 三份脚本的 bootstrap 多写了一级（照搬了 `qa/suites/<批次>/` 的写法），脚本自己导不进来；而当时的预检替它去 `qa/lib` 找到了模块，所以没暴露。已修，并补上两道闸：`lint.py` 的第三项检查，与自检里的「全部脚本过预检」。教训记在这里——**验证器不能和被验的东西共用同一条假设**。
- **没有做的**：收编后**未在真机上重跑**（当时手机未连接）。驾驭库与套件脚本在仓库版本下的第一次真机实跑，将随批次二验收进行；在那之前，它们的真机行为以收编前（2026-11-27 ～ 12-02）的执行记录为准。

## 收编说明（2026-12-10，批次二）

**来历**。批次二（架构评审批次二「当前文档单点归属与存储重构」）的真机回归脚本自 2026-12-08 起在本机 `qa/out/` 下调试（`b2_*.py`），2026-12-10 收进 `suites/batch2-refactor/`：8 份脚本＋共用件 `common.py`＋一键跑法 `run_all.sh`＋索引 README。

**收进来的**

| 内容 | 去向 |
|---|---|
| `b2_common.py` | `common.py`——按名读 `Microcopy` 的 `mc()`、钉住散落字面的 `src_pin`、应用口径的条目解析 `app_entries`、两条文件通道（`adb shell` 直达外部私有目录、`run-as` 读内部目录）、连拍与帧计数、带脚本位置的外壳 `run_b2`、断点续跑的 `Legs` |
| `b2_a.py`、`b2_m.py`、`b2_m2.py`、`b2_tw.py`、`b2_cfg.py`、`b2_s.py`、`b2_rec.py`、`b2_047_ab.py` | `a_basic_share`、`m1_archive`、`m2_topic_archive`、`tw_topics`、`cfg_recreate`、`s1_saf_invalid`、`s2_saf_recover`、`d2_move_out_ab` |
| 夜间模式还原的两步做法 | 并入 `lib/ev.py`（`night_state`／`restore_night`），自检加「夜间模式还原（两步）」一项 |

**收编时做过的改动**

- 机械改写：定位 `qa/lib` 的 bootstrap 向上两级、`from b2_common import …` 改成 `from common import …`、docstring 里的用法路径与文件名；每处替换核对了命中次数。机械改写留下的毛病——六份脚本用法行里的 `<脚本>.py.py`——2026-12-11 订正。
- `b2_a.py` 原先与当前目录相关、用的是 `ev.run` 外壳，收编时换成与其它脚本一致的两行 bootstrap 与 `run_b2` 外壳，并补上开头的空闲等待、装机构建核对与比对字面的源码钉；正文未动。
- 收编后没有立即上真机：仓库版在这台机器上的第一次实跑从 2026-12-10 下午起（批次二 S10），逐例结论在批次二计划 §3。

**2026-12-11 追加：断点续跑**

用户要求长脚本随时保存进度、能从断点处继续（手机随时可能被拿走）。`common.py` 加了 `Legs`——每过一腿，进度立刻落盘到 `out/b2-progress.json`；下次再跑同一份脚本，从第一腿没过的接着跑。七份脚本全部拆腿：正文一行没改（只多一层缩进），逐腿做过 AST 等价比对；写法、腿数与各腿的续跑起点见 [`suites/batch2-refactor/README.md`](./suites/batch2-refactor/README.md)。`run_all.sh` 相应改了两处：护栏中止后的重试即断点续跑；手机不在（adb 里没有设备）立刻停、退出码 3。2026-12-11 按用户要求把记录记细：每份的起跑与结束、腿与步的打点、中止原因都写进 `out/b2-status.log`（时间线）与 `out/b2-status.txt`（一行现状）；会话不在时（额度用完）脚本在下一个腿边界自己停下（会话租约，环境变量 `B2_SESSION_HB`，细则见套件 README）。

**核对到什么程度**

- `lint.py` 对套件全部脚本通过；`py_compile` 通过；`tc_index.py check` 通过（零悬空引用）。
- 离线预检（调试期工具，不入库）：`mc()` 调用逐个求值、`%` 格式化占位数核对、`src_pin` 字面在源码里逐一找到；块式脚本的腿与 `PLAN` 成对、次序一致。
- 免真机自检：`python -I qa/suites/batch2-refactor/common.py` 共 54 项（字面求值器 17 项＋进度逻辑 37 项——函数式与块式各走一遍中断→续跑→完成→重跑跳过、进度走到一半时演练，再走改码／`--from`／`--fresh`／演练／换构建／文件写坏、腿内打点、时间线与一行现状、会话租约）。
- 续跑路径（各腿的恢复函数）平时跑不到，靠 `--restore-only` 在真机上逐腿演练；演练与实跑的结论记在批次二计划 §3。

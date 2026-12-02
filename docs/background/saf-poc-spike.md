# SAF PoC Spike（T-009）

> 状态：**待真机执行**（debt-tracker TD-005）。起草时本环境无设备，2026-11-27 起有真机（RMX3560）可用；PoC 本身仍未执行，见下方各注。代码已按"防御性"实现（不依赖 PoC 结果），PoC 用于验证假设、决定云盘场景是否需单独降级。
> 2026-11-27 注：「当前代码的防御性实现」一节已按架构评审批次一重写后的实现更新（原述 `writeMain`、`EntryParser.decideRecovery` 已不存在），并补一问；PoC 本身仍未执行（debt-tracker TD-005），它现在还要回答 TD-093 的前提在哪些 provider 上成立。
> 2026-11-30 注：PoC 本身仍未执行。架构评审批次一的真机验收顺带拿到本机存储 provider 上第 2 问的答案（见「结论」）；第 1、3 问仍待 PoC。
> 2026-12-02 注：首行的「本环境无设备，无法运行」已订正——2026-11-27 起真机可用（RMX3560，qa 包）；PoC 仍未执行，待填的结论不变。

## 目的

验证 SAF provider 的关键行为，确认 v1.1 SAF 软恢复（.pending/.bak）设计在真实 provider 上是否成立。

## 待验证问题

1. **`ParcelFileDescriptor.getFileDescriptor().sync()` 行为**：
   - 本地外部存储：是否正常 sync（无异常）？
   - 云盘 provider（Google Drive / OneDrive 等）：是否抛 `SyncFailedException`、被静默忽略、还是无实际效果？
   - （2026-11-27 补）`openFileDescriptor(uri, "wt")` 拿到的是普通文件的描述符，还是管道／代理描述符？——决定 `sync` 有无实际作用
2. **`openOutputStream(uri, "wt")` 截断语义**：是否就地截断+写（非原子替换）？崩溃窗口多大？
3. **`openFileDescriptor(uri, "wt")` 可用性**：各 provider 是否支持（用于 fsync）？

## 测试方法（真机）

- 写一个 instrumented test（androidTest）或手动操作：对**本地外部存储** + **至少一种云盘 provider**，分别：
  1. `openOutputStream("wt")` 写入已知内容，再读回，确认截断+写行为。
  2. `openFileDescriptor("wt")` 写入 + `fileDescriptor.sync()`，观察是否抛异常。
- 记录每个 provider 的结果于此文件。

## 决策标准

- **云盘 sync() 不可靠/抛异常**：当前代码已防御（主文档的 sync 尽力而为、不依赖；`.bak` 兜底损坏回滚）。**无需改动**。
- **openFileDescriptor 普遍不支持**：当前代码已回退 `openOutputStream`。**无需改动**。
- 若发现某 provider 的 `openOutputStream("wt")` 本身不保证截断（覆写残留）：需对该 provider 额外处理（先 truncate 再写，或文档为不支持）。
- （2026-11-27 补）**描述符是管道，或 `sync` 无实际效果**：进程被杀时的一致性不受影响；断电后可能丢掉最近一次已报成功的写入，或停在半写状态（TD-093）。届时再定是否对这类 provider 加处理（描述符是普通文件而 `sync` 失败时，按写失败处理）。

## 当前代码的防御性实现（不依赖 PoC 结果；2026-11-27 按现行代码更新）

见 `util/SafMarkdownFile.kt`、`util/SafDocumentIo.kt`；协议全文在 `docs/architecture.md` §4.2。

- `AndroidSafDocumentIo.write`（原 `writeMain`）：优先 `openFileDescriptor("wt")`＋`sync`，失败或不支持时回退 `openOutputStream`（均 try/catch；`sync` 失败被忽略）。
- `safAtomicWrite`：`.bak` 写入并 fsync → `.pending`（内容＝`.bak` 字节数）写入并 fsync、目录项落盘 → 写主文档 → 删 `.pending`、目录项落盘。恢复件在应用私有目录，不经 provider；协议依赖对恢复件的 fsync，对主文档的 fsync 只是尽力而为。
- `ensureConsistent`：判定写在 `SafMarkdownFile` 内部——有标记、且备份字节数与标记相符才回滚；不符或回写失败则不碰主文件，读按失败上报。

**PoC 结论现在影响什么**：进程被杀时的一致性不依赖 provider（写入中途被杀，标记还在，下次读回滚）。断电安全多一个前提——第 3 步主文档的写入已经落盘。本机存储类 provider 上 `sync` 生效，前提成立；`sync` 不生效的 provider 上，标记删除后断电，主文档可能停在旧内容或半写状态，且没有标记可供回滚（TD-093）。

## 结论

（PoC 未执行。下面是 2026-11-30 架构评审批次一真机验收**顺带**得到的局部答案，只覆盖本机存储 provider，不替代 PoC；做法见 `docs/plans/completed/data-integrity-plan.md` §4）

- **第 2 问（`"wt"` 截断语义）——本机存储 provider 上是就地截断后写，不是原子替换。** 证据：在写入窗口内 `kill -9`，主文件出现过 0 字节（刚截断、还没写）和已整份写入两种落点。约 6MB 的文件，`.pending` 从有内容到被删只有十几毫秒（延迟 12 毫秒再杀，有一次已经出了窗口）。
- **第 1、3 问（描述符是普通文件还是管道、`sync` 是否生效、云盘 provider）——仍未知。** 写路径对 `sync` 失败一律忽略、对 `openFileDescriptor` 失败会回退 `openOutputStream`，从外部观察不到走的是哪条。TD-093 的前提（本机存储上 `sync` 生效）依旧只是论证，不是实测。

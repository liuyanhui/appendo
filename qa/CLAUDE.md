# 测试子项目说明 (`qa/`)

## 目录职责

管理测试用例与验收标准，存放真机验收资产与门禁工具。与应用源码（`Appendo/`）并列、独立管理。JVM 单元测试不在这里——它们直测应用内部逻辑，须与应用同模块编译，在 `Appendo/src/test/`。

## 目录结构

```
qa/
├── README.md                 — 操作手册：目录、三条通道分工、怎么跑、红线、新增用例与脚本的流程
├── test-cases.md             — 用例与判据唯一权威源（批次计划只引用 TC-ID，不复制判据）
├── lib/                      — 真机驾驭库（drv/ev/pk/abk/oplus）、lint.py、selftest.py、waitidle.sh、seed-topics.sh
├── suites/<批次>/            — 该批次的真机验收与回归脚本，各有索引（README）
├── release/                  — 发布门槛里操作正式包的核对脚本
├── tools/tc_index.py         — 用例目录工具：校验、筛选、生成批次门禁清单
└── out/                      — 本地产物（证据、备份、状态），不入库
```

## 上手

先读 [`README.md`](./README.md)。常用命令：

```bash
python -I qa/tools/tc_index.py check        # 用例目录校验：ID 重复、表列不齐、悬空引用
python -I qa/lib/selftest.py                # 驾驭库与用例工具的免真机自检
python -I qa/lib/lint.py <脚本.py> …        # 新写或改过的验收脚本预检
```

## 红线

全表见 `README.md`「红线」（7 条）。头两条：**验收只碰 qa 包**；**日常包只许只读核对**，文件名、路径、内容不打印、不入库。

## 修订记录

| 日期 | 变更人 | 摘要 |
|---|---|---|
| 2026-12-03 | Yiyue + Claude | 初版：随测试子项目建立 |

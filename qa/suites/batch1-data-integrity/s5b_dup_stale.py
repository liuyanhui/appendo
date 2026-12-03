# -*- coding: utf-8 -*-
"""S5（数据文件＝qa.md）：TC-007「完全相同重复条目一并删除」腿；TC-105 陈旧目标校验（编辑框＋选中集）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, card_center, swipe_right_at, field, field_text, hide_ime, to_main,
                entries_of, run)
from pk import pick, read, write, cfg, fsha, open_picker, entry, REMOTE_DIR

QA = 'qa.md'
GONE = 'qa.moved'
URI = 'content://com.android.externalstorage.documents/document/primary%3ADownload%2Fappendo-qa%2Fqa.md'
TS_A, TS_B = '2026-01-01 10:00:00.000', '2026-01-01 10:00:03.000'
S0 = '# Appendo\n' + entry(TS_A, 'QA_SAF_A') + entry('2026-01-01 10:00:01.000', 'QA_DUP') \
     + entry('2026-01-01 10:00:02.000', 'QA_DUP') + entry(TS_B, 'QA_SAF_B')
S2 = '# Appendo\n' + entry(TS_A, 'QA_SAF_A') + entry(TS_B, 'QA_SAF_B')
S_NO_A = '# Appendo\n' + entry(TS_B, 'QA_SAF_B')
S_NO_B = '# Appendo\n' + entry(TS_A, 'QA_SAF_A')


def kill_app():
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 qa 进程 pid：' + repr(pid))
    sh('run-as %s kill -9 %s' % (PKG, pid))
    time.sleep(1.5)
    check(not sh('pidof %s' % PKG), '进程没被杀掉')


def texts(ns):
    return [n['text'] for n in ns if n['text']]


def main():
    check(cfg() == (True, URI) and sh('ls %s' % REMOTE_DIR).split('\n').count(QA) == 1, '起点不是 qa.md 模式')
    ns = snap()
    guard_ui(ns, '删除条目')   # 上一轮脚本留下的确认框（qa.md 里上面那条 QA_DUP）

    # ---- TC-007（续）：同内容、不同时间戳的两条不算「完全重复」
    toasts(reset=True)
    ns = tap('删除')
    tt = wait_toast('已删除|删除失败')
    after = read(QA)
    exp1 = ('# Appendo\n' + entry(TS_A, 'QA_SAF_A') + entry('2026-01-01 10:00:01.000', 'QA_DUP')
            + entry(TS_B, 'QA_SAF_B')).encode('utf-8')
    rows = [r[1] for r in entries_ui(ns)]
    ok = (tt == '已删除' and after == exp1 and rows == ['QA_SAF_B', 'QA_DUP', 'QA_SAF_A'])
    ev('订正 13:45:07 那条「❌ 中止」：是脚本预期写错——qa.md 里两条 QA_DUP 是「内容相同、时间戳不同」，按 specs 110 不算完全重复（完全重复＝同 key）；'
       '所以确认框是普通正文「确定要删除这条内容吗？此操作无法撤销。」')
    ev('TC-007 SAF 文件·删的是被滑的那条 %s 确认删除上面那条 QA_DUP（10:00:02）：toast「%s」；列表＝%s；文件＝只剩被滑那条移除后的预期字节（%d 字节），'
       '另一条 QA_DUP（10:00:01）与其余两条逐字节不变' % ('✅' if ok else '❌', tt, rows, len(after)))
    check(ok, 'TC-007 删被滑那条不通过：' + repr((tt, rows, len(after))))

    # ---- TC-007「完全相同重复条目一并删除」腿：同 key（时间戳与内容都相同）的两条
    TS_S = '2026-01-05 12:00:00.000'
    S_SAME = ('# Appendo\n' + entry(TS_A, 'QA_SAF_A') + entry(TS_S, 'QA_SAME') + entry(TS_S, 'QA_SAME')
              + entry(TS_B, 'QA_SAF_B'))
    kill_app()
    write(QA, S_SAME)
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, '已收集 4 条')
    x, y = card_center(ns, 'QA_SAME', 0)
    swipe_right_at(x, y)
    ns = snap()
    shot('tc007-dup-confirm')
    t = texts(ns)
    ok = ('删除条目' in t and '有 2 条相同内容，将全部删除。此操作无法撤销。' in t and '取消' in t and '删除' in t)
    ev('TC-007 重复条目腿：qa.md 里放入两条完全相同的「QA_SAME」（同时间戳同内容）→ 右滑上面那条 → 确认框「删除条目」正文＝%s；按钮＝取消／删除；截图 out/tc007-dup-confirm.png' % (
        [x for x in t if x not in ('取消', '删除')][1:2]))
    check(ok, '确认框不对：' + repr(t))
    ns = tap('取消')
    check(read(QA) == S_SAME.encode('utf-8'), '取消后文件变了')
    ev('取消：文件字节不变（sha %s）' % fsha(QA)[0])
    x, y = card_center(ns, 'QA_SAME', 0)
    swipe_right_at(x, y)
    ns = snap()
    guard_ui(ns, '有 2 条相同内容，将全部删除。此操作无法撤销。')
    toasts(reset=True)
    ns = tap('删除')
    tt = wait_toast('已删除|删除失败')
    after = read(QA)
    rows = [r[1] for r in entries_ui(ns)]
    ok = (tt == '已删除' and after == S2.encode('utf-8') and rows == ['QA_SAF_B', 'QA_SAF_A']
          and '已收集 2 条' in texts(ns))
    ev('TC-007 %s「完全相同重复条目一并删除」（SAF 文件）：再右滑 → 确认「删除」：toast「%s」；两条 QA_SAME 一起没了，列表＝%s「已收集 2 条」；'
       '文件级：删除后的整文件＝「文件头＋原样两条（QA_SAF_A、QA_SAF_B）」预期字节（%d 字节，sha %s）' % (
           '✅' if ok else '❌', tt, rows, len(after), sha(after)))
    check(ok, 'TC-007 重复腿不通过：' + repr((tt, rows, len(after))))

    # ---- TC-105①编辑框：陈旧目标 → 框关、草稿保留
    ns = tap('QA_SAF_A')
    ns = snap()
    guard_ui(ns, '编辑条目')
    check(field_text(ns) == 'QA_SAF_A', '编辑框初值不对')
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(123, wait=0.3)
    type_text('EDITED')
    time.sleep(0.4)
    ns = snap()
    check(field_text(ns) == 'QA_SAF_AEDITED', '编辑框内容不对：' + repr(field_text(ns)))
    hide_ime()
    key(3)   # HOME
    time.sleep(1.5)
    kill_app()
    write(QA, S_NO_A)          # 死亡窗口里：外部删掉正在编辑的那条
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    rows = [r[1] for r in entries_ui(ns)]
    ok = (not has(ns, '编辑条目') and rows == ['QA_SAF_B'] and not has(ns, 'QA_SAF_AEDITED'))
    ev('TC-105 编辑框 %s 编辑「QA_SAF_A」改成「QA_SAF_AEDITED」不保存 → HOME → kill -9 → 外部把该条目从文件删掉 → 重拉：编辑框%s、列表＝%s（陈旧草稿没有落到别的条目上）' % (
        '✅' if ok else '❌', '已关' if not has(ns, '编辑条目') else '还开着', rows))
    check(ok, 'TC-105 编辑框腿不通过')
    ns = tap('QA_SAF_B')
    ns = snap()
    got = field_text(ns)
    ev('TC-105 换条目不串：点「QA_SAF_B」→ 编辑框内容＝%r（是它自己的原文，不是陈旧草稿）' % got)
    check(got == 'QA_SAF_B', '陈旧草稿串到别的条目上了')
    ns = tap('取消')
    # 条目回来后，同一条的草稿还在
    kill_app()
    write(QA, S2)
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    ns = tap('QA_SAF_A')
    ns = snap()
    got = field_text(ns)
    ev('TC-105 草稿保留 %s 外部把「QA_SAF_A」原样放回文件 → 重拉 → 点它：编辑框内容＝%r' % ('✅' if got == 'QA_SAF_AEDITED' else '❌', got))
    # 收干净这条的草稿（改回原文再取消）
    tap(xy=center(field(ns)['box']), wait=0.9)
    sh_full('input keycombination 113 29', timeout=20)
    key(67, wait=0.3)
    type_text('QA_SAF_A')
    time.sleep(0.4)
    hide_ime()
    ns = snap()
    check(field_text(ns) == 'QA_SAF_A', '草稿没收干净：' + repr(field_text(ns)))
    ns = tap('取消')
    ev('（收尾）把该条草稿改回原文后取消，文件未动：sha %s' % fsha(QA)[0])

    # ---- TC-105②选中集：retainedSelection 过滤
    ns = tap('多选')
    guard_ui(ns, '已选 0 条')
    for c in ('QA_SAF_A', 'QA_SAF_B'):
        x, y = card_center(ns, c, 0)
        tap(xy=(x, y))
        ns = snap()
    guard_ui(ns, '已选 2 条')
    key(3)   # HOME
    time.sleep(1.5)
    kill_app()
    write(QA, S_NO_B)
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    rows = [r[1] for r in entries_ui(ns)]
    ok = (has(ns, '已选 1 条') and has(ns, '退出多选') and rows == ['QA_SAF_A'])
    ev('TC-105 选中集 %s 多选勾 2 条 → HOME → kill -9 → 外部删掉其中一条（QA_SAF_B）→ 重拉：仍多选态、%s、列表＝%s（被删的那条从选中集里剔除）' % (
        '✅' if ok else '❌', [x for x in texts(ns) if x.startswith('已选')], rows))
    check(ok, 'TC-105 选中集腿不通过')
    ns = tap('退出多选')
    kill_app()
    write(QA, S2)
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, '已收集 2 条')
    ev('TC-105 收尾：文件恢复为两条（sha %s），配置仍是 qa.md（%s）' % (fsha(QA)[0], cfg() == (True, URI)))


run(main)

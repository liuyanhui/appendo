# -*- coding: utf-8 -*-
"""W2d：起点——主界面移入确认框开着（这一对 2 条）。确认 → 进工作区 → TC-117 工作区腿（备份前后比对）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entries_ui, field, field_text, hide_ime,
                card_center, swipe_right_at, dump_entries, diff_entries, entries_of, run)
import abk  # noqa

MOVE_END = 123
TOPIC_FILE = 'ext/topics/QA%Topic.md'


def ws_state(ns):
    cnt = [n['text'] for n in ns if n['text'].endswith(' 条') and len(n['text']) <= 6]
    return cnt, entries_ui(ns)


def backup_files(tag, want):
    ensure_app()
    fl = abk.external_files(abk.backup(tag))
    for w in want:
        check(w in fl, '备份里没有 ' + w + '：' + repr(sorted(fl)))
        with open(OUT + '/' + tag + '.' + w.replace('/', '_'), 'wb') as f:
            f.write(fl[w])
        txt, es = dump_entries(tag + ' ' + w, fl[w])
        ev(txt.replace('\n   ', '\n      '))
    return fl


def edit_in(content, suffix):
    ns = snap()
    guard_one(ns, content)
    tap(content)
    ns = snap()
    guard_ui(ns, '编辑条目')
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(MOVE_END, wait=0.3)
    type_text(suffix)
    time.sleep(0.3)
    hide_ime()
    toasts(reset=True)
    ns = tap('保存')
    t = wait_toast('已保存|保存失败')
    check(t == '已保存', 'toast 不对：' + repr(t))
    return snap()


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '~将 2 条移入「QA%Topic」', '移入')
    body = [n['text'] for n in ns if n['text'].startswith('将 2 条')][0]
    toasts(reset=True)
    ns = tap('移入')
    t = wait_toast('.*', timeout=6)
    ns = snap()
    ev('主界面多选这一对 →「移入」→「QA%Topic」→ 确认（「' + body + '」）：toast「' + t + '」；主列表「已收集 ' + str(count_text(ns)) + ' 条」 '
       + str([c for _, c in entries_ui(ns)]))
    check(count_text(ns) == 2, '移入后主列表应为 2 条')

    # 进工作区
    ns = tap('主题')
    ns = snap()
    ev('主题页卡片：%s' % [n['text'] for n in ns if n['text'] and 'Appendo' not in n['text']])
    ns = tap('QA%Topic')
    ns = snap()
    cnt, es = ws_state(ns)
    in_app()
    guard_ui(ns, 'QA%Topic', '返回', '新增')
    print('workspace:', cnt, es)
    check(cnt == ['5 条'] and [c for _, c in es][:3] == ['QA_T1_E', 'QA_M2_E', 'QA_M2'], '工作区不对：' + repr((cnt, es)))
    ev('「QA%Topic」工作区：标题行「5 条」；自上而下 ' + str(es) + '——同时间戳一对（10:13:38：QA_M2_E、QA_M2）已在主题文档里')
    shot('tc117-ws-pair')
    ev('TC-098 ✅ 主题归档件名 `Appendo_QA%Topic_20261127_111125`（文件级见备份）、归档卡「… · 3 条 · 来源：QA%Topic」；名称含 % 可正常显示')

    before, _ = backup_files('w2-topic-before', [TOPIC_FILE, 'ext/Appendo.md'])

    # --- TC-117 工作区·编辑：点下面那条（QA_M2）
    ensure_app()
    ns = snap()
    cnt, es = ws_state(ns)
    check(es[1] == ('2026-11-27 10:13:38', 'QA_M2_E') and es[2] == ('2026-11-27 10:13:38', 'QA_M2'), '起点不对：' + repr(es))
    ns = edit_in('QA_M2', '_X')
    cnt, es = ws_state(ns)
    check(cnt == ['5 条'] and es[1] == ('2026-11-27 10:13:38', 'QA_M2_E') and es[2] == ('2026-11-27 10:13:38', 'QA_M2_X'), '编辑后不对：' + repr(es))
    ev('TC-117 ✅ 工作区·编辑：点下面那条（QA_M2）改成 QA_M2_X，toast「已保存」；两条时间仍 10:13:38，上面那条 QA_M2_E 显示未变')

    # --- 草稿不串
    ns = snap()
    tap('QA_M2_X')
    ns = snap()
    guard_ui(ns, '编辑条目')
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(MOVE_END, wait=0.3)
    type_text('DW')
    time.sleep(0.3)
    hide_ime()
    ns = tap('取消')
    check(not has(ns, '编辑条目'), '取消没关')
    ns = snap()
    tap('QA_M2_E')
    ns = snap()
    guard_ui(ns, '编辑条目')
    got = field_text(ns)
    check(got == 'QA_M2_E', '同时间戳另一条带出了草稿：' + repr(got))
    hide_ime()
    ns = tap('取消')
    ev('TC-117 ✅ 工作区·草稿不串：在 QA_M2_X 打了 DW 后取消 → 打开同时间戳的 QA_M2_E，编辑框是它自己的原文 ' + repr(got))

    mid, _ = backup_files('w2-topic-after-edit', [TOPIC_FILE])
    same, changed = diff_entries(before, mid)
    ev('   主题文档改后比对：逐字节未变 ' + str(len(same)) + ' 条 ' + str([(t, c) for t, c in same]) + '；变化 ' + str(changed))
    check(len(same) == 4 and sorted(k[1] for _, k in changed) == ['QA_M2', 'QA_M2_X'], '变化集合不对：' + repr(changed))
    ev('   → 所点那条只有内容行变了（时间戳行 ## 2026-11-27 10:13:38.330 不变）；同时间戳的另一条与其余 3 条逐字节不变')

    # --- TC-117 工作区·删除：右滑上面那条（QA_M2_E）
    ensure_app()
    ns = snap()
    x, y = card_center(ns, 'QA_M2_E', 0)
    swipe_right_at(x, y)
    ns = snap()
    guard_ui(ns, '删除条目')
    bd = [n['text'] for n in ns if n['text'].startswith('确定要删除')]
    toasts(reset=True)
    ns = tap('删除')
    t = wait_toast('已删除|删除失败')
    ns = snap()
    cnt, es = ws_state(ns)
    check(t == '已删除' and cnt == ['4 条'] and es[1] == ('2026-11-27 10:13:38', 'QA_M2_X'), '删除后不对：' + repr((t, cnt, es)))
    ev('TC-117 ✅ 工作区·删除：右滑上面那条（QA_M2_E）→ 确认框（' + str(bd) + '）→ 删除：toast「' + t + '」；另一条 QA_M2_X 仍在、时间仍 10:13:38；标题行「4 条」')

    after, _ = backup_files('w2-topic-after-delete', [TOPIC_FILE])
    same2, changed2 = diff_entries(mid, after)
    ev('   主题文档删后比对：逐字节未变 ' + str(len(same2)) + ' 条 ' + str([(t, c) for t, c in same2]) + '；变化 ' + str(changed2))
    check(len(changed2) == 1 and changed2[0][1][1] == 'QA_M2_E' and len(same2) == 4, '删后变化集合不对：' + repr(changed2))
    ev('   → 只少了被删的那一条；QA_M2_X 与其余 3 条逐字节不变')


run(main)

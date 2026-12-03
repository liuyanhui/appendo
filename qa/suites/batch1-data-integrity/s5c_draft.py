# -*- coding: utf-8 -*-
"""S5c：TC-105「框关＋草稿保留」按正确顺序重做（上一版在核对草稿前先点开了别的条目——草稿只有一个槽，换条目即重置，是脚本顺序错）。
变体 A：进程死亡（kill -9）后外部删条目 → 重拉框关 → 条目放回 → 重拉 → 点它草稿还在。
变体 B：Activity 重建（切系统深浅）代替进程死亡；结束把夜间模式还原成 custom_schedule。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, field, field_text, hide_ime, to_main, run)
from pk import read, write, cfg, entry

QA = 'qa.md'
TS_A, TS_B = '2026-01-01 10:00:00.000', '2026-01-01 10:00:03.000'
S2 = '# Appendo\n' + entry(TS_A, 'QA_SAF_A') + entry(TS_B, 'QA_SAF_B')
S_NO_A = '# Appendo\n' + entry(TS_B, 'QA_SAF_B')


def kill_app():
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 qa 进程 pid：' + repr(pid))
    sh('run-as %s kill -9 %s' % (PKG, pid))
    time.sleep(1.5)
    check(not sh('pidof %s' % PKG), '进程没被杀掉')


def open_edit_draft():
    ns = snap()
    guard_ui(ns, '已收集 2 条')
    ns = tap('QA_SAF_A')
    ns = snap()
    guard_ui(ns, '编辑条目')
    check(field_text(ns) == 'QA_SAF_A', '编辑框初值不是原文：' + repr(field_text(ns)))
    tap(xy=center(field(ns)['box']), wait=0.9)
    key(123, wait=0.3)
    type_text('EDITED')
    time.sleep(0.4)
    ns = snap()
    check(field_text(ns) == 'QA_SAF_AEDITED', '编辑框内容不对：' + repr(field_text(ns)))
    hide_ime()


def clean_draft(ns):
    """把「QA_SAF_A」的草稿改回原文后取消（草稿槽归零）。"""
    ns = tap('QA_SAF_A')
    ns = snap()
    tap(xy=center(field(ns)['box']), wait=0.9)
    sh_full('input keycombination 113 29', timeout=20)
    key(67, wait=0.3)
    type_text('QA_SAF_A')
    time.sleep(0.4)
    hide_ime()
    ns = snap()
    check(field_text(ns) == 'QA_SAF_A', '草稿没收干净：' + repr(field_text(ns)))
    return tap('取消')


def main():
    check(read(QA) == S2.encode('utf-8'), 'qa.md 不是两条的预期内容')
    ev('订正 13:49:32 那条「草稿保留 ❌」：脚本顺序错——核对草稿之前先点开了「QA_SAF_B」（换条目即把唯一的草稿槽重置成那条的原文），'
       '所以随后再点 QA_SAF_A 看到的是原文。按正确顺序重做如下')
    to_main()

    if sys.argv[1:] != ['b']:
        # ---- 变体 A：进程死亡（每次杀之前都先 HOME——系统只在 Activity 停下时存状态）
        open_edit_draft()
        key(3)   # HOME
        time.sleep(1.5)
        kill_app()
        write(QA, S_NO_A)
        ns, o = launch(wait=3.0)
        in_app()
        ns = snap()
        check(not has(ns, '编辑条目'), '框没关')
        key(3)   # HOME
        time.sleep(1.5)
        kill_app()
        write(QA, S2)
        ns, o = launch(wait=3.0)
        in_app()
        ns = snap()
        guard_ui(ns, '已收集 2 条')
        ns = tap('QA_SAF_A')
        ns = snap()
        got = field_text(ns)
        ev('TC-105 草稿保留（进程死亡变体）%s 框关之后不碰别的条目：外部把「QA_SAF_A」原样放回 → 重拉 → 点它：编辑框内容＝%r' % (
            '✅' if got == 'QA_SAF_AEDITED' else '❌', got))
        check(got == 'QA_SAF_AEDITED', '草稿没保留')
        ns = tap('取消')
        clean_draft(ns)

    # ---- 变体 B：Activity 重建（切深色）代替进程死亡
    check('custom_schedule' in sh('cmd uimode night'), '夜间模式不是 custom_schedule')
    open_edit_draft()          # 编辑框开着、应用在前台
    write(QA, S_NO_A)          # 外部删掉正在编辑的那条（应用不轮询真实 mtime，不会自己发现）
    sh('cmd uimode night yes')
    time.sleep(3.0)
    in_app()
    ns = snap()
    check(not has(ns, '编辑条目'), '重建后框没关')
    write(QA, S2)
    sh('cmd uimode night no')
    time.sleep(3.0)
    in_app()
    ns = snap()
    guard_ui(ns, '已收集 2 条')
    ns = tap('QA_SAF_A')
    ns = snap()
    got = field_text(ns)
    ev('TC-105 草稿保留（Activity 重建变体）%s 编辑框开着时外部删掉该条 → 切深色（重建）→ 框已关；外部放回 → 切浅色（重建）→ 点它：编辑框内容＝%r' % (
        '✅' if got == 'QA_SAF_AEDITED' else '❌', got))
    sh('cmd uimode night custom_schedule')
    time.sleep(1.0)
    check(got == 'QA_SAF_AEDITED', '草稿没保留（重建变体）')
    ns = tap('取消')
    ns = clean_draft(ns)
    guard_ui(ns, '已收集 2 条')
    ev('（收尾）夜间模式 → %s；qa.md sha %s；草稿槽已归零' % (sh('cmd uimode night').replace('\n', ' ').strip(), sha(read(QA))))


run(main, night=True)

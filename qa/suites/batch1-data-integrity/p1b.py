# -*- coding: utf-8 -*-
"""P1b：TC-104 进程死亡×草稿保全（工作区宿主）。输入框打一半 → HOME → kill -9 → 重拉 → 工作区、框态与草稿恢复。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, count_text, field_text, hide_ime, type_into, to_main, run)


def kill_app():
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 qa 进程 pid：' + repr(pid))
    rc, o, e = sh_full('run-as %s kill -9 %s' % (PKG, pid))
    time.sleep(1.5)
    alive = sh('pidof %s' % PKG)
    ev('杀进程：`run-as %s kill -9 %s` → rc=%s；之后 pid=%r' % (PKG, pid, rc, alive))
    check(not alive, '进程没被杀掉')


def main():
    ns = to_main()
    ns = tap('主题')
    ns = snap()
    ns = tap('QA%Topic')
    ns = snap()
    in_app()
    guard_ui(ns, 'QA%Topic', '2 条')
    ns = tap('新增')
    ns = snap()
    print('dlg:', [n['text'] for n in ns if n['text']][:8])
    guard_ui(ns, '手动输入内容')
    check(field_text(ns) == '', '输入框初值不为空：' + repr(field_text(ns)))
    ns = type_into(ns, 'DEATH_WS')
    hide_ime()
    ns = snap()
    check(field_text(ns) == 'DEATH_WS', '打字后内容不对')
    key(3)   # HOME
    time.sleep(1.5)
    ev('TC-104 前置（工作区「QA%%Topic」）：输入框打到一半（DEATH_WS）→ HOME；前台=%s' % focus()[-60:])
    kill_app()
    ns, o = launch(wait=3.0)
    in_app()
    shot('tc104-ws-after')
    if not has(ns, '手动输入内容'):
        ns = snap()
    ok_ws = has(ns, 'QA%Topic')
    ok_open = has(ns, '手动输入内容')
    got = field_text(ns) if ok_open else None
    ev('TC-104 %s 工作区进程死亡后重拉：%s；输入框%s，内容=%r' % (
        '✅' if (ok_ws and ok_open and got == 'DEATH_WS') else '❌',
        '仍在工作区「QA%Topic」' if ok_ws else '不在工作区', '恢复为开态' if ok_open else '没有恢复', got))
    check(ok_ws and ok_open and got == 'DEATH_WS', 'TC-104 工作区不通过')
    hide_ime()
    ns = tap('保存')
    t = wait_toast('已追加|追加失败')
    ns = snap()
    ev('恢复后点「保存」：toast「' + t + '」；标题行「' + (count_text(ns) or '?') + '」')
    check('已追加' in t and count_text(ns) == 3, '保存后不对：' + repr((t, count_text(ns))))
    ns = tap('返回')
    ns = tap('返回')
    ns = snap()
    guard_ui(ns, '已收集 5 条')


run(main)

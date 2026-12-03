# -*- coding: utf-8 -*-
"""P1：TC-104 进程死亡×草稿保全（主界面宿主）。输入框打一半 → HOME → kill -9 → 重拉 → 框态与草稿恢复。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, field, field_text, hide_ime, type_into, to_main,
                input_clean, run)


def kill_app():
    pid = sh('pidof %s' % PKG)
    check(pid.isdigit(), '拿不到 qa 进程 pid：' + repr(pid))
    rc, o, e = sh_full('run-as %s kill -9 %s' % (PKG, pid))
    time.sleep(1.5)
    alive = sh('pidof %s' % PKG)
    ev('杀进程：`run-as %s kill -9 %s` → rc=%s out=%r err=%r；之后 pid=%r' % (PKG, pid, rc, o, e, alive))
    check(not alive, '进程没被杀掉')


def main():
    ns = to_main()
    input_clean()
    ns = snap()
    guard_ui(ns, '手动输入')
    tap('手动输入')
    ns = snap()
    guard_ui(ns, '手动输入内容')
    check(field_text(ns) == '', '输入框初值不为空')
    ns = type_into(ns, 'DEATH_MAIN')
    hide_ime()
    ns = snap()
    guard_ui(ns, '手动输入内容')
    check(field_text(ns) == 'DEATH_MAIN', '打字后内容不对')
    key(3)   # HOME
    time.sleep(1.5)
    ev('TC-104 前置：输入框打到一半（DEATH_MAIN）→ 按 HOME 回桌面；前台=%s' % focus()[-60:])
    kill_app()

    # 系统在任务回到前台时重建进程与 Activity（带已保存状态）
    ns, o = launch(wait=3.0)
    ev('重新拉起：%s' % o.replace('\n', ' ⏎ ')[:200])
    in_app()
    print('after relaunch:', [n['text'] for n in ns if n['text']][:8])
    shot('tc104-after')
    if not has(ns, '手动输入内容'):
        ns = snap()
    ok_open = has(ns, '手动输入内容')
    got = field_text(ns) if ok_open else None
    ev('TC-104 %s 进程死亡后重拉：输入框%s，内容=%r' % ('✅' if (ok_open and got == 'DEATH_MAIN') else '❌',
                                                  '恢复为开态' if ok_open else '没有恢复', got))
    check(ok_open and got == 'DEATH_MAIN', 'TC-104 不通过')
    hide_ime()
    ns = tap('保存')
    t = wait_toast('已追加|追加失败')
    ns = snap()
    check(t == '已追加' and count_text(ns) == 5, '保存后不对：' + repr((t, count_text(ns))))
    ev('恢复后点「保存」可正常落盘：toast「' + t + '」；「已收集 5 条」')


run(main)

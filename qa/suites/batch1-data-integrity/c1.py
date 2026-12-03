# -*- coding: utf-8 -*-
"""C1：TC-100 uiMode×草稿保全（系统深浅切换＝uiMode 配置变更→Activity 重建）。三个宿主各做一遍。结束恢复 night=custom_schedule。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, ensure_app, count_text, field, field_text, hide_ime, type_into, input_clean,
                run)

ORIG_NIGHT = 'custom_schedule'


def night(mode, wait=1.8):
    o = sh('cmd uimode night ' + mode)
    time.sleep(wait)
    return o


def is_dark():
    """当前是否深色：读 qa 窗口所在任务的配置不易，直接看系统设置。"""
    return 'Night mode: yes' in sh('cmd uimode night')


def toggle_and_check(title, expect_text, tag):
    """切深色→核对→切浅色→核对。返回最终快照。"""
    night('yes')
    ns = snap()
    in_app()
    guard_ui(ns, title)
    got = field_text(ns)
    check(got == expect_text, '切深色后输入框内容不对：' + repr((title, got, expect_text)))
    shot(tag + '-dark')
    night('no')
    ns = snap()
    in_app()
    guard_ui(ns, title)
    got = field_text(ns)
    check(got == expect_text, '切浅色后输入框内容不对：' + repr((title, got, expect_text)))
    shot(tag + '-light')
    ev('TC-100 ✅ ' + title + '：打到一半（' + expect_text + '）→ `cmd uimode night yes`（深色，Activity 重建）→ 框仍是开态、内容逐字保留 → '
       '`cmd uimode night no`（浅色，再次重建）→ 仍保留；截图 out/' + tag + '-dark.png、out/' + tag + '-light.png')
    return ns


def main():
    check(ORIG_NIGHT in sh('cmd uimode night'), '系统夜间模式不是记录的 custom_schedule，先停下：' + sh('cmd uimode night'))
    ev('前置：系统夜间模式原值 custom_schedule（S0 记录）；本段用 `cmd uimode night yes/no` 来回切，结束后恢复')

    # ---- 宿主一：主界面手动输入
    input_clean()
    ns = snap()
    guard_ui(ns, '手动输入')
    tap('手动输入')
    ns = snap()
    guard_ui(ns, '手动输入内容')
    ns = type_into(ns, 'CFG_MAIN')
    hide_ime()
    ns = toggle_and_check('手动输入内容', 'CFG_MAIN', 'tc100-main')
    ns = tap('取消')
    check(not has(ns, '手动输入内容'), '取消没关')
    check(count_text(ns) == 6, '草稿不该被保存：' + repr(count_text(ns)))
    ev('主界面：切换后点「取消」仍只是关窗（未保存，仍 6 条）')
    input_clean()

    # ---- 宿主二：工作区新增
    ns = tap('主题')
    ns = snap()
    ns = tap('QA%Topic')
    ns = snap()
    in_app()
    guard_ui(ns, 'QA%Topic', '新增')
    tap('新增')
    ns = snap()
    guard_ui(ns, '手动输入内容')
    check(field_text(ns) == '', '工作区输入框初值不为空：' + repr(field_text(ns)))
    ns = type_into(ns, 'CFG_WS')
    hide_ime()
    ns = toggle_and_check('手动输入内容', 'CFG_WS', 'tc100-workspace')
    ns = tap('取消')
    ns = snap()
    guard_ui(ns, '0 条')
    ev('工作区：切换后取消不保存（仍「0 条」）')
    # 清掉工作区输入草稿
    tap('新增')
    ns = snap()
    from ev import clear_field
    if field_text(ns) != '':
        ns = clear_field(ns)
    hide_ime()
    tap('取消')
    ns = tap('返回')
    guard_ui(ns, 'QA%Topic', '返回')

    # ---- 宿主三：主题页命名框
    tap('新建主题')
    ns = snap()
    guard_ui(ns, '创建')
    ns = type_into(ns, 'CFG_NAME%')
    hide_ime()
    ns = toggle_and_check('新建主题', 'CFG_NAME%', 'tc100-topicname')
    ns = tap('取消')
    ev('主题页：命名框切换后取消（未建主题）')
    ns = snap()
    check(not has(ns, 'CFG_NAME%'), '取消后主题不该被建出来')
    ns = tap('返回')
    guard_ui(ns, '已收集 6 条')

    o = night(ORIG_NIGHT)
    ev('收尾：`cmd uimode night custom_schedule` → %s' % sh('cmd uimode night').replace('\n', ' ⏎ '))


run(main)

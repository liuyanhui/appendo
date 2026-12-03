# -*- coding: utf-8 -*-
"""T1：TC-125 新建名含 % 的主题并进入工作区；回主界面。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, guard_one, in_app, ensure_app, count_text, entries_ui, field, field_text, hide_ime,
                type_into, run)  # noqa


def main():
    in_app()
    ns = snap()
    guard_ui(ns, '暂无主题', '新建主题', '返回')
    ev('主题页空态：「暂无主题」＋「点击右上角“＋”新建主题，或在主界面多选条目后「移入主题」」')
    ns = tap('新建主题')
    guard_ui(ns, '创建')
    ev('点「新建主题」→ 命名框：%s' % [n['text'] for n in ns if n['text']])
    ns = type_into(ns, 'QA%Topic')
    print('field after type:', repr(field_text(ns)))
    hide_ime()
    toasts(reset=True)
    ns = tap('创建')
    t = wait_toast('.*', timeout=4)
    ns = snap()
    print([n['text'] for n in ns if n['text']])
    guard_ui(ns, 'QA%Topic')
    ev('TC-125 输入名称「QA%%Topic」→ 创建：toast「' + t + '」；主题卡「%s」' % ' / '.join(n['text'] for n in ns if 'QA%Topic' in n['text'] or '条' in n['text']))
    shot('tc125-topic-card')
    ns = tap('QA%Topic')
    time.sleep(0.8)
    ns = snap()
    print('workspace:', [n['text'] for n in ns if n['text']], [n['desc'] for n in ns if n['desc']])
    in_app()
    guard_ui(ns, '返回', '新增')
    ev('TC-125 ✅ 点「QA%%Topic」卡可正常进入工作区（前台仍是 qa 包，无崩溃）；界面文本 %s'
       % [n['text'] for n in ns if n['text']])
    shot('tc125-workspace')
    ns = tap('返回')
    guard_ui(ns, 'QA%Topic')
    ns = tap('返回')
    guard_ui(ns, '已收集 5 条')
    ev('返回主界面：「已收集 5 条」')


run(main)

# -*- coding: utf-8 -*-
"""A6b：确认恢复 → toast → 回主列表核对同时间戳两条。"""
import sys, time
import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, count_text, entries_ui, mark)  # noqa
in_app()
ns = snap()
guard_ui(ns, '追加到当前文档', '取消', '追加')
body = [n['text'] for n in ns if n['text'].startswith('确定要将归档')]
print('body:', body)
shot('tc022-restore-confirm')
mark()
ns = tap('追加')
t = wait_toast('.*', timeout=6)
time.sleep(0.8)
ns = snap()
print('after restore:', [n['text'] for n in ns if n['text']])
ev('TC-022／TC-114 左滑归档卡 → 确认框「追加到当前文档」（正文：' + (body[0] if body else '?') + '）→「追加」：toast「' + t + '」')
ns = tap('返回')
ns = snap()
es = entries_ui(ns)
print('main entries:', es, 'count', count_text(ns))
ev('回到主列表：「已收集 ' + str(count_text(ns)) + ' 条」；自上而下 ' + str(es))
shot('tc117-same-ts-pair')

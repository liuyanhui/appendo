# -*- coding: utf-8 -*-
"""S7（过渡）：数据文件从 big.md 回到默认——big.md 移走 → 冷启动弹失效对话框 →「回退默认」。"""
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, run)
from pk import cfg, recovery_files, REMOTE_DIR

TITLE = '数据文件访问已失效'


def main():
    check(cfg()[0] and cfg()[1].endswith('big.md'), '起点不是 big.md：' + repr(cfg()))
    stop()
    sh('mv %s/big.md %s/big.moved' % (REMOTE_DIR, REMOTE_DIR))
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, TITLE, '回退默认')
    ev('（过渡）big.md 移走 → 冷启动 → 弹「%s」；点「回退默认」' % TITLE)
    ns = tap('回退默认')
    rows = entries_ui(ns)
    c = cfg()
    ok = (c == (False, None) and len(rows) == 6 and recovery_files() == [])
    ev('（过渡）%s 回到默认文件：列表＝%s；配置＝%r；内部目录恢复件＝%r（6MB 的 .bak 随回退释放）' % (
        '✅' if ok else '❌', [(ts[5:], c0[:12]) for ts, c0 in rows], c, recovery_files()))
    check(ok, '回退默认后不对')


run(main)

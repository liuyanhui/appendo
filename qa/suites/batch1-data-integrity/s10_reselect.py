# -*- coding: utf-8 -*-
"""S10：失效对话框的「重选文件」出口（计划 §3 清单 110(a) 组里的「重选原文件 → 数据完整」）：
选好文件 → 移走 → 冷启动弹框 → 移回 → 点「重选文件」→ 选择器 → 重选同一文件。结束回默认并清理。"""
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, count_text, to_main, run)
from pk import pick, read, write, cfg, recovery_files, open_picker, entry, REMOTE_DIR

F = 'qa3.md'
GONE = 'qa3.moved'
CONTENT = '# Appendo\n' + entry('2026-05-01 09:00:00.000', 'QA_RESEL_A') + entry('2026-05-01 09:00:01.000', 'QA_RESEL_B')
TITLE = '数据文件访问已失效'


def main():
    sh('mkdir -p %s' % REMOTE_DIR)
    write(F, CONTENT)
    to_main()
    ns = open_picker()
    ns = pick(F)
    in_app()
    guard_ui(ns, '已收集 2 条')
    stop()
    sh('mv %s/%s %s/%s' % (REMOTE_DIR, F, REMOTE_DIR, GONE))
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, TITLE, '重选文件', '回退默认')
    sh('mv %s/%s %s/%s' % (REMOTE_DIR, GONE, REMOTE_DIR, F))
    ns = tap('重选文件')
    for _ in range(30):
        time.sleep(0.5)
        if 'documentsui' in focus():
            break
    ns = pick(F)
    in_app()
    rows = [r0[1] for r0 in entries_ui(ns)]
    c = cfg()
    ok = (rows == ['QA_RESEL_B', 'QA_RESEL_A'] and read(F) == CONTENT.encode('utf-8') and c[0]
          and not has(ns, TITLE) and not has(ns, '自定义目录的数据文件暂时无法访问'))
    ev('TC-110 失效对话框「重选文件」出口 %s 文件移走 → 冷启动弹框 → 文件移回 → 点「重选文件」→ 系统选择器重选同一文件：列表＝%s（数据完整）；'
       '文件字节不变（sha %s）；失效对话框与面板都不再出现；配置仍是自定义目录' % (
           '✅' if ok else '❌', rows, sha(read(F))))
    check(ok, '重选文件出口不通过')
    # 收尾：回默认并清理
    stop()
    sh('rm -rf %s; rm -f /sdcard/appendo-qa-ui.xml' % REMOTE_DIR)
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, TITLE, '回退默认')
    ns = tap('回退默认')
    ev('收尾：删除测试目录 → 冷启动弹框 →「回退默认」：配置＝%r；「已收集 %s 条」；恢复件＝%r；夜间模式 %s' % (
        cfg(), count_text(ns), recovery_files(), sh('cmd uimode night').replace('Night mode:', '').strip()))
    check(cfg() == (False, None), '没收回到默认')


run(main)

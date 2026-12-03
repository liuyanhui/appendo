# -*- coding: utf-8 -*-
"""S9：TC-110／TC-012 的「授权失效」触发腿——选好自定义目录文件后 `adb install -r` 覆盖安装（同一 APK），
看这台 ROM 会不会清掉持久化授权（K12 记录：realme 会清）。结束后回到默认文件并清理测试目录。"""
import os
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from drv import run as adb_run  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, count_text, to_main, run)
from pk import pick, read, write, cfg, sp, recovery_files, open_picker, entry, REMOTE_DIR

APK = APK_QA
F = 'qa2.md'
TS = '2026-04-01 08:00:00.000'
CONTENT = '# Appendo\n' + entry(TS, 'QA_GRANT_A') + entry('2026-04-01 08:00:01.000', 'QA_GRANT_B')
TITLE = '数据文件访问已失效'


def main():
    sh('mkdir -p %s' % REMOTE_DIR)
    write(F, CONTENT)
    to_main()
    ns = open_picker()
    ns = pick(F)
    in_app()
    guard_ui(ns, '已收集 2 条')
    c0 = cfg()
    held = sh('dumpsys activity permissions | grep -c appendo-qa').strip()
    ev('TC-110／TC-012「授权失效」腿 前置：选 /sdcard/Download/appendo-qa/qa2.md（2 条）为数据文件；配置＝%r；'
       '`dumpsys activity permissions` 里含 appendo-qa 的授权行＝%s' % (c0[1][-10:], held))
    r = adb_run(['install', '-r', APK], None, 300)
    out = (r.stdout + r.stderr).decode('utf-8', 'replace').strip().replace('\r', '')
    ev('覆盖安装：`adb install -r Appendo-qa.apk`（同一构建）→ %s' % out.replace('\n', ' ⏎ ')[:120])
    check('Success' in out, '安装失败')
    stop()
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    c1 = cfg()
    dlg = has(ns, TITLE)
    ev('覆盖安装后冷启动：配置＝%r；%s' % (c1, '弹「%s」＋「重选文件」「回退默认」＝持久化授权被系统清掉了' % TITLE if dlg else
                                     '没有失效对话框，列表照常＝授权在覆盖安装后保留'))
    if dlg:
        shot('tc110-reinstall-dialog')
        ns = tap('重选文件')
        for _ in range(30):
            time.sleep(0.5)
            if 'documentsui' in focus():
                break
        ns = pick(F)
        in_app()
        rows = [r0[1] for r0 in entries_ui(ns)]
        ev('对话框点「重选文件」→ 系统选择器 → 重选 qa2.md：%s 列表＝%s（数据完整）；qa2.md 字节不变＝%s' % (
            '✅' if rows == ['QA_GRANT_B', 'QA_GRANT_A'] else '❌', rows, read(F) == CONTENT.encode('utf-8')))
        check(rows == ['QA_GRANT_B', 'QA_GRANT_A'], '重选后列表不对')
    else:
        rows = [r0[1] for r0 in entries_ui(ns)]
        ev('列表＝%s' % rows)
        check(rows == ['QA_GRANT_B', 'QA_GRANT_A'], '覆盖安装后列表不对')
    # 回到默认并清理
    stop()
    names = [l.split()[-1] for l in sh('ls -la %s' % REMOTE_DIR).split('\n')[1:] if l.strip()]
    check(all(n in (F, '_write.tmp') for n in names), '目录里有不认识的文件：%r' % names)
    sh('rm -rf %s; rm -f /sdcard/appendo-qa-ui.xml' % REMOTE_DIR)
    ns, o = launch(wait=3.0)
    in_app()
    ns = snap()
    guard_ui(ns, TITLE, '回退默认')
    ns = tap('回退默认')
    c2 = cfg()
    ev('收尾：移走并删除测试目录 → 冷启动弹失效对话框 →「回退默认」：配置＝%r；「已收集 %s 条」；测试目录与界面树临时文件已删；夜间模式 %s' % (
        c2, count_text(ns), sh('cmd uimode night').replace('Night mode:', '').strip()))
    check(c2 == (False, None), '没收回到默认')


run(main)

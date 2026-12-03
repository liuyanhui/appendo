# -*- coding: utf-8 -*-
"""S4：TC-057 分享遇 SAF 失效回退默认文件（数据分家明示）。
自定义目录配置着 qa.md → 应用退到后台 → qa.md 移走 → 分享文本 → 回执 toast；回主界面看列表。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, share, to_main, run)
from pk import fsha, cfg, sp, recovery_files, REMOTE_DIR

QA = 'qa.md'
GONE = 'qa.moved'
URI = 'content://com.android.externalstorage.documents/document/primary%3ADownload%2Fappendo-qa%2Fqa.md'
TOAST = '已追加到默认文件（自定义目录已失效，可打开 appendo 重选）'
TITLE = '数据文件访问已失效'


def main():
    ns = to_main()
    guard_ui(ns, '已收集 4 条')
    check(cfg() == (True, URI), '起点配置不对：' + repr(cfg()))
    key(3)   # HOME
    time.sleep(1.5)
    sh('mv %s/%s %s/%s' % (REMOTE_DIR, QA, REMOTE_DIR, GONE))
    toasts(reset=True)
    share('QA_FALLBACK')
    t = wait_toast('.*', timeout=10)
    time.sleep(1.0)
    c = cfg()
    g = fsha(GONE)
    ev('TC-057 前置：自定义目录＝qa.md（主界面显示其 4 条）→ HOME → `mv qa.md qa.moved` → 分享文本「QA_FALLBACK」给 qa 包')
    ev('分享回执 toast＝「' + t + '」；之后配置＝%r（use_saf=false、file_uri 已清）；qa.moved 字节＝%s（%d 字节，与移走前相同＝新条目没写进原文件）' % (
        c, g[0], g[1]))
    check(t == TOAST, 'toast 不对')
    check(c == (False, None), '配置没清')
    check(g[0] == 'a08c7dda2292699b', '原文件字节变了')
    for _ in range(8):
        ns, o = launch(wait=3.0)
        in_app()
        if '已收集 6 条' in [n['text'] for n in ns]:
            break
        time.sleep(1.5)
        ns = snap()
    rows = [r[1] for r in entries_ui(ns)]
    ok = (rows and rows[0] == 'QA_FALLBACK' and '已收集 6 条' in [n['text'] for n in ns]
          and not has(ns, TITLE) and not has(ns, '自定义目录的数据文件暂时无法访问'))
    ev('TC-057 %s 回主界面：列表如实显示默认文件内容（%d 条，顶部＝%s），不弹失效对话框；界面文本＝%s' % (
        '✅' if ok else '❌', len(rows), rows[0] if rows else None, [n['text'] for n in ns if n['text']][:9]))
    check(ok, 'TC-057 不通过')


run(main)

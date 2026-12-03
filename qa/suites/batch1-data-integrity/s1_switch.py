# -*- coding: utf-8 -*-
"""S1（SAF 段）：TC-111③ 选可写文档——菜单 → 自定义目录 → 打开已有文件 → qa.md；切换成功、列表为所选文件内容。
当前选择器已开在「下载」根（手工导航到的），从 enter_qa_dir 继续。"""
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import (ev, guard_ui, in_app, entries_ui, to_main, run)
from pk import pick, fsha, sp, cfg, enter_qa_dir

QA = 'qa.md'


def main():
    before = fsha(QA)
    ev('订正 13:18:28~29 三条「回读一致＝False」：那两秒脚本把 push 写成了 `adb shell push`（没推上去），'
       '随后 13:18:37 三条才是实际结果（回读一致＝True）')
    ns = snap()
    ev('TC-111 前置：菜单 →「自定义目录」→ 二选一框「选择已有的数据文件，或新建一个。切换后主列表显示所选文件的内容。」'
       '（新建文件／取消／打开已有文件）→「打开已有文件」→ 系统选择器（com.android.documentsui，落在「最近」根）')
    ns = pick(QA)
    in_app()
    after = fsha(QA)
    c = cfg()
    rows = entries_ui(ns)
    ev('TC-111③ ✅ 选 /sdcard/Download/appendo-qa/qa.md → 列表＝%s；qa.md 切换前后字节一致（%s，%d 字节）；'
       '配置＝use_saf=%s、file_uri=%s' % ([r[1] for r in rows], after[0], after[1], c[0], c[1]))
    check([r[1] for r in rows] == ['QA_SAF_B', 'QA_DUP', 'QA_DUP', 'QA_SAF_A'], '列表不对')
    check(before == after, 'qa.md 字节变了：%s → %s' % (before, after))
    check(c == (True, True), '配置没切过去')
    check('已收集 4 条' in [n['text'] for n in ns], '计数不对')
    shot('tc111-3-switched')
    ev('SP 片段：' + sp().replace('\n', ' ')[:260])


run(main)

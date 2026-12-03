# -*- coding: utf-8 -*-
"""v1.6.2 发布——正式包的只读探查（不打印日常包任何文件的名字、路径与内容，只出数量与是否）。"""
import re
import sys
from urllib.parse import unquote

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：发布脚本放在同一个目录
from drv import ADB, DAILY, EXT_DAILY, sh, execout, focus, user_idle_secs, sha  # noqa

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def main():
    x = sh('run-as %s cat shared_prefs/appendo.xml' % DAILY)
    saf = '<boolean name="use_saf" value="true"' in x
    print('模式：%s' % ('自定义目录' if saf else '默认文件模式'))
    m = re.search(r'<string name="file_uri">(.*?)</string>', x)
    if saf and m:
        mm = re.search(r'document/primary%3A(.*)$', m.group(1))
        print('  自定义目录是否在本机共享存储上：%s' % bool(mm))
    # 内部目录
    n_int = 0
    for base in ('files', 'shared_prefs', 'cache'):
        lst = sh("run-as %s sh -c 'cd %s 2>/dev/null && find . -type f' 2>/dev/null" % (DAILY, base))
        n_int += len([t for t in lst.splitlines() if t.strip()])
    print('内部文件数（run-as 可读）：%d' % n_int)
    # 外部私有目录：run-as 与 shell 两种通道各试一次，只看能不能数出文件
    o1 = sh("run-as %s sh -c 'cd %s 2>/dev/null && find . -type f' 2>&1" % (DAILY, EXT_DAILY))
    ok1 = 'denied' not in o1 and 'not found' not in o1
    print('外部私有目录经 run-as：%s（%d 项）' % ('可读' if ok1 else '不可读', len(o1.splitlines()) if ok1 else 0))
    o2 = sh("find %s -type f 2>&1 | wc -l" % EXT_DAILY)
    o2e = sh("find %s -type f 2>&1 | head -1 | cut -c1-60" % EXT_DAILY)
    denied = 'denied' in o2e or 'Permission' in o2e
    print('外部私有目录经 shell：%s（%s 项）' % ('不可读' if denied else '可读', o2.strip() if not denied else '-'))
    # 手机当前状态
    f = focus()
    print('正式包在前台：%s｜桌面在前台：%s｜距最近一次触摸 %.0f 秒' % (
        DAILY in f, 'launcher' in f.lower(), user_idle_secs()))


main()

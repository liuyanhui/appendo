# -*- coding: utf-8 -*-
"""冷启冒烟中止后的诊断（只读）：前台是谁、启动命令回了什么、启动以来有没有崩溃。异常文本里的路径一律抹掉。"""
import re
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：发布脚本放在同一个目录
from drv import DAILY, Fail, sh, focus  # noqa

sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def mask(s):
    return re.sub(r'/storage/emulated/0/\S*', '<路径>', s)


def main():
    f = focus()
    print('前台窗口：', mask(f)[:160])
    print('正式包在前台：%s｜最近一次触摸 %.0f 秒前' % (DAILY in f, __import__('drv').user_idle_secs()))
    t0 = sh("date '+%m-%d %H:%M:%S.000'")
    o = sh('am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n %s/com.yiyue31.android.appendo.MainActivity' % DAILY, None, 60)
    print('am start：', mask(' | '.join(x.strip() for x in o.splitlines() if x.strip()))[:300])
    time.sleep(3.0)
    f = focus()
    print('3 秒后前台窗口：', mask(f)[:160])
    top = sh('dumpsys activity activities | grep -E "mResumedActivity|topResumedActivity" | head -2')
    print('恢复中的 Activity：', mask(top)[:300])
    logs = sh('logcat -d -T %s -v brief 2>/dev/null | grep -E "FATAL EXCEPTION|AndroidRuntime|APPENDO_TOAST|Process: " ' % ("'" + t0 + "'"))
    for l in logs.splitlines()[:40]:
        if 'APPENDO_TOAST' in l or 'FATAL' in l or 'Process:' in l or re.search(r'(Exception|Error)(:|$)', l) or 'at com.yiyue31' in l:
            print('  log:', mask(l)[:220])


main()

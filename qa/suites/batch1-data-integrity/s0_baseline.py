# -*- coding: utf-8 -*-
"""S0：设备与日常包基线（只读）。日常包只记 路径/大小/哈希，不落内容。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa

print('time   =', time.strftime('%Y-%m-%d %H:%M:%S'))
print('model  =', sh('getprop ro.product.model'), '| android', sh('getprop ro.build.version.release'),
      '(sdk', sh('getprop ro.build.version.sdk') + ')', '|', sh('getprop ro.build.display.id'))
print('screen =', sh('wm size'), sh('wm density'))
print('stayon =', repr(sh('settings get global stay_on_while_plugged_in')))
print('night  =', repr(sh('cmd uimode night')))
print('focus  =', focus())
print('appendo packages:', sh('pm list packages | grep appendo').replace('\n', ' ; '))
for p in (DAILY, PKG):
    print(p, '->', sh("dumpsys package %s | grep -m3 -E 'versionName|firstInstallTime|lastUpdateTime'" % p).replace('\n', ' ; '))

rows = tree_hash(DAILY, EXT_DAILY)
with open(OUT + '/daily-before.txt', 'w', encoding='utf-8') as f:
    for r in rows:
        f.write('%s\t%d\t%s\n' % r)
print('daily files =', len(rows))  # 清单只落盘到 out/（不入库）：日常包文件名可能含用户自起的主题名，不打印
qa = tree_hash(PKG, EXT)
print('qa files before install =', len(qa))
print('qa launcher entry:', sh('cmd package resolve-activity --brief -c android.intent.category.LAUNCHER -a android.intent.action.MAIN %s' % PKG).replace('\n', ' '))

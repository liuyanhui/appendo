# -*- coding: utf-8 -*-
"""R0：11-30 续接基线。设备、系统设置、qa 包是否还在、日常包内部文件哈希（与 11-27 基线比对，只记路径/大小/哈希）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev  # noqa

print('time   =', time.strftime('%Y-%m-%d %H:%M:%S'))
print('model  =', sh('getprop ro.product.model'), '| android', sh('getprop ro.build.version.release'), '|', sh('getprop ro.build.display.id'))
idle = user_idle_secs()
f = focus()
print('focus  =', f)
print('idle   = %.0f s' % idle)
print('night  =', sh('cmd uimode night'))
print('stayon =', repr(sh('settings get global stay_on_while_plugged_in')))
pk = sh('pm list packages | grep appendo').replace('\n', ' ; ')
print('packages:', pk)
print('qa:', sh("dumpsys package %s | grep -m3 -E 'versionName|firstInstallTime|lastUpdateTime'" % PKG).replace('\n', ' ; '))
print('qa pid:', repr(sh('pidof %s' % PKG)))

rows = tree_hash(DAILY, EXT_DAILY)
with open(OUT + '/daily-before-1130.txt', 'w', encoding='utf-8') as fh:
    for r in rows:
        fh.write('%s\t%d\t%s\n' % r)
old = {}
for line in open(OUT + '/daily-before.txt', encoding='utf-8'):
    p, sz, h = line.rstrip('\n').split('\t')
    old[p] = (int(sz), h)
new = {p: (sz, h) for p, sz, h in rows}
changed = sorted(p for p in set(old) | set(new) if old.get(p) != new.get(p))
print('daily internal files now =', len(rows), '| changed since 11-27 baseline:', len(changed))  # 只出数量：清单含日常包文件路径，不打印（收编时加固）
for d in ('/storage/emulated/0/Android/data/' + DAILY, '/storage/emulated/0/Android/data/' + DAILY + '/files'):
    print('daily dir:', sh("stat -c '%%n size=%%s mtime=%%y' %s 2>&1" % d))
print('qa internal:', sh('run-as %s ls -la files shared_prefs' % PKG).replace('\n', ' ⏎ '))
ev('R0（11-30 续接）：设备 %s / Android %s；夜间模式 %s；stay_on %s；qa 包 %s；'
   % (sh('getprop ro.product.model'), sh('getprop ro.build.version.release'), sh('cmd uimode night').replace('Night mode: ', ''),
      sh('settings get global stay_on_while_plugged_in'),
      '在装 ' + sh("dumpsys package %s | grep -m1 versionName" % PKG).strip() if 'package:' + PKG in pk else '不在装')
   + '日常包内部文件 %d 个，与 11-27 基线相比变化的：%d 项（清单不打印）' % (len(rows), len(changed)))

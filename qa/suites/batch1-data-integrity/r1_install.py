# -*- coding: utf-8 -*-
"""R1：把修复后的 qa 包装到手机（同包覆盖安装，保留数据）；核对装机字节与本地 APK 一致；冷启动冒烟。"""
import hashlib
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from drv import run as adb_run  # ev.run（脚本外壳）会盖掉同名，adb 调用用别名
from ev import ev, guard_ui, in_app, count_text, entries_ui, run
from pk import cfg, recovery_files

APK = APK_QA


def main():
    stop()
    r = adb_run(['install', '-r', APK], None, 240)
    out = (r.stdout + b' ' + r.stderr).decode('utf-8', 'replace').strip()
    ev('R1 `adb install -r Appendo-qa.apk`（8308214 构建，08:49）→ %s' % out.replace('\n', ' ⏎ '))
    check('Success' in out, '安装失败')
    time.sleep(1.5)
    info = sh("dumpsys package %s | grep -m3 -E 'versionName|lastUpdateTime|firstInstallTime'" % PKG).replace('\n', ' ; ')
    path = sh('pm path %s' % PKG).replace('package:', '').strip()
    remote = sh('sha256sum %s' % q(path)).split()[0]
    local = hashlib.sha256(open(APK, 'rb').read()).hexdigest()
    ev('R1 装机核对：%s；装机字节 sha256 与本地 APK %s（%s）' % (info, '相同' if remote == local else '不同', remote[:16]))
    check('versionName=1.6.1-qa' in info and remote == local, '装机核对不通过')
    c = cfg()
    ns, o = launch(wait=3.0)
    in_app()
    rows = entries_ui(ns)
    ev('R1 冷启动冒烟：配置＝%r（默认文件模式应保持）；「已收集 %s 条」，界面首条＝%r；恢复件＝%r；LaunchState=%s' % (
        c, count_text(ns), rows[0][1][:20] if rows else None, recovery_files(),
        (re.search(r'LaunchState: (\w+)', o) or [None, '?'])[1]))
    check(c == (False, None), '安装后配置变了')


run(main)

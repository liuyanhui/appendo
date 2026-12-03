# -*- coding: utf-8 -*-
"""R9：真机回归收尾——设备清理（只删本次脚本建的文件，删前先列目录）、夜间模式、qa 包状态；再跑 r0_daily.py after。"""
import sys

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, run
from pk import cfg, recovery_files, REMOTE_DIR

MINE = ('big.md', 'big.moved', '_write.tmp', 'big-half.md')


def main():
    listing = sh('ls -la %s 2>&1' % REMOTE_DIR)
    names = [l.split()[-1] for l in listing.split('\n')[1:] if l.strip()]
    ev('设备清理前 /sdcard/Download/appendo-qa/ 内容＝%s（应只有本次脚本建的测试文件）' % names)
    if names and all(n in MINE for n in names):
        sh('rm -rf %s' % REMOTE_DIR)
    elif names:
        raise Fail('目录里有不认识的文件，不删：%r' % names)
    sh('rm -f /sdcard/appendo-qa-ui.xml')
    left = sh('ls /sdcard/Download/appendo-qa 2>&1; ls /sdcard/appendo-qa-ui.xml 2>&1')
    ev('设备清理：删除 /sdcard/Download/appendo-qa/ 与界面树临时文件 → 之后：%s' % left.replace('\n', ' ⏎ ')[:160])
    check('No such file' in left and left.count('No such file') == 2, '没删干净：%r' % left)
    night = sh('cmd uimode night').replace('\n', ' ').strip()
    ev('收尾状态：夜间模式＝%s；qa 包配置＝%r（应为默认文件模式）；内部目录恢复件＝%r；qa 包进程＝%s' % (
        night, cfg(), recovery_files(), sh('pidof %s' % PKG) or '未运行'))
    check(night.endswith('custom_schedule') and cfg() == (False, None) and recovery_files() == [], '收尾状态不对')


run(main)

# -*- coding: utf-8 -*-
"""S1：TC-120 装机＋桌面图标；TC-119 首启引导文案；TC-001 冷启冒烟（qa 包）。"""
import sys
import time

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：同套件脚本互相 import（如 r4_recover 用 s6_recover）
from drv import *  # noqa
from ev import ev, guard_ui, in_app

APK = APK_QA

# --- 日常包外部目录基线复核（确认 S0 的 0 个外部文件是真的为空，不是读不到）
o = sh('run-as %s ls -la %s %s/topics' % (DAILY, EXT_DAILY, EXT_DAILY))
# 只出条目数与读得到与否，不打印清单：日常包的文件名可能含用户自起的主题名（收编时加固）
ev('S0 复核：日常包外部目录 ls → %d 行（其中目录项 %d 行）；读不到＝%s' % (
    len([l for l in o.split('\n') if l.strip()]), len([l for l in o.split('\n') if l[:1] in '-dl']),
    (not o.strip()) or 'denied' in o or 'No such file' in o or 'not found' in o))

# --- TC-120 安装
r = run(['install', '-r', APK], None, 180)
print('install:', r.stdout.decode('utf-8', 'replace').strip(), r.stderr.decode('utf-8', 'replace').strip())
ok = b'Success' in r.stdout
ev('TC-120 安装 `adb install -r Appendo-qa.apk` → %s' % r.stdout.decode('utf-8', 'replace').strip())
check(ok, '安装失败')
time.sleep(1.5)
pk = sh('pm list packages | grep appendo').replace('\n', ' ; ')
info = sh("dumpsys package %s | grep -m4 -E 'versionName|codePath=|firstInstallTime|dataDir='" % PKG).replace('\n', ' ; ')
ev('TC-120 包列表：%s' % pk)
ev('TC-120 %s' % info)
check('package:%s' % PKG in pk and 'package:%s' % DAILY in pk, 'qa 与日常包没有并存')
check('versionName=1.6.1-qa' in info, 'versionName 不是 1.6.1-qa')

# --- TC-120 桌面图标：回桌面逐页找「Appendo QA」（只报有无，不打印桌面内容）
key(3)  # HOME
page, hit, swiped = 0, [], 0
for page in range(8):
    ns = snap()
    hit = find(ns, 'Appendo QA', 'contains')
    if hit:
        break
    swiped += 1
    swipe(940, 1400, 140, 1400, 250, wait=1.0)
for _ in range(swiped):  # 回到用户原来的那一页
    swipe(140, 1400, 940, 1400, 250, wait=0.6)
if hit:
    ev('TC-120 桌面第 %d 页出现「Appendo QA」（bounds=%s）' % (page, hit[0]['box']))
else:
    ev('TC-120 桌面前 8 页没有找到「Appendo QA」图标（realme 可能不自动加图标）')
daily = [n for n in snap() if 'Appendo' in (n['text'] + n['desc']) and 'QA' not in (n['text'] + n['desc'])]
print('launcher appendo-like nodes on current page:', len(daily))

# --- 首次启动
ns = launch(wait=2.5)
ev('qa 包首次拉起；前台=%s' % in_app())
show(ns)
shot('s1-first-launch')
lead = '建议将数据文件保存在外部存储位置，这样重装应用后主列表的数据不会丢失。移入主题的条目和归档保存在应用内，卸载会清除。'
texts = [n['text'] for n in ns]
joined = '\n'.join(texts)
print('LEAD present:', lead in joined)
print('zwsp in ui texts:', joined.count(ZWSP))

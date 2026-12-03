# -*- coding: utf-8 -*-
"""系统文件选择器（DocumentsUI）驾驶：只进 /sdcard/Download/appendo-qa/，只点指定文件名。
「最近」根里会列出用户自己的近期文档（含日常包的数据文件）——一律不碰，只走「下载 → appendo-qa」。"""
import sys
import time

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 驾驭库与本文件同目录（qa/lib）
from drv import *  # noqa
from ev import ev, check, guard_ui

QA_DIR = 'appendo-qa'
REMOTE_DIR = '/sdcard/Download/' + QA_DIR


def in_dir(ns):
    """选择器是否已在 appendo-qa 目录里：顶栏标题是 TextView「appendo-qa」（搜索框里同名的
    AutoCompleteTextView 不算，下载根里那个空的同名目录也不算）且有「显示根目录」钮。"""
    return bool([n for n in ns if n['text'] == QA_DIR and n['cls'] == 'TextView' and center(n['box'])[1] < 300]) \
        and has(ns, '显示根目录')


def list_item(ns, name):
    """内容区里名为 name 的条目（y>=300），没有返回 None。"""
    c = [n for n in ns if n['text'] == name and center(n['box'])[1] >= 300]
    return c[0] if len(c) == 1 else None


ROOT = STORAGE_ROOT_LABEL   # 抽屉里的内部存储根（设备相关，见 drv.STORAGE_ROOT_LABEL）。注意：「下载」根由下载提供器呈现，adb 推送的文件不在其表中，进去是「无任何文件」


def enter_qa_dir():
    """把选择器导航到 appendo-qa 目录：抽屉 → 内部存储根 → 搜索目录名 → 点结果里的目录条目。"""
    f = fg_ok()
    check('documentsui' in f, '选择器不在前台：' + f[-90:])
    ns = snap()
    if in_dir(ns):
        return ns
    if not has(ns, '清除查询'):   # 不在搜索态才需要先回内部存储根
        tap('显示根目录')
        ns = snap()
        it = list_item(ns, ROOT)
        check(it is not None, '抽屉里找不到内部存储根 %r：%r' % (ROOT, [n['text'] for n in ns if n['text'] and center(n['box'])[0] < 900][:10]))
        sh('input tap %d %d' % center(it['box']))
        time.sleep(1.5)
        # 内部存储根顶层目录很多（点开头的一大批在前），用选择器自带搜索直达：搜目录名 → 结果里点目录条目
        tap('搜索')
        sh('input text ' + q(QA_DIR))
        time.sleep(0.6)
        sh('input keyevent 66')
        time.sleep(2.0)
    ns = snap()
    it = list_item(ns, QA_DIR)
    check(it is not None, '搜索结果里找不到 appendo-qa 目录：%r' % [n['text'] for n in ns if n['text']][:10])
    sh('input tap %d %d' % center(it['box']))
    time.sleep(1.5)
    ns = snap()
    check(in_dir(ns), '进目录后不在 appendo-qa：' + repr([n['text'] for n in ns if n['text']][:8]))
    return ns


def pick(name):
    """在选择器里选中 appendo-qa/<name>，等回到 qa 包后返回界面快照。"""
    ns = enter_qa_dir()
    names = [n['text'] for n in ns if n['text'] and center(n['box'])[1] >= 300]
    check(name in names, '目录里没有 %s：%r' % (name, names))
    it = list_item(ns, name)
    check(it is not None, '目标文件条目不唯一：%s' % name)
    sh('input tap %d %d' % center(it['box']))
    for _ in range(40):
        time.sleep(0.5)
        if PKG in focus():
            break
    time.sleep(1.0)
    return snap()


def cancel():
    """在选择器里按返回（什么都不选）。"""
    f = fg_ok()
    check('documentsui' in f, '选择器不在前台')
    sh('input keyevent 4')
    time.sleep(1.2)


def fsha(name):
    data = execout('cat %s/%s' % (REMOTE_DIR, q(name)))
    return sha(data), len(data)


def sp():
    """qa 包的存储配置（内部 SP，run-as 可读）。"""
    x = runas('cat shared_prefs/appendo.xml')
    return x


def cfg():
    """(是否自定义目录模式, file_uri 或 None)——解析 SP 原文，不靠字面。"""
    x = sp()
    m = re.search(r'<string name="file_uri">(.*?)</string>', x)
    return ('<boolean name="use_saf" value="true"' in x, m.group(1) if m else None)


def recovery_files():
    """内部目录里残留的 SAF 恢复件（appendo_saf_*_bak／_pending）。"""
    return [l for l in runas('ls files/').split('\n') if 'appendo_saf_' in l]


def read(name):
    return execout('cat %s/%s' % (REMOTE_DIR, q(name)))


def write(name, data):
    """整体改写 /sdcard/Download/appendo-qa/<name>（经 adb push），回读核对字节。"""
    if isinstance(data, str):
        data = data.encode('utf-8')
    tmp = SAF_DIR + '/_write.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    r = run(['push', tmp, REMOTE_DIR + '/' + name], None, 60)
    back = read(name)
    check(back == data, '写入后回读不一致：%s（%d/%d 字节）' % (name, len(back), len(data)))
    return sha(data)


def entry(ts, content):
    return '\n---\n\n## %s\n\n%s\n\n---\n' % (ts, content)


def open_picker():
    """主界面 → 菜单 → 自定义目录 → 打开已有文件。返回前保证前台是选择器。"""
    ns = tap('菜单')
    ns = tap('自定义目录')
    guard_ui(ns, '自定义目录', '打开已有文件', '新建文件', '取消')
    tap('打开已有文件')
    for _ in range(30):
        time.sleep(0.5)
        if 'documentsui' in focus():
            break
    time.sleep(1.0)
    check('documentsui' in focus(), '选择器没起来')
    return snap()

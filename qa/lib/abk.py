# -*- coding: utf-8 -*-
"""经 adb backup 取 qa 包的文件字节（本机 run-as 读不了外部私有目录——2026-11-27 实测 Permission denied）。

qa 包是 debuggable，Android 12+ 仍允许 adb backup。流程：起 `adb backup -noapk`（后台）→
手机上弹系统确认框 → 点「备份我的数据」→ 得到 .ab → 解 tar。副作用：备份完成后系统会杀掉 app 进程。
"""
import io
import re
import subprocess
import sys
import tarfile
import time

import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 驾驭库与本文件同目录（qa/lib）
from drv import ADB, PKG, OUT, sh, snap, find, center, focus, Fail  # noqa


def decode_ab(path):
    data = open(path, 'rb').read()
    if data[:15] != b'ANDROID BACKUP\n':
        raise Fail('不是 .ab 文件：%r' % data[:40])
    m = re.match(rb'^ANDROID BACKUP\n(\d+)\n(\d+)\n(none|\d+)\n', data)
    if m:
        # 这台 realme 写的是十进制文本头（"ANDROID BACKUP\n5\n1\nnone\n"），不是标准二进制头
        comp = int(m.group(2))
        if m.group(3) != b'none':
            raise Fail('备份被加密，解不了')
        body = data[m.end():]
    else:
        comp = data[19]
        body = data[20:]
    if comp:
        import zlib
        body = zlib.decompress(body)
    files = {}
    tf = tarfile.open(fileobj=io.BytesIO(body))
    for m in tf.getmembers():
        if m.isfile():
            files[m.name] = tf.extractfile(m).read()
    return files


def backup(tag='probe', timeout=90):
    path = '%s/%s.ab' % (OUT, tag)
    ns = []   # 一次界面树都没取到时（如没连设备）也要能报出「没等到确认框」——此前这里会 UnboundLocalError
    p = subprocess.Popen([ADB, 'backup', '-noapk', '-f', path, PKG],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    hit = None
    end = time.time() + 25
    while time.time() < end and p.poll() is None:
        try:
            ns = snap(settle=False)
        except Fail:
            time.sleep(0.6)
            continue
        f = focus()
        if 'backupconfirm' in f:
            for lb in ('Back up my data', '备份我的数据', '备份'):
                c = find(ns, lb, 'contains')
                if c:
                    hit = (lb, c[0])
                    break
        if hit:
            break
        time.sleep(0.6)
    print('confirm dialog:', focus(), '| button:', hit[0] if hit else None)
    if hit is None:
        p.kill()
        show_nodes = [(n['text'], n['desc']) for n in ns if n['text'] or n['desc']]
        raise Fail('没等到备份确认框；当前界面节点：%r' % show_nodes[:25])
    x, y = center(hit[1]['box'])
    sh('input tap %d %d' % (x, y))
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        raise Fail('adb backup 超时')
    print('adb backup stdout:', out.decode('utf-8', 'replace').strip()[:200], '| stderr:', err.decode('utf-8', 'replace').strip()[:200])
    try:
        files = decode_ab(path)
    except Exception as ex:  # noqa
        raise Fail('解析 .ab 失败：%r' % ex)
    return files


PREFIX = {'ef': 'ext/', 'f': 'int/files/', 'sp': 'int/shared_prefs/', 'db': 'int/databases/',
          'r': 'int/', 'c': 'int/cache/'}


def external_files(files):
    """备份 tar 的目录前缀含义（BackupManagerService 约定）：ef=外部私有目录 files/…，
    f=内部 files/，sp=shared_prefs，db=databases，r=内部根，c=cache。统一映成 ext/… 与 int/…。"""
    res = {}
    for k, v in files.items():
        m = re.match(r'^apps/[^/]+/([a-z]+)/(.*)$', k)
        if m and m.group(1) in PREFIX:
            res[PREFIX[m.group(1)] + m.group(2)] = v
    return res


if __name__ == '__main__':
    tag = sys.argv[1] if len(sys.argv) > 1 else 'probe'
    fl = external_files(backup(tag))
    for k in sorted(fl):
        print('%-44s %7d  %r' % (k, len(fl[k]), fl[k][:80]))

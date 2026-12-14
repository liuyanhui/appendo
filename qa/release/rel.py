# -*- coding: utf-8 -*-
"""正式包（日常包）发布核对：备份、覆盖安装、冷启冒烟（TC-001）与前后核对。

铁律：不打印日常包任何文件的名字、路径与内容，只输出数量、大小、是否；界面树只取「已收集 N 条」这一个数
和若干已知文案是否出现，取完即弃、不落盘。
版本号与 versionCode 自动从 Appendo/build.gradle.kts 读取，不硬编码。
用法：python -u -I rel.py before | install | smoke | after
"""
import hashlib
import io
import json
import os
import re
import sys
import tarfile
import time
from urllib.parse import unquote

import os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：发布脚本放在同一个目录
from drv import (ADB, APK_DEBUG, DAILY, EXT_DAILY, OUT, REPO_DIR, Fail, run, sh, execout, focus,  # noqa
                 user_idle_secs, wait_user_idle, q)
from ev import ev

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')
# 备份件含用户内容：只落在不入库的目录（qa/out/ 已被 .gitignore 排除），需要另放时用环境变量指定。
# 这是升级前唯一一份原文备份——before 不覆盖已有的（见 before()）；清理 qa/out/ 之前先把它挪走。
BK = (os.environ.get('APPENDO_DAILY_BACKUP_DIR') or os.path.join(OUT, 'daily-backup')).replace('\\', '/')
APK = APK_DEBUG
MAIN_ACT = DAILY + '/com.yiyue31.android.appendo.MainActivity'
TS = re.compile(r'^## \d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}', re.M)
KNOWN = ('数据文件访问已失效', '读取数据文件失败', '检测到上次异常退出', '该文件不可写', '读取失败', '追加失败',
         '重试', '重新选择文件', '回退默认')


def app_version():
    """从 Appendo/build.gradle.kts 读取预期 (versionName, versionCode)，不硬编码。"""
    p = os.path.join(REPO_DIR, 'Appendo', 'build.gradle.kts')
    txt = open(p, encoding='utf-8').read()
    mn = re.search(r'versionName\s*=\s*"([^"]+)"', txt)
    mc = re.search(r'versionCode\s*=\s*(\d+)', txt)
    if not mn or not mc:
        raise Fail('从 %s 读不到 versionName / versionCode' % p)
    return mn.group(1), int(mc.group(1))


def sp():
    return sh('run-as %s cat shared_prefs/appendo.xml' % DAILY)


def main_path():
    """当前数据文件的设备路径（自定义目录模式）；默认文件模式返回 None。只在本进程内用，不打印。"""
    x = sp()
    m = re.search(r'<string name="file_uri">(.*?)</string>', x)
    if not m or '<boolean name="use_saf" value="true"' not in x:
        return None
    mm = re.search(r'document/primary%3A(.*)$', m.group(1))
    if not mm:
        raise Fail('自定义目录不在本机共享存储上（不是 primary 文档），本脚本不处理')
    return '/storage/emulated/0/' + unquote(mm.group(1))


def read_main():
    p = main_path()
    if p is None:
        data = execout('cat %s/Appendo.md' % q(EXT_DAILY))
    else:
        data = execout('cat %s' % q(p))
    if not data or data[:40].lstrip().startswith(b'cat:'):
        raise Fail('读不到日常包的数据文件')
    return data


def main_stat():
    p = main_path()
    target = (EXT_DAILY + '/Appendo.md') if p is None else p
    a = sh('stat -c ' + q('%s') + ' ' + q(target)).strip()
    b = sh('stat -c ' + q('%y') + ' ' + q(target)).strip()[:19]
    h = sh('sha256sum ' + q(target)).split()[0]
    if not a.isdigit() or len(h) != 64:
        raise Fail('取不到数据文件的大小或哈希')
    return int(a), h, b


def tree(which):
    """which='ext'：shell 读外部私有目录；'int'：run-as 读内部。返回 ([(相对路径, 大小, sha256)], tar 字节)。"""
    if which == 'ext':
        data = execout('tar -cf - -C %s .' % q(EXT_DAILY))
    else:
        data = execout('run-as %s tar -cf - files shared_prefs' % DAILY)
    if not data:
        raise Fail('读不到日常包的 %s 目录' % which)
    tf = tarfile.open(fileobj=io.BytesIO(data))
    rows = []
    for m in tf.getmembers():
        if m.isfile():
            b = tf.extractfile(m).read()
            rows.append((m.name, len(b), hashlib.sha256(b).hexdigest()))
    if not rows:
        raise Fail('日常包的 %s 目录一个文件都没读到' % which)
    return rows, data


def compare(base, now):
    b = dict((r[0], (r[1], r[2])) for r in base)
    n = dict((r[0], (r[1], r[2])) for r in now)
    return {'same': len([k for k in b if n.get(k) == b[k]]), 'changed': len([k for k in b if k in n and n[k] != b[k]]),
            'gone': len([k for k in b if k not in n]), 'added': len([k for k in n if k not in b])}


def before():
    if os.path.exists(BK + '/baseline.json'):
        # 目录里已经有一份备份（上一版发布的，或上一次没走完的）：整个挪到旁边，名字带时间，绝不覆盖
        old = BK + '-prev-' + time.strftime('%Y%m%d-%H%M%S')
        os.rename(BK, old)
        print('已有的备份没有覆盖，挪到了 %s' % old)
    os.makedirs(BK, exist_ok=True)
    d = read_main()
    with open(BK + '/main.md', 'wb') as f:
        f.write(d)
    size, h, mt = main_stat()
    if size != len(d):
        raise Fail('数据文件大小与读到的字节数不一致（%d vs %d）' % (size, len(d)))
    k = len(TS.findall(d.decode('utf-8', 'replace')))
    rows_ext, raw_ext = tree('ext')
    rows_int, raw_int = tree('int')
    with open(BK + '/ext.tar', 'wb') as f:
        f.write(raw_ext)
    with open(BK + '/int.tar', 'wb') as f:
        f.write(raw_int)
    base = {'mode': '默认文件模式' if main_path() is None else '自定义目录', 'size': size, 'sha': h, 'mtime': mt,
            'entries': k, 'ext': rows_ext, 'int': rows_int}
    with open(BK + '/baseline.json', 'w', encoding='utf-8') as f:
        json.dump(base, f, ensure_ascii=False)
    ver_name, _ = app_version()
    ev('v%s 发布前基线（只读）：正式包＝%s；数据文件 %d 字节、sha256 前 16 位 %s、修改时间 %s、时间戳标题 %d 条；'
       '外部私有目录 %d 个文件（%d 字节）；内部 %d 个文件（%d 字节）。备份三件落在 %s（数据文件原文、外部目录 tar、内部目录 tar）' % (
           ver_name, base['mode'], size, h[:16], mt, k, len(rows_ext), sum(r[1] for r in rows_ext),
           len(rows_int), sum(r[1] for r in rows_int), BK))


def install():
    idle = user_idle_secs()
    f = focus()
    if DAILY in f and 0 <= idle < 60:
        raise Fail('用户正在用正式包（最近一次触摸 %.0f 秒前），不装' % idle)
    wait_user_idle(10, 300)
    local = hashlib.sha256(open(APK, 'rb').read()).hexdigest()
    r = run(['install', '-r', APK], None, 240)
    out = r.stdout.decode('utf-8', 'replace').strip()
    if r.returncode != 0 or 'Success' not in out:
        raise Fail('adb install 没有成功：rc=%s %r %r' % (r.returncode, out[:200], r.stderr.decode('utf-8', 'replace')[:200]))
    time.sleep(1.0)
    v = sh('dumpsys package %s | grep -E "versionName|versionCode|lastUpdateTime"' % DAILY)
    p = sh('pm path %s' % DAILY).replace('package:', '').strip().splitlines()[0]
    h = sh('sha256sum %s' % q(p)).split()[0]
    ver_name, ver_code = app_version()
    ok = ('versionName=%s' % ver_name in v and 'versionCode=%d' % ver_code in v and h == local)
    ev('覆盖安装正式包：adb install -r Success；%s；装机 APK 与本地 APK 的 sha256 %s（%s）' % (
        '；'.join(x.strip() for x in v.splitlines() if 'versionCode' in x[:14] or 'versionName' in x or 'lastUpdateTime' in x),
        '相同' if h == local else '不同', h[:16]))
    if not ok:
        raise Fail('装机后的版本或字节与预期（%s/%d）不符' % (ver_name, ver_code))


def ui_probe():
    """只取「已收集 N 条」这一个数与已知文案是否出现。界面树不落盘、不打印其他节点。"""
    if DAILY not in focus():
        raise Fail('前台不是正式包，不读界面树')
    for _ in range(4):
        data = execout('uiautomator dump /dev/tty')
        i = data.find(b'<?xml')
        if i >= 0 and b'</hierarchy>' in data:
            t = data[i:].decode('utf-8', 'replace')
            m = re.search(r'已收集\s*(\d+)\s*条', t)
            return (int(m.group(1)) if m else None), [k for k in KNOWN if k in t]
        time.sleep(0.7)
    raise Fail('界面树连不上（4 次）')


def smoke():
    wait_user_idle(60, 420)
    if 'mWakefulness=Awake' not in sh("dumpsys power | grep -m1 'mWakefulness='"):
        sh('input keyevent KEYCODE_WAKEUP')
        time.sleep(1.0)
    if 'isKeyguardShowing=true' in sh('dumpsys window | grep -m1 isKeyguardShowing'):
        raise Fail('锁屏开着，做不了冷启冒烟——请解锁手机')
    base = json.load(open(BK + '/baseline.json', encoding='utf-8'))
    sh('am force-stop %s' % DAILY)
    time.sleep(0.8)
    t0 = sh("date '+%m-%d %H:%M:%S.000'")
    o = sh('am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n %s' % MAIN_ACT, None, 60)
    time.sleep(2.5)
    n1, known1 = ui_probe()
    time.sleep(2.5)
    n2, known2 = ui_probe()
    logs = sh('logcat -d -T %s -v brief 2>/dev/null | grep -E "FATAL EXCEPTION|AndroidRuntime|APPENDO_TOAST"' % q(t0))
    ls = logs.splitlines()
    fatal = len([l for l in ls if 'FATAL EXCEPTION' in l or ('AndroidRuntime' in l and DAILY in l)])
    toasts = [re.sub(r'.*APPENDO_TOAST[^:]*:\s*', '', l)[:60] for l in ls if 'APPENDO_TOAST' in l]
    sh('input keyevent HOME')
    time.sleep(0.6)
    st = [x.strip() for x in o.splitlines() if x.strip().startswith(('Status:', 'LaunchState:', 'TotalTime:'))]
    ev('TC-001 正式包冷启冒烟：%s；前台＝正式包；计数两次读数 %s、%s（数据文件时间戳标题 %d 条）；已知文案出现 %s；'
       '启动以来 FATAL／AndroidRuntime 行 %d 条，toast %s；已发 HOME 回桌面' % (
           '；'.join(st), n1, n2, base['entries'], known1 + [k for k in known2 if k not in known1], fatal, toasts or '无'))
    if n1 is None or n2 is None or n1 != n2:
        raise Fail('界面上没有读到稳定的「已收集 N 条」')
    if fatal:
        raise Fail('启动以来有崩溃日志')
    if n2 != base['entries']:
        raise Fail('界面计数与数据文件的条目数不一致（%s vs %s）' % (n2, base['entries']))


def after():
    base = json.load(open(BK + '/baseline.json', encoding='utf-8'))
    size, h, mt = main_stat()
    d = read_main()
    rows_ext, _ = tree('ext')
    rows_int, _ = tree('int')
    c_ext = compare(base['ext'], rows_ext)
    c_int = compare(base['int'], rows_int)
    ver_name, _ = app_version()
    ev('v%s 发布后核对：数据文件 %d 字节（原 %d）、sha256 %s、修改时间 %s（原 %s）；外部私有目录 %d 个文件——与备份逐项比较 相同 %d／变了 %d／少了 %d／新增 %d；'
       '内部 %d 个文件——相同 %d／变了 %d／少了 %d／新增 %d' % (
           ver_name, size, base['size'], '与备份相同' if h == base['sha'] else '与备份不同（前 16 位 %s → %s）' % (base['sha'][:16], h[:16]),
           mt, base['mtime'], len(rows_ext), c_ext['same'], c_ext['changed'], c_ext['gone'], c_ext['added'],
           len(rows_int), c_int['same'], c_int['changed'], c_int['gone'], c_int['added']))
    ok = (h == base['sha'] and mt == base['mtime'] and len(d) == base['size']
          and c_ext['changed'] == 0 and c_ext['gone'] == 0 and c_ext['added'] == 0)
    if not ok:
        # 只出结构性数字，不出内容
        t0 = open(BK + '/main.md', 'rb').read()
        t1 = d
        ev('数据文件与备份不同的结构性对比：行数 %d → %d；零宽空格 %d → %d；CR %d → %d；时间戳标题 %d → %d；逐字节相同的前缀长度 %d' % (
            t0.count(b'\n'), t1.count(b'\n'), t0.count('\u200b'.encode()), t1.count('\u200b'.encode()),
            t0.count(b'\r'), t1.count(b'\r'), len(TS.findall(t0.decode('utf-8', 'replace'))), len(TS.findall(t1.decode('utf-8', 'replace'))),
            next((i for i, (a, b) in enumerate(zip(t0, t1)) if a != b), min(len(t0), len(t1)))))
    if c_ext['changed'] or c_ext['gone'] or c_ext['added']:
        raise Fail('外部私有目录的文件在升级后有变化（见上一条证据），请核对后再继续')
    check(ok, '数据文件或内部文件在升级后有变化（见上面的证据行）')


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def go(fn):
    try:
        fn()
    except Exception as ex:  # noqa
        # 异常文本里可能带着数据文件的路径（超时类异常会回显命令行），一律抹掉再记
        msg = str(ex)
        try:
            p = main_path()
            if p:
                msg = msg.replace(p, '<数据文件>')
        except Exception:
            pass
        ev('❌ 中止（%s）：%s' % (type(ex).__name__, msg[:300]))
        try:
            if DAILY in focus():
                sh('input keyevent HOME')
        except Exception:
            pass
        sys.exit(3)


if __name__ == '__main__':
    cmds = {'before': before, 'install': install, 'smoke': smoke, 'after': after}
    cmd = sys.argv[1] if len(sys.argv) == 2 else ''
    if cmd not in cmds:
        print(__doc__)   # 不带参数、参数多于一个或子命令不认识：打印用法，不抛 IndexError／KeyError
        raise SystemExit(2)
    go(cmds[cmd])

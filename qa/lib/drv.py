# -*- coding: utf-8 -*-
"""Appendo qa 包真机验收驱动（qa/lib/drv.py）。

用法（命令行）：python -I qa/lib/drv.py <cmd> [args]
    ui [regex]        dump 界面树（自动等稳定），可按正则过滤
    tap <文本或描述>   点按（精确匹配 text 或 content-desc；多义则报错不点）
    tapxy <x> <y>
    type <ascii文本>
    key <keycode>
    toast             自上次读取以来新增的 APPENDO_TOAST 行（logcat，事实源）
    md [文件路径]      读默认数据文件，落 out/ 并打印（零宽字符显示为 <ZWSP>）
    lsf               列 qa 包内部与外部文件
    shot <名字>        截图到 out/<名字>.png
    focus             当前焦点窗口
    launch / stop     拉起 / 强停 qa 包
也可 import 当库用（各步骤函数断言失败即抛 Fail，不再往下点）。

收编进仓库时（2026-12-03）去掉了全部写死的本机路径，来源依次为：
    ADB                    环境变量 ADB → ANDROID_HOME／ANDROID_SDK_ROOT → 仓库 local.properties 的 sdk.dir → PATH 上的 adb
    APPENDO_QA_OUT         证据与中间文件目录；缺省 <仓库>/qa/out（不入库，见 .gitignore）
    APPENDO_QA_ROOT_LABEL  系统文件选择器抽屉里「内部存储根」的名字（设备相关；缺省是本机验收机的）
本文件往下的逻辑与收编前逐行相同（迁移时经 AST 差分核对）。
"""
import hashlib
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

LIB_DIR = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/')
QA_DIR = os.path.dirname(LIB_DIR)        # <仓库>/qa
REPO_DIR = os.path.dirname(QA_DIR)       # <仓库>


_JAVA_U = re.compile(r'\\u([0-9a-fA-F]{4})')


def _sdk_dir(props):
    """local.properties 里的 sdk.dir；没写或读不了返回 None。
    按 Java properties 的写法还原：`\\\\` 是一个反斜杠，`\\:` 是冒号，非 ASCII 字符写成 `\\uXXXX`
    （中文用户名的机器上 Android Studio 就是这么写的）。编码不对的字节替换掉，不让它在导入期把人拦住。"""
    try:
        with open(props, encoding='utf-8', errors='replace') as f:
            for line in f:
                if line.startswith('sdk.dir='):
                    v = line.split('=', 1)[1].strip().replace('\\\\', '\\')
                    v = _JAVA_U.sub(lambda m: chr(int(m.group(1), 16)), v)
                    return v.replace('\\:', ':')
    except OSError:
        pass
    return None


def _find_adb():
    """adb 可执行文件：环境变量 ADB（原样使用）→ SDK 环境变量 → 仓库 local.properties 的 sdk.dir → PATH 上的 adb。"""
    exe = '.exe' if os.name == 'nt' else ''
    chosen = os.environ.get('ADB')
    if chosen:
        return chosen.replace('\\', '/')
    roots = [os.environ.get(v) for v in ('ANDROID_HOME', 'ANDROID_SDK_ROOT')]
    roots.append(_sdk_dir(os.path.join(REPO_DIR, 'local.properties')))
    for root in roots:
        if root:
            candidate = os.path.join(root, 'platform-tools', 'adb' + exe)
            if os.path.isfile(candidate):
                return candidate.replace('\\', '/')
    return 'adb'


ADB = _find_adb()
PKG = 'com.yiyue31.android.appendo.qa'
DAILY = 'com.yiyue31.android.appendo'   # 日常包＝用户的真实数据：只许只读核对，不打印文件名／路径／内容
NS = 'com.yiyue31.android.appendo'
EXT = '/storage/emulated/0/Android/data/' + PKG + '/files'
EXT_DAILY = '/storage/emulated/0/Android/data/' + DAILY + '/files'
OUT = os.path.abspath(os.environ.get('APPENDO_QA_OUT') or os.path.join(QA_DIR, 'out')).replace('\\', '/')   # 相对路径也转成绝对的：在哪个目录下运行都指向同一处
SAF_DIR = os.path.join(OUT, 'saf').replace('\\', '/')   # SAF 段的本地测试数据文件（big.md 等），由脚本自己生成
STATE = os.path.join(OUT, '.state').replace('\\', '/')
APK_QA = os.path.join(REPO_DIR, 'Appendo', 'build', 'outputs', 'apk', 'qa', 'Appendo-qa.apk').replace('\\', '/')
APK_DEBUG = os.path.join(REPO_DIR, 'Appendo', 'build', 'outputs', 'apk', 'debug', 'Appendo-debug.apk').replace('\\', '/')
SRC_MAIN = os.path.join(REPO_DIR, 'Appendo', 'src', 'main', 'java', 'com', 'yiyue31', 'android', 'appendo', '').replace('\\', '/')
STORAGE_ROOT_LABEL = os.environ.get('APPENDO_QA_ROOT_LABEL', "L's GT NEO 3")   # 设备相关：选择器抽屉里内部存储根的名字
REMOTE_UI = '/sdcard/appendo-qa-ui.xml'
ZWSP = '\u200b'
os.makedirs(SAF_DIR, exist_ok=True)  # OUT 随之建出


class Fail(Exception):
    pass


# ---------------- 底层 ----------------

def run(args, inp=None, timeout=40):
    return subprocess.run([ADB] + args, input=inp, capture_output=True, timeout=timeout)


def sh(cmd, inp=None, timeout=40):
    r = run(['shell', cmd], inp, timeout)
    return r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n').strip()


def sh_full(cmd, inp=None, timeout=40):
    r = run(['shell', cmd], inp, timeout)
    return (r.returncode, r.stdout.decode('utf-8', 'replace').replace('\r\n', '\n').strip(),
            r.stderr.decode('utf-8', 'replace').strip())


def execout(cmd, timeout=90):
    return run(['exec-out', cmd], None, timeout).stdout


def q(s):
    """给远端 shell 用的单引号包裹。"""
    return "'" + s.replace('\\', '\\\\').replace("'", "'\\''") + "'"


def sha(data):
    return hashlib.sha256(data).hexdigest()[:16]


# ---------------- 界面树 ----------------

def boxof(b):
    m = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', b or '')
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))) if m else (0, 0, 0, 0)


def center(box):
    return ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2)


def _node(text, desc, cls, box, click, checked, checkable, enabled, sel):
    return dict(text=text or '', desc=desc or '', cls=(cls or '').rsplit('.', 1)[-1], box=box,
                click=click, checked=checked, checkable=checkable, enabled=enabled, sel=sel)


def parse(data):
    try:
        root = ET.fromstring(data)
        return [_node(n.get('text'), n.get('content-desc'), n.get('class'), boxof(n.get('bounds')),
                      n.get('clickable') == 'true', n.get('checked') == 'true', n.get('checkable') == 'true',
                      n.get('enabled') != 'false', n.get('selected') == 'true') for n in root.iter('node')]
    except ET.ParseError:
        out = []
        for m in re.finditer(r'<node ([^>]*)>', data):
            a = m.group(1)

            def g(k):
                mm = re.search(k + r'="([^"]*)"', a)
                return mm.group(1) if mm else ''
            out.append(_node(g('text'), g('content-desc'), g('class'), boxof(g('bounds')),
                            g('clickable') == 'true', g('checked') == 'true', g('checkable') == 'true',
                            g('enabled') != 'false', g('selected') == 'true'))
        return out


def dump(tries=4):
    # 前台不是 qa 包（也不是明确放行的系统界面）时不读界面树——通知栏／控制中心、别的应用上面
    # 都是用户自己的内容（2026-12-02：用户当场打开微信，一次快照差点读到聊天页）
    fg_ok()
    for _ in range(tries):
        sh('uiautomator dump ' + REMOTE_UI)
        data = execout('cat ' + REMOTE_UI)
        if b'<hierarchy' in data[:400]:
            return data.decode('utf-8', 'replace')
        time.sleep(0.7)
    raise Fail('uiautomator dump 失败')


def snap(settle=True):
    """dump 到连续两次一致（避开入场动画中间帧）。"""
    prev = None
    ns = []
    for _ in range(6 if settle else 1):
        ns = parse(dump())
        sig = tuple((n['text'], n['desc'], n['box'], n['checked']) for n in ns)
        if sig == prev:
            return ns
        prev = sig
        time.sleep(0.35)
    return ns


def show(ns, flt=None):
    rows = []
    for n in ns:
        if not (n['text'] or n['desc'] or n['click'] or n['checkable']):
            continue
        cx, cy = center(n['box'])
        s = '(%4d,%4d) %-30s %-10s %-14s%s%s%s' % (
            cx, cy, n['text'].replace('\n', '⏎')[:30], n['desc'][:10], n['cls'],
            ' *' if n['click'] else '',
            (' [X]' if n['checked'] else ' [ ]') if n['checkable'] else '',
            '' if n['enabled'] else ' DISABLED')
        rows.append(s)
    for s in rows:
        if flt and not re.search(flt, s, re.I):
            continue
        print(s)
    return rows


def find(ns, label, how='exact'):
    res = []
    for n in ns:
        for attr in ('text', 'desc'):
            v = n[attr]
            if ((how == 'exact' and v == label) or (how == 'contains' and label in v)
                    or (how == 'regex' and re.search(label, v))):
                res.append(n)
                break
    return res


ALLOWED_FG = (PKG, '弹出式窗口', 'com.android.documentsui', 'com.android.intentresolver', 'backupconfirm',
              'com.android.permissioncontroller', 'com.android.settings', 'com.android.calendar')


def fg_ok(allowed=()):
    """点按前的护栏：前台必须是 qa 包或明确放行的系统界面，否则不点。"""
    f = focus()
    if any(p in f for p in ALLOWED_FG) or any(p in f for p in allowed):
        # 弹出式窗口（应用自己的下拉菜单／浮窗）不是 qa 包窗口时必须叠在 qa 包上才放行
        if '弹出式窗口' in f and PKG not in sh('dumpsys window | grep -m1 mFocusedApp'):
            raise Fail('弹出式窗口下面不是 qa 包，不点：%s' % f)
        return f
    raise Fail('前台不是 qa 包也不是放行的系统界面，不点：%s' % f)


def user_idle_secs():
    """距最近一次用户活动（真实触摸；我注入的事件也算）过了多少秒。读不到返回 -1。"""
    o = sh("dumpsys power | grep -m1 'lastUserActivityTime='")
    m = re.search(r'\((\d+) ms ago\)', o)
    return int(m.group(1)) / 1000.0 if m else -1.0


def wait_user_idle(min_idle=10.0, max_wait=600.0):
    """用户刚碰过手机就先等（真实触摸与我的注入事件分不开，所以以「安静了 min_idle 秒」为准）。"""
    end = time.time() + max_wait
    while True:
        idle = user_idle_secs()
        if idle < 0 or idle >= min_idle:
            return idle
        if time.time() > end:
            raise Fail('手机一直有人在操作（最近一次触摸 %.1f 秒前），不抢前台' % idle)
        time.sleep(3.0)


def close_shade():
    """控制中心／通知栏开着时用它的关闭钮收起（返回键在这台机器上收不了）。"""
    f = focus()
    if 'NotificationShade' in f:
        sh('input tap 540 2276')
        time.sleep(1.0)
        f = focus()
    return f


def tap(label=None, xy=None, how='exact', index=None, settle_after=True, wait=0.7):
    """点按并返回点后的界面快照。目标找不到或多义就抛 Fail——不盲点。"""
    fg_ok()
    if xy is None:
        ns = snap()
        c = find(ns, label, how)
        if not c:
            raise Fail('找不到点按目标 %r' % label)
        if len(c) > 1 and index is None:
            raise Fail('点按目标多义（%d 个）：%r' % (len(c), label))
        xy = center(c[0 if index is None else index]['box'])
    sh('input tap %d %d' % xy)
    time.sleep(wait)
    return snap() if settle_after else None


def tap_in(ns, label, how='exact', index=None, wait=0.7):
    """在给定快照里找目标再点（适合同一屏上的连续操作，点前不重新 dump——调用方保证界面未变）。"""
    c = find(ns, label, how)
    if not c:
        raise Fail('快照里找不到 %r' % label)
    if len(c) > 1 and index is None:
        raise Fail('目标多义（%d 个）：%r' % (len(c), label))
    xy = center(c[0 if index is None else index]['box'])
    sh('input tap %d %d' % xy)
    time.sleep(wait)
    return snap()


def type_text(s):
    if any(ord(ch) > 127 for ch in s) or '"' in s:
        raise Fail('input text 只支持 ASCII 且不含双引号')
    fg_ok()  # 前台不是 qa 包就不往里打字（用户可能正在别的应用里）
    sh('input text ' + q(s.replace(' ', '%s')))


def key(k, wait=0.7):
    fg_ok()  # 返回／粘贴等按键只许落在 qa 包上
    sh('input keyevent %d' % k)
    time.sleep(wait)


def swipe(x1, y1, x2, y2, ms=300, wait=0.9):
    fg_ok()
    sh('input swipe %d %d %d %d %d' % (x1, y1, x2, y2, ms))
    time.sleep(wait)


def drag(x1, y1, x2, y2, steps=12, wait=0.9):
    """motionevent 逐点拖动（input swipe 失灵时的横向滑动配方）。"""
    fg_ok()
    sh('input motionevent DOWN %d %d' % (x1, y1))
    for i in range(1, steps + 1):
        x = x1 + (x2 - x1) * i // steps
        y = y1 + (y2 - y1) * i // steps
        sh('input motionevent MOVE %d %d' % (x, y))
    sh('input motionevent UP %d %d' % (x2, y2))
    time.sleep(wait)


def shot(name):
    p = OUT + '/' + name + '.png'
    with open(p, 'wb') as f:
        f.write(execout('screencap -p'))
    return p


# ---------------- toast（logcat 事实源） ----------------

def _load():
    st = {}
    try:
        with open(STATE, 'r', encoding='utf-8') as f:
            for line in f:
                k, _, v = line.rstrip('\n').partition('=')
                st[k] = int(v)
    except OSError:
        pass
    return st


def _save(st):
    with open(STATE, 'w', encoding='utf-8') as f:
        for k, v in st.items():
            f.write('%s=%d\n' % (k, v))


def dev_now():
    return int(sh('date +%s%N')) / 1e9


def toast_items():
    """[(设备时间戳秒, 正文字面)]——logcat -v epoch；主缓冲区只有 256K、这台机器日志很密，按时间筛不按行数。"""
    o = sh('logcat -d -v epoch -s APPENDO_TOAST:I')
    res = []
    for l in o.splitlines():
        m = re.match(r'\s*(\d+\.\d+)\s+\d+\s+\d+\s+[A-Z]\s+APPENDO_TOAST:\s?(.*)$', l)
        if m:
            res.append((float(m.group(1)), m.group(2).strip()))
    return res


def toasts(reset=True):
    """自上次 reset（设备时间）以来的 toast 正文字面列表。"""
    st = _load()
    t0 = st.get('toast_t0', 0) / 1e9
    res = [m for (t, m) in toast_items() if t >= t0]
    if reset:
        st['toast_t0'] = int(dev_now() * 1e9)
        _save(st)
    return res


def wait_toast(pattern, timeout=4.0):
    """等一条匹配的 toast（自上次 toasts(reset=True) 之后），返回正文字面；超时抛 Fail。"""
    end = time.time() + timeout
    while True:
        got = toasts(reset=False)
        for m in got:
            if re.search(pattern, m):
                toasts(reset=True)
                return m
        if time.time() > end:
            toasts(reset=True)
            raise Fail('没等到 toast %r；期间出现的：%r' % (pattern, got))
        time.sleep(0.3)


def no_toast(pattern, settle=2.0):
    """确认一段时间内没有匹配的 toast（顺带把时间点推进）。"""
    time.sleep(settle)
    got = toasts(reset=True)
    hit = [m for m in got if re.search(pattern, m)]
    if hit:
        raise Fail('不应出现的 toast 出现了：%r' % hit)
    return got


# ---------------- 文件 ----------------

def runas(cmd, inp=None, timeout=40):
    return sh('run-as %s %s' % (PKG, cmd), inp, timeout)


def rd(path, pkg=PKG):
    return execout('run-as %s cat %s' % (pkg, path))


def put(path, data):
    if isinstance(data, str):
        data = data.encode('utf-8')
    rc, o, e = sh_full("run-as %s sh -c 'cat > %s'" % (PKG, path), inp=data)
    if rc != 0:
        raise Fail('写入 %s 失败：rc=%s %s %s' % (path, rc, o, e))
    back = rd(path)
    if back != data:
        raise Fail('回读与写入不一致：%s' % path)


HEADER = '# Appendo\n'


def entry(ts, content):
    return '\n---\n\n## %s\n\n%s\n\n---\n' % (ts, content)


def vis(text):
    return text.replace(ZWSP, '<ZWSP>')


def read_md(path=EXT + '/Appendo.md', tag='md'):
    data = rd(path)
    if not data and b'No such file' in data:
        raise Fail('读不到 %s' % path)
    st = _load()
    st['md_n'] = st.get('md_n', 0) + 1
    _save(st)
    p = '%s/%s-%02d.md' % (OUT, tag, st['md_n'])
    with open(p, 'wb') as f:
        f.write(data)
    return data


def print_md(data):
    t = data.decode('utf-8', 'replace')
    print('bytes=%d sha=%s zwsp=%d crlf=%d' % (len(data), sha(data), t.count(ZWSP), t.count('\r')))
    print(vis(t))


def tree_hash(pkg, ext):
    """包内全部文件（内部 files/shared_prefs/cache ＋ 外部 files）的 相对路径 大小 sha256 列表。只读。"""
    rows = []
    for base in ('files', 'shared_prefs', 'cache'):
        lst = sh("run-as %s sh -c 'cd %s 2>/dev/null && find . -type f'" % (pkg, base))
        for f in sorted(x for x in lst.splitlines() if x.strip()):
            f = f.strip()
            data = execout('run-as %s cat %s/%s' % (pkg, base, f[2:]))
            rows.append(('%s/%s' % (base, f[2:]), len(data), sha(data)))
    lst = sh("run-as %s sh -c 'cd %s 2>/dev/null && find . -type f'" % (pkg, ext))
    for f in sorted(x for x in lst.splitlines() if x.strip()):
        f = f.strip()
        data = execout('run-as %s cat %s/%s' % (pkg, ext, f[2:]))
        rows.append(('ext/%s' % f[2:], len(data), sha(data)))
    return rows


def lsf():
    print(sh("run-as %s ls -la files files/topics shared_prefs" % PKG))
    print(sh("run-as %s ls -la %s %s/topics" % (PKG, EXT, EXT)))


def focus():
    return sh('dumpsys window | grep -m1 mCurrentFocus')


def launch(wait=2.2):
    # 不用 monkey（计数为 1 时仍会注入一个随机事件，可能点掉首启对话框——2026-11-27 实测）
    o = sh('am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n %s/%s.MainActivity' % (PKG, NS), timeout=60)
    time.sleep(wait)
    return snap(), o


def stop(wait=0.8):
    sh('am force-stop %s' % PKG)
    time.sleep(wait)


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def has(ns, label, how='exact'):
    return bool(find(ns, label, how))


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 0
    c = argv[1]
    a = argv[2:]
    if c == 'ui':
        show(snap(), a[0] if a else None)
    elif c == 'tap':
        ns = tap(a[0], index=int(a[1]) if len(a) > 1 else None)
        show(ns)
    elif c == 'tapxy':
        show(tap(xy=(int(a[0]), int(a[1]))))
    elif c == 'type':
        type_text(a[0])
        time.sleep(0.5)
        show(snap())
    elif c == 'key':
        key(int(a[0]))
        show(snap())
    elif c == 'toast':
        for m in toasts():
            print(m)
    elif c == 'md':
        print_md(read_md())
    elif c == 'lsf':
        lsf()
    elif c == 'shot':
        print(shot(a[0]))
    elif c == 'focus':
        print(focus())
    elif c == 'launch':
        show(launch()[0])
    elif c == 'stop':
        stop()
    elif c == 'swipe':
        swipe(*[int(x) for x in a[:4]], ms=int(a[4]) if len(a) > 4 else 300)
        show(snap())
    else:
        print(__doc__)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv))
    except Fail as ex:
        print('FAIL: %s' % ex)
        sys.exit(3)

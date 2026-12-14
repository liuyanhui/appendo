# -*- coding: utf-8 -*-
"""qa/lib 自检：不连设备，只测驾驭库与用例工具里不碰 adb 的部分——界面树解析与定位、远端引号包裹、
条目块比对、.ab 解码、toast 时间筛、adb 查找、用例目录解析与级别判定。

改过 qa/lib 或 qa/tools 之后先跑这个，再上真机。它证明不了真机行为——那要靠 qa 包实跑。
用法：python -I qa/lib/selftest.py        全部通过退出码 0，否则 1
"""
import contextlib
import hashlib
import io
import os
import re
import shutil
import sys
import tarfile
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
sys.path.insert(0, HERE)

import abk  # noqa: E402
import drv  # noqa: E402
import ev  # noqa: E402
import pk  # noqa: E402
import tc_index  # noqa: E402

FAILS = []


def check(name, fn):
    try:
        fn()
    except Exception as ex:  # noqa
        FAILS.append(name)
        print('✗ %s — %s: %s' % (name, type(ex).__name__, ex))
    else:
        print('✓ %s' % name)


def raises(exc, fn):
    try:
        fn()
    except exc:
        return
    raise AssertionError('应当抛 %s' % exc.__name__)


def patched(module, name, fake, fn):
    old = getattr(module, name)
    setattr(module, name, fake)
    try:
        return fn()
    finally:
        setattr(module, name, old)


def norm(p):
    return os.path.normcase(os.path.abspath(p).replace('\\', '/')).replace('\\', '/')


def node(text='', cls='TextView', y=0, **kw):
    d = dict(text=text, desc='', cls=cls, box=(0, y, 500, y + 80), click=False, checked=False, checkable=False,
             enabled=True, sel=False)
    d.update(kw)
    return d


# ---------------------------------------------------------------- 驾驭库 drv

XML = ('<?xml version="1.0" encoding="UTF-8"?>\n<hierarchy rotation="0">\n'
       '  <node index="0" text="" content-desc="" class="android.widget.FrameLayout" package="x" clickable="false"'
       ' checked="false" checkable="false" enabled="true" selected="false" bounds="[0,0][1080,2400]">\n'
       '    <node index="1" text="手动输入" content-desc="" class="android.widget.Button" package="x" clickable="true"'
       ' checked="false" checkable="false" enabled="true" selected="false" bounds="[40,100][500,260]" />\n'
       '    <node index="2" text="" content-desc="菜单" class="android.widget.ImageButton" package="x" clickable="true"'
       ' checked="true" checkable="true" enabled="false" selected="true" bounds="[900,40][1040,180]" />\n'
       '  </node>\n</hierarchy>\n')


def t_paths():
    assert drv.PKG == 'com.yiyue31.android.appendo.qa'
    assert drv.DAILY == 'com.yiyue31.android.appendo'
    assert drv.QA_DIR.endswith('/qa')
    assert drv.SAF_DIR == drv.OUT + '/saf' and os.path.isdir(drv.SAF_DIR)
    if 'APPENDO_QA_OUT' not in os.environ:
        assert norm(drv.OUT) == norm(os.path.join(drv.QA_DIR, 'out')), drv.OUT
    assert drv.APK_QA.endswith('/Appendo/build/outputs/apk/qa/Appendo-qa.apk')
    assert drv.APK_DEBUG.endswith('/Appendo/build/outputs/apk/debug/Appendo-debug.apk')
    assert drv.SRC_MAIN.endswith('/com/yiyue31/android/appendo/')
    assert os.path.isdir(os.path.join(drv.REPO_DIR, 'Appendo', 'src', 'main'))
    assert drv.STATE == drv.OUT + '/.state' and '\\\\' not in drv.OUT


def t_find_adb():
    keys = ('ADB', 'ANDROID_HOME', 'ANDROID_SDK_ROOT')
    saved = dict((k, os.environ.get(k)) for k in keys)
    saved_repo, tmp = drv.REPO_DIR, tempfile.mkdtemp()
    exe = '.exe' if os.name == 'nt' else ''
    try:
        os.environ['ADB'] = os.path.join(tmp, 'custom-adb' + exe)
        assert drv._find_adb() == os.path.join(tmp, 'custom-adb' + exe).replace('\\', '/')
        for k in keys:
            os.environ.pop(k, None)
        sdk = os.path.join(tmp, 'sdk')
        os.makedirs(os.path.join(sdk, 'platform-tools'))
        open(os.path.join(sdk, 'platform-tools', 'adb' + exe), 'w').close()
        os.environ['ANDROID_HOME'] = sdk
        # 仓库里有 local.properties 也轮不到它：SDK 环境变量在前
        assert norm(drv._find_adb()) == norm(os.path.join(sdk, 'platform-tools', 'adb' + exe))
        for k in keys:
            os.environ.pop(k, None)
        drv.REPO_DIR = tmp
        assert drv._find_adb() == 'adb'          # 什么线索都没有：交给 PATH
        with open(os.path.join(tmp, 'local.properties'), 'w', encoding='utf-8') as f:
            f.write('sdk.dir=' + sdk.replace('\\', '\\\\').replace(':', '\\:') + '\n')
        assert norm(drv._find_adb()) == norm(os.path.join(sdk, 'platform-tools', 'adb' + exe))
        # 中文用户名的机器：Android Studio 把非 ASCII 字符写成 \uXXXX；文件里有坏字节也不该在导入期崩
        sdk_cn = os.path.join(tmp, 'sdk' + chr(0x4E2D) + chr(0x6587))
        os.makedirs(os.path.join(sdk_cn, 'platform-tools'))
        open(os.path.join(sdk_cn, 'platform-tools', 'adb' + exe), 'w').close()
        esc = ''.join(c if ord(c) < 128 else '\\u%04X' % ord(c) for c in sdk_cn.replace('\\', '\\\\').replace(':', '\\:'))
        with open(os.path.join(tmp, 'local.properties'), 'wb') as f:
            f.write(('# 这一行有非 UTF-8 字节：' + chr(0x6CE8) + '\n').encode('utf-8') + b'\xff\xfe\xfd\n')
            f.write(('sdk.dir=' + esc + '\n').encode('ascii'))
        assert norm(drv._find_adb()) == norm(os.path.join(sdk_cn, 'platform-tools', 'adb' + exe)), drv._find_adb()
        with open(os.path.join(tmp, 'local.properties'), 'w', encoding='utf-8') as f:
            f.write('sdk.dir=C\\:\\\\nowhere\\\\\n')
        assert drv._sdk_dir(os.path.join(tmp, 'local.properties')) == 'C:\\nowhere\\'
    finally:
        drv.REPO_DIR = saved_repo
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, ignore_errors=True)


def t_box():
    assert drv.boxof('[10,20][110,220]') == (10, 20, 110, 220)
    assert drv.boxof('') == (0, 0, 0, 0) and drv.boxof(None) == (0, 0, 0, 0) and drv.boxof('垃圾') == (0, 0, 0, 0)
    assert drv.center((0, 0, 100, 50)) == (50, 25)


def t_parse():
    ns = drv.parse(XML)
    assert [n['cls'] for n in ns] == ['FrameLayout', 'Button', 'ImageButton']
    b = ns[1]
    assert b['text'] == '手动输入' and b['box'] == (40, 100, 500, 260) and b['click'] and b['enabled']
    c = ns[2]
    assert c['desc'] == '菜单' and c['checked'] and c['checkable'] and not c['enabled'] and c['sel']
    # XML 不完整时的退路：逐个 <node …> 正则
    bad = ('<hierarchy>\n  <node text="甲" content-desc="" class="android.widget.TextView" clickable="true"'
           ' checked="false" checkable="false" enabled="true" selected="false" bounds="[1,2][3,4]" />\n')
    f = drv.parse(bad)
    assert len(f) == 1 and f[0]['text'] == '甲' and f[0]['box'] == (1, 2, 3, 4) and f[0]['click']


def t_find():
    ns = drv.parse(XML)
    assert [n['text'] for n in drv.find(ns, '手动输入')] == ['手动输入']
    assert [n['desc'] for n in drv.find(ns, '菜单')] == ['菜单']
    assert len(drv.find(ns, '输', 'contains')) == 1
    assert len(drv.find(ns, r'^菜', 'regex')) == 1
    assert drv.find(ns, '不存在') == []
    assert drv.has(ns, '手动输入') and not drv.has(ns, '返回')
    raises(drv.Fail, lambda: drv.check(False, '应当失败'))
    assert drv.check(True, 'x') is None


def t_literals():
    assert drv.q("it's") == "'it'\\''s'"
    assert drv.q('a b') == "'a b'"
    assert drv.sha(b'abc') == hashlib.sha256(b'abc').hexdigest()[:16]
    zw = chr(0x200B)
    assert drv.vis('a' + zw + 'b') == 'a<ZWSP>b'
    assert drv.entry('2026-01-01 00:00:00.000', 'x') == '\n---\n\n## 2026-01-01 00:00:00.000\n\nx\n\n---\n'
    assert drv.HEADER == '# Appendo\n'


LOGCAT = ('0.100  1111  2222 I APPENDO_TOAST: 已追加\n'       # 时间戳与下面的假时钟同一刻度（单位：秒）
          '1.200  1111  2222 I APPENDO_TOAST: Appendo已收到\n'
          '2.300  1111  2222 D OtherTag: 噪声\n')


def t_toast():
    got = patched(drv, 'sh', lambda cmd, inp=None, timeout=40: LOGCAT, drv.toast_items)
    assert got == [(0.1, '已追加'), (1.2, 'Appendo已收到')], got

    state = os.path.join(tempfile.mkdtemp(), '.state')
    saved = drv.STATE, drv.sh

    log = {'text': LOGCAT}
    clock = {'sec': 3}                     # 假的设备时钟：每读一次走 1 秒（真机上「现在」一直在往前走）

    def fake(cmd, inp=None, timeout=40):
        if cmd.startswith('logcat'):
            return log['text']
        if cmd == 'date +%s%N':
            clock['sec'] += 1
            return str(clock['sec'] * 10 ** 9)
        raise AssertionError('不该执行的命令：%r' % cmd)

    def flow():
        drv.STATE, drv.sh = state, fake
        assert list(drv.toasts(reset=True)) == ['已追加', 'Appendo已收到']              # 首次：时间点从 0 起
        assert drv.toasts(reset=False) == []                                        # 时间点已推到现在
        raises(drv.Fail, lambda: drv.wait_toast('已追加', timeout=0.6))              # 之后没有新 toast → 超时
        log['text'] += '5.400  1111  2222 I APPENDO_TOAST: 已追加\n'
        assert drv.wait_toast('已追加', timeout=2) == '已追加'                        # 新 toast 出现：返回正文字面
        assert drv.toasts(reset=False) == []                                        # wait_toast 命中后时间点已推过去
        log['text'] += '6.500  1111  2222 I APPENDO_TOAST: 又一条\n'
        raises(drv.Fail, lambda: drv.no_toast('又一条', settle=0.05))                # 不该出现的 toast 出现了
        assert drv.no_toast('又一条', settle=0.05) == []                             # 上一步已把时间点推过去：不再出现
    try:
        flow()
    finally:
        drv.STATE, drv.sh = saved


# ---------------------------------------------------------------- 护栏与证据 ev

def t_ev_entries():
    head = drv.HEADER
    a = drv.entry('2026-01-01 09:00:00.000', '甲')
    b = drv.entry('2026-01-01 10:00:00', '乙')            # 秒级旧条目
    data = (head + a + b).encode('utf-8')
    h, es = ev.entries_of(data)
    assert h == head and [(t, c) for t, c, _ in es] == [('2026-01-01 09:00:00.000', '甲'), ('2026-01-01 10:00:00', '乙')]
    assert es[0][2] == a.encode('utf-8') and es[1][2] == b.encode('utf-8')
    edited = '\n---\n\n## 2026-01-01 10:00:00\n\n乙'    # 被编辑过的末条：尾部没有分隔线
    h2, es2 = ev.entries_of((head + a + edited).encode('utf-8'))
    assert es2[1][1] == '乙' and es2[1][2] == edited.encode('utf-8')
    same, changed = ev.diff_entries(es, es2)
    assert same == [('2026-01-01 09:00:00.000', '甲')] and changed == [('变化', ('2026-01-01 10:00:00', '乙'))]
    assert ev.diff_entries(es2, es) == ([('2026-01-01 09:00:00.000', '甲')], [('变化', ('2026-01-01 10:00:00', '乙'))])
    text, _ = ev.dump_entries('t', data)
    assert text.splitlines()[0] == 't：%d 字节 sha=%s；文件头 %r；2 条' % (len(data), drv.sha(data), head)
    raises(drv.Fail, lambda: ev.entries_of((head + '\n---\n\n## 时间戳\n没有空行\n').encode('utf-8')))


def t_ev_ui():
    ns = [node('Appendo', y=10), node('已收集 2 条', y=20), node('2026-01-01 10:00:00', y=30), node('乙', y=40),
          node('2026-01-01 09:00:00', y=50), node('甲', y=60), node('按钮', 'Button', 70)]
    assert ev.entries_ui(ns) == [('2026-01-01 10:00:00', '乙'), ('2026-01-01 09:00:00', '甲')]
    assert ev.count_text(ns) == 2 and ev.count_text([node('x')]) is None
    assert ev.guard_ui(ns, '已收集 2 条', '~收集') is True
    raises(drv.Fail, lambda: ev.guard_ui(ns, '返回'))
    assert ev.guard_one(ns, 'Appendo')['text'] == 'Appendo'
    raises(drv.Fail, lambda: ev.guard_one(ns, '收集'))       # 多义
    edit = [node('草稿', 'EditText'), node('第二框', 'EditText')]
    assert ev.field_text(edit, 0) == '草稿' and ev.field_text(edit, 1) == '第二框'
    raises(drv.Fail, lambda: ev.field(edit, 2))


def t_ev_log():
    tmp = tempfile.mkdtemp()
    try:
        def go():
            ev.LOG = os.path.join(tmp, 'evidence-log.md')
            with contextlib.redirect_stdout(io.StringIO()):     # ev() 同时打印，自检里不要这一行
                ev.ev('自检一条')
            with open(ev.LOG, encoding='utf-8') as f:
                line = f.read()
            assert re.match(r'^- \[\d{2}:\d{2}:\d{2}\] 自检一条\n$', line), repr(line)
            assert ev.run(lambda: None) is None                # 成功路径：原样返回
        patched(ev, 'LOG', None, go)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


UIMODE_DUMP = ('mStartDreamImmediatelyOnDock=true  mNightMode=3 (custom_schedule)  mOverrideOn/Off=false/false\n'
               ' waitScreenOff=false mComputedNightMode=false customStart=22:00 customEnd06:20 mCarModeEnableFlags=0\n'
               '  mCurUiMode=0x11 mUiModeLocked=false mSetUiMode=0x11')      # 2026-12-09 RMX3560 的 dumpsys uimode（节选）


def t_ev_night():
    d = UIMODE_DUMP
    assert ev.night_dump_dark(d) is False and ev.night_dump_dark('  mCurUiMode=0x21 ') is True and ev.night_dump_dark('') is False
    assert ev.night_schedule_wants_dark(d, '14:30:00') is False              # 白天
    assert ev.night_schedule_wants_dark(d, '22:00:00') is True               # 跨午夜区间：左端含
    assert ev.night_schedule_wants_dark(d, '23:59:59') is True and ev.night_schedule_wants_dark(d, '03:00:00') is True
    assert ev.night_schedule_wants_dark(d, '06:20:00') is False              # 右端不含
    assert ev.night_schedule_wants_dark('mNightMode=1', '23:00:00') is None  # 没有日程（按日落日出等）
    day = d.replace('customStart=22:00 customEnd06:20', 'customStart=08:00 customEnd=18:00')   # 不跨午夜、带等号的写法
    assert ev.night_schedule_wants_dark(day, '12:00:00') is True and ev.night_schedule_wants_dark(day, '20:00:00') is False

    def scenario(mode, dark, answer=True):
        """跑一遍 restore_night，返回 (发过的命令, 证据行)。系统按这台 ROM 的真实脾气模拟：显式 yes／no 立刻生效，
        切回 custom_schedule 不重算（停在原深浅）。"""
        st, calls, lines = {'mode': mode, 'dark': dark}, [], []

        def fake_sh(cmd, *a, **k):
            calls.append(cmd)
            if not answer:
                return ''
            if cmd.startswith('cmd uimode night '):
                m = cmd.rsplit(' ', 1)[1]
                st['dark'] = (m == 'yes') if m in ('yes', 'no') else st['dark']
                st['mode'] = m
                return ''
            if cmd == 'dumpsys uimode':
                return UIMODE_DUMP.replace('mCurUiMode=0x11', 'mCurUiMode=0x21' if st['dark'] else 'mCurUiMode=0x11')
            if cmd == 'cmd uimode night':
                return 'Night mode: ' + st['mode']
            if cmd == 'date +%H:%M:%S':
                return '14:30:00'                                              # 日程此刻＝浅色
            return ''

        # ev() 在 ev 模块里按全局名解析——先把证据行收集器换上再跑；sleep 不真等
        def run_it():
            patched(ev.time, 'sleep', lambda s: None, lambda: ev.restore_night())
        patched(ev, 'sh', fake_sh, lambda: patched(ev, 'ev', lines.append, run_it))
        sets = [c for c in calls if c.startswith('cmd uimode night ') and c != 'cmd uimode night']
        return sets, lines, st['dark']

    sets, lines, _ = scenario('custom_schedule', False)                       # 已是日程此刻的浅色：什么都不动
    assert sets == [] and lines == [], (sets, lines)
    sets, lines, dark = scenario('yes', True)                                 # 停在深色：先显式设浅色再切回日程，并核位
    assert sets == ['cmd uimode night no', 'cmd uimode night custom_schedule'] and dark is False, (sets, dark)
    assert len(lines) == 1 and 'yes → custom_schedule' in lines[0] and '系统深浅＝浅色' in lines[0], lines
    sets, lines, _ = scenario('yes', True, answer=False)                      # 设备没应答：不动、记一行
    assert sets == [] and len(lines) == 1 and '读不到' in lines[0], (sets, lines)
    old = ev.night_schedule_wants_dark
    try:
        ev.night_schedule_wants_dark = lambda dump, hms: None                 # 读不到日程：只切设置
        sets, lines, _ = scenario('yes', True)
    finally:
        ev.night_schedule_wants_dark = old
    assert sets == ['cmd uimode night custom_schedule'] and '读不到日程' in lines[0], (sets, lines)


# ---------------------------------------------------------------- 系统选择器与配置 pk

def t_pk():
    assert pk.in_dir([node('appendo-qa', y=100), node('显示根目录', 'ImageButton', 100)])
    assert not pk.in_dir([node('appendo-qa', y=500)])           # 列表里的同名条目不算
    assert not pk.in_dir([node('appendo-qa', y=100)])           # 没有「显示根目录」钮
    items = [node('qa.md', y=700), node('appendo-qa', y=100)]
    assert pk.list_item(items, 'qa.md')['text'] == 'qa.md'
    assert pk.list_item(items, 'empty.md') is None
    assert pk.list_item([node('qa.md', y=700), node('qa.md', y=900)], 'qa.md') is None   # 不唯一
    assert pk.cfg.__name__ == 'cfg'                              # 导入齐全（cfg／sp／recovery_files／runas 都在）
    saf = '<map><boolean name="use_saf" value="true" /><string name="file_uri">content://x/qa.md</string></map>'
    plain = '<map><string name="file_uri">content://x/qa.md</string></map>'
    assert patched(pk, 'sp', lambda: saf, pk.cfg) == (True, 'content://x/qa.md')
    assert patched(pk, 'sp', lambda: plain, pk.cfg) == (False, 'content://x/qa.md')
    ls = 'appendo_saf_1_bak\nappendo_saf_1_pending\nother.txt\n'
    assert patched(pk, 'runas', lambda cmd: ls, pk.recovery_files) == ['appendo_saf_1_bak', 'appendo_saf_1_pending']


# ---------------------------------------------------------------- adb backup 解码 abk

def tar_bytes():
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode='w') as tf:
        for name, data in (('apps/pkg/ef/Appendo.md', b'# Appendo\n'), ('apps/pkg/ef/topics/a.md', b'A'),
                           ('apps/pkg/f/x', b'X'), ('apps/pkg/sp/appendo.xml', b'<map/>')):
            ti = tarfile.TarInfo(name)
            ti.size = len(data)
            tf.addfile(ti, io.BytesIO(data))
    return bio.getvalue()


def t_abk():
    tmp = tempfile.mkdtemp()
    try:
        body = tar_bytes()
        p = os.path.join(tmp, 'plain.ab')
        with open(p, 'wb') as f:
            f.write(b'ANDROID BACKUP\n5\n0\nnone\n' + body)   # 不压缩
        files = abk.decode_ab(p)
        assert files['apps/pkg/ef/Appendo.md'] == b'# Appendo\n' and len(files) == 4
        p = os.path.join(tmp, 'zlib.ab')
        with open(p, 'wb') as f:
            f.write(b'ANDROID BACKUP\n5\n1\nnone\n' + zlib.compress(body))   # 这台 realme 的写法：文本头＋zlib
        assert abk.decode_ab(p) == files
        mapped = abk.external_files(files)
        assert sorted(mapped) == ['ext/Appendo.md', 'ext/topics/a.md', 'int/files/x', 'int/shared_prefs/appendo.xml']
        p = os.path.join(tmp, 'bad.ab')
        with open(p, 'wb') as f:
            f.write(b'not a backup')
        raises(drv.Fail, lambda: abk.decode_ab(p))
        with open(p, 'wb') as f:
            f.write(b'ANDROID BACKUP\n5\n1\n1234\n' + body)
        raises(drv.Fail, lambda: abk.decode_ab(p))            # 加了密的备份解不了
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- 用例目录工具

MINI = u"""# 迷你用例文件

| 不是用例的表 | 列 |
|---|---|
| TC-999 | 不该被当成用例：表头不是 ID |

## 1. 甲（P0）

| ID | 用例 | 前置/步骤 | 预期 | 类 | 方式 |
|---|---|---|---|---|---|
| TC-001 | 一 | 步 | 预 | 功能 | 真机 |
| TC-002 | 二 | 步 | 预 | 功能 | JVM：XTest（主）＋真机（P1 增强） |

## 2. 乙（P0/P1）

| ID | 用例 | 预期 | 类 | 方式 | 级 |
|---|---|---|---|---|---|
| TC-010 | 十 | 预 | 数据安全 | 真机 | 退役 |
| TC-011 | 十一 | a\\|b | 出口干净 | adb 注入＋真机 | P1 |

## 3. 丙

**某组（P2——说明）**：以下同组。

| ID | 用例 | 判据（宿主） | 类 | 方式 |
|---|---|---|---|---|
| TC-020 | 二十 | 判 | 功能 | 真机 |

**门槛注**：本段 P0 全过。

| ID | 用例 | 判据 | 类 | 方式 |
|---|---|---|---|---|
| TC-021 | 二一 | 判 | 功能 | 真机 |
"""


def t_tc_index():
    tmp = tempfile.mkdtemp()
    try:
        p = os.path.join(tmp, 'mini.md')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(MINI)
        cases, ragged = tc_index.parse_catalog(p)
        assert [c.id for c in cases] == ['TC-001', 'TC-002', 'TC-010', 'TC-011', 'TC-020', 'TC-021'] and not ragged
        by = dict((c.id, c) for c in cases)
        assert (by['TC-001'].level, by['TC-001'].level_src, by['TC-001'].channel) == ('P0', '小节', '真机')
        assert (by['TC-002'].level, by['TC-002'].level_src, by['TC-002'].channel) == ('P1', '行内', 'JVM')
        assert by['TC-010'].retired and by['TC-010'].level_src == '级列'
        assert (by['TC-011'].level, by['TC-011'].expected, by['TC-011'].channel) == ('P1', 'a|b', 'adb 注入')
        assert (by['TC-020'].level, by['TC-020'].level_src, by['TC-020'].steps) == ('P2', '分组', '判')
        assert (by['TC-021'].level, by['TC-021'].level_src) == ('?', '?')     # 「门槛注」结束了分组，小节标题没有级别
        assert tc_index.split_cells(u'| a\\|b | c |') == ['a|b', 'c']
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_path_join():
    """`OUT + 'x'`／`SAF_DIR + 'x'` 这类拼接，右边的字符串必须以 / 开头。
    收编时的前缀替换曾把分隔符一起剥掉（AST 差分按改写规则自己比对，规则错了它照样通过）。"""
    bad = []
    for rel in ('lib', 'suites', 'release'):
        for base, dirs, files in os.walk(os.path.join(drv.QA_DIR, rel)):
            for name in files:
                if not name.endswith('.py') or name == 'selftest.py':   # 本文件的说明文字里就有这种写法
                    continue
                p = os.path.join(base, name)
                with open(p, encoding='utf-8') as f:
                    src = f.read()
                for m in re.finditer(r"\b(OUT|SAF_DIR)\s*\+\s*(['\"])(?!/)", src):
                    bad.append('%s:%d' % (os.path.relpath(p, drv.QA_DIR).replace('\\', '/'), src.count('\n', 0, m.start()) + 1))
    assert not bad, bad


def t_catalog():
    cases, ragged = tc_index.load()
    ids = [c.id for c in cases]
    assert len(ids) >= 100 and len(ids) == len(set(ids)), 'ID 重复或数量不对：%d' % len(ids)
    assert not ragged, ragged
    assert all(c.title and c.cls and c.way for c in cases if not c.retired)
    assert tc_index.scan_references()              # 全仓库扫描跑得通（悬空引用由 check 子命令报告）
    by = dict((c.id, c) for c in cases)
    assert '时间戳|内容' in by['TC-022'].expected   # 行内转义的竖线不被当成列分隔
    assert 'TC-117' in tc_index.scan_references()   # 用例文件自己不算「被引用」，但仓库别处确实引用过它


def t_lint_all():
    """qa/ 下的每份脚本都过一遍预检：没定义的名字、导入不存在的名字、开头的 bootstrap 指不到 qa/lib。
    2026-12-03 补：qa/release/ 的三份脚本 bootstrap 多写了一级，脚本自己导不进来，而当时的预检替它找到了模块。"""
    import subprocess
    lib = os.path.dirname(os.path.abspath(drv.__file__))
    scripts = []
    for d in (lib, os.path.join(drv.QA_DIR, 'release'), os.path.join(drv.QA_DIR, 'tools')):
        scripts += [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.endswith('.py')]
    for base, dirs, files in os.walk(os.path.join(drv.QA_DIR, 'suites')):
        scripts += [os.path.join(base, n) for n in sorted(files) if n.endswith('.py')]
    r = subprocess.run([sys.executable, '-I', os.path.join(lib, 'lint.py')] + scripts, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    out = r.stdout.decode('utf-8', 'replace')
    assert r.returncode == 0 and out.count(': ok') == len(scripts), '预检未全过（%d/%d）：\n%s' % (out.count(': ok'), len(scripts), out[-900:])


def t_release():
    """qa/release/rel.py 不上设备也能验的两件事：用法守卫；已有的备份不被覆盖。
    read_main 一进来就抛——整段碰不到设备，也碰不到正式包。"""
    import subprocess
    here = os.path.join(drv.QA_DIR, 'release')
    sys.path.insert(0, here)
    try:
        import rel
        for args in ([], ['bogus'], ['before', 'extra']):
            r = subprocess.run([sys.executable, '-I', os.path.join(here, 'rel.py')] + args,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            assert r.returncode == 2 and b'Traceback' not in r.stderr, (args, r.returncode, r.stderr[-300:])
            assert b'rel.py before | install | smoke | after' in r.stdout, args          # 打印了用法
        assert '\\' not in rel.BK and rel.BK.endswith('/daily-backup')                   # 证据日志里不出现混合分隔符
        vn, vc = rel.app_version()
        assert re.match(r'^\d+\.\d+\.\d+$', vn) and vc >= 15, (vn, vc)                   # 从 build.gradle.kts 自动读版本号
        tmp = tempfile.mkdtemp()
        saved_bk = rel.BK
        try:
            rel.BK = os.path.join(tmp, 'daily-backup').replace('\\', '/')
            os.makedirs(rel.BK)
            with open(os.path.join(rel.BK, 'baseline.json'), 'w') as f:
                f.write('{}')
            with open(os.path.join(rel.BK, 'main.md'), 'w') as f:
                f.write('OLD')

            def boom():
                raise drv.Fail('桩：不碰设备')
            rel.read_main = boom
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    rel.before()
                raise AssertionError('before() 应当在桩处抛出')
            except drv.Fail:
                pass
            moved = [n for n in os.listdir(tmp) if n.startswith('daily-backup-prev-')]
            assert len(moved) == 1, os.listdir(tmp)                                      # 旧备份挪到了带时间戳的旁边目录
            with open(os.path.join(tmp, moved[0], 'main.md')) as f:
                assert f.read() == 'OLD'
            assert os.listdir(rel.BK) == []                                              # 新目录留给这一次的备份
        finally:
            rel.BK = saved_bk
            shutil.rmtree(tmp, ignore_errors=True)
    finally:
        sys.path.remove(here)
        sys.modules.pop('rel', None)


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    print('qa/lib 自检（%s，Python %s）' % (os.name, sys.version.split()[0]))
    CHECKS = (('路径推导', t_paths), ('adb 查找顺序', t_find_adb), ('坐标解析', t_box), ('界面树解析', t_parse),
              ('目标定位', t_find), ('字面量小件', t_literals), ('toast 时间筛', t_toast),
              ('条目块比对', t_ev_entries), ('界面条目与核卡', t_ev_ui), ('证据日志', t_ev_log),
              ('夜间模式还原（两步）', t_ev_night),
              ('系统选择器与配置', t_pk), ('adb backup 解码', t_abk), ('路径拼接不丢分隔符', t_path_join),
              ('用例解析规则（样例）', t_tc_index), ('真实用例目录', t_catalog), ('脚本预检（全量过 lint）', t_lint_all),
              ('发布脚本的用法守卫与备份不覆盖', t_release))
    for name, fn in CHECKS:
        check(name, fn)
    if FAILS:
        print('自检未通过：%d 项失败（%s）' % (len(FAILS), '、'.join(FAILS)))
        sys.exit(1)
    print('自检通过：%d 项' % len(CHECKS))

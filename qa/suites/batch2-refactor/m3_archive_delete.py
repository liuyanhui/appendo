# -*- coding: utf-8 -*-
"""真机回归·M 组（三）：归档删除（默认模式）——TC-023（P1 数据安全，只有真机通道，发版必过）。

由原 batch1-data-integrity/t023.py 改造并入（2026-12-14）：去掉写死的版本号与卸载重装步骤，改为与本套件一致的可重跑风格
（reset_default 起步、common.expect_build() 核对装机构建、mc()/src_pin 从源码取字面、ext_ls/ext_cat 文件级核对归档件 1→0 与主文件不变）。
说明：2026-12-14 改造并入时已过 lint / py_compile / 源码字面校验，尚未在真机实跑（原 t023.py 最近真机通过记录为 2026-12-02）。

用法：python -u -I qa/suites/batch2-refactor/m3_archive_delete.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))  # qa/lib：驾驭库
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # 本目录：common
from common import *  # noqa
from common import mc, src_pin  # noqa

SEED = [('2026-02-01 10:00:00.000', 'TC023_SEED')]
NAME_RE = r'^Appendo_\d{8}_\d{6}(?:_\d+)?$'
FILE_RE = r'^Appendo_\d{8}_\d{6}(?:_\d+)?\.md$'


def delete_dialog_body_tpl():
    """归档删除确认框正文字面模板，从 ui/ArchiveListScreen.kt 源码取。"""
    src = open(os.path.join(SRC_MAIN, 'ui', 'ArchiveListScreen.kt'), encoding='utf-8').read()
    m = re.search(r'Text\("(确定要删除归档 .*?)"\)', src)
    check(m is not None, '源码里没找到归档删除确认框正文')
    s = m.group(1)
    out, i = [], 0
    while i < len(s):
        if s[i] == '\\' and i + 1 < len(s):
            out.append({'n': '\n', '"': '"'}.get(s[i + 1], s[i + 1]))
            i += 2
        else:
            out.append(s[i])
            i += 1
    body = ''.join(out)
    check('${archiveToDelete!!.name}' in body, '确认框正文里没有名字占位')
    return body


def archive_files():
    return sorted(n for n in ext_ls() if re.match(FILE_RE, n))


def archive_cards(ns):
    return find(ns, NAME_RE, 'regex')


def swipe_right_card(ns):
    cs = archive_cards(ns)
    check(len(cs) == 1, '归档卡应恰好 1 张，实际 %d' % len(cs))
    x, y = center(cs[0]['box'])
    fg_ok()
    swipe_right_at(x, y)
    return cs[0]['text']


def main():
    src_pin(
        ('ui/ArchiveListScreen.kt', '"删除归档"'),
        ('ui/ArchiveListScreen.kt', '"归档管理"'),
        ('ui/ArchiveListScreen.kt', 'showToast(context, "已删除")'),
        ('ui/MainScreen.kt', 'contentDescription = "菜单"'),
    )
    tpl = delete_dialog_body_tpl()
    wait_idle()
    expect_build()
    expect_default_mode()

    # 1. 复位到默认模式 1 条种子，并「只归档，保留列表」造出一份归档件
    ns = reset_default(SEED)
    guard_ui(ns, '已收集 1 条', '归档')
    main_before = ext_cat(MAIN)
    check(archive_files() == [], '复位后不应有归档件：%r' % (archive_files(),))

    ns = tap('归档')
    guard_ui(ns, mc('dlgArchiveBody', n=1), mc('BTN_ARCHIVE_ONLY'))
    mark()
    tap(mc('BTN_ARCHIVE_ONLY'), settle_after=False)
    t_arch = wait_toast('^已归档到 ', timeout=8)
    ns = snap()
    check(count_text(ns) == 1, '只归档后主列表应仍是 1 条：%r' % (count_text(ns),))
    files_before = archive_files()
    check(len(files_before) == 1, '只归档后磁盘应恰好 1 份归档件：%r' % (files_before,))
    ev('TC-023 前置：「只归档，保留列表」toast「%s」；磁盘归档件＝%s；主列表仍「已收集 1 条」' % (t_arch, files_before))

    # 2. 进入归档管理，核对归档卡
    ns = tap('菜单')
    guard_ui(ns, '归档管理')
    ns = tap('归档管理')
    in_app()
    cs = archive_cards(ns)
    check(len(cs) == 1, '进归档管理应恰好 1 张归档卡：%d' % len(cs))
    name = cs[0]['text']
    want_body = tpl.replace('${archiveToDelete!!.name}', name + '.md')

    # 3. 右滑 → 确认框「删除归档」→「取消」：归档卡与文件都在
    check(swipe_right_card(ns) == name, '右滑的不是同一张卡')
    ns = snap()
    guard_ui(ns, '删除归档', mc('BTN_CANCEL'), mc('BTN_DELETE'))
    got_body = [n['text'] for n in ns if n['text'].startswith('确定要删除归档')]
    check(got_body == [want_body], '确认框正文不对：%r；期望 %r' % (got_body, [want_body]))
    shot('b2-023-delete-dialog')
    ns = tap(mc('BTN_CANCEL'))
    check(len(archive_cards(ns)) == 1 and not has(ns, '删除归档'), '取消后归档卡应仍在')
    check(archive_files() == files_before, '取消后磁盘归档件被意外改动：%r' % (archive_files(),))

    # 4. 再右滑 →「删除」→ toast「已删除」→ 空态；文件级归档件 0 份、主文件逐字节不变
    check(swipe_right_card(ns) == name, '第二次右滑的不是同一张卡')
    ns = snap()
    guard_ui(ns, '删除归档', mc('BTN_DELETE'))
    mark()
    tap(mc('BTN_DELETE'), settle_after=False)
    t_del = wait_toast('^已删除$', timeout=6)
    ns = snap()
    check(not archive_cards(ns), '删除后仍有归档卡：%r' % ([c['text'] for c in archive_cards(ns)],))
    guard_ui(ns, mc('ARCHIVE_EMPTY_TITLE'), mc('ARCHIVE_EMPTY_BODY'))
    check(archive_files() == [], '删除后磁盘仍有归档件：%r' % (archive_files(),))
    check(ext_cat(MAIN) == main_before, '归档删除后主文件字节发生变化')

    ns = tap('返回')
    in_app()
    guard_ui(ns, '已收集 1 条')
    ev('TC-023 ✅ 归档管理右滑「%s」→ 确认框「删除归档」→「取消」卡与文件仍在 → 再右滑 →「删除」→ toast「%s」→ 空态「%s」；'
       '磁盘归档件 1→0 份，主文件逐字节不变，回主界面仍「已收集 1 条」' % (name, t_del, mc('ARCHIVE_EMPTY_TITLE')))


if __name__ == '__main__':
    run_b2(main)

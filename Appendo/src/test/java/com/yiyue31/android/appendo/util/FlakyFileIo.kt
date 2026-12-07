package com.yiyue31.android.appendo.util

import java.io.File
import java.io.IOException

/**
 * 写失败注入替身（TD-084，批次二设计 §9.3）：以委托方式包住生产实现，按开关制造确定性失败，
 * 并记录调用计数（断言「失败路径真的被走过」，防只拒改名时退化覆写悄悄成功让用例变绿）。
 *
 * - [failTempWrite]：[FileBasedDocumentIo.writeAndSync] 抛 IOException——「临时件已建、写入中途失败」，
 *   临时件善后（自删）由 `atomicWrite` 的 catch 负责；
 * - [failRename]：[FileBasedDocumentIo.rename] 返回 false——退化覆写分支入口；
 * - [failOverwrite]：[FileBasedDocumentIo.overwrite] 抛 IOException。
 *
 * 8 处既有注入统一 `failRename = true` ＋ `failOverwrite = true`：精确复刻「目标不可写」在
 * Windows 上的两步全失败路径（renameTo 被拒＋fallback 覆写被拒），三平台一致成立
 * （原 `setWritable(false)` 在 POSIX 上 rename 可替换只读目标、注入空转）。
 */
class FlakyFileIo(
    private val real: FileBasedDocumentIo = RealFileBasedDocumentIo
) : FileBasedDocumentIo by real {

    var failTempWrite = false
    var failRename = false
    var failOverwrite = false

    var tempWrites = 0
        private set
    var renames = 0
        private set
    var overwrites = 0
        private set
    var deletes = 0
        private set

    override fun writeAndSync(temp: File, content: ByteArray) {
        tempWrites++
        if (failTempWrite) throw IOException("injected temp-write failure")
        real.writeAndSync(temp, content)
    }

    override fun rename(temp: File, target: File): Boolean {
        renames++
        return if (failRename) false else real.rename(temp, target)
    }

    override fun overwrite(target: File, content: ByteArray) {
        overwrites++
        if (failOverwrite) throw IOException("injected overwrite failure")
        real.overwrite(target, content)
    }

    override fun delete(file: File): Boolean {
        deletes++
        return real.delete(file)
    }
}

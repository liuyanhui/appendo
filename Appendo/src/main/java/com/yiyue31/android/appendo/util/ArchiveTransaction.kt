package com.yiyue31.android.appendo.util

import android.content.Context
import java.io.File

/**
 * 归档事务的结果（util 层；`ui.ArchiveFlow` 把它映射为 `ArchiveOutcome`）。
 */
sealed interface ArchiveTxResult {
    /** 归档件已写成；[cleared]＝源是否已清空。 */
    data class Archived(val file: File, val cleared: Boolean) : ArchiveTxResult

    /** 源里没有条目：不产归档件，也不清空。 */
    object NothingToArchive : ArchiveTxResult

    /** 源读失败。读不到 ≠ 没内容——源未动、不产归档件。 */
    object SourceReadFailed : ArchiveTxResult

    /** 归档件没写成（目标不可得、写失败）：源未动。 */
    object ArchiveFailed : ArchiveTxResult

    /** 归档件已写成，但源清空失败：数据在归档件里。 */
    object ClearFailed : ArchiveTxResult
}

/**
 * 归档事务（架构评审批次一，TD-067②）：读源 → 写归档件 → （可选）清空源，**在同一次持 [FileOperationLock] 内完成**。
 *
 * 此前读源写归档、清空源各持一次锁，两段之间分享接收路径可以插入一条——随后被清空，又不在归档件里。
 * 现在并发的追加要么排在事务之前（进归档件），要么排在之后（留在源里），不会丢。
 *
 * 失败语义：
 * - 源读失败、归档件写失败 → 源不动（「归档失败绝不清空」，TD-017）；
 * - 清空失败 → 归档件已经写成，数据有去处，用户可重试或从归档件恢复。
 */
object ArchiveTransaction {

    /**
     * @param source 当前文档（默认文件或自定义目录）
     * @param target 归档件路径；为空表示调用方放弃了本次归档（如同秒后缀已满，不得覆盖既有归档件）
     * @param context 用来建归档件句柄
     * @param clearSource 「归档并清空」为 true；「只归档」为 false
     */
    fun run(
        context: Context,
        source: MarkdownFileOperations,
        target: File?,
        clearSource: Boolean
    ): ArchiveTxResult = synchronized(FileOperationLock) {
        if (target == null) return ArchiveTxResult.ArchiveFailed
        val read = runCatching { source.readAllWithStatus() }.getOrNull()
            ?: return ArchiveTxResult.SourceReadFailed
        if (read.failed) return ArchiveTxResult.SourceReadFailed
        val content = read.content
        if (content.isBlank() || !content.contains("## ")) return ArchiveTxResult.NothingToArchive

        val body = if (content.startsWith(MarkdownFormatter.FILE_HEADER)) {
            content.substring(MarkdownFormatter.FILE_HEADER.length)
        } else {
            content
        }
        val archiveFile = FileBasedMarkdownFile(context, target)
        if (!archiveFile.writeAll(MarkdownFormatter.FILE_HEADER + body)) {
            return ArchiveTxResult.ArchiveFailed
        }
        if (clearSource && !source.clear()) return ArchiveTxResult.ClearFailed
        ArchiveTxResult.Archived(target, cleared = clearSource)
    }
}

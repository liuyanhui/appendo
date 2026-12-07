package com.yiyue31.android.appendo.util

import android.content.Context
import android.net.Uri
import java.io.File

/**
 * Factory for creating appropriate MarkdownFileOperations implementation
 * based on current storage mode (SAF vs default).
 *
 * 批次二 S7（TD-064）：收窄为 internal——「当前文档」句柄的唯一取用点是 `data.openCurrentDocument`，
 * 工厂不再作为绕过取用点、取出无通知句柄的公开入口；[create] 的 `onWritten` 无缺省值，
 * 调用方必须显式表态（生产路径只经取用点注入）。
 */
internal object MarkdownFileFactory {

    /**
     * Create the appropriate MarkdownFileOperations implementation.
     *
     * @param context Application context
     * @param useSAF Whether to use SAF (Storage Access Framework) mode
     * @param fileUri SAF URI (required if useSAF is true)
     * @param defaultFile Default file (used if useSAF is false)
     * @param onWritten 写盘成功后的回调（显式传入——生产只经 data.openCurrentDocument 注入）
     * @return Appropriate MarkdownFileOperations implementation
     */
    fun create(
        context: Context,
        useSAF: Boolean,
        fileUri: Uri?,
        defaultFile: File,
        onWritten: () -> Unit
    ): MarkdownFileOperations {
        return if (useSAF && fileUri != null) {
            SafMarkdownFile(context, fileUri, onWritten)
        } else {
            FileBasedMarkdownFile(defaultFile, onWritten = onWritten)
        }
    }
}

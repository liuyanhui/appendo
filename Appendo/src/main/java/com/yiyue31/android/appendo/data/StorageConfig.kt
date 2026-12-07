package com.yiyue31.android.appendo.data

import android.content.Context
import android.net.Uri
import com.yiyue31.android.appendo.util.MarkdownFileFactory
import com.yiyue31.android.appendo.util.MarkdownFileOperations
import java.io.File

/**
 * 持久化存储配置的一次快照（specs 108 技术前提）。
 *
 * 存储模式与文件 URI 以 SharedPreferences 里的配置为**唯一真相**：界面不缓存它们，每次要操作数据文件时
 * 重新取一份快照、据它建句柄。分享接收路径判定自定义目录失效后会直接清配置并回退默认文件
 * （`ShareReceiverActivity`），主界面此前缓存的三个状态不会跟着变，继续按旧 URI 建句柄、读失败后弹出
 * 误导性的失效对话框（TD-072）。
 */
data class StorageConfig(
    /** 配置为自定义目录且 URI 非空。 */
    val useSaf: Boolean,
    val uri: Uri?,
    val defaultFile: File
)

/** 每次调用重读配置——不要把结果存成界面状态。 */
fun FileRepository.storageConfig(): StorageConfig {
    val uri = getFileUri()
    return StorageConfig(useSaf = uri != null, uri = uri, defaultFile = getDefaultFile())
}

/**
 * 按配置快照建当前数据文件的句柄（**唯一取用点**，批次二 S7／TD-064）。
 *
 * 只留这一个重载：`onWritten` 固定注入 `repository.setFileLastModified(...)`——经此取出的句柄
 * 写盘成功后自动触碰刷新键（2 秒轮询随之刷新主列表），调用方不再手工补调；只传配置快照的旧重载
 * 已删（不留取出无通知句柄的绕行口）。主题文档、归档件、恢复件处置不经此——它们不带通知。
 */
fun openCurrentDocument(context: Context, repository: FileRepository, config: StorageConfig = repository.storageConfig()): MarkdownFileOperations =
    MarkdownFileFactory.create(
        context,
        config.useSaf,
        config.uri,
        config.defaultFile,
        onWritten = { repository.setFileLastModified(System.currentTimeMillis()) }
    )

package com.yiyue31.android.appendo.ui

/**
 * 数据文件访问判定（specs 108；设计 `data-integrity-design.md` §3.8 决策表）。
 *
 * 读不到数据文件时界面怎么处置，只取决于三件事：持久化配置是哪种存储模式、这一次读成没成、
 * 此前是否已处于失效态。纯函数，JVM 直测。
 */
internal sealed interface StorageAccess {
    /** 读成功。失效态解除；在显示的失效对话框一并关闭。 */
    data class Readable(val useSaf: Boolean) : StorageAccess

    /** 默认模式下建不出或读不了文件：显示失效面板（重试），不弹框。 */
    object DefaultUnreadable : StorageAccess

    /**
     * 自定义目录的访问授权失效，或文件被移走、删除：显示失效面板。
     * @property showDialog 是否弹引导对话框——首次发现才弹，已在失效态时不重复弹
     */
    data class SafUnreadable(val showDialog: Boolean) : StorageAccess
}

/**
 * 决策表（设计 §3.8）。读成功一律判 [StorageAccess.Readable]，无论此前是否失效——
 * 分享接收路径判定自定义目录失效后会回退默认文件，主界面下次读成功即应解除失效态（TD-072）。
 *
 * @param useSaf 持久化配置是否为自定义目录（本次读取所用的配置快照）
 * @param readFailed 本次读取是否失败
 * @param failedBefore 此前是否已处于失效态
 */
internal fun evaluateStorageAccess(useSaf: Boolean, readFailed: Boolean, failedBefore: Boolean): StorageAccess =
    when {
        !readFailed -> StorageAccess.Readable(useSaf)
        !useSaf -> StorageAccess.DefaultUnreadable
        else -> StorageAccess.SafUnreadable(showDialog = !failedBefore)
    }

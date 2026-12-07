package com.yiyue31.android.appendo.util

import android.util.Log
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream

/**
 * 默认文件模式的 I/O 缝（TD-066 ⑤／TD-084，批次二设计 D5）：只提供 `java.io` 的裸原语——
 * 原子写算法（临时件命名、孤儿清扫、失败自删、退化覆写次序）留在 [FileBasedMarkdownFile]，
 * 本缝对实现类零反向依赖。与 SAF 侧的 [SafDocumentIo] 对称：算法可 JVM 测试，失败可确定性注入
 * （Windows／Linux／macOS 一致；替代原 `setWritable(false)` 注入在 POSIX 上的空转）。
 */
interface FileBasedDocumentIo {
    /** 读文件全部字节并按 UTF-8 解码；读失败返回 null（≠ 空文件——调用方按读失败处置，TD-012）。 */
    fun read(file: File): String?

    /** 文件是否存在；查询失败即 false。 */
    fun exists(file: File): Boolean

    /** 建父目录后新建文件；失败抛异常（由调用方兜成失败返回值，不外抛）。 */
    fun createNewFile(file: File)

    /** [file] 所在目录下的各项；目录不可得返回空表。 */
    fun listSiblings(file: File): List<File>

    /** 删除；失败即 false。 */
    fun delete(file: File): Boolean

    /** 在 [dir] 下按 [prefix]/[suffix] 建临时件（父目录不存在则先建）；失败抛异常。 */
    fun createTemp(dir: File, prefix: String, suffix: String): File

    /** 向临时件写入字节并 fsync；失败抛异常（临时件的善后由 atomicWrite 负责）。 */
    fun writeAndSync(temp: File, content: ByteArray)

    /** rename；失败即 false（退化覆写分支入口）。 */
    fun rename(temp: File, target: File): Boolean

    /** 直接覆写目标（非原子，rename 失败时的尽力保数据）；失败抛异常。 */
    fun overwrite(target: File, content: ByteArray)
}

/** 生产实现：真实 `java.io`。 */
object RealFileBasedDocumentIo : FileBasedDocumentIo {

    private const val TAG = "FileBasedDocumentIo"

    override fun read(file: File): String? = try {
        FileInputStream(file).use { it.readBytes().toString(Charsets.UTF_8) }
    } catch (e: Exception) {
        Log.e(TAG, "Failed to read file", e)
        null
    }

    override fun exists(file: File): Boolean = file.exists()

    override fun createNewFile(file: File) {
        file.parentFile?.mkdirs()
        file.createNewFile()
    }

    override fun listSiblings(file: File): List<File> =
        file.parentFile?.listFiles()?.toList() ?: emptyList()

    override fun delete(file: File): Boolean = file.delete()

    override fun createTemp(dir: File, prefix: String, suffix: String): File {
        if (!dir.exists()) dir.mkdirs()
        return File.createTempFile(prefix, suffix, dir)
    }

    override fun writeAndSync(temp: File, content: ByteArray) {
        FileOutputStream(temp).use { output ->
            output.write(content)
            output.fd.sync()
        }
    }

    override fun rename(temp: File, target: File): Boolean = temp.renameTo(target)

    override fun overwrite(target: File, content: ByteArray) {
        FileOutputStream(target).use { it.write(content) }
    }
}

package com.yiyue31.android.appendo.data

import android.content.ContentResolver
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.net.Uri
import android.os.ParcelFileDescriptor
import com.yiyue31.android.appendo.util.FileBasedMarkdownFile
import com.yiyue31.android.appendo.util.SafMarkdownFile
import com.yiyue31.android.appendo.util.SafRecoveryFiles
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.mockito.ArgumentMatchers
import org.mockito.ArgumentMatchers.any
import org.mockito.ArgumentMatchers.anyInt
import org.mockito.ArgumentMatchers.eq
import org.mockito.Mockito.mockStatic
import org.mockito.Mockito.verify
import org.mockito.kotlin.mock
import org.mockito.kotlin.whenever
import java.io.File
import java.io.FileNotFoundException

/**
 * FileRepository 的存储配置与数据文件切换（架构评审批次一）：句柄随持久化配置走（specs 108 技术前提、
 * TD-072）、切换先校验后提交（TD-080）、回退与切换不删未消费的恢复件（TD-058）。
 *
 * 纯 JVM：真实 FileRepository＋内存 SP＋mock ContentResolver；`Uri.parse` 以 mockStatic 供数。
 * 恢复件的回写走真实的 SafMarkdownFile，provider 一律写不了（等价「授权已失效」）。
 */
class FileRepositoryStorageTest {

    private companion object {
        const val OLD = "content://docs/old"
        const val NEW = "content://docs/new"
    }

    /**
     * 一对新旧 URI 的替身；恢复件按 `uri.toString()`（新名）与 `uri.hashCode()`（旧名）派生，
     * 两者对同一 mock 实例都稳定，所以每个替身实例须在整个用例里复用。
     */
    private class FakeUris {
        val old: Uri = mock()
        val new: Uri = mock()

        fun withParsing(block: () -> Unit) {
            mockStatic(Uri::class.java).use { statics ->
                statics.`when`<Uri> { Uri.parse(ArgumentMatchers.anyString()) }
                    .thenAnswer { if (it.getArgument<String>(0) == NEW) new else old }
                block()
            }
        }
    }

    private lateinit var tempDir: File
    private lateinit var store: HashMap<String, Any?>
    private lateinit var context: Context
    private lateinit var resolver: ContentResolver
    private lateinit var repository: FileRepository
    private lateinit var uris: FakeUris

    @Before
    fun setup() {
        tempDir = File(System.getProperty("java.io.tmpdir"), "appendo_repo_${System.nanoTime()}").apply { mkdirs() }
        store = HashMap()
        uris = FakeUris()

        val editor = mock<SharedPreferences.Editor>()
        whenever(editor.putBoolean(ArgumentMatchers.anyString(), ArgumentMatchers.anyBoolean()))
            .thenAnswer { store[it.getArgument(0)] = it.getArgument(1); editor }
        whenever(editor.putString(ArgumentMatchers.anyString(), ArgumentMatchers.anyString()))
            .thenAnswer { store[it.getArgument(0)] = it.getArgument(1); editor }
        whenever(editor.putLong(ArgumentMatchers.anyString(), ArgumentMatchers.anyLong()))
            .thenAnswer { store[it.getArgument(0)] = it.getArgument(1); editor }
        whenever(editor.remove(ArgumentMatchers.anyString()))
            .thenAnswer { store.remove(it.getArgument<String>(0)); editor }

        val prefs = mock<SharedPreferences>()
        whenever(prefs.edit()).thenReturn(editor)
        whenever(prefs.getBoolean(ArgumentMatchers.anyString(), ArgumentMatchers.anyBoolean()))
            .thenAnswer { store[it.getArgument<String>(0)] as? Boolean ?: it.getArgument(1) }
        whenever(prefs.contains(ArgumentMatchers.anyString()))
            .thenAnswer { store.containsKey(it.getArgument<String>(0)) }
        whenever(prefs.getString(ArgumentMatchers.anyString(), ArgumentMatchers.any()))
            .thenAnswer { store[it.getArgument<String>(0)] as? String ?: it.getArgument(1) }
        whenever(prefs.getLong(ArgumentMatchers.anyString(), ArgumentMatchers.anyLong()))
            .thenAnswer { store[it.getArgument<String>(0)] as? Long ?: it.getArgument(1) }

        context = mock()
        whenever(context.getSharedPreferences("appendo", Context.MODE_PRIVATE)).thenReturn(prefs)
        whenever(context.filesDir).thenReturn(tempDir)
        resolver = mock()
        whenever(context.contentResolver).thenReturn(resolver)
        repository = FileRepository(context)
    }

    @After
    fun cleanup() {
        tempDir.deleteRecursively()
    }

    private fun useSafDocument(uriString: String) {
        store["use_saf"] = true
        store["file_uri"] = uriString
    }

    /** 让 provider 对「写」一律失败：回写恢复件必然失败。 */
    private fun providerRejectsAllWrites() {
        whenever(resolver.openFileDescriptor(ArgumentMatchers.any(), ArgumentMatchers.anyString())).thenReturn(null)
        whenever(resolver.openOutputStream(ArgumentMatchers.any(), ArgumentMatchers.anyString())).thenReturn(null)
    }

    /** 给 [uri] 留下「未消费」的恢复件（**旧名**——升级前落盘的形态，TD-090 兼容）：标记＋完整备份。 */
    private fun seedUnconsumedLegacyRecoveryFiles(uri: Uri): Pair<File, File> {
        val prefix = SafRecoveryFiles.legacyPrefixFor(uri.hashCode())
        val bak = SafRecoveryFiles.backup(tempDir, prefix)
            .apply { writeText("# Appendo\n\n---\n\n## 2026-01-01 00:00:00.000\n\n笔记\n\n---\n") }
        val pending = SafRecoveryFiles.pending(tempDir, prefix).apply { writeText(bak.length().toString()) }
        return bak to pending
    }

    /** 同上，按**新名**（批次二起的摘要命名）落盘。 */
    private fun seedUnconsumedNewRecoveryFiles(uri: Uri): Pair<File, File> {
        val prefix = SafRecoveryFiles.prefixFor(uri.toString())
        val bak = SafRecoveryFiles.backup(tempDir, prefix)
            .apply { writeText("# Appendo\n\n---\n\n## 2026-01-01 00:00:00.000\n\n笔记\n\n---\n") }
        val pending = SafRecoveryFiles.pending(tempDir, prefix).apply { writeText(bak.length().toString()) }
        return bak to pending
    }

    // ---------- 句柄随持久化配置走（specs 108 技术前提、TD-072） ----------

    @Test
    fun openCurrentDocument_currentDocWrite_notifiesTouchingRefreshKey() {
        // 批次二 S7（TD-064）：经唯一取用点取出的句柄写盘成功后自动触碰 file_last_modified。
        // 默认模式（FileBased）：真实临时目录写一次，键被写上时间戳。
        uris.withParsing {
            val before = repository.getFileLastModified()
            val md = openCurrentDocument(context, repository)
            assertTrue((md as FileBasedMarkdownFile).initHeader())
            assertTrue(md.append("写后通知测试"))
            val after = repository.getFileLastModified()
            assertTrue("写成功后刷新键被触碰", after > before)
        }
    }

    @Test
    fun openCurrentDocument_currentDocWrite_notifiesTouchingRefreshKey_safMode() {
        // 自定义目录模式（SAF）：句柄由 mock resolver 供 I/O——用可读可写的 provider 行为验证通知路径成立
        useSafDocument(NEW)
        whenever(resolver.openInputStream(any())).thenReturn(java.io.ByteArrayInputStream("# Appendo\n".toByteArray()))
        whenever(resolver.openOutputStream(any(), any())).thenReturn(mock())
        uris.withParsing {
            val before = repository.getFileLastModified()
            val md = openCurrentDocument(context, repository)
            assertTrue(md is SafMarkdownFile)
            assertTrue(md.append("saf 写后通知"))
            assertTrue("SAF 写成功同样触碰刷新键", repository.getFileLastModified() > before)
        }
    }

    @Test
    fun topicDocWrite_outsideTakePoint_doesNotTouchRefreshKey() {
        // 主题文档不经取用点构造（无回调）：写成功不触碰刷新键——不误刷主列表
        val topicFile = File(tempDir, "topics").apply { mkdirs() }.resolve("t.md")
        val topicMd = FileBasedMarkdownFile(topicFile)
        assertTrue(topicMd.initHeader())
        val before = repository.getFileLastModified()
        assertTrue(topicMd.append("主题条目"))
        assertEquals("主题写入不触碰主列表刷新键", before, repository.getFileLastModified())
    }

    @Test
    fun storageConfig_followsPersistedPreferences_onEveryCall() {
        useSafDocument(NEW)
        uris.withParsing {
            val saf = repository.storageConfig()
            assertTrue(saf.useSaf)
            assertEquals(uris.new, saf.uri)

            // 分享接收路径判定自定义目录失效后直接清配置（主界面毫不知情）
            store.clear()
            val fallback = repository.storageConfig()
            assertFalse("配置是唯一真相：回退后不再是自定义目录", fallback.useSaf)
            assertNull(fallback.uri)
        }
    }

    @Test
    fun openCurrentDocument_switchesHandleWhenPersistedConfigChanges() {
        useSafDocument(NEW)
        uris.withParsing {
            assertTrue("自定义目录 → SAF 句柄", openCurrentDocument(context, repository) is SafMarkdownFile)

            // 分享接收路径回退默认后配置被清：句柄随之切到默认文件（旧实现会继续用缓存的旧 URI）
            store.clear()
            assertTrue(openCurrentDocument(context, repository) is FileBasedMarkdownFile)
        }
    }

    @Test
    fun openCurrentDocument_safFlagWithoutUri_fallsBackToDefaultFile() {
        // 配置残缺（标记为 SAF 但没有 URI）：按默认文件处置，不把读失败误判成自定义目录失效
        store["use_saf"] = true
        val config = repository.storageConfig()
        assertFalse(config.useSaf)
        assertTrue(openCurrentDocument(context, repository) is FileBasedMarkdownFile)
    }

    // ---------- 切换先校验后提交（TD-080） ----------

    @Test
    fun saveFileUri_writableDocument_takesPersistablePermission_thenSwitches() {
        val descriptor = mock<ParcelFileDescriptor>()
        whenever(resolver.openFileDescriptor(eq(uris.new), eq("w"))).thenReturn(descriptor)
        uris.withParsing {
            assertTrue(repository.saveFileUri(uris.new))
        }
        verify(resolver).takePersistableUriPermission(
            uris.new,
            Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
        )
        verify(descriptor).close()
        assertEquals(true, store["use_saf"])
        assertEquals("配置记下的是所选 URI", uris.new.toString(), store["file_uri"])
    }

    @Test
    fun saveFileUri_readOnlyDocument_returnsFalse_configUntouched() {
        whenever(resolver.openFileDescriptor(eq(uris.new), eq("w"))).thenThrow(FileNotFoundException("read-only"))
        uris.withParsing {
            assertFalse(repository.saveFileUri(uris.new))
        }
        assertNull("校验不过不写配置", store["use_saf"])
        assertNull(store["file_uri"])
    }

    @Test
    fun saveFileUri_permissionNotPersistable_returnsFalse_configUntouched() {
        whenever(resolver.openFileDescriptor(eq(uris.new), eq("w"))).thenReturn(mock<ParcelFileDescriptor>())
        whenever(resolver.takePersistableUriPermission(eq(uris.new), anyInt()))
            .thenThrow(SecurityException("no persistable grant"))
        uris.withParsing {
            assertFalse(repository.saveFileUri(uris.new))
        }
        assertNull(store["use_saf"])
        verify(resolver).releasePersistableUriPermission(eq(uris.new), anyInt())
    }

    // ---------- 恢复件处置（TD-058） ----------

    @Test
    fun clearFileUri_keepsRecoveryFiles_whenTheyCannotBeConsumed() {
        // 旧名兼容：升级前落盘的未消费恢复件，升级后回退默认——消费不了就原样保留（TD-058 语义经旧名路径成立）
        useSafDocument(OLD)
        val (bak, pending) = seedUnconsumedLegacyRecoveryFiles(uris.old)
        providerRejectsAllWrites()
        val bakBytes = bak.readBytes()

        uris.withParsing {
            repository.clearFileUri()
        }

        assertNull("回退本身照常完成", store["use_saf"])
        assertNull(store["file_uri"])
        assertTrue("未消费的恢复件原样保留", bak.exists())
        assertTrue(pending.exists())
        assertTrue(bakBytes.contentEquals(bak.readBytes()))
    }

    @Test
    fun clearFileUri_keepsRecoveryFiles_whenTheyCannotBeConsumed_newName() {
        // 新名变体：批次二命名的未消费恢复件同样「消费不了就保留」
        useSafDocument(OLD)
        val (bak, pending) = seedUnconsumedNewRecoveryFiles(uris.old)
        providerRejectsAllWrites()

        uris.withParsing {
            repository.clearFileUri()
        }

        assertNull(store["use_saf"])
        assertTrue(bak.exists())
        assertTrue(pending.exists())
    }

    @Test
    fun clearFileUri_deletesRecoveryFiles_whenNothingIsPending() {
        // 旧名兼容清理：升级前留下的孤立 .bak（无标记）在释放时一并删
        useSafDocument(OLD)
        val bak = SafRecoveryFiles.backup(tempDir, SafRecoveryFiles.legacyPrefixFor(uris.old.hashCode()))
            .apply { writeText("stale backup") }

        uris.withParsing {
            repository.clearFileUri()
        }

        assertFalse("没有待回滚的写入：旧名陈旧备份清掉", bak.exists())
    }

    @Test
    fun clearFileUri_deletesRecoveryFiles_whenNothingIsPending_newName() {
        useSafDocument(OLD)
        val bak = SafRecoveryFiles.backup(tempDir, SafRecoveryFiles.prefixFor(uris.old.toString()))
            .apply { writeText("stale backup") }

        uris.withParsing {
            repository.clearFileUri()
        }

        assertFalse("新名陈旧备份同样清掉", bak.exists())
    }

    @Test
    fun saveFileUri_oldRecoveryFilesCannotBeConsumed_switchStillProceeds() {
        // 失效态下改选别的文件：旧文件（旧名恢复件）消费不了，也不能挡住切换
        useSafDocument(OLD)
        val (bak, pending) = seedUnconsumedLegacyRecoveryFiles(uris.old)
        providerRejectsAllWrites()
        whenever(resolver.openFileDescriptor(eq(uris.new), eq("w"))).thenReturn(mock<ParcelFileDescriptor>())

        uris.withParsing {
            assertTrue(repository.saveFileUri(uris.new))
        }

        assertEquals("切换照常完成", uris.new.toString(), store["file_uri"])
        assertTrue("旧文件的恢复件留着，重新选回时自愈", bak.exists())
        assertTrue(pending.exists())
    }

    @Test
    fun saveFileUri_newNameRecoveryFilesCannotBeConsumed_switchStillProceeds() {
        useSafDocument(OLD)
        val (bak, pending) = seedUnconsumedNewRecoveryFiles(uris.old)
        providerRejectsAllWrites()
        whenever(resolver.openFileDescriptor(eq(uris.new), eq("w"))).thenReturn(mock<ParcelFileDescriptor>())

        uris.withParsing {
            assertTrue(repository.saveFileUri(uris.new))
        }

        assertEquals("切换照常完成", uris.new.toString(), store["file_uri"])
        assertTrue(bak.exists())
        assertTrue(pending.exists())
    }
}

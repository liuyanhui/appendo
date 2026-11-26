package com.yiyue31.android.appendo.ui

import android.content.Context
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import com.yiyue31.android.appendo.util.EntryParser
import com.yiyue31.android.appendo.util.FileBasedMarkdownFile
import com.yiyue31.android.appendo.util.MarkdownFormatter
import org.mockito.kotlin.mock
import java.io.File

/**
 * 归档／主题恢复（架构评审批次一，TD-059、TD-067①）。
 *
 * 直调生产路径 [restoreFromFile]：读源 → `appendMissingEntries`（单次持锁、按 key 去重、一次写）。
 * 此前这里测的是与生产循环镜像的一份算法（「镜像算法腿」），生产路径本身没有测试。
 * 纯 JVM：真实 FileBasedMarkdownFile＋真实临时文件。
 */
class ArchiveRestoreDeduplicationTest {

    @get:Rule
    val tmp = TemporaryFolder()

    private val context: Context = mock()
    private lateinit var current: FileBasedMarkdownFile

    @Before
    fun setUp() {
        current = FileBasedMarkdownFile(context, File(tmp.root, "current.md"))
        assertTrue(current.initHeader())
    }

    private val ts1 = "2026-04-18 10:30:45"
    private val ts2 = "2026-04-18 10:31:20"
    private val ts3 = "2026-04-18 10:35:00"

    private fun currentHas(vararg entries: Pair<String, String>) {
        entries.forEach { assertTrue(current.appendEntry(it.first, it.second)) }
    }

    private fun archiveOf(vararg entries: Pair<String, String>): File =
        tmp.newFile().apply {
            writeText(MarkdownFormatter.FILE_HEADER + entries.joinToString("") { EntryParser.format(it.first, it.second) })
        }

    private fun currentContents() = EntryParser.parse(current.readAll()).map { it.content }

    // ---------- 去重（需求 43、87：key＝timestamp|content）----------

    @Test
    fun restore_identicalEntries_nothingAppended_reportsSkipped() {
        currentHas(ts1 to "entry1", ts2 to "entry2")
        val before = current.readAll()
        val archive = archiveOf(ts1 to "entry1", ts2 to "entry2")

        val result = restoreFromFile(archive, current)

        assertEquals(RestoreResult.Appended(added = 0, skipped = 2), result)
        assertEquals(before, current.readAll())
        assertEquals(Microcopy.toastAppendedCountSkipped(0, 2), restoreToast(result))
    }

    @Test
    fun restore_partialOverlap_onlyNewOnesAppended_withOriginalTimestamp() {
        currentHas(ts1 to "entry1", ts2 to "entry2")
        val archive = archiveOf(ts1 to "entry1", ts3 to "entry3")

        val result = restoreFromFile(archive, current)

        assertEquals(RestoreResult.Appended(added = 1, skipped = 1), result)
        assertEquals(listOf("entry1", "entry2", "entry3"), currentContents())
        assertEquals("恢复的条目保留原时间戳", ts3, EntryParser.parse(current.readAll()).last().rawTimestamp)
        assertEquals(Microcopy.toastAppendedCountSkipped(1, 1), restoreToast(result))
    }

    @Test
    fun restore_allNew_allAppended_noSkipSuffixInToast() {
        currentHas(ts1 to "entry1")
        val archive = archiveOf(ts3 to "entry2", "2026-04-18 10:36:00" to "entry3")

        val result = restoreFromFile(archive, current)

        assertEquals(RestoreResult.Appended(added = 2, skipped = 0), result)
        assertEquals(listOf("entry1", "entry2", "entry3"), currentContents())
        assertEquals("specs 43：跳过数为 0 不显示跳过后缀", Microcopy.toastAppendedCount(2), restoreToast(result))
    }

    @Test
    fun restore_intoEmptyDocument_allAppended() {
        val archive = archiveOf(ts1 to "entry1", ts2 to "entry2")

        assertEquals(RestoreResult.Appended(2, 0), restoreFromFile(archive, current))
        assertEquals(listOf("entry1", "entry2"), currentContents())
    }

    @Test
    fun restore_sameTimestampDifferentContent_notTreatedAsDuplicate() {
        // specs 110 的前提场景：归档恢复＋编辑造成同时间戳新旧两版并存
        currentHas(ts1 to "entry1")
        val archive = archiveOf(ts1 to "entry1", ts1 to "different content")

        val result = restoreFromFile(archive, current)

        assertEquals(RestoreResult.Appended(added = 1, skipped = 1), result)
        assertEquals(listOf("entry1", "different content"), currentContents())
    }

    @Test
    fun restore_duplicatesWithinArchive_appendedOnlyOnce() {
        val archive = archiveOf(ts1 to "dup", ts1 to "dup", ts2 to "other")

        val result = restoreFromFile(archive, current)

        assertEquals("归档内部重复同样去重", RestoreResult.Appended(added = 2, skipped = 1), result)
        assertEquals(listOf("dup", "other"), currentContents())
    }

    @Test
    fun restore_afterArchiveOnly_noDuplicates() {
        // 只归档后恢复同一份归档：一条都不重复
        currentHas(ts1 to "entry1", ts2 to "entry2")
        val archive = archiveOf(ts1 to "entry1", ts2 to "entry2")

        assertEquals(RestoreResult.Appended(0, 2), restoreFromFile(archive, current))
        assertEquals(listOf("entry1", "entry2"), currentContents())
    }

    // ---------- 失败如实上报（需求 43 的透明提示）----------

    @Test
    fun restore_sourceEmpty_reportsSourceEmpty_targetUntouched() {
        val before = current.readAll()
        val emptyArchive = tmp.newFile().apply { writeText(MarkdownFormatter.FILE_HEADER) }

        val result = restoreFromFile(emptyArchive, current)

        assertEquals(RestoreResult.SourceEmpty, result)
        assertEquals(before, current.readAll())
        assertEquals(Microcopy.TOAST_RESTORE_SOURCE_EMPTY, restoreToast(result))
    }

    @Test
    fun restore_sourceUnreadable_reportsFailed_targetUntouched() {
        currentHas(ts1 to "entry1")
        val before = current.readAll()
        val missing = File(tmp.root, "deleted-archive.md")

        val result = restoreFromFile(missing, current)

        assertEquals(RestoreResult.Failed, result)
        assertEquals(before, current.readAll())
        assertEquals(Microcopy.TOAST_APPEND_FAILED, restoreToast(result))
    }

    @Test
    fun restore_targetUnreadable_reportsFailed() {
        val archive = archiveOf(ts1 to "entry1")
        val occupied = File(tmp.root, "occupied").apply { mkdirs() }

        val result = restoreFromFile(archive, FileBasedMarkdownFile(context, occupied))

        assertEquals(RestoreResult.Failed, result)
    }

    @Test
    fun restore_targetWriteFails_reportsFailed_nothingHalfAppended() {
        currentHas(ts1 to "entry1")
        val before = current.readAll()
        val archive = archiveOf(ts2 to "entry2", ts3 to "entry3")
        val file = current.file
        // 写失败注入沿既有先例：只读目标（POSIX 上 rename 可替换只读目标，此注入不生效）
        assumeTrue(file.setWritable(false))
        try {
            assertEquals("全有或全无——不存在「追加了一半」", RestoreResult.Failed, restoreFromFile(archive, current))
            assertEquals(before, current.readAll())
        } finally {
            file.setWritable(true)
        }
    }
}

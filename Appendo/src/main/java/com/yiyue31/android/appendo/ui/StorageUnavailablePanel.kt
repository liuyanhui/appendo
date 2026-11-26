package com.yiyue31.android.appendo.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp

/**
 * 数据文件失效面板（specs 108(c)(i)；设计 `data-integrity-design.md` §3.8）：主界面读不到数据文件时，
 * 取代内容区的列表与空态——不显示「已收集 0 条」「暂无收集内容」这类假空态。说明与出口按存储模式各一套：
 *
 * - 自定义目录（授权失效，或文件被移走、删除）：「重新选择文件」＋「回退默认」；
 * - 默认模式（建不出或读不了文件）：「重试」。
 *
 * 无状态：三个出口都归宿主。视觉沿主题工作区的读失败态（标题色说明＋主色填充按钮）。
 *
 * @param safConfigured 持久化配置是否为自定义目录——每次组合现读，不缓存
 * @param onPickFile 「重新选择文件」：拉起系统文件选择器，只选既有文档
 * @param onFallbackDefault 「回退默认」：清配置、释放授权，回到默认文件
 * @param onRetry 「重试」：重新读取
 */
@Composable
internal fun StorageUnavailablePanel(
    safConfigured: Boolean,
    onPickFile: () -> Unit,
    onFallbackDefault: () -> Unit,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    Box(
        modifier = modifier,
        contentAlignment = Alignment.Center
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(
                text = if (safConfigured) Microcopy.PANEL_SAF_UNAVAILABLE else Microcopy.PANEL_READ_FAILED,
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center
            )
            Spacer(modifier = Modifier.height(16.dp))
            if (safConfigured) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = onPickFile) {
                        Text(Microcopy.BTN_PICK_FILE)
                    }
                    TextButton(onClick = onFallbackDefault) {
                        Text(Microcopy.BTN_FALLBACK_DEFAULT)
                    }
                }
            } else {
                Button(onClick = onRetry) {
                    Text(Microcopy.BTN_RETRY)
                }
            }
        }
    }
}

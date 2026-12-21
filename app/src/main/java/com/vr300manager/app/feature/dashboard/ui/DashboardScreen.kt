package com.vr300manager.app.feature.dashboard.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.Devices
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.PowerSettingsNew
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Router
import androidx.compose.material.icons.rounded.Speed
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.feature.dashboard.data.DiagnosticFinding
import com.vr300manager.app.feature.dashboard.data.DiagnosticSeverity
import com.vr300manager.app.feature.dashboard.model.ClientsSummary
import com.vr300manager.app.feature.dashboard.model.DeviceIdentity
import com.vr300manager.app.feature.dashboard.model.DslSummary
import com.vr300manager.app.feature.dashboard.model.LanSummary
import com.vr300manager.app.feature.dashboard.model.WanSummary
import com.vr300manager.app.feature.dashboard.model.WirelessSummary
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    modifier: Modifier = Modifier,
    viewModel: DashboardViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val isConnected = uiState.sessionStatus is RouterSessionStatus.Connected

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = {
                    Column {
                        Text("VR300 V2 Manager", style = MaterialTheme.typography.titleLarge)
                        val subtitle = when {
                            !isConnected -> "Not Connected"
                            uiState.snapshot != null -> "Connected • Synced in ${uiState.snapshot!!.loadDurationMs} ms"
                            else -> "Connected • Syncing..."
                        }
                        Text(
                            subtitle,
                            style = MaterialTheme.typography.labelMedium,
                            color = if (isConnected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                },
                actions = {
                    if (isConnected) {
                        IconButton(onClick = viewModel::refreshDashboard, enabled = !uiState.isRefreshing) {
                            Icon(Icons.Rounded.Refresh, contentDescription = "Refresh")
                        }
                        IconButton(onClick = viewModel::logout) {
                            Icon(Icons.Rounded.PowerSettingsNew, contentDescription = "Logout")
                        }
                    } else {
                        IconButton(onClick = viewModel::refreshGateway) {
                            Icon(Icons.Rounded.Refresh, contentDescription = "Refresh Wi-Fi")
                        }
                    }
                }
            )
        }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (!isConnected) {
                item(key = "login") {
                    Spacer(modifier = Modifier.height(4.dp))
                    LoginCard(uiState = uiState, viewModel = viewModel)
                }
            } else {
                if (uiState.isRefreshing) {
                    item(key = "progress") { LinearProgressIndicator(modifier = Modifier.fillMaxWidth()) }
                }
                val snap = uiState.snapshot
                if (snap != null) {
                    item(key = "diag_hdr") { TroubleshootingSectionHeader(uiState.findings) }
                    items(uiState.findings, key = { it.id }) { finding -> DiagnosticFindingCard(finding) }
                    item(key = "identity") { IdentityCard(snap.identity) }
                    item(key = "wan") { WanCard(snap.wan) }
                    item(key = "dsl") { DslCard(snap.dsl) }
                    item(key = "wifi") { WirelessCard(snap.wireless) }
                    item(key = "lan") { LanAndClientsCard(snap.lan, snap.clients) }
                    item(key = "thermal") { ThermalNoteCard() }
                }
            }
            item(key = "bottom_pad") { Spacer(modifier = Modifier.height(16.dp)) }
        }
    }
}

@Composable
private fun TroubleshootingSectionHeader(findings: List<DiagnosticFinding>) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (findings.isEmpty()) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.tertiaryContainer
        ),
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(if (findings.isEmpty()) Icons.Rounded.CheckCircle else Icons.Rounded.Warning, contentDescription = null)
            Spacer(modifier = Modifier.width(10.dp))
            Text(
                text = if (findings.isEmpty()) "Diagnostics: No WAN/DSL anomalies detected."
                else "Diagnostics: ${findings.size} finding(s) detected",
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium
            )
        }
    }
}

@Composable
private fun DiagnosticFindingCard(f: DiagnosticFinding) {
    val container = when (f.severity) {
        DiagnosticSeverity.CRITICAL -> MaterialTheme.colorScheme.errorContainer
        DiagnosticSeverity.WARNING -> MaterialTheme.colorScheme.tertiaryContainer
        DiagnosticSeverity.INFO -> MaterialTheme.colorScheme.surfaceVariant
    }
    Card(colors = CardDefaults.cardColors(containerColor = container), modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Text(f.title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
            Text(f.description, style = MaterialTheme.typography.bodySmall)
            Text("Supporting stats:", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
            f.supportingStats.forEach { Text("• $it", style = MaterialTheme.typography.labelSmall) }
            Text("Possible causes (not confirmed):", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
            f.possibleCauses.forEach { Text("• $it", style = MaterialTheme.typography.labelSmall) }
            Text("Recommended actions:", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
            f.recommendedActions.forEach { Text("• $it", style = MaterialTheme.typography.labelSmall) }
            Text("Expected improvement: ${f.expectedImprovement}", style = MaterialTheme.typography.labelSmall)
            Text("How to verify: ${f.verificationMethod}", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun ThermalNoteCard() {
    Card(modifier = Modifier.fillMaxWidth()) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Rounded.Info, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                "Thermal Diagnostics: Unavailable (FIRMWARE) — Archer VR300 V2 stock firmware exposes no temperature sensors.",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun LoginCard(uiState: DashboardUiState, viewModel: DashboardViewModel) {
    var showPwd by remember { mutableStateOf(false) }
    val isConnecting = uiState.sessionStatus is RouterSessionStatus.Connecting
    val errorMsg = (uiState.sessionStatus as? RouterSessionStatus.Error)?.message

    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.Router, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                Spacer(modifier = Modifier.width(8.dp))
                Text("Connect to Archer VR300 V2", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            }
            Text(uiState.gatewayContext.statusMessage, style = MaterialTheme.typography.bodySmall)
            OutlinedTextField(value = uiState.hostInput, onValueChange = viewModel::updateHost, label = { Text("Router Gateway IP") }, singleLine = true, enabled = !isConnecting, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(value = uiState.usernameInput, onValueChange = viewModel::updateUsername, label = { Text("Username") }, singleLine = true, enabled = !isConnecting, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(
                value = uiState.passwordInput,
                onValueChange = viewModel::updatePassword,
                label = { Text("Router Admin Password") },
                leadingIcon = { Icon(Icons.Rounded.Lock, contentDescription = null) },
                trailingIcon = {
                    IconButton(onClick = { showPwd = !showPwd }) {
                        Icon(if (showPwd) Icons.Rounded.VisibilityOff else Icons.Rounded.Visibility, contentDescription = "Toggle password")
                    }
                },
                visualTransformation = if (showPwd) VisualTransformation.None else PasswordVisualTransformation(),
                singleLine = true,
                enabled = !isConnecting,
                modifier = Modifier.fillMaxWidth()
            )
            if (errorMsg != null) {
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Warning, contentDescription = null)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(errorMsg, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onErrorContainer)
                    }
                }
            }
            Button(
                onClick = viewModel::connectAndLoad,
                enabled = !isConnecting && uiState.passwordInput.isNotEmpty(),
                modifier = Modifier.fillMaxWidth()
            ) {
                if (isConnecting) {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Connecting...")
                } else {
                    Text("Login & Open Dashboard")
                }
            }
        }
    }
}

@Composable
private fun IdentityCard(state: FeatureState<DeviceIdentity>) {
    DashboardSectionCard("Router Status", Icons.Rounded.Router) {
        when (state) {
            is FeatureState.Available -> {
                val d = state.data
                MetricRow("Model", d.modelName)
                MetricRow("Hardware", d.hardwareVersion)
                MetricRow("Firmware", d.firmwareVersion)
                MetricRow("Mode", d.operationMode)
                MetricRow("Uptime", formatUptime(d.uptimeSeconds))
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun WanCard(state: FeatureState<WanSummary>) {
    val connected = (state as? FeatureState.Available)?.data?.status.equals("Connected", true)
    DashboardSectionCard("Internet / WAN", if (connected) Icons.Rounded.CloudDone else Icons.Rounded.CloudOff, (state as? FeatureState.Available)?.data?.status) {
        when (state) {
            is FeatureState.Available -> {
                val w = state.data
                MetricRow("Interface", "${w.activeName} (${w.connectionType})")
                MetricRow("Public IPv4", w.externalIp)
                MetricRow("Gateway", w.gateway)
                MetricRow("DNS Servers", w.dnsServers.joinToString(", ").ifBlank { "None" })
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun DslCard(state: FeatureState<DslSummary>) {
    DashboardSectionCard("DSL Line Statistics", Icons.Rounded.Speed, (state as? FeatureState.Available)?.data?.modulation) {
        when (state) {
            is FeatureState.Available -> {
                val d = state.data
                MetricRow("Line Status", d.status)
                MetricRow("Current Sync", "${formatKbps(d.downstreamKbps)} ↓  /  ${formatKbps(d.upstreamKbps)} ↑")
                if (d.downstreamMaxKbps != null || d.upstreamMaxKbps != null) {
                    MetricRow("Max Attainable", "${formatKbps(d.downstreamMaxKbps)} ↓  /  ${formatKbps(d.upstreamMaxKbps)} ↑")
                }
                MetricRow("SNR Margin", "${formatTenthsDb(d.snrDownTenthsDb)} ↓  /  ${formatTenthsDb(d.snrUpTenthsDb)} ↑")
                MetricRow("Attenuation", "${formatTenthsDb(d.attenDownTenthsDb)} ↓  /  ${formatTenthsDb(d.attenUpTenthsDb)} ↑")
                if (d.crcErrors != null || d.fecErrors != null) {
                    MetricRow("CRC / FEC", "${d.crcErrors ?: "—"} / ${d.fecErrors ?: "—"}")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun WirelessCard(state: FeatureState<WirelessSummary>) {
    DashboardSectionCard("Wireless Networks", Icons.Rounded.Wifi) {
        when (state) {
            is FeatureState.Available -> {
                val w = state.data
                w.radios.forEachIndexed { idx, r ->
                    if (idx > 0) HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                    MetricRow("${r.bandLabel} (${if (r.enabled) "ON" else "OFF"})", "${r.ssid} • Ch ${r.channel}")
                }
                if (w.guest24Enabled != null || w.guest5Enabled != null) {
                    HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                    MetricRow("Guest Wi-Fi", "2.4G: ${if (w.guest24Enabled == true) "ON" else "OFF"} • 5G: ${if (w.guest5Enabled == true) "ON" else "OFF"}")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun LanAndClientsCard(lanState: FeatureState<LanSummary>, clientsState: FeatureState<ClientsSummary>) {
    DashboardSectionCard("LAN & Connected Devices", Icons.Rounded.Devices) {
        when (lanState) {
            is FeatureState.Available -> {
                val l = lanState.data
                MetricRow("LAN IP / Mask", "${l.gatewayIp} / ${l.subnetMask}")
                l.dhcpEnabled?.let { MetricRow("DHCP Server", if (it) "Enabled" else "Disabled") }
            }
            is FeatureState.Unavailable -> UnavailableNote(lanState)
        }
        HorizontalDivider(modifier = Modifier.padding(vertical = 6.dp))
        when (clientsState) {
            is FeatureState.Available -> {
                val c = clientsState.data
                MetricRow("Active / Known", "${c.activeCount} active / ${c.totalKnown} total")
                if (c.wiredCount != null && c.wirelessCount != null) {
                    MetricRow("Breakdown", "${c.wirelessCount} wireless • ${c.wiredCount} wired")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(clientsState)
        }
    }
}

@Composable
private fun DashboardSectionCard(title: String, icon: ImageVector, badge: String? = null, content: @Composable () -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                }
                if (!badge.isNullOrBlank()) AssistChip(onClick = {}, label = { Text(badge) })
            }
            content()
        }
    }
}

@Composable
private fun MetricRow(label: String, value: String) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(0.42f))
        Text(value, style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Medium, modifier = Modifier.weight(0.58f))
    }
}

@Composable
private fun UnavailableNote(state: FeatureState.Unavailable) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Icon(Icons.Rounded.Info, contentDescription = null, modifier = Modifier.size(16.dp))
        Spacer(modifier = Modifier.width(6.dp))
        Text("Unavailable (${state.source.name}): ${state.reason}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

private fun formatUptime(seconds: Long): String {
    val d = seconds / 86400
    val h = (seconds % 86400) / 3600
    val m = (seconds % 3600) / 60
    return buildString {
        if (d > 0) append("${d}d ")
        if (h > 0 || d > 0) append("${h}h ")
        append("${m}m")
    }
}

private fun formatKbps(kbps: Long?): String = if (kbps == null) "—" else String.format(Locale.US, "%.2f Mbps", kbps / 1000.0)
private fun formatTenthsDb(tenths: Int?): String = if (tenths == null) "—" else String.format(Locale.US, "%.1f dB", tenths / 10.0)

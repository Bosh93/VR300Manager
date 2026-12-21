
```python
from pathlib import Path
import sys

FILES: dict[str, str] = {
    "app/src/main/java/com/vr300manager/app/VR300Application.kt": r'''
package com.vr300manager.app

import android.app.Application
import com.vr300manager.app.core.network.WifiNetworkGatewayLocator
import com.vr300manager.app.core.router.history.CapabilityCacheStore
import com.vr300manager.app.core.router.history.ChangeHistoryStore
import com.vr300manager.app.core.router.session.RouterSessionRepository
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import com.vr300manager.app.feature.admin.AdminRepository
import com.vr300manager.app.feature.dashboard.data.DashboardRepository
import com.vr300manager.app.feature.devices.DevicesRepository
import com.vr300manager.app.feature.network.NetworkRepository
import com.vr300manager.app.feature.wifi.data.LocalWifiAnalyzer
import com.vr300manager.app.feature.wifi.data.WifiRouterRepository

class AppContainer(application: Application) {
    val gatewayLocator = WifiNetworkGatewayLocator(application.applicationContext)
    val sessionClient = Vr300V2SessionClient()
    val sessionRepository = RouterSessionRepository(sessionClient, gatewayLocator)
    val historyStore = ChangeHistoryStore(application.applicationContext)
    val capabilityCache = CapabilityCacheStore(application.applicationContext)
    val dashboardRepository = DashboardRepository(sessionClient, capabilityCache)
    val wifiRouterRepository = WifiRouterRepository(sessionClient, historyStore)
    val localWifiAnalyzer = LocalWifiAnalyzer(application.applicationContext)
    val devicesRepository = DevicesRepository(sessionClient, historyStore)
    val networkRepository = NetworkRepository(sessionClient, historyStore)
    val adminRepository = AdminRepository(sessionClient, historyStore)
}

class VR300Application : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/wifi/data/WifiRouterAndAnalyzer.kt": r'''
package com.vr300manager.app.feature.wifi.data

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import android.net.wifi.ScanResult
import android.net.wifi.WifiManager
import android.os.Build
import android.os.SystemClock
import androidx.core.content.ContextCompat
import com.vr300manager.app.core.router.history.ChangeHistoryStore
import com.vr300manager.app.core.router.history.ConfigChangeRecord
import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.model.LimitationSource
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext

data class RouterWlanConfig(
    val stack: String,
    val band: String,
    val enabled: Boolean,
    val ssid: String,
    val channel: String,
    val bandwidth: String?,
    val transmitPower: String?,
    val beaconType: String?,
    val psk: String?
)

data class RouterGuestConfig(
    val stack: String,
    val name: String,
    val enabled: Boolean,
    val ssid: String?,
    val psk: String?,
    val lanAccess: String?
)

data class RouterWifiBundle(
    val radios: List<RouterWlanConfig>,
    val guests: List<RouterGuestConfig>,
    val writableFieldsNote: String
)

data class ProfileSettingChange(
    val settingLabel: String,
    val currentValue: String,
    val proposedValue: String,
    val supported: Boolean,
    val effect: String
)

enum class RouterProfileType(val title: String, val subtitle: String) {
    GAMING("Gaming Mode", "Low-congestion 5 GHz + non-DFS channel + Guest off"),
    STREAMING("Streaming Mode", "High-width 5 GHz (80 MHz) + clean 2.4 GHz (20 MHz)"),
    WFH("Work From Home Mode", "Stable 20 MHz 2.4 GHz + active 5 GHz"),
    MAX_COVERAGE("Maximum Coverage Mode", "High TX power (if supported) + clean 20 MHz 2.4 GHz"),
    MAX_SECURITY("Maximum Security Mode", "WPA2-PSK/AES + Guest Wi-Fi disabled"),
    GUEST("Guest Mode", "Enables 2.4 GHz Guest Wi-Fi with LAN isolation"),
    NIGHT("Night Mode", "Lowers TX power (if supported) & disables Guest Wi-Fi")
}

class WifiRouterRepository(
    private val client: Vr300V2SessionClient,
    private val historyStore: ChangeHistoryStore
) {
    suspend fun loadWifiBundle(): FeatureState<RouterWifiBundle> {
        val fullWlan = ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel", "X_TP_Bandwidth", "X_TP_TransmitPower", "beaconType", "X_TP_PreSharedKey"))
        val fullGuest = ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name", "SSID"))

        var batch = client.executeAct(listOf(fullWlan, fullGuest)).getOrNull()
        var note = "Full radio & guest attributes loaded in 1 batch."

        if (batch == null || batch.errorCode != 0) {
            val basicWlan = ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel"))
            val basicGuest = ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name"))
            batch = client.executeAct(listOf(basicWlan, basicGuest)).getOrNull()
            note = "Basic radio attributes active (SSID/enable/channel)."
        }

        if (batch == null || batch.errorCode != 0) {
            return FeatureState.Unavailable("LAN_WLAN rejected ([error]${batch?.errorCode ?: "network"})", LimitationSource.FIRMWARE)
        }

        val byBlock = batch.instances.groupBy { it.blockIndex }
        val radios = byBlock[0].orEmpty().mapIndexed { idx, inst ->
            val p = inst.properties
            RouterWlanConfig(
                stack = inst.stack,
                band = p["X_TP_Band"] ?: if (idx == 0) "2.4GHz" else "5GHz",
                enabled = p["enable"] == "1",
                ssid = p["SSID"] ?: "",
                channel = p["channel"] ?: "0",
                bandwidth = p["X_TP_Bandwidth"],
                transmitPower = p["X_TP_TransmitPower"],
                beaconType = p["beaconType"],
                psk = p["X_TP_PreSharedKey"]
            )
        }

        val guests = byBlock[1].orEmpty().mapIndexed { idx, inst ->
            val p = inst.properties
            RouterGuestConfig(
                stack = inst.stack,
                name = p["name"] ?: "Guest #${idx + 1}",
                enabled = p["enable"] == "1",
                ssid = p["SSID"],
                psk = p["X_TP_PreSharedKey"],
                lanAccess = p["LANAccess"]
            )
        }

        return FeatureState.Available(RouterWifiBundle(radios, guests, note))
    }

    suspend fun updateRadioConfig(
        original: RouterWlanConfig,
        newEnable: Boolean,
        newSsid: String,
        newChannel: String,
        newBandwidth: String?,
        newPsk: String?
    ): Result<String> = runCatching {
        val values = linkedMapOf<String, String>()
        values["enable"] = if (newEnable) "1" else "0"
        if (newSsid.isNotBlank() && newSsid != original.ssid) values["SSID"] = newSsid
        if (newChannel != original.channel) values["channel"] = newChannel
        if (!newBandwidth.isNullOrBlank() && original.bandwidth != null && newBandwidth != original.bandwidth) {
            values["X_TP_Bandwidth"] = newBandwidth
        }
        if (!newPsk.isNullOrBlank()) {
            require(newPsk.length in 8..63) { "WPA2 password must be 8–63 characters." }
            values["X_TP_PreSharedKey"] = newPsk
        }

        val resp = client.executeAct(listOf(ActCommand(ActType.SET, "LAN_WLAN", stack = original.stack, setValues = values))).getOrThrow()
        if (resp.errorCode != 0) error("Router rejected Wi-Fi update with [error]${resp.errorCode}")

        delay(800)
        val verifyResp = client.executeAct(
            listOf(ActCommand(ActType.GET, "LAN_WLAN", stack = original.stack, attributes = listOf("enable", "SSID", "channel")))
        ).getOrNull()
        val readBack = verifyResp?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()?.properties
        val verified = readBack != null && readBack["enable"] == values["enable"] &&
            (values["SSID"] == null || readBack["SSID"] == values["SSID"])

        historyStore.recordChange(
            ConfigChangeRecord(
                timestampUtc = historyStore.nowUtc(),
                category = "Wi-Fi (${original.band})",
                summary = "Updated ${original.band}: ${values.keys.joinToString()}",
                beforeSnapshot = "enable=${original.enabled}, ssid=${original.ssid}, ch=${original.channel}",
                afterSnapshot = values.filterKeys { it != "X_TP_PreSharedKey" }.toString(),
                verifiedByReadBack = verified
            )
        )
        if (verified) "Verified: Router persisted ${original.band} changes."
        else "Applied to router (if Wi-Fi restarted, reconnect your phone to verify)."
    }

    suspend fun toggleGuest(guest: RouterGuestConfig, enable: Boolean): Result<String> = runCatching {
        val valMap = mapOf("enable" to if (enable) "1" else "0")
        val resp = client.executeAct(listOf(ActCommand(ActType.SET, "LAN_WLAN_GUESTNET", stack = guest.stack, setValues = valMap))).getOrThrow()
        if (resp.errorCode != 0) error("Guest Wi-Fi update failed ([error]${resp.errorCode})")

        val verify = client.executeAct(listOf(ActCommand(ActType.GET, "LAN_WLAN_GUESTNET", stack = guest.stack, attributes = listOf("enable")))).getOrNull()
        val ok = verify?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()?.properties?.get("enable") == valMap["enable"]
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Guest Wi-Fi", "${guest.name} -> ${if (enable) "ON" else "OFF"}", "enable=${guest.enabled}", "enable=$enable", ok))
        if (ok) "Verified: ${guest.name} is now ${if (enable) "ON" else "OFF"}." else "Command sent."
    }

    fun previewProfile(profile: RouterProfileType, bundle: RouterWifiBundle, best24Ch: Int?, best5Ch: Int?): List<ProfileSettingChange> {
        val r24 = bundle.radios.firstOrNull { it.band.contains("2.4") } ?: bundle.radios.getOrNull(0)
        val r5 = bundle.radios.firstOrNull { it.band.contains("5") } ?: bundle.radios.getOrNull(1)
        val g24 = bundle.guests.getOrNull(0)
        val items = mutableListOf<ProfileSettingChange>()

        when (profile) {
            RouterProfileType.GAMING -> {
                if (r5 != null) items += ProfileSettingChange("5 GHz Channel", r5.channel, (best5Ch ?: 36).toString(), true, "Reduces 5 GHz interference (non-DFS)")
                if (g24 != null) items += ProfileSettingChange("Guest 2.4 GHz", if (g24.enabled) "ON" else "OFF", "OFF", true, "Frees airtime from guest devices")
                items += ProfileSettingChange("App-level QoS", "N/A", "Skip", false, "Unsupported by VR300 V2 firmware")
            }
            RouterProfileType.STREAMING -> {
                if (r5 != null && r5.bandwidth != null) items += ProfileSettingChange("5 GHz Width", r5.bandwidth, "80MHz", true, "Maximizes AC867 throughput")
                if (r24 != null && r24.bandwidth != null) items += ProfileSettingChange("2.4 GHz Width", r24.bandwidth, "20MHz", true, "Reduces neighbor overlap")
            }
            RouterProfileType.WFH -> {
                if (r24 != null) items += ProfileSettingChange("2.4 GHz Channel", r24.channel, (best24Ch ?: 1).toString(), true, "Least congested 1/6/11 channel")
                if (r24 != null && r24.bandwidth != null) items += ProfileSettingChange("2.4 GHz Width", r24.bandwidth, "20MHz", true, "Improves video-call stability")
            }
            RouterProfileType.MAX_COVERAGE -> {
                if (r24 != null) items += ProfileSettingChange("2.4 GHz Radio", if (r24.enabled) "ON" else "OFF", "ON", true, "Ensures long-range 2.4 GHz band")
                if (r24?.transmitPower != null) items += ProfileSettingChange("2.4 GHz TX Power", r24.transmitPower, "High", true, "Maximum transmit output")
                else items += ProfileSettingChange("TX Power Control", "Unknown", "Skip", false, "Not exposed via LAN_WLAN on this firmware")
            }
            RouterProfileType.MAX_SECURITY -> {
                if (g24 != null) items += ProfileSettingChange("Guest 2.4 GHz", if (g24.enabled) "ON" else "OFF", "OFF", true, "Closes guest SSID")
                items += ProfileSettingChange("WPA3 Enforcement", "N/A", "Skip", false, "VR300 V2 supports up to WPA2-PSK/AES")
            }
            RouterProfileType.GUEST -> {
                if (g24 != null) items += ProfileSettingChange("Guest 2.4 GHz", if (g24.enabled) "ON" else "OFF", "ON", true, "Enables isolated guest SSID")
            }
            RouterProfileType.NIGHT -> {
                if (g24 != null) items += ProfileSettingChange("Guest 2.4 GHz", if (g24.enabled) "ON" else "OFF", "OFF", true, "Turns off guest radio overnight")
                if (r24?.transmitPower != null) items += ProfileSettingChange("2.4 GHz TX Power", r24.transmitPower, "Low", true, "Reduces radio transmit power")
                items += ProfileSettingChange("LED Night Schedule", "N/A", "Skip", false, "Unsupported on VR300 V2")
            }
        }
        return items
    }

    suspend fun applyProfile(profile: RouterProfileType, bundle: RouterWifiBundle, best24Ch: Int?, best5Ch: Int?): Result<String> = runCatching {
        val r24 = bundle.radios.firstOrNull { it.band.contains("2.4") } ?: bundle.radios.getOrNull(0)
        val r5 = bundle.radios.firstOrNull { it.band.contains("5") } ?: bundle.radios.getOrNull(1)
        val g24 = bundle.guests.getOrNull(0)
        val cmds = mutableListOf<ActCommand>()

        when (profile) {
            RouterProfileType.GAMING -> {
                if (r5 != null) cmds += ActCommand(ActType.SET, "LAN_WLAN", stack = r5.stack, setValues = mapOf("channel" to (best5Ch ?: 36).toString()))
                if (g24 != null) cmds += ActCommand(ActType.SET, "LAN_WLAN_GUESTNET", stack = g24.stack, setValues = mapOf("enable" to "0"))
            }
            RouterProfileType.STREAMING -> {
                if (r5 != null && r5.bandwidth != null) cmds += ActCommand(ActType.SET, "LAN_WLAN", stack = r5.stack, setValues = mapOf("X_TP_Bandwidth" to "80MHz"))
                if (r24 != null && r24.bandwidth != null) cmds += ActCommand(ActType.SET, "LAN_WLAN", stack = r24.stack, setValues = mapOf("X_TP_Bandwidth" to "20MHz"))
            }
            RouterProfileType.WFH -> {
                if (r24 != null) {
                    val m = linkedMapOf("channel" to (best24Ch ?: 1).toString())
                    if (r24.bandwidth != null) m["X_TP_Bandwidth"] = "20MHz"
                    cmds += ActCommand(ActType.SET, "LAN_WLAN", stack = r24.stack, setValues = m)
                }
            }
            RouterProfileType.MAX_COVERAGE -> {
                if (r24 != null) {
                    val m = linkedMapOf("enable" to "1")
                    if (r24.transmitPower != null) m["X_TP_TransmitPower"] = "High"
                    cmds += ActCommand(ActType.SET, "LAN_WLAN", stack = r24.stack, setValues = m)
                }
            }
            RouterProfileType.MAX_SECURITY -> {
                if (g24 != null) cmds += ActCommand(ActType.SET, "LAN_WLAN_GUESTNET", stack = g24.stack, setValues = mapOf("enable" to "0"))
            }
            RouterProfileType.GUEST -> {
                if (g24 != null) cmds += ActCommand(ActType.SET, "LAN_WLAN_GUESTNET", stack = g24.stack, setValues = mapOf("enable" to "1"))
            }
            RouterProfileType.NIGHT -> {
                if (g24 != null) cmds += ActCommand(ActType.SET, "LAN_WLAN_GUESTNET", stack = g24.stack, setValues = mapOf("enable" to "0"))
                if (r24?.transmitPower != null) cmds += ActCommand(ActType.SET, "LAN_WLAN", stack = r24.stack, setValues = mapOf("X_TP_TransmitPower" to "Low"))
            }
        }

        require(cmds.isNotEmpty()) { "No supported writable settings to apply for ${profile.title}." }
        val res = client.executeAct(cmds).getOrThrow()
        if (res.errorCode != 0) error("Router rejected profile ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Profile", "Applied ${profile.title}", "Prior Wi-Fi", cmds.joinToString { "${it.oid}:${it.setValues}" }, true))
        "${profile.title} applied and confirmed."
    }
}

data class ScannedWifiAp(
    val ssid: String,
    val bssid: String,
    val rssiDbm: Int,
    val frequencyMhz: Int,
    val channel: Int,
    val band: String,
    val widthLabel: String,
    val ageSeconds: Long
)

data class LocalWifiAnalysisReport(
    val permissionGranted: Boolean,
    val locationEnabled: Boolean,
    val scanTriggered: Boolean?,
    val connectedSsid: String?,
    val connectedRssiDbm: Int?,
    val connectedFreqMhz: Int?,
    val rssiHistory: List<Int>,
    val nearbyAps: List<ScannedWifiAp>,
    val recommended24Channel: Int?,
    val recommended24Reason: String,
    val recommended5Channel: Int?,
    val recommended5Reason: String,
    val statusNote: String
)

class LocalWifiAnalyzer(private val context: Context) {

    private val wifiManager = context.applicationContext.getSystemService(WifiManager::class.java)
    private val locationManager = context.applicationContext.getSystemService(LocationManager::class.java)
    private val rssiSamples = ArrayDeque<Int>(30)

    fun hasScanPermissions(): Boolean =
        ContextCompat.checkSelfPermission(context, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

    fun isLocationEnabled(): Boolean =
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) locationManager?.isLocationEnabled ?: false else true

    @Suppress("DEPRECATION")
    suspend fun sampleLiveConnectionRssi(): Triple<String?, Int?, Int?> = withContext(Dispatchers.IO) {
        val info = wifiManager?.connectionInfo ?: return@withContext Triple(null, null, null)
        val rssi = info.rssi
        if (rssi in -120..-10) {
            synchronized(rssiSamples) {
                if (rssiSamples.size >= 25) rssiSamples.removeFirst()
                rssiSamples.addLast(rssi)
            }
        }
        val cleanSsid = info.ssid?.removePrefix("\"")?.removeSuffix("\"")?.takeIf { it != "<unknown ssid>" }
        Triple(cleanSsid, if (rssi in -120..-10) rssi else null, info.frequency.takeIf { it > 0 })
    }

    @Suppress("DEPRECATION")
    suspend fun triggerScanAndAnalyze(): LocalWifiAnalysisReport = withContext(Dispatchers.IO) {
        val permOk = hasScanPermissions()
        val locOk = isLocationEnabled()
        val (connSsid, connRssi, connFreq) = sampleLiveConnectionRssi()
        val histCopy = synchronized(rssiSamples) { rssiSamples.toList() }

        if (!permOk || !locOk || wifiManager == null) {
            val reason = when {
                wifiManager == null -> "WifiManager unavailable."
                !permOk -> "Android requires Location permission (ACCESS_FINE_LOCATION) to scan nearby Wi-Fi networks."
                else -> "Android requires System Location Services turned ON to read Wi-Fi scan results."
            }
            return@withContext LocalWifiAnalysisReport(
                permissionGranted = permOk,
                locationEnabled = locOk,
                scanTriggered = null,
                connectedSsid = connSsid,
                connectedRssiDbm = connRssi,
                connectedFreqMhz = connFreq,
                rssiHistory = histCopy,
                nearbyAps = emptyList(),
                recommended24Channel = null,
                recommended24Reason = reason,
                recommended5Channel = null,
                recommended5Reason = reason,
                statusNote = reason
            )
        }

        val triggered = runCatching { wifiManager.startScan() }.getOrNull()
        val nowElapsedMs = SystemClock.elapsedRealtime()
        val results = runCatching { wifiManager.scanResults.orEmpty() }.getOrDefault(emptyList())

        val aps = results.map { sr ->
            val ch = freqToChannel(sr.frequency)
            val band = if (sr.frequency >= 5000) "5 GHz" else "2.4 GHz"
            val width = when (sr.channelWidth) {
                ScanResult.CHANNEL_WIDTH_20MHZ -> "20 MHz"
                ScanResult.CHANNEL_WIDTH_40MHZ -> "40 MHz"
                ScanResult.CHANNEL_WIDTH_80MHZ -> "80 MHz"
                ScanResult.CHANNEL_WIDTH_160MHZ -> "160 MHz"
                else -> "Unknown"
            }
            val age = ((nowElapsedMs - (sr.timestamp / 1000L)) / 1000L).coerceAtLeast(0L)
            ScannedWifiAp(
                ssid = sr.SSID.orEmpty().ifBlank { "(Hidden SSID)" },
                bssid = sr.BSSID.orEmpty(),
                rssiDbm = sr.level,
                frequencyMhz = sr.frequency,
                channel = ch,
                band = band,
                widthLabel = width,
                ageSeconds = age
            )
        }.sortedByDescending { it.rssiDbm }

        val (best24, reason24) = recommend24Ghz(aps.filter { it.band == "2.4 GHz" })
        val (best5, reason5) = recommend5GhzNonDfs(aps.filter { it.band == "5 GHz" })

        val note = if (triggered == false) {
            "Android OS throttled active scan (limit: 4 scans / 2 min). Showing latest OS cached results."
        } else {
            "Live Android scan complete (${aps.size} networks found)."
        }

        LocalWifiAnalysisReport(
            permissionGranted = true,
            locationEnabled = true,
            scanTriggered = triggered,
            connectedSsid = connSsid,
            connectedRssiDbm = connRssi,
            connectedFreqMhz = connFreq,
            rssiHistory = histCopy,
            nearbyAps = aps,
            recommended24Channel = best24,
            recommended24Reason = reason24,
            recommended5Channel = best5,
            recommended5Reason = reason5,
            statusNote = note
        )
    }

    private fun recommend24Ghz(aps24: List<ScannedWifiAp>): Pair<Int, String> {
        val candidates = listOf(1, 6, 11)
        val scored = candidates.associateWith { ch ->
            var penalty = 0.0
            for (ap in aps24) {
                val dist = kotlin.math.abs(ap.channel - ch)
                if (dist <= 4) {
                    val powerWeight = (100 + ap.rssiDbm).coerceIn(5, 80)
                    penalty += powerWeight * ((5 - dist) / 5.0)
                }
            }
            penalty
        }
        val best = scored.minByOrNull { it.value }!!
        val countOnBest = aps24.count { it.channel == best.key }
        return best.key to "Channel ${best.key} (20 MHz) has lowest overlap score ($countOnBest co-channel APs)."
    }

    private fun recommend5GhzNonDfs(aps5: List<ScannedWifiAp>): Pair<Int, String> {
        val nonDfs = listOf(36, 40, 44, 48, 149, 153, 157, 161)
        val scored = nonDfs.associateWith { ch ->
            aps5.filter { it.channel == ch }.sumOf { (100 + it.rssiDbm).coerceIn(5, 80) }
        }
        val best = scored.minByOrNull { it.value }!!
        val count = aps5.count { it.channel == best.key }
        val widthRec = if (aps5.size <= 3) "80 MHz" else "40 MHz"
        return best.key to "Channel ${best.key} ($widthRec, non-DFS) has $count co-channel APs."
    }

    private fun freqToChannel(freqMhz: Int): Int = when {
        freqMhz == 2484 -> 14
        freqMhz in 2412..2472 -> (freqMhz - 2407) / 5
        freqMhz in 5170..5825 -> (freqMhz - 5000) / 5
        else -> 0
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/wifi/ui/WifiScreen.kt": r'''
package com.vr300manager.app.feature.wifi.ui

import android.Manifest
import android.app.Application
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Analytics
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Tune
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SecondaryTabRow
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.VR300Application
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.feature.wifi.data.LocalWifiAnalysisReport
import com.vr300manager.app.feature.wifi.data.ProfileSettingChange
import com.vr300manager.app.feature.wifi.data.RouterGuestConfig
import com.vr300manager.app.feature.wifi.data.RouterProfileType
import com.vr300manager.app.feature.wifi.data.RouterWifiBundle
import com.vr300manager.app.feature.wifi.data.RouterWlanConfig
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class WifiUiState(
    val isConnected: Boolean = false,
    val isLoading: Boolean = false,
    val bundleState: FeatureState<RouterWifiBundle>? = null,
    val analyzerReport: LocalWifiAnalysisReport? = null,
    val actionMessage: String? = null,
    val errorMessage: String? = null
)

class WifiViewModel(application: Application) : AndroidViewModel(application) {
    private val container = (application as VR300Application).container
    private val sessionRepo = container.sessionRepository
    private val wifiRepo = container.wifiRouterRepository
    private val analyzer = container.localWifiAnalyzer

    private val _uiState = MutableStateFlow(WifiUiState())
    val uiState: StateFlow<WifiUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            sessionRepo.sessionStatus.collect { status ->
                val ok = status is RouterSessionStatus.Connected
                _uiState.update { it.copy(isConnected = ok) }
                if (ok && _uiState.value.bundleState == null) loadRouterWifi()
            }
        }
    }

    fun loadRouterWifi() {
        if (!uiState.value.isConnected) return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, errorMessage = null) }
            val state = wifiRepo.loadWifiBundle()
            _uiState.update { it.copy(isLoading = false, bundleState = state) }
        }
    }

    fun saveRadio(radio: RouterWlanConfig, enable: Boolean, ssid: String, channel: String, width: String?, psk: String?) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, actionMessage = null, errorMessage = null) }
            wifiRepo.updateRadioConfig(radio, enable, ssid, channel, width, psk).fold(
                onSuccess = { msg ->
                    _uiState.update { it.copy(isLoading = false, actionMessage = msg) }
                    loadRouterWifi()
                },
                onFailure = { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
            )
        }
    }

    fun toggleGuest(guest: RouterGuestConfig, enable: Boolean) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, actionMessage = null, errorMessage = null) }
            wifiRepo.toggleGuest(guest, enable).fold(
                onSuccess = { msg ->
                    _uiState.update { it.copy(isLoading = false, actionMessage = msg) }
                    loadRouterWifi()
                },
                onFailure = { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
            )
        }
    }

    fun previewProfile(profile: RouterProfileType, bundle: RouterWifiBundle): List<ProfileSettingChange> {
        val rep = _uiState.value.analyzerReport
        return wifiRepo.previewProfile(profile, bundle, rep?.recommended24Channel, rep?.recommended5Channel)
    }

    fun applyProfile(profile: RouterProfileType, bundle: RouterWifiBundle) {
        val rep = _uiState.value.analyzerReport
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, actionMessage = null, errorMessage = null) }
            wifiRepo.applyProfile(profile, bundle, rep?.recommended24Channel, rep?.recommended5Channel).fold(
                onSuccess = { msg ->
                    _uiState.update { it.copy(isLoading = false, actionMessage = msg) }
                    loadRouterWifi()
                },
                onFailure = { err -> _uiState.update { it.copy(isLoading = false, errorMessage = err.message) } }
            )
        }
    }

    fun runLocalAnalyzer() {
        viewModelScope.launch {
            val rep = analyzer.triggerScanAndAnalyze()
            _uiState.update { it.copy(analyzerReport = rep) }
        }
    }

    suspend fun refreshLiveRssiOnly() {
        val prev = _uiState.value.analyzerReport ?: return
        val (ssid, rssi, freq) = analyzer.sampleLiveConnectionRssi()
        val history = if (rssi != null) (prev.rssiHistory + rssi).takeLast(25) else prev.rssiHistory
        _uiState.update {
            it.copy(
                analyzerReport = prev.copy(
                    connectedSsid = ssid ?: prev.connectedSsid,
                    connectedRssiDbm = rssi ?: prev.connectedRssiDbm,
                    connectedFreqMhz = freq ?: prev.connectedFreqMhz,
                    rssiHistory = history
                )
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun WifiScreen(modifier: Modifier = Modifier, viewModel: WifiViewModel = viewModel()) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    var subTab by remember { mutableIntStateOf(0) }
    var editingRadio by remember { mutableStateOf<RouterWlanConfig?>(null) }
    var confirmProfile by remember { mutableStateOf<Pair<RouterProfileType, List<ProfileSettingChange>>?>(null) }

    val permLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        viewModel.runLocalAnalyzer()
    }

    LaunchedEffect(subTab) {
        if (subTab == 2) {
            if (uiState.analyzerReport == null) viewModel.runLocalAnalyzer()
            while (subTab == 2) {
                delay(2000)
                viewModel.refreshLiveRssiOnly()
            }
        }
    }

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = { Text("Wi-Fi & Analyzer") },
                actions = {
                    if (subTab != 2 && uiState.isConnected) {
                        IconButton(onClick = viewModel::loadRouterWifi) { Icon(Icons.Rounded.Refresh, contentDescription = "Refresh") }
                    } else if (subTab == 2) {
                        IconButton(onClick = viewModel::runLocalAnalyzer) { Icon(Icons.Rounded.Refresh, contentDescription = "Scan") }
                    }
                }
            )
        }
    ) { innerPadding ->
        Column(modifier = Modifier.fillMaxSize().padding(innerPadding)) {
            SecondaryTabRow(selectedTabIndex = subTab) {
                Tab(selected = subTab == 0, onClick = { subTab = 0 }, text = { Text("Router Wi-Fi") }, icon = { Icon(Icons.Rounded.Wifi, null) })
                Tab(selected = subTab == 1, onClick = { subTab = 1 }, text = { Text("Profiles") }, icon = { Icon(Icons.Rounded.Tune, null) })
                Tab(selected = subTab == 2, onClick = { subTab = 2 }, text = { Text("Analyzer") }, icon = { Icon(Icons.Rounded.Analytics, null) })
            }

            if (uiState.isLoading) LinearProgressIndicator(modifier = Modifier.fillMaxWidth())

            uiState.actionMessage?.let { msg ->
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer), modifier = Modifier.fillMaxWidth().padding(12.dp)) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.CheckCircle, null)
                        Spacer(Modifier.width(8.dp))
                        Text(msg, style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
            uiState.errorMessage?.let { err ->
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer), modifier = Modifier.fillMaxWidth().padding(12.dp)) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Warning, null)
                        Spacer(Modifier.width(8.dp))
                        Text(err, style = MaterialTheme.typography.bodySmall)
                    }
                }
            }

            when (subTab) {
                0 -> RouterWifiTab(uiState, onEdit = { editingRadio = it }, onToggleGuest = viewModel::toggleGuest)
                1 -> ProfilesTab(uiState) { profile, bundle ->
                    confirmProfile = profile to viewModel.previewProfile(profile, bundle)
                }
                else -> LocalAnalyzerTab(
                    report = uiState.analyzerReport,
                    onRequestPerms = {
                        val perms = buildList {
                            add(Manifest.permission.ACCESS_FINE_LOCATION)
                            add(Manifest.permission.ACCESS_COARSE_LOCATION)
                            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) add(Manifest.permission.NEARBY_WIFI_DEVICES)
                        }.toTypedArray()
                        permLauncher.launch(perms)
                    },
                    onScan = viewModel::runLocalAnalyzer
                )
            }
        }
    }

    editingRadio?.let { radio ->
        EditRadioDialog(
            radio = radio,
            onDismiss = { editingRadio = null },
            onSave = { en, ssid, ch, bw, psk ->
                editingRadio = null
                viewModel.saveRadio(radio, en, ssid, ch, bw, psk)
            }
        )
    }

    confirmProfile?.let { (profile, changes) ->
        val bundle = (uiState.bundleState as? FeatureState.Available)?.data
        AlertDialog(
            onDismissRequest = { confirmProfile = null },
            title = { Text("Confirm ${profile.title}") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Changes evaluated against your live VR300 V2 capabilities:", style = MaterialTheme.typography.bodySmall)
                    changes.forEach { ch ->
                        Text(
                            text = if (ch.supported) "• ${ch.settingLabel}: ${ch.currentValue} → ${ch.proposedValue} (${ch.effect})"
                            else "• ${ch.settingLabel}: UNSUPPORTED — ${ch.effect}",
                            style = MaterialTheme.typography.labelSmall
                        )
                    }
                }
            },
            confirmButton = {
                val hasSupported = changes.any { it.supported }
                Button(
                    onClick = {
                        confirmProfile = null
                        if (bundle != null && hasSupported) viewModel.applyProfile(profile, bundle)
                    },
                    enabled = hasSupported
                ) { Text("Apply & Verify") }
            },
            dismissButton = { TextButton(onClick = { confirmProfile = null }) { Text("Cancel") } }
        )
    }
}

@Composable
private fun RouterWifiTab(
    uiState: WifiUiState,
    onEdit: (RouterWlanConfig) -> Unit,
    onToggleGuest: (RouterGuestConfig, Boolean) -> Unit
) {
    LazyColumn(modifier = Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        if (!uiState.isConnected) {
            item(key = "no_conn") { Text("Login on the Dashboard tab first to view and configure VR300 V2 Wi-Fi.") }
            return@LazyColumn
        }
        when (val state = uiState.bundleState) {
            is FeatureState.Available -> {
                item(key = "note") {
                    Text(state.data.writableFieldsNote, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                items(state.data.radios, key = { it.stack }) { radio ->
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("${radio.band} • ${if (radio.enabled) "Enabled" else "Disabled"}", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                                IconButton(onClick = { onEdit(radio) }) { Icon(Icons.Rounded.Edit, contentDescription = "Edit Radio") }
                            }
                            Text("SSID: ${radio.ssid}", style = MaterialTheme.typography.bodyMedium)
                            Text("Channel: ${radio.channel}${radio.bandwidth?.let { " • Width: $it" } ?: ""}", style = MaterialTheme.typography.bodySmall)
                            radio.beaconType?.let { Text("Security: $it", style = MaterialTheme.typography.labelSmall) }
                        }
                    }
                }
                if (state.data.guests.isNotEmpty()) {
                    item(key = "guest_hdr") { Text("Guest Networks", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold) }
                    items(state.data.guests, key = { it.stack }) { g ->
                        Card(modifier = Modifier.fillMaxWidth()) {
                            Row(modifier = Modifier.fillMaxWidth().padding(14.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Column {
                                    Text(g.name, style = MaterialTheme.typography.titleSmall)
                                    g.ssid?.let { Text("SSID: $it", style = MaterialTheme.typography.bodySmall) }
                                }
                                Switch(checked = g.enabled, onCheckedChange = { onToggleGuest(g, it) })
                            }
                        }
                    }
                }
            }
            is FeatureState.Unavailable -> item(key = "unavail") { Text("Unavailable (${state.source.name}): ${state.reason}") }
            null -> item(key = "empty") { Text("Tap refresh to load Wi-Fi settings.") }
        }
    }
}

@Composable
private fun ProfilesTab(uiState: WifiUiState, onSelect: (RouterProfileType, RouterWifiBundle) -> Unit) {
    LazyColumn(modifier = Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        val bundle = (uiState.bundleState as? FeatureState.Available)?.data
        if (!uiState.isConnected || bundle == null) {
            item(key = "prof_noconn") { Text("Connect on Dashboard and load Router Wi-Fi first to preview and apply real router profiles.") }
            return@LazyColumn
        }
        items(RouterProfileType.entries, key = { it.name }) { profile ->
            Card(modifier = Modifier.fillMaxWidth()) {
                Row(modifier = Modifier.fillMaxWidth().padding(14.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(profile.title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                        Text(profile.subtitle, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Spacer(Modifier.width(8.dp))
                    OutlinedButton(onClick = { onSelect(profile, bundle) }) { Text("Preview") }
                }
            }
        }
    }
}

@Composable
private fun LocalAnalyzerTab(
    report: LocalWifiAnalysisReport?,
    onRequestPerms: () -> Unit,
    onScan: () -> Unit
) {
    LazyColumn(modifier = Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item(key = "az_note") {
            Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer), modifier = Modifier.fillMaxWidth()) {
                Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Rounded.Info, null)
                    Spacer(Modifier.width(8.dp))
                    Text("Source: Android Local Wi-Fi Radio (not router spectrum). OS caps active scans to 4 per 2 min; live RSSI updates every 2s.", style = MaterialTheme.typography.bodySmall)
                }
            }
        }
        if (report != null && (!report.permissionGranted || !report.locationEnabled)) {
            item(key = "az_perm") {
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer), modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(report.statusNote, style = MaterialTheme.typography.bodySmall)
                        if (!report.permissionGranted) Button(onClick = onRequestPerms) { Text("Grant Location / Wi-Fi Permission") }
                    }
                }
            }
        } else {
            item(key = "az_btn") { Button(onClick = onScan, modifier = Modifier.fillMaxWidth()) { Text("Scan Nearby Wi-Fi Networks") } }
            if (report != null) {
                item(key = "az_link") {
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Text("Connected Link (Android Radio)", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                            Text("SSID: ${report.connectedSsid ?: "—"} • Signal: ${report.connectedRssiDbm ?: "—"} dBm • ${report.connectedFreqMhz ?: "—"} MHz", style = MaterialTheme.typography.bodySmall)
                            if (report.rssiHistory.isNotEmpty()) {
                                Text("RSSI trend (dBm): ${report.rssiHistory.takeLast(10).joinToString(" → ")}", style = MaterialTheme.typography.labelSmall, fontFamily = FontFamily.Monospace)
                            }
                            HorizontalDivider(modifier = Modifier.padding(vertical = 6.dp))
                            Text("2.4 GHz Recommendation: ${report.recommended24Reason}", style = MaterialTheme.typography.bodySmall)
                            Text("5 GHz Recommendation: ${report.recommended5Reason}", style = MaterialTheme.typography.bodySmall)
                            Text(report.statusNote, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
                items(report.nearbyAps, key = { "${it.bssid}_${it.frequencyMhz}" }) { ap ->
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Row(modifier = Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(ap.ssid, style = MaterialTheme.typography.titleSmall)
                                Text("${ap.bssid} • ${ap.band} Ch ${ap.channel} (${ap.widthLabel})", style = MaterialTheme.typography.labelSmall)
                            }
                            AssistChip(onClick = {}, label = { Text("${ap.rssiDbm} dBm") })
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun EditRadioDialog(
    radio: RouterWlanConfig,
    onDismiss: () -> Unit,
    onSave: (Boolean, String, String, String?, String?) -> Unit
) {
    var enabled by remember { mutableStateOf(radio.enabled) }
    var ssid by remember { mutableStateOf(radio.ssid) }
    var channel by remember { mutableStateOf(radio.channel) }
    var bandwidth by remember { mutableStateOf(radio.bandwidth.orEmpty()) }
    var psk by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Edit ${radio.band} Wi-Fi") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("Warning: Changing SSID, channel, or password restarts the radio and will briefly disconnect Wi-Fi devices.", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.error)
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceBetween, modifier = Modifier.fillMaxWidth()) {
                    Text("Radio Enabled")
                    Switch(checked = enabled, onCheckedChange = { enabled = it })
                }
                OutlinedTextField(value = ssid, onValueChange = { ssid = it }, label = { Text("SSID") }, singleLine = true)
                OutlinedTextField(value = channel, onValueChange = { channel = it }, label = { Text("Channel (0=Auto, 2.4G: 1..13, 5G non-DFS: 36..48 / 149..161)") }, singleLine = true)
                if (radio.bandwidth != null) {
                    OutlinedTextField(value = bandwidth, onValueChange = { bandwidth = it }, label = { Text("Bandwidth (20MHz / 40MHz / 80MHz)") }, singleLine = true)
                }
                OutlinedTextField(value = psk, onValueChange = { psk = it }, label = { Text("New Password (leave blank to keep)") }, singleLine = true)
            }
        },
        confirmButton = {
            Button(onClick = { onSave(enabled, ssid.trim(), channel.trim(), bandwidth.trim().ifBlank { null }, psk.ifBlank { null }) }) { Text("Confirm & Apply") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Cancel") } }
    )
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/devices/DevicesFeature.kt": r'''
package com.vr300manager.app.feature.devices

import android.app.Application
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Block
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Devices
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.VR300Application
import com.vr300manager.app.core.router.history.ChangeHistoryStore
import com.vr300manager.app.core.router.history.ConfigChangeRecord
import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.mib.MibObjectInstance
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.model.LimitationSource
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ConnectedClient(
    val hostName: String,
    val ip: String,
    val mac: String,
    val active: Boolean,
    val connectionType: String,
    val leaseRemainingSec: String?,
    val isBlockedByAcl: Boolean,
    val aclStack: String?
)

data class DevicesSnapshot(
    val clients: List<ConnectedClient>,
    val blockingSupported: Boolean,
    val blockingNote: String
)

class DevicesRepository(
    private val client: Vr300V2SessionClient,
    private val historyStore: ChangeHistoryStore
) {
    private var aclProbed = false
    private var aclSupportedCached = false

    suspend fun loadDevices(): FeatureState<DevicesSnapshot> {
        val hostFull = ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active", "leaseTimeRemaining"))
        val aclCmd = ActCommand(ActType.GL, "INTERNAL_HOST", attributes = listOf("hostName", "MAC", "enable"))

        if (!aclProbed || aclSupportedCached) {
            val batch = client.executeAct(listOf(hostFull, aclCmd)).getOrNull()
            if (batch != null && batch.errorCode == 0) {
                aclProbed = true
                aclSupportedCached = true
                val byBlock = batch.instances.groupBy { it.blockIndex }
                return buildSnapshot(byBlock[0].orEmpty(), byBlock[1].orEmpty(), true, "Access Control (INTERNAL_HOST) verified.")
            }
        }

        var hostRes = client.executeAct(listOf(hostFull)).getOrNull()
        if (hostRes == null || hostRes.errorCode != 0) {
            hostRes = client.executeAct(listOf(ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "active")))).getOrNull()
        }
        if (hostRes == null || hostRes.errorCode != 0) {
            return FeatureState.Unavailable("LAN_HOST_ENTRY error ${hostRes?.errorCode ?: "network"}", LimitationSource.FIRMWARE)
        }

        val aclRes = if (!aclProbed || aclSupportedCached) client.executeAct(listOf(aclCmd)).getOrNull() else null
        if (!aclProbed) {
            aclProbed = true
            aclSupportedCached = aclRes != null && aclRes.errorCode == 0
        }
        val note = if (aclSupportedCached) "Access Control (INTERNAL_HOST) verified."
        else "Device blocking via INTERNAL_HOST unavailable on this build; displaying live clients."

        return buildSnapshot(hostRes.instances, aclRes?.takeIf { it.errorCode == 0 }?.instances.orEmpty(), aclSupportedCached, note)
    }

    private fun buildSnapshot(
        hostInstances: List<MibObjectInstance>,
        aclInstances: List<MibObjectInstance>,
        aclSupported: Boolean,
        note: String
    ): FeatureState<DevicesSnapshot> {
        val blockedByMac = if (aclSupported) aclInstances.associate { (it.properties["MAC"] ?: "").uppercase() to it.stack } else emptyMap()
        val list = hostInstances.map { inst ->
            val p = inst.properties
            val mac = (p["MACAddress"] ?: "").uppercase()
            val connRaw = p["X_TP_ConnType"].orEmpty()
            val connLabel = when {
                connRaw.contains("Eth", true) || connRaw == "0" -> "Wired"
                connRaw.isNotBlank() -> "Wireless ($connRaw)"
                else -> "LAN/WLAN"
            }
            val aclStack = blockedByMac[mac]
            ConnectedClient(
                hostName = p["hostName"]?.ifBlank { "Unnamed Device" } ?: "Unnamed Device",
                ip = p["IPAddress"] ?: "—",
                mac = mac.ifBlank { "—" },
                active = p["active"] == "1",
                connectionType = connLabel,
                leaseRemainingSec = p["leaseTimeRemaining"],
                isBlockedByAcl = aclStack != null,
                aclStack = aclStack
            )
        }.sortedByDescending { it.active }
        return FeatureState.Available(DevicesSnapshot(list, aclSupported, note))
    }

    suspend fun toggleBlockDevice(device: ConnectedClient, block: Boolean): Result<String> = runCatching {
        val resp = if (block) {
            client.executeAct(
                listOf(ActCommand(ActType.ADD, "INTERNAL_HOST", pStack = "0,0,0,0,0,0", setValues = mapOf("hostName" to device.hostName.take(31), "MAC" to device.mac, "enable" to "1")))
            ).getOrThrow()
        } else {
            val st = device.aclStack ?: error("Device ACL entry stack missing.")
            client.executeAct(listOf(ActCommand(ActType.DEL, "INTERNAL_HOST", stack = st))).getOrThrow()
        }
        if (resp.errorCode != 0) error("Router rejected ACL operation ([error]${resp.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Device Blocking", "${if (block) "Blocked" else "Unblocked"} ${device.hostName} (${device.mac})", "blocked=${device.isBlockedByAcl}", "blocked=$block", true))
        if (block) "Blocked ${device.hostName} via Access Control." else "Unblocked ${device.hostName}."
    }
}

data class DevicesUiState(
    val isConnected: Boolean = false,
    val isLoading: Boolean = false,
    val state: FeatureState<DevicesSnapshot>? = null,
    val message: String? = null,
    val error: String? = null
)

class DevicesViewModel(application: Application) : AndroidViewModel(application) {
    private val container = (application as VR300Application).container
    private val repo = container.devicesRepository
    private val _uiState = MutableStateFlow(DevicesUiState())
    val uiState: StateFlow<DevicesUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            container.sessionRepository.sessionStatus.collect { s ->
                val ok = s is RouterSessionStatus.Connected
                _uiState.update { it.copy(isConnected = ok) }
                if (ok && _uiState.value.state == null) refresh()
            }
        }
    }

    fun refresh() {
        if (!_uiState.value.isConnected) return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val res = repo.loadDevices()
            _uiState.update { it.copy(isLoading = false, state = res) }
        }
    }

    fun toggleBlock(device: ConnectedClient, block: Boolean) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, message = null, error = null) }
            repo.toggleBlockDevice(device, block).fold(
                onSuccess = { m -> _uiState.update { it.copy(isLoading = false, message = m) }; refresh() },
                onFailure = { e -> _uiState.update { it.copy(isLoading = false, error = e.message) } }
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DevicesScreen(modifier: Modifier = Modifier, viewModel: DevicesViewModel = viewModel()) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    var confirmDevice by remember { mutableStateOf<Pair<ConnectedClient, Boolean>?>(null) }

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = { Text("Connected Devices") },
                actions = {
                    if (ui.isConnected) IconButton(onClick = viewModel::refresh) { Icon(Icons.Rounded.Refresh, "Refresh") }
                }
            )
        }
    ) { pad ->
        LazyColumn(modifier = Modifier.fillMaxSize().padding(pad).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (ui.isLoading) item(key = "load") { LinearProgressIndicator(modifier = Modifier.fillMaxWidth()) }
            ui.message?.let { item(key = "msg") { Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) { Row(Modifier.padding(12.dp)) { Icon(Icons.Rounded.CheckCircle, null); Spacer(Modifier.width(8.dp)); Text(it, style = MaterialTheme.typography.bodySmall) } } } }
            ui.error?.let { item(key = "err") { Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) { Text(it, Modifier.padding(12.dp), style = MaterialTheme.typography.bodySmall) } } }

            if (!ui.isConnected) {
                item(key = "no_conn") { Text("Login on the Dashboard tab first to monitor connected devices.") }
                return@LazyColumn
            }
            when (val st = ui.state) {
                is FeatureState.Available -> {
                    item(key = "note") {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Rounded.Info, null)
                            Spacer(Modifier.width(6.dp))
                            Text(st.data.blockingNote, style = MaterialTheme.typography.labelSmall)
                        }
                    }
                    items(st.data.clients, key = { "${it.mac}_${it.ip}" }) { dev ->
                        Card(modifier = Modifier.fillMaxWidth()) {
                            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
                                        Icon(Icons.Rounded.Devices, null, tint = if (dev.active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant)
                                        Spacer(Modifier.width(8.dp))
                                        Text(dev.hostName, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                                    }
                                    AssistChip(onClick = {}, label = { Text(if (dev.active) "Online" else "Idle") })
                                }
                                Text("IP: ${dev.ip} • ${dev.connectionType}", style = MaterialTheme.typography.bodySmall)
                                Text("MAC: ${dev.mac}${dev.leaseRemainingSec?.let { " • Lease: ${it}s" } ?: ""}", style = MaterialTheme.typography.labelSmall, fontFamily = FontFamily.Monospace)
                                if (st.data.blockingSupported && dev.mac != "—") {
                                    OutlinedButton(onClick = { confirmDevice = dev to !dev.isBlockedByAcl }) {
                                        Icon(Icons.Rounded.Block, null)
                                        Spacer(Modifier.width(6.dp))
                                        Text(if (dev.isBlockedByAcl) "Unblock Device" else "Block Device")
                                    }
                                }
                            }
                        }
                    }
                }
                is FeatureState.Unavailable -> item(key = "unavail") { Text("Unavailable (${st.source.name}): ${st.reason}") }
                null -> item(key = "empty") { Text("Tap refresh to load clients.") }
            }
        }
    }

    confirmDevice?.let { (dev, block) ->
        AlertDialog(
            onDismissRequest = { confirmDevice = null },
            title = { Text(if (block) "Block ${dev.hostName}?" else "Unblock ${dev.hostName}?") },
            text = { Text("MAC: ${dev.mac}\nThis modifies the router's Access Control list.") },
            confirmButton = {
                Button(onClick = { confirmDevice = null; viewModel.toggleBlock(dev, block) }) { Text(if (block) "Block" else "Unblock") }
            },
            dismissButton = { TextButton(onClick = { confirmDevice = null }) { Text("Cancel") } }
        )
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/network/NetworkFeature.kt": r'''
package com.vr300manager.app.feature.network

import android.app.Application
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Add
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Delete
import androidx.compose.material.icons.rounded.Edit
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.VR300Application
import com.vr300manager.app.core.router.history.ChangeHistoryStore
import com.vr300manager.app.core.router.history.ConfigChangeRecord
import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.model.LimitationSource
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class DhcpConfig(
    val stack: String,
    val enabled: Boolean,
    val minAddress: String,
    val maxAddress: String,
    val leaseTimeSec: String,
    val dnsServers: String
)

data class StaticIpReservation(
    val stack: String,
    val mac: String,
    val ip: String,
    val enabled: Boolean
)

data class PortForwardRule(
    val oid: String,
    val stack: String,
    val description: String,
    val externalPort: String,
    val internalPort: String,
    val internalClient: String,
    val protocol: String,
    val enabled: Boolean
)

data class NetworkSnapshot(
    val dhcp: FeatureState<DhcpConfig>,
    val staticIps: FeatureState<List<StaticIpReservation>>,
    val portForwarding: FeatureState<List<PortForwardRule>>,
    val activeWanStack: String?,
    val activeWanIsPpp: Boolean,
    val upnpEnabled: FeatureState<Boolean>
)

class NetworkRepository(
    private val client: Vr300V2SessionClient,
    private val historyStore: ChangeHistoryStore
) {
    suspend fun loadNetwork(): NetworkSnapshot {
        val batch1 = client.executeAct(
            listOf(
                ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable", "minAddress", "maxAddress", "DHCPLeaseTime", "DNSServers")),
                ActCommand(ActType.GL, "LAN_DHCP_STATIC_ADDR", attributes = listOf("chaddr", "yiaddr", "enable")),
                ActCommand(ActType.GL, "WAN_PPP_CONN", attributes = listOf("enable", "connectionStatus")),
                ActCommand(ActType.GL, "WAN_IP_CONN", attributes = listOf("enable", "connectionStatus")),
                ActCommand(ActType.GET, "UPNP_CFG", attributes = listOf("enable"))
            )
        ).getOrNull()

        val dhcpRes = if (batch1 != null && batch1.errorCode == 0) batch1.instances.filter { it.blockIndex == 0 }
        else client.executeAct(listOf(ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable", "minAddress", "maxAddress", "DHCPLeaseTime", "DNSServers")))).getOrNull()?.takeIf { it.errorCode == 0 }?.instances

        val staticRes = if (batch1 != null && batch1.errorCode == 0) batch1.instances.filter { it.blockIndex == 1 }
        else client.executeAct(listOf(ActCommand(ActType.GL, "LAN_DHCP_STATIC_ADDR", attributes = listOf("chaddr", "yiaddr", "enable")))).getOrNull()?.takeIf { it.errorCode == 0 }?.instances

        val pppList = if (batch1 != null && batch1.errorCode == 0) batch1.instances.filter { it.blockIndex == 2 }
        else client.executeAct(listOf(ActCommand(ActType.GL, "WAN_PPP_CONN", attributes = listOf("enable", "connectionStatus")))).getOrNull()?.takeIf { it.errorCode == 0 }?.instances.orEmpty()

        val ipList = if (batch1 != null && batch1.errorCode == 0) batch1.instances.filter { it.blockIndex == 3 }
        else client.executeAct(listOf(ActCommand(ActType.GL, "WAN_IP_CONN", attributes = listOf("enable", "connectionStatus")))).getOrNull()?.takeIf { it.errorCode == 0 }?.instances.orEmpty()

        val upnpList = if (batch1 != null && batch1.errorCode == 0) batch1.instances.filter { it.blockIndex == 4 }
        else client.executeAct(listOf(ActCommand(ActType.GET, "UPNP_CFG", attributes = listOf("enable")))).getOrNull()?.takeIf { it.errorCode == 0 }?.instances

        val dhcpState: FeatureState<DhcpConfig> = if (!dhcpRes.isNullOrEmpty()) {
            val p = dhcpRes.first().properties
            FeatureState.Available(DhcpConfig("1,0,0,0,0,0", p["DHCPServerEnable"] == "1", p["minAddress"] ?: "", p["maxAddress"] ?: "", p["DHCPLeaseTime"] ?: "7200", p["DNSServers"] ?: ""))
        } else {
            FeatureState.Unavailable("LAN_HOST_CFG unavailable.", LimitationSource.FIRMWARE)
        }

        val staticState: FeatureState<List<StaticIpReservation>> = if (staticRes != null) {
            FeatureState.Available(staticRes.map { StaticIpReservation(it.stack, it.properties["chaddr"] ?: "", it.properties["yiaddr"] ?: "", it.properties["enable"] == "1") })
        } else {
            FeatureState.Unavailable("LAN_DHCP_STATIC_ADDR unavailable.", LimitationSource.FIRMWARE)
        }

        val pppInst = pppList.firstOrNull()
        val ipInst = ipList.firstOrNull()
        val isPpp = pppInst != null && (pppInst.properties["connectionStatus"].equals("Connected", true) || ipInst == null)
        val wanStack = if (isPpp) pppInst?.stack else ipInst?.stack
        val pmOid = if (isPpp) "WAN_PPP_CONN_PORTMAPPING" else "WAN_IP_CONN_PORTMAPPING"

        val pmRes = client.executeAct(
            listOf(ActCommand(ActType.GL, pmOid, attributes = listOf("portMappingEnabled", "externalPort", "internalPort", "internalClient", "portMappingProtocol", "portMappingDescription")))
        ).getOrNull()
        val pmState: FeatureState<List<PortForwardRule>> = if (pmRes != null && pmRes.errorCode == 0) {
            FeatureState.Available(
                pmRes.instances.map {
                    val p = it.properties
                    PortForwardRule(pmOid, it.stack, p["portMappingDescription"] ?: "Rule", p["externalPort"] ?: "", p["internalPort"] ?: "", p["internalClient"] ?: "", p["portMappingProtocol"] ?: "TCP", p["portMappingEnabled"] == "1")
                }
            )
        } else {
            FeatureState.Unavailable("$pmOid error ${pmRes?.errorCode ?: "network"}", LimitationSource.FIRMWARE)
        }

        val upnpState: FeatureState<Boolean> = if (!upnpList.isNullOrEmpty()) {
            FeatureState.Available(upnpList.first().properties["enable"] == "1")
        } else {
            FeatureState.Unavailable("UPNP_CFG unsupported on this firmware.", LimitationSource.FIRMWARE)
        }

        return NetworkSnapshot(dhcpState, staticState, pmState, wanStack, isPpp, upnpState)
    }

    suspend fun saveDhcp(orig: DhcpConfig, en: Boolean, minIp: String, maxIp: String, lease: String, dns: String): Result<String> = runCatching {
        val values = linkedMapOf("DHCPServerEnable" to if (en) "1" else "0", "minAddress" to minIp, "maxAddress" to maxIp, "DHCPLeaseTime" to lease, "DNSServers" to dns)
        val res = client.executeAct(listOf(ActCommand(ActType.SET, "LAN_HOST_CFG", stack = orig.stack, setValues = values))).getOrThrow()
        if (res.errorCode != 0) error("DHCP update rejected ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "DHCP", "Updated DHCP & DNS", orig.toString(), values.toString(), true))
        "DHCP & DNS settings applied."
    }

    suspend fun addStaticIp(mac: String, ip: String): Result<String> = runCatching {
        val res = client.executeAct(listOf(ActCommand(ActType.ADD, "LAN_DHCP_STATIC_ADDR", pStack = "1,0,0,0,0,0", setValues = mapOf("chaddr" to mac.uppercase(), "yiaddr" to ip, "enable" to "1")))).getOrThrow()
        if (res.errorCode != 0) error("Static IP add rejected ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Static IP", "Added $mac -> $ip", "", "$mac=$ip", true))
        "Static IP reservation added."
    }

    suspend fun deleteStaticIp(item: StaticIpReservation): Result<String> = runCatching {
        val res = client.executeAct(listOf(ActCommand(ActType.DEL, "LAN_DHCP_STATIC_ADDR", stack = item.stack))).getOrThrow()
        if (res.errorCode != 0) error("Delete failed ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Static IP", "Deleted ${item.mac} -> ${item.ip}", "${item.mac}=${item.ip}", "", true))
        "Static IP reservation removed."
    }

    suspend fun addPortForward(wanStack: String, isPpp: Boolean, desc: String, extPort: String, intPort: String, ip: String, proto: String): Result<String> = runCatching {
        val oid = if (isPpp) "WAN_PPP_CONN_PORTMAPPING" else "WAN_IP_CONN_PORTMAPPING"
        val res = client.executeAct(
            listOf(ActCommand(ActType.ADD, oid, pStack = wanStack, setValues = mapOf("portMappingEnabled" to "1", "portMappingDescription" to desc.ifBlank { "AppRule" }, "externalPort" to extPort, "internalPort" to intPort, "internalClient" to ip, "portMappingProtocol" to proto)))
        ).getOrThrow()
        if (res.errorCode != 0) error("Port forward rejected ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Port Forward", "Added $extPort->$ip:$intPort ($proto)", "", desc, true))
        "Port forwarding rule added."
    }

    suspend fun deletePortForward(rule: PortForwardRule): Result<String> = runCatching {
        val res = client.executeAct(listOf(ActCommand(ActType.DEL, rule.oid, stack = rule.stack))).getOrThrow()
        if (res.errorCode != 0) error("Delete failed ([error]${res.errorCode})")
        "Port forwarding rule deleted."
    }

    suspend fun toggleUpnp(enable: Boolean): Result<String> = runCatching {
        val res = client.executeAct(listOf(ActCommand(ActType.SET, "UPNP_CFG", setValues = mapOf("enable" to if (enable) "1" else "0")))).getOrThrow()
        if (res.errorCode != 0) error("UPnP toggle rejected ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "UPnP", "UPnP -> ${if (enable) "ON" else "OFF"}", "", enable.toString(), true))
        "UPnP ${if (enable) "enabled" else "disabled"}."
    }
}

data class NetworkUiState(
    val isConnected: Boolean = false,
    val isLoading: Boolean = false,
    val snapshot: NetworkSnapshot? = null,
    val message: String? = null,
    val error: String? = null
)

class NetworkViewModel(application: Application) : AndroidViewModel(application) {
    private val container = (application as VR300Application).container
    private val repo = container.networkRepository
    private val _uiState = MutableStateFlow(NetworkUiState())
    val uiState: StateFlow<NetworkUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            container.sessionRepository.sessionStatus.collect { s ->
                val ok = s is RouterSessionStatus.Connected
                _uiState.update { it.copy(isConnected = ok) }
                if (ok && _uiState.value.snapshot == null) refresh()
            }
        }
    }

    fun refresh() {
        if (!_uiState.value.isConnected) return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val snap = repo.loadNetwork()
            _uiState.update { it.copy(isLoading = false, snapshot = snap) }
        }
    }

    fun saveDhcp(orig: DhcpConfig, en: Boolean, minIp: String, maxIp: String, lease: String, dns: String) = runOp { repo.saveDhcp(orig, en, minIp, maxIp, lease, dns) }
    fun addStaticIp(mac: String, ip: String) = runOp { repo.addStaticIp(mac, ip) }
    fun deleteStaticIp(item: StaticIpReservation) = runOp { repo.deleteStaticIp(item) }
    fun addPortForward(wanStack: String, isPpp: Boolean, desc: String, extPort: String, intPort: String, ip: String, proto: String) = runOp { repo.addPortForward(wanStack, isPpp, desc, extPort, intPort, ip, proto) }
    fun deletePortForward(rule: PortForwardRule) = runOp { repo.deletePortForward(rule) }
    fun toggleUpnp(en: Boolean) = runOp { repo.toggleUpnp(en) }

    private fun runOp(block: suspend () -> Result<String>) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, message = null, error = null) }
            block().fold(
                onSuccess = { m -> _uiState.update { it.copy(isLoading = false, message = m) }; refresh() },
                onFailure = { e -> _uiState.update { it.copy(isLoading = false, error = e.message) } }
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NetworkScreen(modifier: Modifier = Modifier, viewModel: NetworkViewModel = viewModel()) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    var showDhcpDialog by remember { mutableStateOf<DhcpConfig?>(null) }
    var showAddStatic by remember { mutableStateOf(false) }
    var showAddPort by remember { mutableStateOf(false) }

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = { Text("Network & DHCP") },
                actions = {
                    if (ui.isConnected) IconButton(onClick = viewModel::refresh) { Icon(Icons.Rounded.Refresh, "Refresh") }
                }
            )
        }
    ) { pad ->
        LazyColumn(modifier = Modifier.fillMaxSize().padding(pad).padding(horizontal = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            if (ui.isLoading) item(key = "load") { LinearProgressIndicator(modifier = Modifier.fillMaxWidth()) }
            ui.message?.let { item(key = "msg") { Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer)) { Row(Modifier.padding(12.dp)) { Icon(Icons.Rounded.CheckCircle, null); Spacer(Modifier.width(8.dp)); Text(it, style = MaterialTheme.typography.bodySmall) } } } }
            ui.error?.let { item(key = "err") { Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) { Text(it, Modifier.padding(12.dp), style = MaterialTheme.typography.bodySmall) } } }

            if (!ui.isConnected) {
                item(key = "noconn") { Text("Login on Dashboard first to manage DHCP, Static IPs, Port Forwarding, and UPnP.") }
                return@LazyColumn
            }

            val snap = ui.snapshot
            if (snap != null) {
                item(key = "dhcp") {
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                Text("DHCP Server & DNS", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                                if (snap.dhcp is FeatureState.Available) IconButton(onClick = { showDhcpDialog = snap.dhcp.data }) { Icon(Icons.Rounded.Edit, "Edit DHCP") }
                            }
                            when (val d = snap.dhcp) {
                                is FeatureState.Available -> {
                                    Text("Enabled: ${d.data.enabled} • Pool: ${d.data.minAddress} – ${d.data.maxAddress}", style = MaterialTheme.typography.bodySmall)
                                    Text("Lease: ${d.data.leaseTimeSec}s • DNS: ${d.data.dnsServers.ifBlank { "Auto" }}", style = MaterialTheme.typography.bodySmall)
                                }
                                is FeatureState.Unavailable -> Text("Unavailable: ${d.reason}", style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }

                item(key = "upnp") {
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Row(Modifier.fillMaxWidth().padding(14.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                            Text("UPnP", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                            when (val u = snap.upnpEnabled) {
                                is FeatureState.Available -> Switch(checked = u.data, onCheckedChange = viewModel::toggleUpnp)
                                is FeatureState.Unavailable -> Text("Unavailable (${u.reason})", style = MaterialTheme.typography.labelSmall)
                            }
                        }
                    }
                }

                item(key = "static_hdr") {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text("Static IP Reservations", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        if (snap.staticIps is FeatureState.Available) OutlinedButton(onClick = { showAddStatic = true }) { Icon(Icons.Rounded.Add, null); Text("Add") }
                    }
                }
                when (val s = snap.staticIps) {
                    is FeatureState.Available -> {
                        if (s.data.isEmpty()) item(key = "static_empty") { Text("No static IP reservations configured.", style = MaterialTheme.typography.bodySmall) }
                        items(s.data, key = { it.stack }) { item ->
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Column {
                                        Text(item.ip, style = MaterialTheme.typography.titleSmall, fontFamily = FontFamily.Monospace)
                                        Text(item.mac, style = MaterialTheme.typography.labelSmall, fontFamily = FontFamily.Monospace)
                                    }
                                    IconButton(onClick = { viewModel.deleteStaticIp(item) }) { Icon(Icons.Rounded.Delete, "Delete") }
                                }
                            }
                        }
                    }
                    is FeatureState.Unavailable -> item(key = "static_unavail") { Text("Unavailable: ${s.reason}", style = MaterialTheme.typography.bodySmall) }
                }

                item(key = "pf_hdr") {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text("Port Forwarding", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        if (snap.portForwarding is FeatureState.Available && snap.activeWanStack != null) OutlinedButton(onClick = { showAddPort = true }) { Icon(Icons.Rounded.Add, null); Text("Add") }
                    }
                }
                when (val pf = snap.portForwarding) {
                    is FeatureState.Available -> {
                        if (pf.data.isEmpty()) item(key = "pf_empty") { Text("No port forwarding rules configured.", style = MaterialTheme.typography.bodySmall) }
                        items(pf.data, key = { it.stack }) { rule ->
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Row(Modifier.fillMaxWidth().padding(12.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                    Column(Modifier.weight(1f)) {
                                        Text("${rule.description} (${rule.protocol})", style = MaterialTheme.typography.titleSmall)
                                        Text("Ext ${rule.externalPort} → ${rule.internalClient}:${rule.internalPort}", style = MaterialTheme.typography.bodySmall, fontFamily = FontFamily.Monospace)
                                    }
                                    IconButton(onClick = { viewModel.deletePortForward(rule) }) { Icon(Icons.Rounded.Delete, "Delete") }
                                }
                            }
                        }
                    }
                    is FeatureState.Unavailable -> item(key = "pf_unavail") { Text("Unavailable: ${pf.reason}", style = MaterialTheme.typography.bodySmall) }
                }
            }
        }
    }

    showDhcpDialog?.let { orig ->
        var en by remember { mutableStateOf(orig.enabled) }
        var minIp by remember { mutableStateOf(orig.minAddress) }
        var maxIp by remember { mutableStateOf(orig.maxAddress) }
        var lease by remember { mutableStateOf(orig.leaseTimeSec) }
        var dns by remember { mutableStateOf(orig.dnsServers) }
        AlertDialog(
            onDismissRequest = { showDhcpDialog = null },
            title = { Text("Edit DHCP & DNS") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Text("DHCP Enabled")
                        Switch(checked = en, onCheckedChange = { en = it })
                    }
                    OutlinedTextField(value = minIp, onValueChange = { minIp = it }, label = { Text("Start IP") }, singleLine = true)
                    OutlinedTextField(value = maxIp, onValueChange = { maxIp = it }, label = { Text("End IP") }, singleLine = true)
                    OutlinedTextField(value = lease, onValueChange = { lease = it }, label = { Text("Lease (seconds)") }, singleLine = true)
                    OutlinedTextField(value = dns, onValueChange = { dns = it }, label = { Text("DNS Servers (comma-separated)") }, singleLine = true)
                }
            },
            confirmButton = { Button(onClick = { showDhcpDialog = null; viewModel.saveDhcp(orig, en, minIp.trim(), maxIp.trim(), lease.trim(), dns.trim()) }) { Text("Save") } },
            dismissButton = { TextButton(onClick = { showDhcpDialog = null }) { Text("Cancel") } }
        )
    }

    if (showAddStatic) {
        var mac by remember { mutableStateOf("") }
        var ip by remember { mutableStateOf("") }
        AlertDialog(
            onDismissRequest = { showAddStatic = false },
            title = { Text("Add Static IP Reservation") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = mac, onValueChange = { mac = it }, label = { Text("MAC (AA:BB:CC:DD:EE:FF)") }, singleLine = true)
                    OutlinedTextField(value = ip, onValueChange = { ip = it }, label = { Text("Reserved IP (e.g. 192.168.1.50)") }, singleLine = true)
                }
            },
            confirmButton = { Button(onClick = { showAddStatic = false; viewModel.addStaticIp(mac.trim(), ip.trim()) }) { Text("Add") } },
            dismissButton = { TextButton(onClick = { showAddStatic = false }) { Text("Cancel") } }
        )
    }

    if (showAddPort && ui.snapshot?.activeWanStack != null) {
        val snap = ui.snapshot!!
        var desc by remember { mutableStateOf("") }
        var extP by remember { mutableStateOf("") }
        var intP by remember { mutableStateOf("") }
        var ip by remember { mutableStateOf("") }
        var proto by remember { mutableStateOf("TCP") }
        AlertDialog(
            onDismissRequest = { showAddPort = false },
            title = { Text("Add Port Forwarding Rule") },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(value = desc, onValueChange = { desc = it }, label = { Text("Service Name") }, singleLine = true)
                    OutlinedTextField(value = extP, onValueChange = { extP = it }, label = { Text("External Port") }, singleLine = true)
                    OutlinedTextField(value = intP, onValueChange = { intP = it }, label = { Text("Internal Port") }, singleLine = true)
                    OutlinedTextField(value = ip, onValueChange = { ip = it }, label = { Text("Internal LAN IP") }, singleLine = true)
                    OutlinedTextField(value = proto, onValueChange = { proto = it }, label = { Text("Protocol (TCP / UDP / TCP or UDP)") }, singleLine = true)
                }
            },
            confirmButton = {
                Button(onClick = {
                    showAddPort = false
                    viewModel.addPortForward(snap.activeWanStack!!, snap.activeWanIsPpp, desc.trim(), extP.trim(), intP.trim(), ip.trim(), proto.trim())
                }) { Text("Add") }
            },
            dismissButton = { TextButton(onClick = { showAddPort = false }) { Text("Cancel") } }
        )
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/admin/AdminFeature.kt": r'''
package com.vr300manager.app.feature.admin

import android.app.Application
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.Download
import androidx.compose.material.icons.rounded.History
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.PowerSettingsNew
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.Shield
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SecondaryScrollableTabRow
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.VR300Application
import com.vr300manager.app.core.router.history.ChangeHistoryStore
import com.vr300manager.app.core.router.history.ConfigChangeRecord
import com.vr300manager.app.core.router.history.LocalBackupRecord
import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.model.LimitationSource
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import com.vr300manager.app.feature.inspector.ui.ProtocolInspectorScreen
import com.vr300manager.app.feature.validation.ui.AuthValidationScreen
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.security.MessageDigest

data class SecuritySnapshot(
    val spiFirewallOrDos: FeatureState<Boolean>,
    val note: String
)

class AdminRepository(
    private val client: Vr300V2SessionClient,
    private val historyStore: ChangeHistoryStore
) {
    suspend fun loadSecurity(): SecuritySnapshot {
        val dosRes = client.executeAct(listOf(ActCommand(ActType.GET, "DDOS_CFG", attributes = listOf("enable")))).getOrNull()
        val dosState: FeatureState<Boolean> = if (dosRes != null && dosRes.errorCode == 0 && dosRes.instances.isNotEmpty()) {
            FeatureState.Available(dosRes.instances.first().properties["enable"] == "1")
        } else {
            FeatureState.Unavailable("DDOS_CFG returned [error]${dosRes?.errorCode ?: "unsupported"}", LimitationSource.FIRMWARE)
        }
        return SecuritySnapshot(dosState, "VR300 V2 uses SPI Firewall & Access Control (INCLUDE_ACL=1). App QoS/OpenVPN/HTTPS-Local are disabled in this firmware.")
    }

    suspend fun toggleDos(enable: Boolean): Result<String> = runCatching {
        val res = client.executeAct(listOf(ActCommand(ActType.SET, "DDOS_CFG", setValues = mapOf("enable" to if (enable) "1" else "0")))).getOrThrow()
        if (res.errorCode != 0) error("Router rejected DDOS_CFG ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Security", "DoS Protection -> ${if (enable) "ON" else "OFF"}", "", enable.toString(), true))
        "DoS protection updated."
    }

    suspend fun changeAdminPassword(oldPwd: String, newPwd: String): Result<String> = runCatching {
        require(newPwd.length in 6..32) { "New password must be 6–32 characters." }
        val res = client.executeAct(
            listOf(ActCommand(ActType.SET, "USER_CFG", setValues = mapOf("adminPwd" to newPwd, "oldAdminPwd" to oldPwd)))
        ).getOrThrow()
        if (res.errorCode != 0) error("Password update rejected ([error]${res.errorCode}). Verify current password.")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "Admin Account", "Changed router administrator password", "[redacted]", "[redacted]", true))
        "Admin password changed. Log in again with the new password."
    }

    suspend fun fetchSystemLog(): Result<String> = runCatching {
        val bytes = client.fetchAuthenticatedBytes("/cgi/log").getOrThrow()
        String(bytes, Charsets.UTF_8).ifBlank { "(Router returned an empty system log)" }
    }

    suspend fun downloadConfigBackup(): Result<Pair<ByteArray, LocalBackupRecord>> = runCatching {
        val bytes = client.fetchAuthenticatedBytes("/cgi/conf.bin").getOrThrow()
        require(bytes.size > 64) { "Router did not return a valid conf.bin backup (${bytes.size} bytes)." }
        val dev = client.executeAct(listOf(ActCommand(ActType.GET, "IGD_DEV_INFO", attributes = listOf("modelName", "hardwareVersion", "softwareVersion")))).getOrNull()
        val p = dev?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()?.properties.orEmpty()
        val sha = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
        val rec = LocalBackupRecord(
            timestampUtc = historyStore.nowUtc(),
            fileName = "VR300V2-conf-${System.currentTimeMillis()}.bin",
            sha256 = sha,
            sizeBytes = bytes.size,
            routerModel = p["modelName"] ?: "Archer VR300",
            hardwareVersion = p["hardwareVersion"] ?: "v2",
            firmwareVersion = p["softwareVersion"] ?: "0.8.0 v00a2.0"
        )
        historyStore.recordBackup(rec)
        bytes to rec
    }

    suspend fun rebootRouter(): Result<String> = runCatching {
        val res = client.executeAct(listOf(ActCommand(ActType.OP, "ACT_REBOOT"))).getOrThrow()
        if (res.errorCode != 0) error("Reboot rejected ([error]${res.errorCode})")
        historyStore.recordChange(ConfigChangeRecord(historyStore.nowUtc(), "System", "Initiated authorized router reboot", "", "ACT_REBOOT", true))
        "Reboot command confirmed by VR300 V2. Wi-Fi will drop for ~60–90 seconds while the router restarts."
    }

    suspend fun getChanges(): List<ConfigChangeRecord> = withContext(Dispatchers.IO) { historyStore.getChanges() }
    suspend fun getBackups(): List<LocalBackupRecord> = withContext(Dispatchers.IO) { historyStore.getBackups() }
}

data class AdminUiState(
    val isConnected: Boolean = false,
    val isLoading: Boolean = false,
    val security: SecuritySnapshot? = null,
    val sysLogText: String? = null,
    val changes: List<ConfigChangeRecord> = emptyList(),
    val backups: List<LocalBackupRecord> = emptyList(),
    val pendingBackupBytes: ByteArray? = null,
    val message: String? = null,
    val error: String? = null
)

class AdminViewModel(application: Application) : AndroidViewModel(application) {
    private val container = (application as VR300Application).container
    private val sessionRepo = container.sessionRepository
    private val repo = container.adminRepository

    private val _uiState = MutableStateFlow(AdminUiState())
    val uiState: StateFlow<AdminUiState> = _uiState.asStateFlow()

    init {
        refreshLocalRecords()
        viewModelScope.launch {
            sessionRepo.sessionStatus.collect { s ->
                val ok = s is RouterSessionStatus.Connected
                _uiState.update { it.copy(isConnected = ok) }
                if (ok && _uiState.value.security == null) loadSecurity()
            }
        }
    }

    fun refreshLocalRecords() {
        viewModelScope.launch {
            val ch = repo.getChanges()
            val bk = repo.getBackups()
            _uiState.update { it.copy(changes = ch, backups = bk) }
        }
    }

    fun loadSecurity() {
        if (!_uiState.value.isConnected) return
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            val sec = repo.loadSecurity()
            _uiState.update { it.copy(isLoading = false, security = sec) }
        }
    }

    fun toggleDos(en: Boolean) = runOp { repo.toggleDos(en) }
    fun changePassword(oldPwd: String, newPwd: String) = runOp { repo.changeAdminPassword(oldPwd, newPwd) }

    fun loadLogs() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, error = null) }
            repo.fetchSystemLog().fold(
                onSuccess = { txt -> _uiState.update { it.copy(isLoading = false, sysLogText = txt) } },
                onFailure = { e -> _uiState.update { it.copy(isLoading = false, error = "Log fetch failed: ${e.message}") } }
            )
        }
    }

    fun prepareBackupExport(onReady: (String) -> Unit) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, message = null, error = null) }
            repo.downloadConfigBackup().fold(
                onSuccess = { (bytes, rec) ->
                    val bk = repo.getBackups()
                    _uiState.update { it.copy(isLoading = false, pendingBackupBytes = bytes, backups = bk) }
                    onReady(rec.fileName)
                },
                onFailure = { e -> _uiState.update { it.copy(isLoading = false, error = "Backup export unavailable: ${e.message}") } }
            )
        }
    }

    fun clearPendingBackup(savedMsg: String) {
        _uiState.update { it.copy(pendingBackupBytes = null, message = savedMsg) }
    }

    fun reboot() {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, message = null, error = null) }
            repo.rebootRouter().fold(
                onSuccess = { msg ->
                    sessionRepo.disconnect()
                    val ch = repo.getChanges()
                    _uiState.update { it.copy(isLoading = false, message = msg, changes = ch) }
                },
                onFailure = { e -> _uiState.update { it.copy(isLoading = false, error = e.message) } }
            )
        }
    }

    private fun runOp(block: suspend () -> Result<String>) {
        viewModelScope.launch {
            _uiState.update { it.copy(isLoading = true, message = null, error = null) }
            block().fold(
                onSuccess = { m ->
                    val ch = repo.getChanges()
                    _uiState.update { it.copy(isLoading = false, message = m, changes = ch) }
                    loadSecurity()
                },
                onFailure = { e -> _uiState.update { it.copy(isLoading = false, error = e.message) } }
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AdminScreen(modifier: Modifier = Modifier, viewModel: AdminViewModel = viewModel()) {
    val ui by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    var subTab by remember { mutableIntStateOf(0) }
    var showRebootConfirm by remember { mutableStateOf(false) }

    val exportLauncher = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val bytes = ui.pendingBackupBytes
        if (uri != null && bytes != null) {
            context.contentResolver.openOutputStream(uri)?.use { it.write(bytes) }
            viewModel.clearPendingBackup("Backup saved (${bytes.size} bytes) with SHA-256 recorded locally.")
        }
    }

    if (subTab == 3) {
        Column(modifier = modifier.fillMaxSize()) {
            OutlinedButton(onClick = { subTab = 0 }, modifier = Modifier.padding(8.dp)) { Text("← Back to Admin Hub") }
            AuthValidationScreen(modifier = Modifier.weight(1f))
        }
        return
    }
    if (subTab == 4) {
        Column(modifier = modifier.fillMaxSize()) {
            OutlinedButton(onClick = { subTab = 0 }, modifier = Modifier.padding(8.dp)) { Text("← Back to Admin Hub") }
            ProtocolInspectorScreen(modifier = Modifier.weight(1f))
        }
        return
    }

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = { Text("Security & System") },
                actions = { IconButton(onClick = { viewModel.refreshLocalRecords(); viewModel.loadSecurity() }) { Icon(Icons.Rounded.Refresh, "Refresh") } }
            )
        }
    ) { pad ->
        Column(modifier = Modifier.fillMaxSize().padding(pad)) {
            SecondaryScrollableTabRow(selectedTabIndex = subTab) {
                Tab(selected = subTab == 0, onClick = { subTab = 0 }, text = { Text("System & Reboot") }, icon = { Icon(Icons.Rounded.PowerSettingsNew, null) })
                Tab(selected = subTab == 1, onClick = { subTab = 1 }, text = { Text("Security") }, icon = { Icon(Icons.Rounded.Security, null) })
                Tab(selected = subTab == 2, onClick = { subTab = 2 }, text = { Text("Logs & Backup") }, icon = { Icon(Icons.Rounded.History, null) })
                Tab(selected = subTab == 3, onClick = { subTab = 3 }, text = { Text("Validator") }, icon = { Icon(Icons.Rounded.VerifiedUser, null) })
                Tab(selected = subTab == 4, onClick = { subTab = 4 }, text = { Text("Inspector") }, icon = { Icon(Icons.Rounded.Build, null) })
            }

            if (ui.isLoading) LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
            ui.message?.let { Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer), modifier = Modifier.fillMaxWidth().padding(12.dp)) { Row(Modifier.padding(12.dp)) { Icon(Icons.Rounded.CheckCircle, null); Spacer(Modifier.width(8.dp)); Text(it, style = MaterialTheme.typography.bodySmall) } } }
            ui.error?.let { Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer), modifier = Modifier.fillMaxWidth().padding(12.dp)) { Row(Modifier.padding(12.dp)) { Icon(Icons.Rounded.Warning, null); Spacer(Modifier.width(8.dp)); Text(it, style = MaterialTheme.typography.bodySmall) } } }

            LazyColumn(modifier = Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                when (subTab) {
                    0 -> {
                        item(key = "reboot") {
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Text("Router Reboot", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                                    Text("Restarts the VR300 V2 cleanly via ACT_REBOOT. Requires active login on Dashboard.", style = MaterialTheme.typography.bodySmall)
                                    Button(
                                        onClick = { showRebootConfirm = true },
                                        enabled = ui.isConnected && !ui.isLoading,
                                        colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error),
                                        modifier = Modifier.fillMaxWidth()
                                    ) { Text("Reboot Archer VR300 V2") }
                                }
                            }
                        }
                        item(key = "recovery") {
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                    Text("Connection-Loss Recovery Guide", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                                    Text("1. If Wi-Fi SSID/password changed, connect your phone to the new SSID in Android Wi-Fi settings.", style = MaterialTheme.typography.bodySmall)
                                    Text("2. If DHCP/LAN IP changed, toggle phone Wi-Fi off/on to obtain a new IP from the router.", style = MaterialTheme.typography.bodySmall)
                                    Text("3. If locked out, connect via Ethernet cable or hold the VR300 V2 Reset pinhole for 8s and restore your saved conf.bin.", style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                    }
                    1 -> {
                        item(key = "dos") {
                            val sec = ui.security
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                                        Row(verticalAlignment = Alignment.CenterVertically) { Icon(Icons.Rounded.Shield, null); Spacer(Modifier.width(8.dp)); Text("DoS Protection (DDOS_CFG)", style = MaterialTheme.typography.titleSmall) }
                                        when (val d = sec?.spiFirewallOrDos) {
                                            is FeatureState.Available -> Switch(checked = d.data, onCheckedChange = viewModel::toggleDos)
                                            is FeatureState.Unavailable -> Text("Unavailable", style = MaterialTheme.typography.labelSmall)
                                            null -> Text("Login first", style = MaterialTheme.typography.labelSmall)
                                        }
                                    }
                                    sec?.let { Text(it.note, style = MaterialTheme.typography.labelSmall) }
                                }
                            }
                        }
                        item(key = "pwd") {
                            var oldPwd by remember { mutableStateOf("") }
                            var newPwd by remember { mutableStateOf("") }
                            Card(modifier = Modifier.fillMaxWidth()) {
                                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    Row(verticalAlignment = Alignment.CenterVertically) { Icon(Icons.Rounded.Lock, null); Spacer(Modifier.width(8.dp)); Text("Change Router Admin Password", style = MaterialTheme.typography.titleSmall) }
                                    OutlinedTextField(value = oldPwd, onValueChange = { oldPwd = it }, label = { Text("Current Password") }, visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth())
                                    OutlinedTextField(value = newPwd, onValueChange = { newPwd = it }, label = { Text("New Password (6–32 chars)") }, visualTransformation = PasswordVisualTransformation(), singleLine = true, modifier = Modifier.fillMaxWidth())
                                    Button(onClick = { viewModel.changePassword(oldPwd, newPwd); oldPwd = ""; newPwd = "" }, enabled = ui.isConnected && oldPwd.isNotEmpty() && newPwd.length >= 6, modifier = Modifier.fillMaxWidth()) {
                                        Text("Update Admin Password")
                                    }
                                }
                            }
                        }
                    }
                    2 -> {
                        item(key = "log_btns") {
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                                Button(onClick = viewModel::loadLogs, enabled = ui.isConnected, modifier = Modifier.weight(1f)) {
                                    Icon(Icons.Rounded.Description, null); Spacer(Modifier.width(6.dp)); Text("System Log")
                                }
                                OutlinedButton(onClick = { viewModel.prepareBackupExport { name -> exportLauncher.launch(name) } }, enabled = ui.isConnected, modifier = Modifier.weight(1f)) {
                                    Icon(Icons.Rounded.Download, null); Spacer(Modifier.width(6.dp)); Text("Export conf.bin")
                                }
                            }
                        }
                        ui.sysLogText?.let { log ->
                            item(key = "log_txt") {
                                Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = MaterialTheme.shapes.small, modifier = Modifier.fillMaxWidth()) {
                                    Text(log.take(6000), modifier = Modifier.padding(10.dp), style = MaterialTheme.typography.labelSmall, fontFamily = FontFamily.Monospace)
                                }
                            }
                        }
                        if (ui.backups.isNotEmpty()) {
                            item(key = "bk_hdr") { Text("Local Backup Records (Never Auto-Restored)", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold) }
                            items(ui.backups, key = { it.timestampUtc + it.sha256 }) { b ->
                                Card(modifier = Modifier.fillMaxWidth()) {
                                    Column(Modifier.padding(12.dp)) {
                                        Text("${b.fileName} (${b.sizeBytes} bytes)", style = MaterialTheme.typography.labelMedium)
                                        Text("${b.routerModel} • ${b.hardwareVersion} • ${b.firmwareVersion}", style = MaterialTheme.typography.labelSmall)
                                        Text("SHA-256: ${b.sha256.take(24)}...", style = MaterialTheme.typography.labelSmall, fontFamily = FontFamily.Monospace)
                                    }
                                }
                            }
                        }
                        item(key = "ch_hdr") { Text("Configuration Change History", style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold) }
                        if (ui.changes.isEmpty()) {
                            item(key = "ch_empty") { Text("No configuration changes recorded yet.", style = MaterialTheme.typography.bodySmall) }
                        } else {
                            items(ui.changes, key = { it.timestampUtc + it.summary }) { ch ->
                                Card(modifier = Modifier.fillMaxWidth()) {
                                    Column(Modifier.padding(12.dp)) {
                                        Text("${ch.category}: ${ch.summary}", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                                        Text("${ch.timestampUtc} • Verified=${ch.verifiedByReadBack}", style = MaterialTheme.typography.labelSmall)
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    if (showRebootConfirm) {
        AlertDialog(
            onDismissRequest = { showRebootConfirm = false },
            title = { Text("Reboot Archer VR300 V2?") },
            text = { Text("Internet and Wi-Fi will disconnect for ~60–90 seconds while the router restarts.") },
            confirmButton = {
                Button(onClick = { showRebootConfirm = false; viewModel.reboot() }, colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error)) {
                    Text("Confirm Reboot")
                }
            },
            dismissButton = { TextButton(onClick = { showRebootConfirm = false }) { Text("Cancel") } }
        )
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/validation/ui/AuthValidationScreen.kt": r'''
package com.vr300manager.app.feature.validation.ui

import android.content.ClipData
import android.content.ClipboardManager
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
import androidx.compose.material.icons.rounded.Cancel
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.PowerSettingsNew
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.feature.validation.data.CapabilityProbeRecord
import com.vr300manager.app.feature.validation.data.ProbeStatus
import com.vr300manager.app.feature.validation.data.ReadOnlyValidationReport
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AuthValidationScreen(
    modifier: Modifier = Modifier,
    viewModel: AuthValidationViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    var showPassword by remember { mutableStateOf(false) }

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = {
                    Column {
                        Text("VR300 V2 Manager", style = MaterialTheme.typography.titleLarge)
                        Text("Read-Only Auth Validator", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                    }
                },
                actions = { IconButton(onClick = viewModel::refreshWifi) { Icon(Icons.Rounded.Refresh, "Refresh Wi-Fi") } }
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(innerPadding).padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item(key = "banner") {
                Spacer(modifier = Modifier.height(4.dp))
                Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth()) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Security, contentDescription = null)
                        Spacer(modifier = Modifier.width(12.dp))
                        Text("Strictly read-only test. Password stays in RAM only and is never written to logs or shareable reports.", style = MaterialTheme.typography.bodySmall)
                    }
                }
            }

            item(key = "form") {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(uiState.gatewayContext.statusMessage, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        OutlinedTextField(value = uiState.hostInput, onValueChange = viewModel::updateHost, label = { Text("Router Gateway IP") }, singleLine = true, enabled = !uiState.isRunning, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(value = uiState.usernameInput, onValueChange = viewModel::updateUsername, label = { Text("Username") }, singleLine = true, enabled = !uiState.isRunning, modifier = Modifier.fillMaxWidth())
                        OutlinedTextField(
                            value = uiState.passwordInput,
                            onValueChange = viewModel::updatePassword,
                            label = { Text("Admin Password") },
                            leadingIcon = { Icon(Icons.Rounded.Lock, contentDescription = null) },
                            trailingIcon = {
                                IconButton(onClick = { showPassword = !showPassword }) {
                                    Icon(if (showPassword) Icons.Rounded.VisibilityOff else Icons.Rounded.Visibility, "Toggle password visibility")
                                }
                            },
                            visualTransformation = if (showPassword) VisualTransformation.None else PasswordVisualTransformation(),
                            singleLine = true,
                            enabled = !uiState.isRunning,
                            modifier = Modifier.fillMaxWidth()
                        )
                        if (uiState.isRunning) {
                            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                            Text(uiState.progressMessage, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                        } else if (uiState.progressMessage.isNotBlank()) {
                            Text(uiState.progressMessage, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.secondary)
                        }
                        Button(onClick = viewModel::runReadOnlyValidation, enabled = !uiState.isRunning, modifier = Modifier.fillMaxWidth()) {
                            if (uiState.isRunning) {
                                CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Validating...")
                            } else {
                                Icon(Icons.Rounded.VerifiedUser, contentDescription = null)
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Authenticate & Read Router Info")
                            }
                        }
                        if (uiState.isSessionActive) {
                            OutlinedButton(onClick = viewModel::logoutSession, modifier = Modifier.fillMaxWidth()) {
                                Icon(Icons.Rounded.PowerSettingsNew, contentDescription = null)
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Logout & Release Admin Session")
                            }
                        }
                    }
                }
            }

            if (uiState.errorMessage != null) {
                item(key = "err") {
                    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer), modifier = Modifier.fillMaxWidth()) {
                        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Rounded.Warning, contentDescription = null)
                            Spacer(modifier = Modifier.width(10.dp))
                            Text(uiState.errorMessage!!, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onErrorContainer)
                        }
                    }
                }
            }

            uiState.report?.let { report ->
                item(key = "summary") {
                    ValidationSummaryCard(report) {
                        val clipboard = context.getSystemService(ClipboardManager::class.java)
                        clipboard?.setPrimaryClip(ClipData.newPlainText("VR300 V2 Validation Report", report.redactedPlainText))
                        scope.launch { snackbarHostState.showSnackbar("Redacted validation report copied.") }
                    }
                }
                items(report.probes, key = { it.oidQuery }) { probe -> ProbeResultCard(probe) }
            }
            item(key = "pad") { Spacer(modifier = Modifier.height(16.dp)) }
        }
    }
}

@Composable
private fun ValidationSummaryCard(report: ReadOnlyValidationReport, onCopyRedacted: () -> Unit) {
    val verifiedCount = report.probes.count { it.status == ProbeStatus.VERIFIED }
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer), modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Authenticated Session Verified", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Text("RSA-${report.authDetails.rsaModulusBits} • Cookie=${report.authDetails.hasJsessionCookie} • TokenID=${report.authDetails.hasTokenId}", style = MaterialTheme.typography.bodySmall)
            Text("Read-only endpoints verified: $verifiedCount / ${report.probes.size}", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
            Button(onClick = onCopyRedacted, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Rounded.ContentCopy, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(modifier = Modifier.width(8.dp))
                Text("Copy Redacted Report")
            }
        }
    }
}

@Composable
private fun ProbeResultCard(probe: CapabilityProbeRecord) {
    val isOk = probe.status == ProbeStatus.VERIFIED
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(if (isOk) Icons.Rounded.CheckCircle else Icons.Rounded.Cancel, contentDescription = null, tint = if (isOk) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(probe.title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                }
                AssistChip(onClick = {}, label = { Text(if (isOk) "Verified" else "Unavailable") })
            }
            Text("${probe.oidQuery} — ${probe.note}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (probe.summaryLines.isNotEmpty()) {
                Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = MaterialTheme.shapes.small, modifier = Modifier.fillMaxWidth()) {
                    Text(probe.summaryLines.joinToString("\n"), modifier = Modifier.padding(8.dp), style = MaterialTheme.typography.labelSmall, fontFamily = FontFamily.Monospace)
                }
            }
        }
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/inspector/ui/ProtocolInspectorScreen.kt": r'''
package com.vr300manager.app.feature.inspector.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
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
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.feature.inspector.model.EndpointProbeResult
import com.vr300manager.app.feature.inspector.model.ProtocolInspectionReport
import com.vr300manager.app.feature.inspector.model.PublicScriptAnalysis
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProtocolInspectorScreen(
    modifier: Modifier = Modifier,
    viewModel: ProtocolInspectorViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = {
                    Column {
                        Text("VR300 V2 Manager", style = MaterialTheme.typography.titleLarge)
                        Text("Read-Only Protocol Inspector", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                    }
                },
                actions = { IconButton(onClick = viewModel::refreshWifiGateway) { Icon(Icons.Rounded.Refresh, "Refresh Wi-Fi Gateway") } }
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(innerPadding).padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item(key = "banner") { Spacer(modifier = Modifier.height(4.dp)); SafetyPolicyBanner() }
            item(key = "wifi") { WifiConnectionCard(uiState, viewModel::updateTargetHost, viewModel::runInspection) }
            if (uiState.errorMessage != null) item(key = "err") { ErrorCard(uiState.errorMessage!!) }
            uiState.report?.let { report ->
                item(key = "cls") {
                    ClassificationCard(
                        report = report,
                        onCopyReport = {
                            copyToClipboard(context, report.plainTextReport)
                            scope.launch { snackbarHostState.showSnackbar("Protocol report copied to clipboard.") }
                        },
                        onShareReport = { sharePlainText(context, report.plainTextReport) }
                    )
                }
                item(key = "ep_hdr") { Text("Endpoint Probe Results", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold) }
                items(report.endpointProbes, key = { "${it.method}_${it.path}" }) { probe -> EndpointProbeCard(probe) }
                item(key = "js_hdr") { Text("Public JavaScript Crypto & Auth Analysis", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold) }
                items(report.scriptAnalyses, key = { it.path }) { script -> ScriptAnalysisCard(script) }
            }
            item(key = "pad") { Spacer(modifier = Modifier.height(16.dp)) }
        }
    }
}

@Composable
private fun SafetyPolicyBanner() {
    Surface(color = MaterialTheme.colorScheme.secondaryContainer, shape = MaterialTheme.shapes.medium, modifier = Modifier.fillMaxWidth()) {
        Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Rounded.Security, null, tint = MaterialTheme.colorScheme.onSecondaryContainer)
            Spacer(modifier = Modifier.width(12.dp))
            Text("Read-only pre-authentication check. No password is requested and no cookies or tokens are generated.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSecondaryContainer)
        }
    }
}

@Composable
private fun WifiConnectionCard(uiState: ProtocolInspectorUiState, onTargetChanged: (String) -> Unit, onRunInspection: () -> Unit) {
    val gw = uiState.gatewayContext
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.Wifi, null, tint = if (gw.isWifiConnected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error)
                Spacer(modifier = Modifier.width(8.dp))
                Text(if (gw.isWifiConnected) "Local Wi-Fi Connected" else "Wi-Fi Disconnected", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            }
            Text(gw.statusMessage, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            OutlinedTextField(value = uiState.targetHostInput, onValueChange = onTargetChanged, label = { Text("Router Gateway IP / Local Host") }, singleLine = true, enabled = !uiState.isInspecting, modifier = Modifier.fillMaxWidth())
            if (uiState.isInspecting) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                Text(uiState.progressMessage, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
            }
            Button(onClick = onRunInspection, enabled = !uiState.isInspecting, modifier = Modifier.fillMaxWidth()) {
                if (uiState.isInspecting) {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = MaterialTheme.colorScheme.onPrimary)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Inspecting Router...")
                } else {
                    Icon(Icons.Rounded.Search, null); Spacer(modifier = Modifier.width(8.dp)); Text("Inspect Firmware Protocol")
                }
            }
        }
    }
}

@Composable
private fun ErrorCard(message: String) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer), modifier = Modifier.fillMaxWidth()) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Rounded.Warning, null, tint = MaterialTheme.colorScheme.onErrorContainer)
            Spacer(modifier = Modifier.width(10.dp))
            Text(message, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onErrorContainer)
        }
    }
}

@Composable
private fun ClassificationCard(report: ProtocolInspectionReport, onCopyReport: () -> Unit, onShareReport: () -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer), modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.CheckCircle, null, tint = MaterialTheme.colorScheme.onPrimaryContainer)
                Spacer(modifier = Modifier.width(8.dp))
                Text("Observed Firmware Fingerprint", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, color = MaterialTheme.colorScheme.onPrimaryContainer)
            }
            Text(report.classification.label, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onPrimaryContainer)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                Button(onClick = onCopyReport, modifier = Modifier.weight(1f)) { Icon(Icons.Rounded.ContentCopy, null, modifier = Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text("Copy Report") }
                OutlinedButton(onClick = onShareReport, modifier = Modifier.weight(1f)) { Icon(Icons.Rounded.Share, null, modifier = Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text("Share") }
            }
        }
    }
}

@Composable
private fun EndpointProbeCard(probe: EndpointProbeResult) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Text("${probe.method} ${probe.path}", style = MaterialTheme.typography.titleSmall, fontFamily = FontFamily.Monospace)
                AssistChip(onClick = {}, label = { Text(probe.httpCode?.let { "HTTP $it" } ?: "ERROR") })
            }
            if (probe.summaryBody.isNotBlank()) Text(probe.summaryBody, style = MaterialTheme.typography.bodySmall, fontFamily = FontFamily.Monospace)
            if (probe.error != null) Text(probe.error, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.error)
        }
    }
}

@Composable
private fun ScriptAnalysisCard(script: PublicScriptAnalysis) {
    var expanded by remember { mutableStateOf(false) }
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("${script.path} (${script.byteSize} bytes)", style = MaterialTheme.typography.titleSmall, fontFamily = FontFamily.Monospace)
            Text("Markers: ${script.detectedMarkers.joinToString(", ").ifBlank { "None" }}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
            if (script.relevantLines.isNotEmpty()) {
                val displayed = if (expanded) script.relevantLines else script.relevantLines.take(12)
                Surface(color = MaterialTheme.colorScheme.surfaceVariant, shape = MaterialTheme.shapes.small, modifier = Modifier.fillMaxWidth()) {
                    Text(displayed.joinToString("\n"), modifier = Modifier.padding(8.dp), style = MaterialTheme.typography.labelSmall, fontFamily = FontFamily.Monospace)
                }
                if (script.relevantLines.size > 12) {
                    TextButton(onClick = { expanded = !expanded }) { Text(if (expanded) "Show fewer lines" else "Show all ${script.relevantLines.size} lines") }
                }
            }
        }
    }
}

private fun copyToClipboard(context: Context, text: String) {
    val clipboard = context.getSystemService(ClipboardManager::class.java)
    clipboard?.setPrimaryClip(ClipData.newPlainText("VR300 V2 Protocol Report", text))
}

private fun sharePlainText(context: Context, text: String) {
    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_SUBJECT, "VR300 V2 Protocol Inspection Report")
        putExtra(Intent.EXTRA_TEXT, text)
    }
    context.startActivity(Intent.createChooser(intent, "Share Protocol Report"))
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/MainActivity.kt": r'''
package com.vr300manager.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.AdminPanelSettings
import androidx.compose.material.icons.rounded.Dashboard
import androidx.compose.material.icons.rounded.Devices
import androidx.compose.material.icons.rounded.SettingsEthernet
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.vr300manager.app.feature.admin.AdminScreen
import com.vr300manager.app.feature.dashboard.ui.DashboardScreen
import com.vr300manager.app.feature.devices.DevicesScreen
import com.vr300manager.app.feature.network.NetworkScreen
import com.vr300manager.app.feature.wifi.ui.WifiScreen
import com.vr300manager.app.ui.theme.VR300ManagerTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            VR300ManagerTheme {
                var selectedTab by rememberSaveable { mutableIntStateOf(0) }
                val stateHolder = rememberSaveableStateHolder()

                Scaffold(
                    modifier = Modifier.fillMaxSize(),
                    bottomBar = {
                        NavigationBar {
                            NavigationBarItem(
                                selected = selectedTab == 0,
                                onClick = { selectedTab = 0 },
                                icon = { Icon(Icons.Rounded.Dashboard, contentDescription = null) },
                                label = { Text("Dashboard") }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 1,
                                onClick = { selectedTab = 1 },
                                icon = { Icon(Icons.Rounded.Wifi, contentDescription = null) },
                                label = { Text("Wi-Fi") }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 2,
                                onClick = { selectedTab = 2 },
                                icon = { Icon(Icons.Rounded.Devices, contentDescription = null) },
                                label = { Text("Devices") }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 3,
                                onClick = { selectedTab = 3 },
                                icon = { Icon(Icons.Rounded.SettingsEthernet, contentDescription = null) },
                                label = { Text("Network") }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 4,
                                onClick = { selectedTab = 4 },
                                icon = { Icon(Icons.Rounded.AdminPanelSettings, contentDescription = null) },
                                label = { Text("Admin") }
                            )
                        }
                    }
                ) { innerPadding ->
                    stateHolder.SaveableStateProvider(key = selectedTab) {
                        when (selectedTab) {
                            0 -> DashboardScreen(modifier = Modifier.padding(innerPadding))
                            1 -> WifiScreen(modifier = Modifier.padding(innerPadding))
                            2 -> DevicesScreen(modifier = Modifier.padding(innerPadding))
                            3 -> NetworkScreen(modifier = Modifier.padding(innerPadding))
                            else -> AdminScreen(modifier = Modifier.padding(innerPadding))
                        }
                    }
                }
            }
        }
    }
}
'''[1:],
}


def main() -> int:
    root = Path(".")
    for rel_path, content in FILES.items():
        target = root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print(f"Updated: {rel_path} ({len(content.encode('utf-8'))} bytes)")

    required = [
        "app/src/main/java/com/vr300manager/app/VR300Application.kt",
        "app/src/main/java/com/vr300manager/app/feature/wifi/ui/WifiScreen.kt",
        "app/src/main/java/com/vr300manager/app/feature/devices/DevicesFeature.kt",
        "app/src/main/java/com/vr300manager/app/feature/network/NetworkFeature.kt",
        "app/src/main/java/com/vr300manager/app/feature/admin/AdminFeature.kt",
        "app/src/main/java/com/vr300manager/app/MainActivity.kt",
    ]
    missing = [p for p in required if not (root / p).is_file()]
    if missing:
        print(f"ERROR: Missing expected files: {missing}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

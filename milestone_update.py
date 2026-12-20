from pathlib import Path
import sys

FILES: dict[str, str] = {
    "app/build.gradle.kts": r'''
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

android {
    namespace = "com.vr300manager.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.vr300manager.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 3
        versionName = "0.3.0-milestone3"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
    }
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2025.08.00")
    implementation(composeBom)

    implementation("androidx.core:core-ktx:1.15.0")
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.8.7")

    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")

    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.9.0")

    debugImplementation("androidx.compose.ui:ui-tooling")
}
'''[1:],

    "app/src/main/AndroidManifest.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.ACCESS_WIFI_STATE" />

    <application
        android:name=".VR300Application"
        android:allowBackup="false"
        android:label="@string/app_name"
        android:networkSecurityConfig="@xml/network_security_config"
        android:supportsRtl="true"
        android:theme="@style/Theme.VR300Manager">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:windowSoftInputMode="adjustResize">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>

</manifest>
'''[1:],

    "app/src/main/java/com/vr300manager/app/VR300Application.kt": r'''
package com.vr300manager.app

import android.app.Application
import com.vr300manager.app.core.network.WifiNetworkGatewayLocator
import com.vr300manager.app.core.router.session.RouterSessionRepository
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import com.vr300manager.app.feature.dashboard.data.DashboardRepository

class AppContainer(application: Application) {
    val gatewayLocator = WifiNetworkGatewayLocator(application.applicationContext)
    val sessionClient = Vr300V2SessionClient()
    val sessionRepository = RouterSessionRepository(sessionClient, gatewayLocator)
    val dashboardRepository = DashboardRepository(sessionClient)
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

    "app/src/main/java/com/vr300manager/app/core/router/model/FeatureState.kt": r'''
package com.vr300manager.app.core.router.model

enum class LimitationSource {
    HARDWARE,
    FIRMWARE,
    MODE,
    NETWORK
}

sealed interface FeatureState<out T> {
    data class Available<T>(val data: T) : FeatureState<T>
    data class Unavailable(
        val reason: String,
        val source: LimitationSource
    ) : FeatureState<Nothing>
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/core/router/session/RouterSessionRepository.kt": r'''
package com.vr300manager.app.core.router.session

import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.network.WifiNetworkGatewayLocator
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

sealed interface RouterSessionStatus {
    data object Disconnected : RouterSessionStatus
    data object Connecting : RouterSessionStatus
    data class Connected(val details: RouterAuthResult.Authenticated) : RouterSessionStatus
    data class Error(val message: String) : RouterSessionStatus
}

class RouterSessionRepository(
    val client: Vr300V2SessionClient,
    private val gatewayLocator: WifiNetworkGatewayLocator
) {
    private val _sessionStatus = MutableStateFlow<RouterSessionStatus>(RouterSessionStatus.Disconnected)
    val sessionStatus: StateFlow<RouterSessionStatus> = _sessionStatus.asStateFlow()

    fun currentGateway(): WifiGatewayContext = gatewayLocator.inspectActiveWifi()

    suspend fun connect(
        hostInput: String,
        username: String,
        password: String
    ): RouterAuthResult {
        val gw = gatewayLocator.inspectActiveWifi()
        if (!gw.isWifiConnected) {
            val err = RouterAuthResult.Failed("Wi-Fi", gw.statusMessage)
            _sessionStatus.value = RouterSessionStatus.Error(gw.statusMessage)
            return err
        }

        _sessionStatus.value = RouterSessionStatus.Connecting
        val result = client.authenticate(
            rawHostOrUrl = hostInput,
            username = username.trim().ifEmpty { "admin" },
            password = password,
            gatewayContext = gw
        )

        _sessionStatus.value = when (result) {
            is RouterAuthResult.Authenticated -> RouterSessionStatus.Connected(result)
            is RouterAuthResult.WrongPassword -> RouterSessionStatus.Error(
                buildString {
                    append("Incorrect router password (code ${result.code}).")
                    result.attemptsUsed?.let { append(" Attempts used: $it.") }
                    result.forbidSeconds?.takeIf { it > 0 }?.let { append(" Wait ${it}s.") }
                }
            )
            is RouterAuthResult.LockedOut -> RouterSessionStatus.Error(
                "Router login locked (${result.forbidSeconds ?: "?"}s remaining)."
            )
            is RouterAuthResult.Failed -> RouterSessionStatus.Error(
                "Authentication failed at [${result.stage}]: ${result.message}"
            )
        }
        return result
    }

    suspend fun disconnect() {
        client.logout()
        _sessionStatus.value = RouterSessionStatus.Disconnected
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/model/DashboardModels.kt": r'''
package com.vr300manager.app.feature.dashboard.model

import com.vr300manager.app.core.router.model.FeatureState

data class DeviceIdentity(
    val modelName: String,
    val hardwareVersion: String,
    val firmwareVersion: String,
    val uptimeSeconds: Long,
    val operationMode: String
)

data class WanSummary(
    val activeName: String,
    val connectionType: String,
    val status: String,
    val externalIp: String,
    val gateway: String,
    val dnsServers: List<String>
)

data class DslSummary(
    val status: String,
    val modulation: String,
    val annexType: String?,
    val downstreamKbps: Long?,
    val upstreamKbps: Long?,
    val downstreamMaxKbps: Long?,
    val upstreamMaxKbps: Long?,
    val snrDownTenthsDb: Int?,
    val snrUpTenthsDb: Int?,
    val attenDownTenthsDb: Int?,
    val attenUpTenthsDb: Int?,
    val crcErrors: Long?,
    val fecErrors: Long?
)

data class LanSummary(
    val gatewayIp: String,
    val subnetMask: String,
    val macAddress: String?,
    val dhcpEnabled: Boolean?
)

data class WlanRadioSummary(
    val bandLabel: String,
    val ssid: String,
    val enabled: Boolean,
    val channel: String,
    val bandwidth: String?
)

data class WirelessSummary(
    val radios: List<WlanRadioSummary>,
    val guest24Enabled: Boolean?,
    val guest5Enabled: Boolean?
)

data class ClientsSummary(
    val totalKnown: Int,
    val activeCount: Int,
    val wiredCount: Int?,
    val wirelessCount: Int?
)

data class DashboardSnapshot(
    val refreshedAtUtc: String,
    val identity: FeatureState<DeviceIdentity>,
    val wan: FeatureState<WanSummary>,
    val dsl: FeatureState<DslSummary>,
    val lan: FeatureState<LanSummary>,
    val wireless: FeatureState<WirelessSummary>,
    val clients: FeatureState<ClientsSummary>
)
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/data/DashboardRepository.kt": r'''
package com.vr300manager.app.feature.dashboard.data

import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.mib.MibBatchResponse
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.model.LimitationSource
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import com.vr300manager.app.feature.dashboard.model.ClientsSummary
import com.vr300manager.app.feature.dashboard.model.DashboardSnapshot
import com.vr300manager.app.feature.dashboard.model.DeviceIdentity
import com.vr300manager.app.feature.dashboard.model.DslSummary
import com.vr300manager.app.feature.dashboard.model.LanSummary
import com.vr300manager.app.feature.dashboard.model.WanSummary
import com.vr300manager.app.feature.dashboard.model.WirelessSummary
import com.vr300manager.app.feature.dashboard.model.WlanRadioSummary
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

class DashboardRepository(private val client: Vr300V2SessionClient) {

    suspend fun fetchDashboard(): DashboardSnapshot {
        val identity = loadIdentity()
        val mode = (identity as? FeatureState.Available)?.data?.operationMode ?: "Unknown"
        val wan = loadWan()
        val dsl = loadDsl(mode)
        val lan = loadLan()
        val wireless = loadWireless()
        val clients = loadClients()
        val nowUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

        return DashboardSnapshot(
            refreshedAtUtc = nowUtc,
            identity = identity,
            wan = wan,
            dsl = dsl,
            lan = lan,
            wireless = wireless,
            clients = clients
        )
    }

    private suspend fun loadIdentity(): FeatureState<DeviceIdentity> {
        val devRes = querySafe(
            ActCommand(
                ActType.GET,
                "IGD_DEV_INFO",
                attributes = listOf("modelName", "hardwareVersion", "softwareVersion", "upTime")
            )
        )
        val modeRes = querySafe(
            ActCommand(ActType.GET, "SYS_MODE", attributes = listOf("mode"))
        )

        val dev = devRes.getOrElse {
            return FeatureState.Unavailable("Unable to read IGD_DEV_INFO: ${it.message}", LimitationSource.NETWORK)
        }
        if (dev.errorCode != 0 || dev.instances.isEmpty()) {
            return FeatureState.Unavailable("IGD_DEV_INFO returned [error]${dev.errorCode}", LimitationSource.FIRMWARE)
        }
        val props = dev.instances.first().properties
        val modeProps = modeRes.getOrNull()?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()?.properties.orEmpty()

        return FeatureState.Available(
            DeviceIdentity(
                modelName = props["modelName"] ?: "Archer VR300",
                hardwareVersion = props["hardwareVersion"] ?: "Unknown",
                firmwareVersion = props["softwareVersion"] ?: "Unknown",
                uptimeSeconds = props["upTime"]?.toLongOrNull() ?: 0L,
                operationMode = modeProps["mode"] ?: "Unknown"
            )
        )
    }

    private suspend fun loadWan(): FeatureState<WanSummary> {
        val ppp = querySafe(
            ActCommand(
                ActType.GL,
                "WAN_PPP_CONN",
                attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")
            )
        ).getOrNull()

        val ip = querySafe(
            ActCommand(
                ActType.GL,
                "WAN_IP_CONN",
                attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")
            )
        ).getOrNull()

        val activePpp = ppp?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull {
            it.properties["enable"] == "1" || it.properties["connectionStatus"].equals("Connected", true)
        } ?: ppp?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()

        val activeIp = ip?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull {
            it.properties["enable"] == "1" || it.properties["connectionStatus"].equals("Connected", true)
        } ?: ip?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()

        val chosen = when {
            activePpp != null && activePpp.properties["connectionStatus"].equals("Connected", true) -> "PPPoE" to activePpp.properties
            activeIp != null && activeIp.properties["connectionStatus"].equals("Connected", true) -> "IPoE/DHCP" to activeIp.properties
            activePpp != null -> "PPPoE" to activePpp.properties
            activeIp != null -> "IPoE/DHCP" to activeIp.properties
            else -> null
        } ?: return FeatureState.Unavailable("No configured WAN_PPP_CONN or WAN_IP_CONN instances found.", LimitationSource.FIRMWARE)

        val (connType, p) = chosen
        val dns = p["DNSServers"]
            ?.split(",")
            ?.map { it.trim() }
            ?.filter { it.isNotEmpty() && it != "0.0.0.0" }
            .orEmpty()

        return FeatureState.Available(
            WanSummary(
                activeName = p["name"] ?: connType,
                connectionType = connType,
                status = p["connectionStatus"] ?: "Unknown",
                externalIp = p["externalIPAddress"]?.ifBlank { "0.0.0.0" } ?: "0.0.0.0",
                gateway = p["defaultGateway"]?.ifBlank { "—" } ?: "—",
                dnsServers = dns
            )
        )
    }

    private suspend fun loadDsl(operationMode: String): FeatureState<DslSummary> {
        if (!operationMode.equals("DSL", ignoreCase = true) && !operationMode.equals("Unknown", ignoreCase = true)) {
            return FeatureState.Unavailable(
                "Router is in $operationMode mode (DSL modem interface inactive).",
                LimitationSource.MODE
            )
        }

        val dslResp = querySafe(
            ActCommand(
                ActType.GL,
                "WAN_DSL_INTF_CFG",
                attributes = listOf(
                    "status", "modulationType", "X_TP_AnnexType",
                    "downstreamCurrRate", "upstreamCurrRate",
                    "downstreamMaxRate", "upstreamMaxRate",
                    "downstreamNoiseMargin", "upstreamNoiseMargin",
                    "downstreamAttenuation", "upstreamAttenuation"
                )
            )
        ).getOrElse {
            return FeatureState.Unavailable("Failed to read WAN_DSL_INTF_CFG: ${it.message}", LimitationSource.NETWORK)
        }

        if (dslResp.errorCode != 0) {
            return FeatureState.Unavailable("WAN_DSL_INTF_CFG returned [error]${dslResp.errorCode}", LimitationSource.FIRMWARE)
        }

        val active = dslResp.instances.firstOrNull {
            val st = it.properties["status"].orEmpty()
            st.isNotBlank() && !st.equals("Disabled", ignoreCase = true)
        } ?: dslResp.instances.firstOrNull()
            ?: return FeatureState.Unavailable("No DSL interface slots returned.", LimitationSource.HARDWARE)

        val statsResp = querySafe(
            ActCommand(
                ActType.GL,
                "WAN_DSL_INTF_STATS_TOTAL",
                attributes = listOf("CRCErrors", "FECErrors", "ATUCCRCErrors", "ATUCFECErrors")
            )
        ).getOrNull()

        val statProps = statsResp?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()?.properties.orEmpty()
        val p = active.properties

        return FeatureState.Available(
            DslSummary(
                status = p["status"] ?: "Unknown",
                modulation = p["modulationType"] ?: "Unknown",
                annexType = p["X_TP_AnnexType"],
                downstreamKbps = p["downstreamCurrRate"]?.toLongOrNull(),
                upstreamKbps = p["upstreamCurrRate"]?.toLongOrNull(),
                downstreamMaxKbps = p["downstreamMaxRate"]?.toLongOrNull(),
                upstreamMaxKbps = p["upstreamMaxRate"]?.toLongOrNull(),
                snrDownTenthsDb = p["downstreamNoiseMargin"]?.toIntOrNull(),
                snrUpTenthsDb = p["upstreamNoiseMargin"]?.toIntOrNull(),
                attenDownTenthsDb = p["downstreamAttenuation"]?.toIntOrNull(),
                attenUpTenthsDb = p["upstreamAttenuation"]?.toIntOrNull(),
                crcErrors = statProps["CRCErrors"]?.toLongOrNull(),
                fecErrors = statProps["FECErrors"]?.toLongOrNull()
            )
        )
    }

    private suspend fun loadLan(): FeatureState<LanSummary> {
        val lanResp = querySafe(
            ActCommand(
                ActType.GL,
                "LAN_IP_INTF",
                attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")
            )
        ).getOrElse {
            return FeatureState.Unavailable("Failed to read LAN_IP_INTF: ${it.message}", LimitationSource.NETWORK)
        }

        if (lanResp.errorCode != 0 || lanResp.instances.isEmpty()) {
            return FeatureState.Unavailable("LAN_IP_INTF returned [error]${lanResp.errorCode}", LimitationSource.FIRMWARE)
        }

        val p = lanResp.instances.first().properties
        val dhcpResp = querySafe(
            ActCommand(
                ActType.GET,
                "LAN_HOST_CFG",
                stack = "1,0,0,0,0,0",
                attributes = listOf("DHCPServerEnable")
            )
        ).getOrNull()

        val dhcpEnabled = dhcpResp?.takeIf { it.errorCode == 0 }?.instances?.firstOrNull()
            ?.properties?.get("DHCPServerEnable")?.let { it == "1" }

        return FeatureState.Available(
            LanSummary(
                gatewayIp = p["IPInterfaceIPAddress"] ?: "Unknown",
                subnetMask = p["IPInterfaceSubnetMask"] ?: "Unknown",
                macAddress = p["X_TP_MACAddress"],
                dhcpEnabled = dhcpEnabled
            )
        )
    }

    private suspend fun loadWireless(): FeatureState<WirelessSummary> {
        // Use verified TR-098 attributes; fall back to minimal set if firmware rejects optional fields
        var wlanResp = querySafe(
            ActCommand(
                ActType.GL,
                "LAN_WLAN",
                attributes = listOf("enable", "SSID", "X_TP_Band", "channel", "X_TP_Bandwidth")
            )
        ).getOrElse {
            return FeatureState.Unavailable("Failed to read LAN_WLAN: ${it.message}", LimitationSource.NETWORK)
        }

        if (wlanResp.errorCode != 0) {
            wlanResp = querySafe(
                ActCommand(
                    ActType.GL,
                    "LAN_WLAN",
                    attributes = listOf("enable", "X_TP_Band", "SSID", "channel")
                )
            ).getOrDefault(wlanResp)
        }

        if (wlanResp.errorCode != 0) {
            return FeatureState.Unavailable(
                "LAN_WLAN returned [error]${wlanResp.errorCode} on this firmware build.",
                LimitationSource.FIRMWARE
            )
        }

        val radios = wlanResp.instances.mapIndexed { idx, inst ->
            val p = inst.properties
            WlanRadioSummary(
                bandLabel = p["X_TP_Band"] ?: if (idx == 0) "2.4GHz" else "5GHz",
                ssid = p["SSID"] ?: "(Hidden/Unset)",
                enabled = p["enable"] == "1",
                channel = p["channel"] ?: "Auto",
                bandwidth = p["X_TP_Bandwidth"]
            )
        }

        val guestResp = querySafe(
            ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name"))
        ).getOrNull()

        val guests = guestResp?.takeIf { it.errorCode == 0 }?.instances.orEmpty()
        val g24 = guests.getOrNull(0)?.properties?.get("enable")?.let { it == "1" }
        val g5 = guests.getOrNull(1)?.properties?.get("enable")?.let { it == "1" }

        return FeatureState.Available(
            WirelessSummary(
                radios = radios,
                guest24Enabled = g24,
                guest5Enabled = g5
            )
        )
    }

    private suspend fun loadClients(): FeatureState<ClientsSummary> {
        var hostResp = querySafe(
            ActCommand(
                ActType.GL,
                "LAN_HOST_ENTRY",
                attributes = listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")
            )
        ).getOrElse {
            return FeatureState.Unavailable("Failed to read LAN_HOST_ENTRY: ${it.message}", LimitationSource.NETWORK)
        }

        if (hostResp.errorCode != 0) {
            hostResp = querySafe(
                ActCommand(
                    ActType.GL,
                    "LAN_HOST_ENTRY",
                    attributes = listOf("hostName", "IPAddress", "MACAddress", "active")
                )
            ).getOrDefault(hostResp)
        }

        if (hostResp.errorCode != 0) {
            return FeatureState.Unavailable("LAN_HOST_ENTRY returned [error]${hostResp.errorCode}", LimitationSource.FIRMWARE)
        }

        val items = hostResp.instances
        val activeItems = items.filter { it.properties["active"] == "1" }
        val hasConnType = items.any { it.properties.containsKey("X_TP_ConnType") }
        val wired = if (hasConnType) {
            activeItems.count { it.properties["X_TP_ConnType"].orEmpty().contains("Eth", ignoreCase = true) || it.properties["X_TP_ConnType"] == "0" }
        } else null
        val wireless = if (wired != null) (activeItems.size - wired).coerceAtLeast(0) else null

        return FeatureState.Available(
            ClientsSummary(
                totalKnown = items.size,
                activeCount = activeItems.size,
                wiredCount = wired,
                wirelessCount = wireless
            )
        )
    }

    private suspend fun querySafe(cmd: ActCommand): Result<MibBatchResponse> {
        return client.executeAct(listOf(cmd))
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/ui/DashboardViewModel.kt": r'''
package com.vr300manager.app.feature.dashboard.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.vr300manager.app.VR300Application
import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.router.session.RouterAuthResult
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.feature.dashboard.model.DashboardSnapshot
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class DashboardUiState(
    val gatewayContext: WifiGatewayContext,
    val hostInput: String,
    val usernameInput: String = "admin",
    val passwordInput: String = "",
    val sessionStatus: RouterSessionStatus = RouterSessionStatus.Disconnected,
    val isRefreshing: Boolean = false,
    val snapshot: DashboardSnapshot? = null
)

class DashboardViewModel(application: Application) : AndroidViewModel(application) {

    private val container = (application as VR300Application).container
    private val sessionRepo = container.sessionRepository
    private val dashboardRepo = container.dashboardRepository

    private val _uiState: MutableStateFlow<DashboardUiState>

    init {
        val gw = sessionRepo.currentGateway()
        _uiState = MutableStateFlow(
            DashboardUiState(
                gatewayContext = gw,
                hostInput = gw.gatewayIp ?: "192.168.1.1"
            )
        )

        viewModelScope.launch {
            sessionRepo.sessionStatus.collect { status ->
                _uiState.update { it.copy(sessionStatus = status) }
            }
        }
    }

    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    fun refreshGateway() {
        val gw = sessionRepo.currentGateway()
        _uiState.update {
            it.copy(
                gatewayContext = gw,
                hostInput = gw.gatewayIp ?: it.hostInput
            )
        }
    }

    fun updateHost(value: String) {
        _uiState.update { it.copy(hostInput = value) }
    }

    fun updateUsername(value: String) {
        _uiState.update { it.copy(usernameInput = value) }
    }

    fun updatePassword(value: String) {
        _uiState.update { it.copy(passwordInput = value) }
    }

    fun connectAndLoad() {
        val state = _uiState.value
        if (state.passwordInput.isEmpty()) return
        val pwd = state.passwordInput

        viewModelScope.launch {
            val auth = sessionRepo.connect(
                hostInput = state.hostInput,
                username = state.usernameInput,
                password = pwd
            )
            if (auth is RouterAuthResult.Authenticated) {
                _uiState.update { it.copy(passwordInput = "") }
                refreshDashboard()
            }
        }
    }

    fun refreshDashboard() {
        if (sessionRepo.sessionStatus.value !is RouterSessionStatus.Connected) return
        viewModelScope.launch {
            _uiState.update { it.copy(isRefreshing = true) }
            val snap = dashboardRepo.fetchDashboard()
            _uiState.update { it.copy(isRefreshing = false, snapshot = snap) }
        }
    }

    fun logout() {
        viewModelScope.launch {
            sessionRepo.disconnect()
            _uiState.update { it.copy(snapshot = null, isRefreshing = false) }
        }
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/ui/DashboardScreen.kt": r'''
package com.vr300manager.app.feature.dashboard.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.Devices
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.PowerSettingsNew
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Router
import androidx.compose.material.icons.rounded.SettingsEthernet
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
import com.vr300manager.app.feature.dashboard.model.ClientsSummary
import com.vr300manager.app.feature.dashboard.model.DashboardSnapshot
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
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("VR300 V2 Manager", style = MaterialTheme.typography.titleLarge)
                        Text(
                            if (isConnected) "Connected • Live Dashboard" else "Not Connected",
                            style = MaterialTheme.typography.labelMedium,
                            color = if (isConnected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                },
                actions = {
                    if (isConnected) {
                        IconButton(onClick = viewModel::refreshDashboard, enabled = !uiState.isRefreshing) {
                            Icon(Icons.Rounded.Refresh, contentDescription = "Refresh Dashboard")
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
                item {
                    Spacer(modifier = Modifier.height(4.dp))
                    LoginCard(uiState = uiState, viewModel = viewModel)
                }
            } else {
                if (uiState.isRefreshing) {
                    item { LinearProgressIndicator(modifier = Modifier.fillMaxWidth()) }
                }
                val snap = uiState.snapshot
                if (snap != null) {
                    item { IdentityCard(snap.identity) }
                    item { WanCard(snap.wan) }
                    item { DslCard(snap.dsl) }
                    item { WirelessCard(snap.wireless) }
                    item { LanAndClientsCard(snap.lan, snap.clients) }
                }
            }
            item { Spacer(modifier = Modifier.height(24.dp)) }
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

            OutlinedTextField(
                value = uiState.hostInput,
                onValueChange = viewModel::updateHost,
                label = { Text("Router Gateway IP") },
                singleLine = true,
                enabled = !isConnecting,
                modifier = Modifier.fillMaxWidth()
            )
            OutlinedTextField(
                value = uiState.usernameInput,
                onValueChange = viewModel::updateUsername,
                label = { Text("Username") },
                singleLine = true,
                enabled = !isConnecting,
                modifier = Modifier.fillMaxWidth()
            )
            OutlinedTextField(
                value = uiState.passwordInput,
                onValueChange = viewModel::updatePassword,
                label = { Text("Router Admin Password") },
                leadingIcon = { Icon(Icons.Rounded.Lock, contentDescription = null) },
                trailingIcon = {
                    IconButton(onClick = { showPwd = !showPwd }) {
                        Icon(
                            if (showPwd) Icons.Rounded.VisibilityOff else Icons.Rounded.Visibility,
                            contentDescription = "Toggle password"
                        )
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
    DashboardSectionCard(title = "Router Status", icon = Icons.Rounded.Router) {
        when (state) {
            is FeatureState.Available -> {
                val d = state.data
                MetricRow("Model", d.modelName)
                MetricRow("Hardware", d.hardwareVersion)
                MetricRow("Firmware", d.firmwareVersion)
                MetricRow("Operation Mode", d.operationMode)
                MetricRow("Uptime", formatUptime(d.uptimeSeconds))
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun WanCard(state: FeatureState<WanSummary>) {
    val connected = (state as? FeatureState.Available)?.data?.status.equals("Connected", true)
    DashboardSectionCard(
        title = "Internet / WAN",
        icon = if (connected) Icons.Rounded.CloudDone else Icons.Rounded.CloudOff,
        badge = (state as? FeatureState.Available)?.data?.status
    ) {
        when (state) {
            is FeatureState.Available -> {
                val w = state.data
                MetricRow("Interface", "${w.activeName} (${w.connectionType})")
                MetricRow("Public IPv4", w.externalIp)
                MetricRow("WAN Gateway", w.gateway)
                MetricRow("DNS Servers", w.dnsServers.joinToString(", ").ifBlank { "None" })
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun DslCard(state: FeatureState<DslSummary>) {
    DashboardSectionCard(
        title = "DSL Line Statistics",
        icon = Icons.Rounded.Speed,
        badge = (state as? FeatureState.Available)?.data?.modulation
    ) {
        when (state) {
            is FeatureState.Available -> {
                val d = state.data
                MetricRow("Line Status", d.status)
                MetricRow(
                    "Current Sync",
                    "${formatKbps(d.downstreamKbps)} ↓  /  ${formatKbps(d.upstreamKbps)} ↑"
                )
                if (d.downstreamMaxKbps != null || d.upstreamMaxKbps != null) {
                    MetricRow(
                        "Max Attainable",
                        "${formatKbps(d.downstreamMaxKbps)} ↓  /  ${formatKbps(d.upstreamMaxKbps)} ↑"
                    )
                }
                MetricRow(
                    "SNR Margin",
                    "${formatTenthsDb(d.snrDownTenthsDb)} ↓  /  ${formatTenthsDb(d.snrUpTenthsDb)} ↑"
                )
                MetricRow(
                    "Line Attenuation",
                    "${formatTenthsDb(d.attenDownTenthsDb)} ↓  /  ${formatTenthsDb(d.attenUpTenthsDb)} ↑"
                )
                if (d.crcErrors != null || d.fecErrors != null) {
                    MetricRow("CRC / FEC Errors", "${d.crcErrors ?: "—"} / ${d.fecErrors ?: "—"}")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun WirelessCard(state: FeatureState<WirelessSummary>) {
    DashboardSectionCard(title = "Wireless Networks", icon = Icons.Rounded.Wifi) {
        when (state) {
            is FeatureState.Available -> {
                val w = state.data
                w.radios.forEachIndexed { index, radio ->
                    if (index > 0) HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                    MetricRow(
                        label = "${radio.bandLabel} (${if (radio.enabled) "ON" else "OFF"})",
                        value = "${radio.ssid} • Ch ${radio.channel}${radio.bandwidth?.let { " • $it" } ?: ""}"
                    )
                }
                if (w.guest24Enabled != null || w.guest5Enabled != null) {
                    HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                    MetricRow(
                        "Guest Wi-Fi",
                        "2.4G: ${if (w.guest24Enabled == true) "ON" else "OFF"} • 5G: ${if (w.guest5Enabled == true) "ON" else "OFF"}"
                    )
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun LanAndClientsCard(
    lanState: FeatureState<LanSummary>,
    clientsState: FeatureState<ClientsSummary>
) {
    DashboardSectionCard(title = "LAN & Connected Devices", icon = Icons.Rounded.Devices) {
        when (lanState) {
            is FeatureState.Available -> {
                val l = lanState.data
                MetricRow("LAN IP / Mask", "${l.gatewayIp} / ${l.subnetMask}")
                l.dhcpEnabled?.let { MetricRow("DHCP Server", if (it) "Enabled" else "Disabled") }
                l.macAddress?.let { MetricRow("LAN MAC", it) }
            }
            is FeatureState.Unavailable -> UnavailableNote(lanState)
        }
        HorizontalDivider(modifier = Modifier.padding(vertical = 6.dp))
        when (clientsState) {
            is FeatureState.Available -> {
                val c = clientsState.data
                MetricRow("Active / Known Clients", "${c.activeCount} active / ${c.totalKnown} total")
                if (c.wiredCount != null && c.wirelessCount != null) {
                    MetricRow("Active Breakdown", "${c.wirelessCount} wireless • ${c.wiredCount} wired")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(clientsState)
        }
    }
}

@Composable
private fun DashboardSectionCard(
    title: String,
    icon: ImageVector,
    badge: String? = null,
    content: @Composable () -> Unit
) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                }
                if (!badge.isNullOrBlank()) {
                    AssistChip(onClick = {}, label = { Text(badge) })
                }
            }
            content()
        }
    }
}

@Composable
private fun MetricRow(label: String, value: String) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.weight(0.42f)
        )
        Text(
            text = value,
            style = MaterialTheme.typography.bodySmall,
            fontWeight = FontWeight.Medium,
            modifier = Modifier.weight(0.58f)
        )
    }
}

@Composable
private fun UnavailableNote(state: FeatureState.Unavailable) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Icon(Icons.Rounded.Info, contentDescription = null, modifier = Modifier.size(16.dp))
        Spacer(modifier = Modifier.width(6.dp))
        Text(
            text = "Unavailable (${state.source.name}): ${state.reason}",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

private fun formatUptime(seconds: Long): String {
    val days = seconds / 86400
    val hours = (seconds % 86400) / 3600
    val mins = (seconds % 3600) / 60
    return buildString {
        if (days > 0) append("${days}d ")
        if (hours > 0 || days > 0) append("${hours}h ")
        append("${mins}m")
    }
}

private fun formatKbps(kbps: Long?): String {
    if (kbps == null) return "—"
    return String.format(Locale.US, "%.2f Mbps", kbps / 1000.0)
}

private fun formatTenthsDb(tenths: Int?): String {
    if (tenths == null) return "—"
    return String.format(Locale.US, "%.1f dB", tenths / 10.0)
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
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.Dashboard
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.vr300manager.app.feature.dashboard.ui.DashboardScreen
import com.vr300manager.app.feature.inspector.ui.ProtocolInspectorScreen
import com.vr300manager.app.feature.validation.ui.AuthValidationScreen
import com.vr300manager.app.ui.theme.VR300ManagerTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            VR300ManagerTheme {
                var selectedTab by rememberSaveable { mutableIntStateOf(0) }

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
                                icon = { Icon(Icons.Rounded.VerifiedUser, contentDescription = null) },
                                label = { Text("Validate") }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 2,
                                onClick = { selectedTab = 2 },
                                icon = { Icon(Icons.Rounded.Build, contentDescription = null) },
                                label = { Text("Inspector") }
                            )
                        }
                    }
                ) { innerPadding ->
                    when (selectedTab) {
                        0 -> DashboardScreen(modifier = Modifier.padding(innerPadding))
                        1 -> AuthValidationScreen(modifier = Modifier.padding(innerPadding))
                        else -> ProtocolInspectorScreen(modifier = Modifier.padding(innerPadding))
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
        "app/src/main/java/com/vr300manager/app/core/router/session/RouterSessionRepository.kt",
        "app/src/main/java/com/vr300manager/app/feature/dashboard/data/DashboardRepository.kt",
        "app/src/main/java/com/vr300manager/app/feature/dashboard/ui/DashboardScreen.kt",
    ]
    missing = [p for p in required if not (root / p).is_file()]
    if missing:
        print(f"ERROR: Missing expected files: {missing}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

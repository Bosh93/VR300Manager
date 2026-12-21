package com.vr300manager.app.feature.dashboard.data

import com.vr300manager.app.core.router.history.CachedCapabilities
import com.vr300manager.app.core.router.history.CapabilityCacheStore
import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.mib.MibObjectInstance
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

class DashboardRepository(
    private val client: Vr300V2SessionClient,
    private val capabilityCache: CapabilityCacheStore
) {
    private var memoryCaps: CachedCapabilities? = null

    fun resetCapabilityCache() {
        memoryCaps = null
    }

    suspend fun fetchDashboardProgressive(
        onCoreReady: (DashboardSnapshot) -> Unit
    ): DashboardSnapshot {
        val startMs = System.currentTimeMillis()
        val cached = memoryCaps
        if (cached != null) return fetchSingleFastBatch(cached, startMs)

        val coreCommands = listOf(
            ActCommand(ActType.GET, "IGD_DEV_INFO", attributes = listOf("modelName", "hardwareVersion", "softwareVersion", "upTime")),
            ActCommand(ActType.GET, "SYS_MODE", attributes = listOf("mode")),
            ActCommand(ActType.GL, "WAN_PPP_CONN", attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")),
            ActCommand(ActType.GL, "WAN_IP_CONN", attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")),
            ActCommand(ActType.GL, "WAN_DSL_INTF_CFG", attributes = listOf("status", "modulationType", "downstreamCurrRate", "upstreamCurrRate", "downstreamMaxRate", "upstreamMaxRate", "downstreamNoiseMargin", "upstreamNoiseMargin", "downstreamAttenuation", "upstreamAttenuation")),
            ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "active"))
        )

        val coreRes = client.executeAct(coreCommands)
        val coreBatch = coreRes.getOrNull()
        val nowUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

        if (coreBatch == null || coreBatch.errorCode != 0) {
            val errMsg = coreRes.exceptionOrNull()?.message ?: "Batch returned [error]${coreBatch?.errorCode}"
            val unavail = FeatureState.Unavailable(errMsg, LimitationSource.NETWORK)
            return DashboardSnapshot(nowUtc, System.currentTimeMillis() - startMs, unavail, unavail, unavail, unavail, unavail, unavail)
        }

        val byBlock = coreBatch.instances.groupBy { it.blockIndex }
        val identity = buildIdentity(byBlock[0].orEmpty(), byBlock[1].orEmpty())
        val opMode = (identity as? FeatureState.Available)?.data?.operationMode ?: "Unknown"
        val fwKey = (identity as? FeatureState.Available)?.data?.firmwareVersion ?: "vr300v2"

        val loadingState = FeatureState.Unavailable("Loading extended modules...", LimitationSource.NETWORK)
        val coreSnapshot = DashboardSnapshot(
            refreshedAtUtc = nowUtc,
            loadDurationMs = System.currentTimeMillis() - startMs,
            identity = identity,
            wan = buildWan(byBlock[2].orEmpty(), byBlock[3].orEmpty()),
            dsl = buildDsl(opMode, byBlock[4].orEmpty(), emptyList()),
            lan = loadingState,
            wireless = loadingState,
            clients = buildClients(byBlock[5].orEmpty(), connTypeSupported = false)
        )

        val diskCaps = capabilityCache.load(fwKey)
        if (diskCaps != null) {
            memoryCaps = diskCaps
            onCoreReady(coreSnapshot)
            return fetchSingleFastBatch(diskCaps, startMs)
        }

        onCoreReady(coreSnapshot)
        val resolved = resolveOptionalCapabilities(fwKey)
        memoryCaps = resolved
        capabilityCache.save(resolved)
        return fetchSingleFastBatch(resolved, startMs)
    }

    private suspend fun fetchSingleFastBatch(caps: CachedCapabilities, startMs: Long): DashboardSnapshot {
        val commands = mutableListOf<ActCommand>()
        val keyMap = mutableMapOf<String, Int>()
        fun addCmd(tag: String, cmd: ActCommand) {
            keyMap[tag] = commands.size
            commands += cmd
        }

        addCmd("DEV", ActCommand(ActType.GET, "IGD_DEV_INFO", attributes = listOf("modelName", "hardwareVersion", "softwareVersion", "upTime")))
        addCmd("MODE", ActCommand(ActType.GET, "SYS_MODE", attributes = listOf("mode")))
        addCmd("PPP", ActCommand(ActType.GL, "WAN_PPP_CONN", attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")))
        addCmd("IP", ActCommand(ActType.GL, "WAN_IP_CONN", attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")))
        addCmd("DSL", ActCommand(ActType.GL, "WAN_DSL_INTF_CFG", attributes = listOf("status", "modulationType", "downstreamCurrRate", "upstreamCurrRate", "downstreamMaxRate", "upstreamMaxRate", "downstreamNoiseMargin", "upstreamNoiseMargin", "downstreamAttenuation", "upstreamAttenuation")))

        val hostAttrs = if (caps.connTypeSupported) listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")
        else listOf("hostName", "IPAddress", "MACAddress", "active")
        addCmd("HOSTS", ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = hostAttrs))

        if (caps.dslStatsSupported) addCmd("DSL_STATS", ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors")))
        if (caps.lanIpSupported) addCmd("LAN_IP", ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")))
        if (caps.lanDhcpSupported) addCmd("DHCP", ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable")))
        if (caps.wlanSupported) addCmd("WLAN", ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel")))
        if (caps.guestWlanSupported) addCmd("GUEST", ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name")))

        val batchResult = client.executeAct(commands)
        val batch = batchResult.getOrNull()
        val nowUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

        if (batch == null || batch.errorCode != 0) {
            val errMsg = batchResult.exceptionOrNull()?.message ?: "Batch returned [error]${batch?.errorCode}"
            val unavail = FeatureState.Unavailable(errMsg, LimitationSource.NETWORK)
            return DashboardSnapshot(nowUtc, System.currentTimeMillis() - startMs, unavail, unavail, unavail, unavail, unavail, unavail)
        }

        val byBlock = batch.instances.groupBy { it.blockIndex }
        val identity = buildIdentity(keyMap["DEV"]?.let { byBlock[it] }.orEmpty(), keyMap["MODE"]?.let { byBlock[it] }.orEmpty())
        val opMode = (identity as? FeatureState.Available)?.data?.operationMode ?: "Unknown"

        return DashboardSnapshot(
            refreshedAtUtc = nowUtc,
            loadDurationMs = System.currentTimeMillis() - startMs,
            identity = identity,
            wan = buildWan(keyMap["PPP"]?.let { byBlock[it] }.orEmpty(), keyMap["IP"]?.let { byBlock[it] }.orEmpty()),
            dsl = buildDsl(opMode, keyMap["DSL"]?.let { byBlock[it] }.orEmpty(), keyMap["DSL_STATS"]?.let { byBlock[it] }.orEmpty()),
            lan = buildLan(caps, keyMap["LAN_IP"]?.let { byBlock[it] }.orEmpty(), keyMap["DHCP"]?.let { byBlock[it] }.orEmpty()),
            wireless = buildWireless(caps, keyMap["WLAN"]?.let { byBlock[it] }.orEmpty(), keyMap["GUEST"]?.let { byBlock[it] }.orEmpty()),
            clients = buildClients(keyMap["HOSTS"]?.let { byBlock[it] }.orEmpty(), caps.connTypeSupported)
        )
    }

    private suspend fun resolveOptionalCapabilities(fwKey: String): CachedCapabilities {
        val probeAll = client.executeAct(
            listOf(
                ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors")),
                ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")),
                ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable")),
                ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel")),
                ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name")),
                ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active"))
            )
        ).getOrNull()

        if (probeAll != null && probeAll.errorCode == 0) {
            return CachedCapabilities(fwKey, true, true, true, true, true, true)
        }

        return CachedCapabilities(
            firmwareKey = fwKey,
            dslStatsSupported = probeSingle(ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors"))),
            lanIpSupported = probeSingle(ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress"))),
            lanDhcpSupported = probeSingle(ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable"))),
            wlanSupported = probeSingle(ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel"))),
            guestWlanSupported = probeSingle(ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name"))),
            connTypeSupported = probeSingle(ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")))
        )
    }

    private suspend fun probeSingle(cmd: ActCommand): Boolean {
        val res = client.executeAct(listOf(cmd)).getOrNull()
        return res != null && res.errorCode == 0
    }

    private fun buildIdentity(devList: List<MibObjectInstance>, modeList: List<MibObjectInstance>): FeatureState<DeviceIdentity> {
        val p = devList.firstOrNull()?.properties ?: return FeatureState.Unavailable("IGD_DEV_INFO empty.", LimitationSource.FIRMWARE)
        val mode = modeList.firstOrNull()?.properties?.get("mode") ?: "Unknown"
        return FeatureState.Available(
            DeviceIdentity(
                modelName = p["modelName"] ?: "Archer VR300",
                hardwareVersion = p["hardwareVersion"] ?: "Unknown",
                firmwareVersion = p["softwareVersion"] ?: "Unknown",
                uptimeSeconds = p["upTime"]?.toLongOrNull() ?: 0L,
                operationMode = mode
            )
        )
    }

    private fun buildWan(pppList: List<MibObjectInstance>, ipList: List<MibObjectInstance>): FeatureState<WanSummary> {
        val activePpp = pppList.firstOrNull { it.properties["connectionStatus"].equals("Connected", true) } ?: pppList.firstOrNull()
        val activeIp = ipList.firstOrNull { it.properties["connectionStatus"].equals("Connected", true) } ?: ipList.firstOrNull()
        val chosen = when {
            activePpp != null && activePpp.properties["connectionStatus"].equals("Connected", true) -> "PPPoE" to activePpp.properties
            activeIp != null && activeIp.properties["connectionStatus"].equals("Connected", true) -> "IPoE/DHCP" to activeIp.properties
            activePpp != null -> "PPPoE" to activePpp.properties
            activeIp != null -> "IPoE/DHCP" to activeIp.properties
            else -> null
        } ?: return FeatureState.Unavailable("No configured WAN connections.", LimitationSource.FIRMWARE)

        val (connType, p) = chosen
        val dns = p["DNSServers"]?.split(",")?.map { it.trim() }?.filter { it.isNotEmpty() && it != "0.0.0.0" }.orEmpty()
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

    private fun buildDsl(opMode: String, dslList: List<MibObjectInstance>, statsList: List<MibObjectInstance>): FeatureState<DslSummary> {
        if (!opMode.equals("DSL", ignoreCase = true) && !opMode.equals("Unknown", ignoreCase = true)) {
            return FeatureState.Unavailable("Router is in $opMode mode.", LimitationSource.MODE)
        }
        val active = dslList.firstOrNull {
            val st = it.properties["status"].orEmpty()
            st.isNotBlank() && !st.equals("Disabled", ignoreCase = true)
        } ?: dslList.firstOrNull() ?: return FeatureState.Unavailable("No DSL slots.", LimitationSource.HARDWARE)

        val p = active.properties
        val st = statsList.firstOrNull()?.properties.orEmpty()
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
                crcErrors = st["CRCErrors"]?.toLongOrNull(),
                fecErrors = st["FECErrors"]?.toLongOrNull()
            )
        )
    }

    private fun buildLan(caps: CachedCapabilities, lanIpList: List<MibObjectInstance>, dhcpList: List<MibObjectInstance>): FeatureState<LanSummary> {
        if (!caps.lanIpSupported) return FeatureState.Unavailable("LAN_IP_INTF unavailable on this firmware.", LimitationSource.FIRMWARE)
        val p = lanIpList.firstOrNull()?.properties ?: return FeatureState.Unavailable("No LAN_IP_INTF instances.", LimitationSource.FIRMWARE)
        val dhcp = dhcpList.firstOrNull()?.properties?.get("DHCPServerEnable")?.let { it == "1" }
        return FeatureState.Available(LanSummary(p["IPInterfaceIPAddress"] ?: "Unknown", p["IPInterfaceSubnetMask"] ?: "Unknown", p["X_TP_MACAddress"], dhcp))
    }

    private fun buildWireless(caps: CachedCapabilities, wlanList: List<MibObjectInstance>, guestList: List<MibObjectInstance>): FeatureState<WirelessSummary> {
        if (!caps.wlanSupported) return FeatureState.Unavailable("LAN_WLAN unavailable on this firmware.", LimitationSource.FIRMWARE)
        val radios = wlanList.mapIndexed { idx, inst ->
            val p = inst.properties
            WlanRadioSummary(
                bandLabel = p["X_TP_Band"] ?: if (idx == 0) "2.4GHz" else "5GHz",
                ssid = p["SSID"] ?: "(Unset)",
                enabled = p["enable"] == "1",
                channel = p["channel"] ?: "Auto",
                bandwidth = p["X_TP_Bandwidth"]
            )
        }
        val g24 = guestList.getOrNull(0)?.properties?.get("enable")?.let { it == "1" }
        val g5 = guestList.getOrNull(1)?.properties?.get("enable")?.let { it == "1" }
        return FeatureState.Available(WirelessSummary(radios, g24, g5))
    }

    private fun buildClients(hostsList: List<MibObjectInstance>, connTypeSupported: Boolean): FeatureState<ClientsSummary> {
        val activeItems = hostsList.filter { it.properties["active"] == "1" }
        val wired = if (connTypeSupported) {
            activeItems.count {
                val t = it.properties["X_TP_ConnType"].orEmpty()
                t.contains("Eth", ignoreCase = true) || t == "0"
            }
        } else null
        val wireless = if (wired != null) (activeItems.size - wired).coerceAtLeast(0) else null
        return FeatureState.Available(ClientsSummary(hostsList.size, activeItems.size, wired, wireless))
    }
}

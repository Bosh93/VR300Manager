package com.vr300manager.app.feature.dashboard.data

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

class DashboardRepository(private val client: Vr300V2SessionClient) {

    private var capabilitiesResolved = false
    private var dslStatsSupported = false
    private var dslStatsError: String = ""
    private var lanIpSupported = false
    private var lanIpError: String = ""
    private var lanDhcpSupported = false
    private var wlanSupported = false
    private var wlanError: String = ""
    private var guestWlanSupported = false
    private var connTypeSupported = false

    fun resetCapabilityCache() {
        capabilitiesResolved = false
        dslStatsSupported = false
        dslStatsError = ""
        lanIpSupported = false
        lanIpError = ""
        lanDhcpSupported = false
        wlanSupported = false
        wlanError = ""
        guestWlanSupported = false
        connTypeSupported = false
    }

    suspend fun fetchDashboard(): DashboardSnapshot {
        if (!capabilitiesResolved) {
            probeOptionalCapabilitiesOnce()
        }

        // Build a single batched /cgi_gdpr call using only verified OIDs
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

        val hostAttrs = if (connTypeSupported) {
            listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")
        } else {
            listOf("hostName", "IPAddress", "MACAddress", "active")
        }
        addCmd("HOSTS", ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = hostAttrs))

        if (dslStatsSupported) {
            addCmd("DSL_STATS", ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors")))
        }
        if (lanIpSupported) {
            addCmd("LAN_IP", ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")))
        }
        if (lanDhcpSupported) {
            addCmd("DHCP", ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable")))
        }
        if (wlanSupported) {
            addCmd("WLAN", ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel")))
        }
        if (guestWlanSupported) {
            addCmd("GUEST", ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name")))
        }

        val batchResult = client.executeAct(commands)
        val batch = batchResult.getOrNull()
        val nowUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

        if (batch == null || batch.errorCode != 0) {
            val errMsg = batchResult.exceptionOrNull()?.message
                ?: "Batch request returned [error]${batch?.errorCode}"
            val unavail = FeatureState.Unavailable(errMsg, LimitationSource.NETWORK)
            return DashboardSnapshot(nowUtc, unavail, unavail, unavail, unavail, unavail, unavail)
        }

        val byBlock = batch.instances.groupBy { it.blockIndex }

        val devList = keyMap["DEV"]?.let { byBlock[it] }.orEmpty()
        val modeList = keyMap["MODE"]?.let { byBlock[it] }.orEmpty()
        val pppList = keyMap["PPP"]?.let { byBlock[it] }.orEmpty()
        val ipList = keyMap["IP"]?.let { byBlock[it] }.orEmpty()
        val dslList = keyMap["DSL"]?.let { byBlock[it] }.orEmpty()
        val dslStatsList = keyMap["DSL_STATS"]?.let { byBlock[it] }.orEmpty()
        val lanIpList = keyMap["LAN_IP"]?.let { byBlock[it] }.orEmpty()
        val dhcpList = keyMap["DHCP"]?.let { byBlock[it] }.orEmpty()
        val wlanList = keyMap["WLAN"]?.let { byBlock[it] }.orEmpty()
        val guestList = keyMap["GUEST"]?.let { byBlock[it] }.orEmpty()
        val hostsList = keyMap["HOSTS"]?.let { byBlock[it] }.orEmpty()

        val identity = buildIdentity(devList, modeList)
        val opMode = (identity as? FeatureState.Available)?.data?.operationMode ?: "Unknown"

        return DashboardSnapshot(
            refreshedAtUtc = nowUtc,
            identity = identity,
            wan = buildWan(pppList, ipList),
            dsl = buildDsl(opMode, dslList, dslStatsList),
            lan = buildLan(lanIpList, dhcpList),
            wireless = buildWireless(wlanList, guestList),
            clients = buildClients(hostsList)
        )
    }

    private suspend fun probeOptionalCapabilitiesOnce() {
        // 1. Try all optional OIDs together in a single batch first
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
            dslStatsSupported = true
            lanIpSupported = true
            lanDhcpSupported = true
            wlanSupported = true
            guestWlanSupported = true
            connTypeSupported = true
            capabilitiesResolved = true
            return
        }

        // 2. If any optional item caused an error, test individually once and cache the result
        probeSingle("WAN_DSL_INTF_STATS_TOTAL", ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors")))
            .also { (ok, err) -> dslStatsSupported = ok; dslStatsError = err }

        probeSingle("LAN_IP_INTF", ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")))
            .also { (ok, err) -> lanIpSupported = ok; lanIpError = err }

        probeSingle("LAN_HOST_CFG", ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable")))
            .also { (ok, _) -> lanDhcpSupported = ok }

        probeSingle("LAN_WLAN", ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel")))
            .also { (ok, err) -> wlanSupported = ok; wlanError = err }

        probeSingle("LAN_WLAN_GUESTNET", ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name")))
            .also { (ok, _) -> guestWlanSupported = ok }

        probeSingle("LAN_HOST_ENTRY(X_TP_ConnType)", ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")))
            .also { (ok, _) -> connTypeSupported = ok }

        capabilitiesResolved = true
    }

    private suspend fun probeSingle(label: String, cmd: ActCommand): Pair<Boolean, String> {
        val res = client.executeAct(listOf(cmd)).getOrNull()
        return if (res != null && res.errorCode == 0) {
            true to ""
        } else {
            false to "$label returned [error]${res?.errorCode ?: "network"}"
        }
    }

    private fun buildIdentity(
        devList: List<MibObjectInstance>,
        modeList: List<MibObjectInstance>
    ): FeatureState<DeviceIdentity> {
        val p = devList.firstOrNull()?.properties
            ?: return FeatureState.Unavailable("IGD_DEV_INFO returned no instances.", LimitationSource.FIRMWARE)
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

    private fun buildWan(
        pppList: List<MibObjectInstance>,
        ipList: List<MibObjectInstance>
    ): FeatureState<WanSummary> {
        val activePpp = pppList.firstOrNull {
            it.properties["connectionStatus"].equals("Connected", true)
        } ?: pppList.firstOrNull()
        val activeIp = ipList.firstOrNull {
            it.properties["connectionStatus"].equals("Connected", true)
        } ?: ipList.firstOrNull()

        val chosen = when {
            activePpp != null && activePpp.properties["connectionStatus"].equals("Connected", true) -> "PPPoE" to activePpp.properties
            activeIp != null && activeIp.properties["connectionStatus"].equals("Connected", true) -> "IPoE/DHCP" to activeIp.properties
            activePpp != null -> "PPPoE" to activePpp.properties
            activeIp != null -> "IPoE/DHCP" to activeIp.properties
            else -> null
        } ?: return FeatureState.Unavailable("No configured WAN connections found.", LimitationSource.FIRMWARE)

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

    private fun buildDsl(
        opMode: String,
        dslList: List<MibObjectInstance>,
        statsList: List<MibObjectInstance>
    ): FeatureState<DslSummary> {
        if (!opMode.equals("DSL", ignoreCase = true) && !opMode.equals("Unknown", ignoreCase = true)) {
            return FeatureState.Unavailable("Router is in $opMode mode.", LimitationSource.MODE)
        }
        val active = dslList.firstOrNull {
            val st = it.properties["status"].orEmpty()
            st.isNotBlank() && !st.equals("Disabled", ignoreCase = true)
        } ?: dslList.firstOrNull()
            ?: return FeatureState.Unavailable("No DSL interface slots returned.", LimitationSource.HARDWARE)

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

    private fun buildLan(
        lanIpList: List<MibObjectInstance>,
        dhcpList: List<MibObjectInstance>
    ): FeatureState<LanSummary> {
        if (!lanIpSupported) {
            return FeatureState.Unavailable(lanIpError.ifBlank { "LAN_IP_INTF unavailable." }, LimitationSource.FIRMWARE)
        }
        val p = lanIpList.firstOrNull()?.properties
            ?: return FeatureState.Unavailable("No LAN_IP_INTF instances.", LimitationSource.FIRMWARE)
        val dhcp = dhcpList.firstOrNull()?.properties?.get("DHCPServerEnable")?.let { it == "1" }
        return FeatureState.Available(
            LanSummary(
                gatewayIp = p["IPInterfaceIPAddress"] ?: "Unknown",
                subnetMask = p["IPInterfaceSubnetMask"] ?: "Unknown",
                macAddress = p["X_TP_MACAddress"],
                dhcpEnabled = dhcp
            )
        )
    }

    private fun buildWireless(
        wlanList: List<MibObjectInstance>,
        guestList: List<MibObjectInstance>
    ): FeatureState<WirelessSummary> {
        if (!wlanSupported) {
            return FeatureState.Unavailable(wlanError.ifBlank { "LAN_WLAN unavailable." }, LimitationSource.FIRMWARE)
        }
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

    private fun buildClients(hostsList: List<MibObjectInstance>): FeatureState<ClientsSummary> {
        val activeItems = hostsList.filter { it.properties["active"] == "1" }
        val wired = if (connTypeSupported) {
            activeItems.count {
                val t = it.properties["X_TP_ConnType"].orEmpty()
                t.contains("Eth", ignoreCase = true) || t == "0"
            }
        } else null
        val wireless = if (wired != null) (activeItems.size - wired).coerceAtLeast(0) else null
        return FeatureState.Available(
            ClientsSummary(
                totalKnown = hostsList.size,
                activeCount = activeItems.size,
                wiredCount = wired,
                wirelessCount = wireless
            )
        )
    }
}

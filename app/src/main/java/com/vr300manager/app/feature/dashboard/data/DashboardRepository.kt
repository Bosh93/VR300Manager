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

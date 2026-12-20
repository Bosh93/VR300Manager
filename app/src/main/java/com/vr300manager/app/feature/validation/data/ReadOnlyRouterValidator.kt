package com.vr300manager.app.feature.validation.data

import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.mib.MibObjectInstance
import com.vr300manager.app.core.router.session.RouterAuthResult
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

enum class ProbeStatus {
    VERIFIED,
    UNAVAILABLE_OR_ERROR
}

data class CapabilityProbeRecord(
    val title: String,
    val oidQuery: String,
    val status: ProbeStatus,
    val errorCode: Int?,
    val summaryLines: List<String>,
    val note: String
)

data class ReadOnlyValidationReport(
    val timestampUtc: String,
    val targetBaseUrl: String,
    val authDetails: RouterAuthResult.Authenticated,
    val probes: List<CapabilityProbeRecord>,
    val redactedPlainText: String
)

class ReadOnlyRouterValidator(private val client: Vr300V2SessionClient) {

    suspend fun authenticateAndValidateReadOnly(
        hostInput: String,
        username: String,
        password: String,
        gatewayContext: WifiGatewayContext,
        onProgress: (String) -> Unit
    ): Result<ReadOnlyValidationOutcome> {
        onProgress("Authenticating via /cgi/getParm -> /cgi/login -> TokenID...")
        val authResult = client.authenticate(hostInput, username, password, gatewayContext)
        if (authResult !is RouterAuthResult.Authenticated) {
            return Result.success(ReadOnlyValidationOutcome.AuthFailed(authResult))
        }

        val records = mutableListOf<CapabilityProbeRecord>()

        onProgress("1/6 Reading Device Identity (IGD_DEV_INFO)...")
        records += probeOid(
            title = "Device Identity",
            actType = ActType.GET,
            oid = "IGD_DEV_INFO",
            preferredAttrs = listOf("modelName", "hardwareVersion", "softwareVersion", "upTime", "description")
        ) { instances ->
            val p = instances.firstOrNull()?.properties.orEmpty()
            listOfNotNull(
                p["modelName"]?.let { "Model: $it" },
                p["hardwareVersion"]?.let { "Hardware: $it" },
                p["softwareVersion"]?.let { "Firmware: $it" },
                p["upTime"]?.let { "Uptime: ${it}s" }
            )
        }

        onProgress("2/6 Reading Operation Mode (SYS_MODE)...")
        records += probeOid(
            title = "Operation Mode",
            actType = ActType.GET,
            oid = "SYS_MODE",
            preferredAttrs = listOf("mode")
        ) { instances ->
            instances.mapNotNull { it.properties["mode"]?.let { m -> "Mode: $m" } }
        }

        onProgress("3/6 Reading DSL Line Status (WAN_DSL_INTF_CFG)...")
        records += probeOid(
            title = "DSL Physical Interface",
            actType = ActType.GL,
            oid = "WAN_DSL_INTF_CFG",
            preferredAttrs = listOf(
                "status",
                "modulationType",
                "downstreamCurrRate",
                "upstreamCurrRate",
                "downstreamMaxRate",
                "upstreamMaxRate",
                "downstreamNoiseMargin",
                "upstreamNoiseMargin",
                "downstreamAttenuation",
                "upstreamAttenuation"
            )
        ) { instances ->
            val active = instances.firstOrNull {
                val st = it.properties["status"].orEmpty()
                st.isNotBlank() && !st.equals("Disabled", ignoreCase = true)
            } ?: instances.firstOrNull()
            val p = active?.properties.orEmpty()
            if (p.isEmpty()) emptyList() else listOfNotNull(
                p["status"]?.let { "Status: $it (slots=${instances.size})" },
                p["modulationType"]?.let { "Modulation: $it" },
                if (p["downstreamCurrRate"] != null || p["upstreamCurrRate"] != null) {
                    "Current Sync: Down=${p["downstreamCurrRate"] ?: "?"} / Up=${p["upstreamCurrRate"] ?: "?"}"
                } else null,
                if (p["downstreamNoiseMargin"] != null || p["upstreamNoiseMargin"] != null) {
                    "SNR Margin (raw): Down=${p["downstreamNoiseMargin"] ?: "?"} / Up=${p["upstreamNoiseMargin"] ?: "?"}"
                } else null,
                if (p["downstreamAttenuation"] != null || p["upstreamAttenuation"] != null) {
                    "Attenuation (raw): Down=${p["downstreamAttenuation"] ?: "?"} / Up=${p["upstreamAttenuation"] ?: "?"}"
                } else null
            )
        }

        onProgress("4/6 Reading WAN Connections (WAN_IP_CONN & WAN_PPP_CONN)...")
        records += probeOid(
            title = "WAN IP Connections",
            actType = ActType.GL,
            oid = "WAN_IP_CONN",
            preferredAttrs = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")
        ) { instances ->
            summarizeWanInstances(instances)
        }
        records += probeOid(
            title = "WAN PPP Connections",
            actType = ActType.GL,
            oid = "WAN_PPP_CONN",
            preferredAttrs = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")
        ) { instances ->
            summarizeWanInstances(instances)
        }

        onProgress("5/6 Reading Connected Clients (LAN_HOST_ENTRY)...")
        records += probeOid(
            title = "Connected LAN/WLAN Clients",
            actType = ActType.GL,
            oid = "LAN_HOST_ENTRY",
            preferredAttrs = listOf("hostName", "IPAddress", "MACAddress", "active", "leaseTimeRemaining")
        ) { instances ->
            val lines = mutableListOf("Total entries returned: ${instances.size}")
            instances.take(12).forEach { inst ->
                val p = inst.properties
                lines += "${p["hostName"] ?: "Unknown"} | ${p["IPAddress"] ?: "?"} | ${p["MACAddress"] ?: "?"} | active=${p["active"] ?: "?"}"
            }
            if (instances.size > 12) lines += "...and ${instances.size - 12} more entries"
            lines
        }

        onProgress("6/6 Reading Wi-Fi Radios (LAN_WLAN)...")
        records += probeOid(
            title = "Wireless Radios",
            actType = ActType.GL,
            oid = "LAN_WLAN",
            preferredAttrs = listOf("enable", "SSID", "channel", "operatingStandards", "operatingChannelBandwidth")
        ) { instances ->
            instances.mapIndexed { idx, inst ->
                val p = inst.properties
                "Radio #$idx: SSID=\"${p["SSID"] ?: "?"}\" | enable=${p["enable"] ?: "?"} | ch=${p["channel"] ?: "?"} | width=${p["operatingChannelBandwidth"] ?: "?"}"
            }
        }

        val timestampUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))
        val draft = ReadOnlyValidationReport(
            timestampUtc = timestampUtc,
            targetBaseUrl = authResult.baseUrl,
            authDetails = authResult,
            probes = records,
            redactedPlainText = ""
        )
        val finalReport = draft.copy(redactedPlainText = formatRedactedReport(draft))
        return Result.success(ReadOnlyValidationOutcome.Success(finalReport))
    }

    private suspend fun probeOid(
        title: String,
        actType: ActType,
        oid: String,
        preferredAttrs: List<String>,
        formatter: (List<MibObjectInstance>) -> List<String>
    ): CapabilityProbeRecord {
        val primary = client.executeAct(
            listOf(ActCommand(actType = actType, oid = oid, attributes = preferredAttrs))
        )

        val response = primary.getOrElse { err ->
            return CapabilityProbeRecord(
                title = title,
                oidQuery = "${actType.name} $oid",
                status = ProbeStatus.UNAVAILABLE_OR_ERROR,
                errorCode = null,
                summaryLines = emptyList(),
                note = "Request error: ${err.message}"
            )
        }

        val finalResp = if ((response.errorCode ?: -1) != 0 && preferredAttrs.isNotEmpty()) {
            client.executeAct(listOf(ActCommand(actType = actType, oid = oid, attributes = emptyList())))
                .getOrDefault(response)
        } else {
            response
        }

        val errCode = finalResp.errorCode
        return if (errCode == 0) {
            val formatted = formatter(finalResp.instances)
            CapabilityProbeRecord(
                title = title,
                oidQuery = "${actType.name} $oid",
                status = ProbeStatus.VERIFIED,
                errorCode = 0,
                summaryLines = formatted.ifEmpty {
                    listOf("Returned ${finalResp.instances.size} instance(s) with keys: ${finalResp.instances.firstOrNull()?.properties?.keys?.take(8)?.joinToString()}")
                },
                note = "Verified live from router (${finalResp.instances.size} instance(s))."
            )
        } else {
            CapabilityProbeRecord(
                title = title,
                oidQuery = "${actType.name} $oid",
                status = ProbeStatus.UNAVAILABLE_OR_ERROR,
                errorCode = errCode,
                summaryLines = emptyList(),
                note = "Router returned [error]${errCode ?: "unknown"} (not available or unsupported in current mode)."
            )
        }
    }

    private fun summarizeWanInstances(instances: List<MibObjectInstance>): List<String> {
        if (instances.isEmpty()) return listOf("0 connection instances configured.")
        return instances.mapIndexed { idx, inst ->
            val p = inst.properties
            "WAN #$idx (${p["name"] ?: "?"}): enable=${p["enable"] ?: "?"} | status=${p["connectionStatus"] ?: "?"} | ip=${p["externalIPAddress"] ?: "?"} | dns=${p["DNSServers"] ?: "?"}"
        }
    }

    private fun formatRedactedReport(report: ReadOnlyValidationReport): String = buildString {
        appendLine("=== VR300 V2 MILESTONE 2 READ-ONLY AUTH VALIDATION ===")
        appendLine("Timestamp (UTC): ${report.timestampUtc}")
        appendLine("Target URL: ${report.targetBaseUrl}")
        appendLine("Auth Status: VERIFIED (RSA=${report.authDetails.rsaModulusBits}-bit, JSESSIONID=${report.authDetails.hasJsessionCookie}, TokenID=${report.authDetails.hasTokenId})")
        appendLine("Credentials / Cookies / Tokens: [REDACTED — NOT RECORDED]")
        appendLine()
        for (p in report.probes) {
            appendLine("[${p.status.name}] ${p.title} (${p.oidQuery}) -> ${p.note}")
            p.summaryLines.forEach { line ->
                appendLine("  $line")
            }
            appendLine()
        }
    }
}

sealed interface ReadOnlyValidationOutcome {
    data class Success(val report: ReadOnlyValidationReport) : ReadOnlyValidationOutcome
    data class AuthFailed(val failure: RouterAuthResult) : ReadOnlyValidationOutcome
}

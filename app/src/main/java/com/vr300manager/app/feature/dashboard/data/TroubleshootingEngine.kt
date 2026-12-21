package com.vr300manager.app.feature.dashboard.data

import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.feature.dashboard.model.DashboardSnapshot
import java.util.Locale

enum class DiagnosticSeverity { INFO, WARNING, CRITICAL }

data class DiagnosticFinding(
    val id: String,
    val title: String,
    val severity: DiagnosticSeverity,
    val description: String,
    val supportingStats: List<String>,
    val possibleCauses: List<String>,
    val recommendedActions: List<String>,
    val expectedImprovement: String,
    val verificationMethod: String
)

class TroubleshootingEngine {

    private var previousCrc: Long? = null
    private var previousTimestampMs: Long? = null
    private var previousWanIp: String? = null

    fun reset() {
        previousCrc = null
        previousTimestampMs = null
        previousWanIp = null
    }

    fun analyze(snapshot: DashboardSnapshot): List<DiagnosticFinding> {
        val findings = mutableListOf<DiagnosticFinding>()
        val nowMs = System.currentTimeMillis()
        val wan = (snapshot.wan as? FeatureState.Available)?.data
        val dsl = (snapshot.dsl as? FeatureState.Available)?.data
        val id = (snapshot.identity as? FeatureState.Available)?.data

        if (wan != null) {
            if (!wan.status.equals("Connected", true)) {
                findings += DiagnosticFinding(
                    id = "wan_down",
                    title = "Internet / WAN Disconnected",
                    severity = DiagnosticSeverity.CRITICAL,
                    description = "Active WAN interface (${wan.activeName}) is currently '${wan.status}'.",
                    supportingStats = listOf(
                        "WAN Interface: ${wan.activeName} (${wan.connectionType})",
                        "Public IP: ${wan.externalIp}",
                        "DSL Link: ${dsl?.status ?: "Unknown"}"
                    ),
                    possibleCauses = listOf("PPPoE auth/session drop", "DSL physical line desync", "Upstream ISP outage"),
                    recommendedActions = listOf(
                        "Check DSL physical status; if Down, inspect RJ11 cable and microfilter.",
                        "If DSL is Up while PPPoE is Disconnected, verify credentials or reboot router."
                    ),
                    expectedImprovement = "WAN status returns to Connected with a valid ISP IPv4 address.",
                    verificationMethod = "Tap Refresh on Dashboard and confirm WAN status = Connected."
                )
            } else if (previousWanIp != null && previousWanIp != wan.externalIp) {
                findings += DiagnosticFinding(
                    id = "wan_ip_changed",
                    title = "WAN IP Re-Assigned (Recent Reconnect)",
                    severity = DiagnosticSeverity.INFO,
                    description = "External IPv4 changed ($previousWanIp → ${wan.externalIp}).",
                    supportingStats = listOf("Previous: $previousWanIp", "Current: ${wan.externalIp}", "Uptime: ${id?.uptimeSeconds ?: 0}s"),
                    possibleCauses = listOf("Temporary PPPoE reconnect", "ISP dynamic IP rotation"),
                    recommendedActions = listOf("Monitor uptime and DSL SNR margin if drops recur."),
                    expectedImprovement = "Stable public IP during normal use.",
                    verificationMethod = "Observe WAN IP and uptime across several refreshes."
                )
            }
            previousWanIp = wan.externalIp

            if (wan.status.equals("Connected", true) && wan.dnsServers.isEmpty()) {
                findings += DiagnosticFinding(
                    id = "dns_missing",
                    title = "No WAN DNS Servers Assigned",
                    severity = DiagnosticSeverity.WARNING,
                    description = "WAN reports Connected, but no ISP DNS servers were listed on ${wan.activeName}.",
                    supportingStats = listOf("WAN Status: ${wan.status}", "DNS Servers: none"),
                    possibleCauses = listOf("ISP PPPoE omitted DNS", "Static DNS not set on LAN DHCP"),
                    recommendedActions = listOf("Set primary/secondary DNS (e.g., 1.1.1.1 / 8.8.8.8) under Network → DHCP."),
                    expectedImprovement = "Reliable domain resolution for connected devices.",
                    verificationMethod = "Confirm DNS addresses persist after saving DHCP settings."
                )
            }
        }

        if (dsl != null) {
            if (!dsl.status.equals("Up", true)) {
                findings += DiagnosticFinding(
                    id = "dsl_no_sync",
                    title = "DSL Line Not Synchronized",
                    severity = DiagnosticSeverity.CRITICAL,
                    description = "VDSL/ADSL physical layer reports status '${dsl.status}'.",
                    supportingStats = listOf("DSL Status: ${dsl.status}", "Modulation: ${dsl.modulation}"),
                    possibleCauses = listOf("Unplugged or loose RJ11 DSL cable", "Faulty phone wall jack or splitter", "ISP line outage"),
                    recommendedActions = listOf("Inspect RJ11 cable into VR300 V2 DSL port", "Test directly at main wall jack."),
                    expectedImprovement = "DSL link reaches 'Up' with valid sync rates.",
                    verificationMethod = "Refresh Dashboard and confirm DSL Status = Up and Mbps > 0."
                )
            } else {
                val snrDown = dsl.snrDownTenthsDb
                val snrUp = dsl.snrUpTenthsDb
                if ((snrDown != null && snrDown < 60) || (snrUp != null && snrUp < 60)) {
                    findings += DiagnosticFinding(
                        id = "dsl_low_snr",
                        title = "Low DSL SNR Margin (< 6.0 dB)",
                        severity = DiagnosticSeverity.WARNING,
                        description = "Noise margin is below the 6.0 dB stability threshold.",
                        supportingStats = listOf(
                            "Downstream SNR: ${snrDown?.let { String.format(Locale.US, "%.1f dB", it / 10.0) } ?: "—"}",
                            "Upstream SNR: ${snrUp?.let { String.format(Locale.US, "%.1f dB", it / 10.0) } ?: "—"}"
                        ),
                        possibleCauses = listOf("Copper line noise or bridge taps", "Degraded phone splitter", "Nearby electrical interference"),
                        recommendedActions = listOf("Inspect indoor phone wiring and splitters", "Contact ISP if margin remains below 6 dB."),
                        expectedImprovement = "Higher SNR margin (>= 6.0 dB) and fewer drops.",
                        verificationMethod = "Monitor SNR Margin and verify CRC errors do not climb rapidly."
                    )
                }

                val attenDown = dsl.attenDownTenthsDb
                if (attenDown != null && attenDown > 350) {
                    findings += DiagnosticFinding(
                        id = "dsl_high_atten",
                        title = "High Downstream Line Attenuation",
                        severity = DiagnosticSeverity.INFO,
                        description = "Downstream attenuation is elevated (${String.format(Locale.US, "%.1f dB", attenDown / 10.0)}).",
                        supportingStats = listOf(
                            "Down Attenuation: ${String.format(Locale.US, "%.1f dB", attenDown / 10.0)}",
                            "Current / Max Rate: ${dsl.downstreamKbps ?: "?"} / ${dsl.downstreamMaxKbps ?: "?"} kbps"
                        ),
                        possibleCauses = listOf("Long copper distance to DSLAM/cabinet", "Oxidized or poor indoor phone splice"),
                        recommendedActions = listOf("Check indoor RJ11 wiring quality."),
                        expectedImprovement = "Removing poor splices may recover margin.",
                        verificationMethod = "Compare Attenuation and Max Rate after inspecting indoor wiring."
                    )
                }

                val crc = dsl.crcErrors
                if (crc != null && previousCrc != null && previousTimestampMs != null) {
                    val deltaCrc = crc - previousCrc!!
                    val deltaSec = ((nowMs - previousTimestampMs!!) / 1000.0).coerceAtLeast(1.0)
                    val crcPerMin = (deltaCrc / deltaSec) * 60.0
                    if (deltaCrc > 20 && crcPerMin > 30.0) {
                        findings += DiagnosticFinding(
                            id = "dsl_crc_burst",
                            title = "Active CRC Error Burst",
                            severity = DiagnosticSeverity.WARNING,
                            description = "CRC errors jumped by $deltaCrc (~${crcPerMin.toInt()}/min).",
                            supportingStats = listOf("Total CRC: $crc", "Delta: +$deltaCrc in ${deltaSec.toInt()}s"),
                            possibleCauses = listOf("Impulse noise on phone line", "Low SNR margin during interference"),
                            recommendedActions = listOf("Separate DSL cables from power adapters", "Monitor SNR margin."),
                            expectedImprovement = "Reduced packet loss and latency jitter.",
                            verificationMethod = "Refresh in 2–5 minutes and confirm CRC delta rate drops."
                        )
                    }
                }
                previousCrc = crc
                previousTimestampMs = nowMs
            }
        }
        return findings
    }
}

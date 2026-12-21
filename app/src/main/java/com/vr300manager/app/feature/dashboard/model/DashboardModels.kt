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
    val loadDurationMs: Long,
    val identity: FeatureState<DeviceIdentity>,
    val wan: FeatureState<WanSummary>,
    val dsl: FeatureState<DslSummary>,
    val lan: FeatureState<LanSummary>,
    val wireless: FeatureState<WirelessSummary>,
    val clients: FeatureState<ClientsSummary>
)

package com.vr300manager.app.feature.inspector.model

import com.vr300manager.app.core.network.WifiGatewayContext

enum class AuthProtocolClassification(val label: String) {
    ENCRYPTED_CGI_GDPR_GET_PARM("Encrypted /cgi_gdpr + /cgi/getParm"),
    ENCRYPTED_CGI_GDPR_GET_GDPR_PARM("Encrypted /cgi_gdpr + /cgi/getGDPRParm"),
    LEGACY_CGI_LOGIN("Classic /cgi? + /cgi/login"),
    UNKNOWN_REQUIRES_ANALYSIS("Unclassified — Inspect raw output")
}

data class EndpointProbeResult(
    val method: String,
    val path: String,
    val httpCode: Int?,
    val statusMessage: String,
    val importantHeaders: Map<String, String>,
    val summaryBody: String,
    val error: String? = null
)

data class PublicScriptAnalysis(
    val path: String,
    val httpCode: Int?,
    val byteSize: Int,
    val detectedMarkers: List<String>,
    val relevantLines: List<String>,
    val error: String? = null
)

data class ProtocolInspectionReport(
    val targetBaseUrl: String,
    val timestampUtc: String,
    val gatewayContext: WifiGatewayContext,
    val classification: AuthProtocolClassification,
    val htmlTitle: String?,
    val discoveredScriptPaths: List<String>,
    val inlineAuthMarkers: List<String>,
    val endpointProbes: List<EndpointProbeResult>,
    val scriptAnalyses: List<PublicScriptAnalysis>,
    val plainTextReport: String
)

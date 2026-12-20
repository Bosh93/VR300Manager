package com.vr300manager.app.feature.inspector.data

import com.vr300manager.app.core.network.LocalRouterHttpClientFactory
import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.feature.inspector.model.AuthProtocolClassification
import com.vr300manager.app.feature.inspector.model.EndpointProbeResult
import com.vr300manager.app.feature.inspector.model.ProtocolInspectionReport
import com.vr300manager.app.feature.inspector.model.PublicScriptAnalysis
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.net.URI
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

class ProtocolInspectorRepository {

    companion object {
        private val SCRIPT_SRC_REGEX = Regex(
            """<script[^>]+src\s*=\s*["']([^"']+)["']""",
            RegexOption.IGNORE_CASE
        )
        private val TITLE_REGEX = Regex(
            """<title[^>]*>(.*?)</title>""",
            setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL)
        )
        private val PARM_ASSIGN_REGEX = Regex(
            """(ee|nn|seq)\s*=\s*["']([^"']*)["']"""
        )
        private val CRYPTO_KEYWORDS = listOf(
            "getParm",
            "getGDPRParm",
            "cgi_gdpr",
            "cgi/login",
            "RSAKey",
            "setPublic",
            "nopadding",
            "PKCS",
            "AES",
            "CryptoJS",
            "encrypt",
            "doLogin",
            "TokenID",
            "token",
            "seq",
            "md5",
            "key=",
            "iv=",
            "k=",
            "i="
        )
        private val FALLBACK_JS_PATHS = listOf(
            "/js/encrypt.js",
            "/js/lib.js",
            "/js/su.js",
            "/js/proxy.js",
            "/js/oid_str.js",
            "/js/str.js"
        )
        private val INTERESTING_HEADER_KEYS = setOf(
            "server",
            "content-type",
            "location",
            "cache-control",
            "www-authenticate"
        )
    }

    suspend fun runReadOnlyInspection(
        rawHostOrUrl: String,
        gatewayContext: WifiGatewayContext,
        onProgress: (String) -> Unit
    ): Result<ProtocolInspectionReport> = withContext(Dispatchers.IO) {
        runCatching {
            val baseUrl = normalizeAndValidateLocalBaseUrl(rawHostOrUrl)
            val client = LocalRouterHttpClientFactory.create(gatewayContext.wifiNetwork)
            val probes = mutableListOf<EndpointProbeResult>()

            onProgress("1/4 Requesting GET / (unauthenticated)...")
            val rootResult = executeGet(client, baseUrl, "/")
            probes += rootResult.probe

            onProgress("2/4 Checking GET /login.htm...")
            val loginResult = executeGet(client, baseUrl, "/login.htm")
            probes += loginResult.probe

            onProgress("3/4 Probing pre-auth endpoints (/cgi/getParm & /cgi/getGDPRParm)...")
            val getParmProbe = executePreAuthPost(client, baseUrl, "/cgi/getParm")
            val getGdprParmProbe = executePreAuthPost(client, baseUrl, "/cgi/getGDPRParm")
            probes += getParmProbe
            probes += getGdprParmProbe

            val combinedHtml = listOfNotNull(rootResult.rawBody, loginResult.rawBody).joinToString("\n")
            val htmlTitle = TITLE_REGEX.find(combinedHtml)?.groupValues?.getOrNull(1)?.trim()

            val discoveredScripts = SCRIPT_SRC_REGEX.findAll(combinedHtml)
                .map { it.groupValues[1].substringBefore("?").trim() }
                .filter { it.endsWith(".js", ignoreCase = true) }
                .distinct()
                .toList()

            val inlineMarkers = extractRelevantLines(
                combinedHtml.lines()
                    .filter { line ->
                        !line.contains("<script", ignoreCase = true) &&
                            CRYPTO_KEYWORDS.any { kw -> line.contains(kw, ignoreCase = true) }
                    }
                    .joinToString("\n"),
                maxLines = 25
            )

            onProgress("4/4 Inspecting public JavaScript assets...")
            val candidateJsPaths = (discoveredScripts + FALLBACK_JS_PATHS)
                .map { if (it.startsWith("/")) it else "/$it" }
                .distinct()

            val scriptAnalyses = candidateJsPaths.mapNotNull { jsPath ->
                analyzePublicScript(client, baseUrl, jsPath)
            }

            val classification = classifyProtocol(
                getParmProbe = getParmProbe,
                getGdprParmProbe = getGdprParmProbe,
                scriptAnalyses = scriptAnalyses,
                inlineMarkers = inlineMarkers
            )

            val timestampUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

            val reportDraft = ProtocolInspectionReport(
                targetBaseUrl = baseUrl,
                timestampUtc = timestampUtc,
                gatewayContext = gatewayContext,
                classification = classification,
                htmlTitle = htmlTitle,
                discoveredScriptPaths = discoveredScripts,
                inlineAuthMarkers = inlineMarkers,
                endpointProbes = probes,
                scriptAnalyses = scriptAnalyses,
                plainTextReport = ""
            )

            reportDraft.copy(plainTextReport = formatPlainTextReport(reportDraft))
        }
    }

    private fun normalizeAndValidateLocalBaseUrl(input: String): String {
        val trimmed = input.trim().removeSuffix("/")
        require(trimmed.isNotEmpty()) { "Router address cannot be empty." }

        val withScheme = when {
            trimmed.startsWith("http://", ignoreCase = true) -> trimmed
            trimmed.startsWith("https://", ignoreCase = true) ->
                throw IllegalArgumentException("Local VR300 V2 admin interface uses http:// (not https://).")
            else -> "http://$trimmed"
        }

        val uri = URI(withScheme)
        val host = uri.host ?: throw IllegalArgumentException("Invalid router address: $input")

        val isAllowedLocalHost = host.equals("tplinkmodem.net", ignoreCase = true) ||
            host.equals("tplinkwifi.net", ignoreCase = true) ||
            isPrivateOrLinkLocalIpv4(host)

        require(isAllowedLocalHost) {
            "Safety block: Target '$host' is not a local private LAN IP or TP-Link local domain."
        }

        val portPart = if (uri.port != -1) ":${uri.port}" else ""
        return "http://$host$portPart"
    }

    private fun isPrivateOrLinkLocalIpv4(host: String): Boolean {
        val parts = host.split(".")
        if (parts.size != 4) return false
        val octets = parts.map { it.toIntOrNull() ?: return false }
        if (octets.any { it !in 0..255 }) return false
        val (a, b, _, _) = octets
        return a == 10 ||
            (a == 172 && b in 16..31) ||
            (a == 192 && b == 168) ||
            (a == 169 && b == 254)
    }

    private data class RawGetResult(
        val probe: EndpointProbeResult,
        val rawBody: String?
    )

    private fun executeGet(client: OkHttpClient, baseUrl: String, path: String): RawGetResult {
        val request = Request.Builder()
            .url("$baseUrl$path")
            .get()
            .header("Referer", "$baseUrl/")
            .build()

        return try {
            client.newCall(request).execute().use { response ->
                val body = response.body?.string().orEmpty()
                val headers = filterHeaders(response.headers.toMultimap())
                val title = TITLE_REGEX.find(body)?.groupValues?.getOrNull(1)?.trim()
                val summary = buildString {
                    append("bytes=${body.toByteArray().size}")
                    if (!title.isNullOrBlank()) append(" | title=\"$title\"")
                }
                RawGetResult(
                    probe = EndpointProbeResult(
                        method = "GET",
                        path = path,
                        httpCode = response.code,
                        statusMessage = response.message,
                        importantHeaders = headers,
                        summaryBody = summary
                    ),
                    rawBody = if (response.isSuccessful) body else null
                )
            }
        } catch (e: Exception) {
            RawGetResult(
                probe = EndpointProbeResult(
                    method = "GET",
                    path = path,
                    httpCode = null,
                    statusMessage = "Connection failed",
                    importantHeaders = emptyMap(),
                    summaryBody = "",
                    error = "${e.javaClass.simpleName}: ${e.message}"
                ),
                rawBody = null
            )
        }
    }

    private fun executePreAuthPost(client: OkHttpClient, baseUrl: String, path: String): EndpointProbeResult {
        val request = Request.Builder()
            .url("$baseUrl$path")
            .post("".toRequestBody(null))
            .header("Referer", "$baseUrl/")
            .build()

        return try {
            client.newCall(request).execute().use { response ->
                val body = response.body?.string().orEmpty()
                val headers = filterHeaders(response.headers.toMultimap())
                val sanitized = sanitizePreAuthParams(body)
                EndpointProbeResult(
                    method = "POST",
                    path = path,
                    httpCode = response.code,
                    statusMessage = response.message,
                    importantHeaders = headers,
                    summaryBody = sanitized.ifBlank { "<empty body>" }
                )
            }
        } catch (e: Exception) {
            EndpointProbeResult(
                method = "POST",
                path = path,
                httpCode = null,
                statusMessage = "Request failed",
                importantHeaders = emptyMap(),
                summaryBody = "",
                error = "${e.javaClass.simpleName}: ${e.message}"
            )
        }
    }

    private fun analyzePublicScript(
        client: OkHttpClient,
        baseUrl: String,
        path: String
    ): PublicScriptAnalysis? {
        val request = Request.Builder()
            .url("$baseUrl$path")
            .get()
            .header("Referer", "$baseUrl/")
            .build()

        return try {
            client.newCall(request).execute().use { response ->
                if (!response.isSuccessful) return null
                val body = response.body?.string().orEmpty()
                val markers = CRYPTO_KEYWORDS.filter { kw ->
                    body.contains(kw, ignoreCase = true)
                }
                val relevantLines = extractRelevantLines(body, maxLines = 45)
                PublicScriptAnalysis(
                    path = path,
                    httpCode = response.code,
                    byteSize = body.toByteArray().size,
                    detectedMarkers = markers,
                    relevantLines = relevantLines
                )
            }
        } catch (e: Exception) {
            PublicScriptAnalysis(
                path = path,
                httpCode = null,
                byteSize = 0,
                detectedMarkers = emptyList(),
                relevantLines = emptyList(),
                error = "${e.javaClass.simpleName}: ${e.message}"
            )
        }
    }

    private fun sanitizePreAuthParams(body: String): String {
        val trimmed = body.trim()
        if (trimmed.isEmpty()) return ""
        val sanitized = PARM_ASSIGN_REGEX.replace(trimmed) { match ->
            val key = match.groupValues[1]
            val value = match.groupValues[2]
            if (key == "nn" && value.length > 16) {
                """$key="<HEX_${value.length}_CHARS>""""
            } else {
                """$key="$value""""
            }
        }
        return sanitized.take(400)
    }

    private fun extractRelevantLines(text: String, maxLines: Int): List<String> {
        if (text.isBlank()) return emptyList()
        val rawLines = text.lines()
        val result = mutableListOf<String>()
        for (line in rawLines) {
            val trimmed = line.trim()
            if (trimmed.isEmpty()) continue
            val matches = CRYPTO_KEYWORDS.any { kw -> trimmed.contains(kw, ignoreCase = true) }
            if (matches) {
                result += if (trimmed.length > 260) {
                    extractWindowAroundKeywords(trimmed)
                } else {
                    trimmed
                }
                if (result.size >= maxLines) break
            }
        }
        return result.distinct()
    }

    private fun extractWindowAroundKeywords(minifiedLine: String): String {
        val snippets = mutableListOf<String>()
        for (kw in CRYPTO_KEYWORDS) {
            var idx = minifiedLine.indexOf(kw, ignoreCase = true)
            var count = 0
            while (idx >= 0 && count < 2 && snippets.size < 6) {
                val start = (idx - 55).coerceAtLeast(0)
                val end = (idx + kw.length + 95).coerceAtMost(minifiedLine.length)
                snippets += "...${minifiedLine.substring(start, end)}..."
                idx = minifiedLine.indexOf(kw, startIndex = idx + kw.length, ignoreCase = true)
                count++
            }
        }
        return snippets.joinToString("  |  ").ifBlank { minifiedLine.take(260) }
    }

    private fun filterHeaders(multimap: Map<String, List<String>>): Map<String, String> {
        val out = linkedMapOf<String, String>()
        for ((k, v) in multimap) {
            if (k.lowercase() in INTERESTING_HEADER_KEYS) {
                out[k] = v.joinToString(", ")
            }
        }
        return out
    }

    private fun classifyProtocol(
        getParmProbe: EndpointProbeResult,
        getGdprParmProbe: EndpointProbeResult,
        scriptAnalyses: List<PublicScriptAnalysis>,
        inlineMarkers: List<String>
    ): AuthProtocolClassification {
        val allText = (scriptAnalyses.flatMap { it.relevantLines } + inlineMarkers)
            .joinToString("\n")
        val hasCgiGdpr = allText.contains("cgi_gdpr", ignoreCase = true)
        val hasGetParm = getParmProbe.httpCode == 200 &&
            (getParmProbe.summaryBody.contains("nn=") || getParmProbe.summaryBody.contains("ee="))
        val hasGetGdprParm = getGdprParmProbe.httpCode == 200 &&
            (getGdprParmProbe.summaryBody.contains("nn=") || getGdprParmProbe.summaryBody.contains("ee="))

        return when {
            hasGetGdprParm && hasCgiGdpr -> AuthProtocolClassification.ENCRYPTED_CGI_GDPR_GET_GDPR_PARM
            hasGetParm && hasCgiGdpr -> AuthProtocolClassification.ENCRYPTED_CGI_GDPR_GET_PARM
            allText.contains("cgi/login", ignoreCase = true) -> AuthProtocolClassification.LEGACY_CGI_LOGIN
            else -> AuthProtocolClassification.UNKNOWN_REQUIRES_ANALYSIS
        }
    }

    private fun formatPlainTextReport(report: ProtocolInspectionReport): String = buildString {
        appendLine("=== VR300 V2 MILESTONE 0 PROTOCOL REPORT ===")
        appendLine("Timestamp (UTC): ${report.timestampUtc}")
        appendLine("Target URL: ${report.targetBaseUrl}")
        appendLine("Wi-Fi Interface: ${report.gatewayContext.interfaceName ?: "N/A"}")
        appendLine("Phone IP: ${report.gatewayContext.localDeviceIp ?: "N/A"}")
        appendLine("Detected Gateway: ${report.gatewayContext.gatewayIp ?: "N/A"}")
        appendLine("HTML Title: ${report.htmlTitle ?: "N/A"}")
        appendLine("Classification: ${report.classification.label}")
        appendLine()
        appendLine("--- ENDPOINT PROBES ---")
        for (p in report.endpointProbes) {
            appendLine("${p.method} ${p.path} -> HTTP ${p.httpCode ?: "ERR"} ${p.statusMessage}")
            if (p.importantHeaders.isNotEmpty()) {
                appendLine("  Headers: ${p.importantHeaders}")
            }
            if (p.summaryBody.isNotBlank()) {
                appendLine("  Summary: ${p.summaryBody}")
            }
            if (p.error != null) {
                appendLine("  Error: ${p.error}")
            }
        }
        appendLine()
        appendLine("--- DISCOVERED <script src> PATHS ---")
        if (report.discoveredScriptPaths.isEmpty()) {
            appendLine("(None parsed from HTML)")
        } else {
            report.discoveredScriptPaths.forEach { appendLine("  $it") }
        }
        if (report.inlineAuthMarkers.isNotEmpty()) {
            appendLine()
            appendLine("--- INLINE HTML AUTH MARKERS ---")
            report.inlineAuthMarkers.forEach { appendLine("  $it") }
        }
        appendLine()
        appendLine("--- PUBLIC JS CRYPTO / AUTH LINES ---")
        for (js in report.scriptAnalyses) {
            appendLine("File: ${js.path} (HTTP ${js.httpCode ?: "ERR"}, ${js.byteSize} bytes)")
            appendLine("Markers: ${js.detectedMarkers.joinToString(", ").ifBlank { "none" }}")
            js.relevantLines.forEach { line ->
                appendLine("  > $line")
            }
            if (js.error != null) {
                appendLine("  Error: ${js.error}")
            }
        }
    }
}

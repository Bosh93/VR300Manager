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
            "cgi_gdpr",
            "cgi/login",
            "RSAKey",
            "setPublic",
            "nopadding",
            "PKCS",
            "AES",
            "encrypt",
            "doLogin",
            "TokenID",
            "seq"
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

            onProgress("1/5 Fetching GET / login shell...")
            val rootResult = executeGet(client, baseUrl, "/")
            probes += rootResult.probe

            onProgress("2/5 Verifying POST /cgi/getParm...")
            val getParmProbe = executePreAuthPost(client, baseUrl, "/cgi/getParm")
            probes += getParmProbe

            val rootHtml = rootResult.rawBody.orEmpty()
            val htmlTitle = TITLE_REGEX.find(rootHtml)?.groupValues?.getOrNull(1)?.trim()

            val discoveredScripts = SCRIPT_SRC_REGEX.findAll(rootHtml)
                .map { normalizeScriptPath(it.groupValues[1]) }
                .filter { it.endsWith(".js", ignoreCase = true) }
                .distinct()
                .toList()

            onProgress("3/5 Extracting doLogin() from /...")
            val doLoginSlice = extractSection(
                source = rootHtml,
                anchors = listOf("function doLogin", "doLogin("),
                beforeChars = 250,
                afterChars = 2600
            )

            onProgress("4/5 Fetching tpEncrypt.js, encrypt.js, lib.js, oid_str.js...")
            val tpEncryptRaw = fetchText(client, baseUrl, "/js/tpEncrypt.js")
            val encryptJsRaw = fetchText(client, baseUrl, "/js/encrypt.js")
            val libJsRaw = fetchText(client, baseUrl, "/js/lib.js")
            val oidStrRaw = fetchText(client, baseUrl, "/js/oid_str.js")

            onProgress("5/5 Extracting Milestone 1 protocol sections...")
            val encryptRsaSlice = extractSection(
                source = encryptJsRaw.orEmpty(),
                anchors = listOf("$.rsa.encrypt", "function sEncrypt", "function RSAEncrypt"),
                beforeChars = 150,
                afterChars = 3500
            )

            val libCgiGdprSlice = extractSection(
                source = libJsRaw.orEmpty(),
                anchors = listOf("/cgi_gdpr", "TokenID"),
                beforeChars = 400,
                afterChars = 2800
            )

            val libActSlice = extractSection(
                source = libJsRaw.orEmpty(),
                anchors = listOf("act: function", "ACT_GET", "getToken:"),
                beforeChars = 200,
                afterChars = 2400
            )

            val includeFlags = oidStrRaw.orEmpty()
                .lines()
                .map { it.trim() }
                .filter { it.startsWith("var INCLUDE_") || it.startsWith("var WEB_INCLUDE_") }

            val scriptAnalyses = buildList {
                add(
                    PublicScriptAnalysis(
                        path = "/ (doLogin section)",
                        httpCode = rootResult.probe.httpCode,
                        byteSize = rootHtml.toByteArray().size,
                        detectedMarkers = listOf("doLogin", "AESEncrypt", "rsaEncrypt"),
                        relevantLines = doLoginSlice.lines()
                    )
                )
                add(
                    PublicScriptAnalysis(
                        path = "/js/tpEncrypt.js (FULL)",
                        httpCode = if (tpEncryptRaw != null) 200 else null,
                        byteSize = tpEncryptRaw?.toByteArray()?.size ?: 0,
                        detectedMarkers = listOf("AES", "RSA", "Encryptor", "getSignature"),
                        relevantLines = tpEncryptRaw?.lines().orEmpty()
                    )
                )
                add(
                    PublicScriptAnalysis(
                        path = "/js/encrypt.js (RSA & sEncrypt section)",
                        httpCode = if (encryptJsRaw != null) 200 else null,
                        byteSize = encryptJsRaw?.toByteArray()?.size ?: 0,
                        detectedMarkers = listOf("sEncrypt", "RSAEncrypt", "nopadding", "pkcs1pad2"),
                        relevantLines = encryptRsaSlice.lines()
                    )
                )
                add(
                    PublicScriptAnalysis(
                        path = "/js/lib.js (/cgi_gdpr & TokenID section)",
                        httpCode = if (libJsRaw != null) 200 else null,
                        byteSize = libJsRaw?.toByteArray()?.size ?: 0,
                        detectedMarkers = listOf("/cgi_gdpr", "TokenID", "ACT_CGI"),
                        relevantLines = (libCgiGdprSlice + "\n--- ACT/TOKEN ---\n" + libActSlice).lines()
                    )
                )
                add(
                    PublicScriptAnalysis(
                        path = "/js/oid_str.js (INCLUDE_* feature flags)",
                        httpCode = if (oidStrRaw != null) 200 else null,
                        byteSize = oidStrRaw?.toByteArray()?.size ?: 0,
                        detectedMarkers = listOf("INCLUDE_* (${includeFlags.size} flags)"),
                        relevantLines = includeFlags
                    )
                )
            }

            val timestampUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

            val draft = ProtocolInspectionReport(
                targetBaseUrl = baseUrl,
                timestampUtc = timestampUtc,
                gatewayContext = gatewayContext,
                classification = AuthProtocolClassification.ENCRYPTED_CGI_GDPR_GET_PARM,
                htmlTitle = htmlTitle,
                discoveredScriptPaths = discoveredScripts,
                inlineAuthMarkers = doLoginSlice.lines().take(30),
                endpointProbes = probes,
                scriptAnalyses = scriptAnalyses,
                plainTextReport = ""
            )

            draft.copy(plainTextReport = formatPlainTextReport(draft))
        }
    }

    private fun normalizeScriptPath(rawSrc: String): String {
        val clean = rawSrc.substringBefore("?").trim()
        val withoutDotDot = clean.removePrefix("../").removePrefix("./")
        return if (withoutDotDot.startsWith("/")) withoutDotDot else "/$withoutDotDot"
    }

    private fun extractSection(
        source: String,
        anchors: List<String>,
        beforeChars: Int,
        afterChars: Int
    ): String {
        if (source.isBlank()) return "(empty)"
        for (anchor in anchors) {
            val idx = source.indexOf(anchor, ignoreCase = false)
            if (idx >= 0) {
                val start = (idx - beforeChars).coerceAtLeast(0)
                val end = (idx + afterChars).coerceAtMost(source.length)
                return source.substring(start, end)
            }
        }
        return "(anchors not found: $anchors)"
    }

    private fun fetchText(client: OkHttpClient, baseUrl: String, path: String): String? {
        val request = Request.Builder()
            .url("$baseUrl$path")
            .get()
            .header("Referer", "$baseUrl/")
            .build()
        return try {
            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) response.body?.string() else null
            }
        } catch (_: Exception) {
            null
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
                val headers = response.headers.toMultimap()
                    .filterKeys { it.lowercase() in setOf("server", "content-type", "location") }
                    .mapValues { it.value.joinToString(", ") }
                RawGetResult(
                    probe = EndpointProbeResult(
                        method = "GET",
                        path = path,
                        httpCode = response.code,
                        statusMessage = response.message,
                        importantHeaders = headers,
                        summaryBody = "bytes=${body.toByteArray().size}"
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
                val sanitized = PARM_ASSIGN_REGEX.replace(body.trim()) { match ->
                    val key = match.groupValues[1]
                    val value = match.groupValues[2]
                    if (key == "nn" && value.length > 16) {
                        """$key="<HEX_${value.length}_CHARS>""""
                    } else {
                        """$key="$value""""
                    }
                }
                EndpointProbeResult(
                    method = "POST",
                    path = path,
                    httpCode = response.code,
                    statusMessage = response.message,
                    importantHeaders = emptyMap(),
                    summaryBody = sanitized.take(400)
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

    private fun formatPlainTextReport(report: ProtocolInspectionReport): String = buildString {
        appendLine("=== VR300 V2 MILESTONE 1 DEEP PROTOCOL REPORT ===")
        appendLine("Timestamp (UTC): ${report.timestampUtc}")
        appendLine("Target URL: ${report.targetBaseUrl}")
        appendLine("Classification: ${report.classification.label}")
        appendLine()
        appendLine("--- ENDPOINT PROBES ---")
        for (p in report.endpointProbes) {
            appendLine("${p.method} ${p.path} -> HTTP ${p.httpCode ?: "ERR"} ${p.statusMessage}")
            if (p.summaryBody.isNotBlank()) appendLine("  ${p.summaryBody}")
            if (p.error != null) appendLine("  Error: ${p.error}")
        }
        appendLine()
        for (js in report.scriptAnalyses) {
            appendLine("==================================================")
            appendLine("SECTION: ${js.path} (HTTP ${js.httpCode ?: "ERR"}, ${js.byteSize} bytes)")
            appendLine("==================================================")
            js.relevantLines.forEach { appendLine(it) }
            appendLine()
        }
    }
}

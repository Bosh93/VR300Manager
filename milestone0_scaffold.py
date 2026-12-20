from pathlib import Path
import sys

FILES: dict[str, str] = {
    "settings.gradle.kts": r'''
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "VR300Manager"
include(":app")
'''[1:],

    "build.gradle.kts": r'''
plugins {
    id("com.android.application") version "8.9.1" apply false
    id("org.jetbrains.kotlin.android") version "2.1.20" apply false
    id("org.jetbrains.kotlin.plugin.compose") version "2.1.20" apply false
}
'''[1:],

    "gradle.properties": r'''
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
kotlin.code.style=official
android.nonTransitiveRClass=true
'''[1:],

    "app/proguard-rules.pro": r'''
# Add project-specific ProGuard / R8 rules here when enabling release minification.
'''[1:],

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
        versionCode = 1
        versionName = "0.1.0-milestone0"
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

    "app/src/main/res/xml/network_security_config.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="true" />
</network-security-config>
'''[1:],

    "app/src/main/res/values/strings.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">VR300 Manager</string>
</resources>
'''[1:],

    "app/src/main/res/values/themes.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="Theme.VR300Manager" parent="android:Theme.Material.Light.NoActionBar" />
</resources>
'''[1:],

    "app/src/main/java/com/vr300manager/app/MainActivity.kt": r'''
package com.vr300manager.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.vr300manager.app.feature.inspector.ui.ProtocolInspectorScreen
import com.vr300manager.app.ui.theme.VR300ManagerTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            VR300ManagerTheme {
                ProtocolInspectorScreen()
            }
        }
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/ui/theme/Theme.kt": r'''
package com.vr300manager.app.ui.theme

import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext

private val LightColors = lightColorScheme(
    primary = Color(0xFF005AC1),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFD8E2FF),
    onPrimaryContainer = Color(0xFF001A41),
    secondary = Color(0xFF006874),
    onSecondary = Color.White,
    secondaryContainer = Color(0xFF97F0FF),
    onSecondaryContainer = Color(0xFF001F24),
    background = Color(0xFFF8F9FC),
    surface = Color(0xFFFFFFFF),
    surfaceVariant = Color(0xFFE1E2EC)
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFFADC6FF),
    onPrimary = Color(0xFF002E69),
    primaryContainer = Color(0xFF004494),
    onPrimaryContainer = Color(0xFFD8E2FF),
    secondary = Color(0xFF4FD8EB),
    onSecondary = Color(0xFF00363D),
    background = Color(0xFF111318),
    surface = Color(0xFF191C22),
    surfaceVariant = Color(0xFF44474F)
)

@Composable
fun VR300ManagerTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = true,
    content: @Composable () -> Unit
) {
    val colorScheme = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            val context = LocalContext.current
            if (darkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }
        darkTheme -> DarkColors
        else -> LightColors
    }

    MaterialTheme(
        colorScheme = colorScheme,
        content = content
    )
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/core/network/WifiNetworkGatewayLocator.kt": r'''
package com.vr300manager.app.core.network

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.os.Build
import java.net.Inet4Address

data class WifiGatewayContext(
    val isWifiConnected: Boolean,
    val wifiNetwork: Network?,
    val gatewayIp: String?,
    val localDeviceIp: String?,
    val interfaceName: String?,
    val dnsServers: List<String>,
    val statusMessage: String
)

class WifiNetworkGatewayLocator(private val context: Context) {

    fun inspectActiveWifi(): WifiGatewayContext {
        val cm = context.getSystemService(ConnectivityManager::class.java)
            ?: return WifiGatewayContext(
                isWifiConnected = false,
                wifiNetwork = null,
                gatewayIp = null,
                localDeviceIp = null,
                interfaceName = null,
                dnsServers = emptyList(),
                statusMessage = "ConnectivityManager unavailable on this device."
            )

        @Suppress("DEPRECATION")
        val wifiNetwork = cm.allNetworks.firstOrNull { network ->
            val caps = cm.getNetworkCapabilities(network) ?: return@firstOrNull false
            caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
        } ?: return WifiGatewayContext(
            isWifiConnected = false,
            wifiNetwork = null,
            gatewayIp = null,
            localDeviceIp = null,
            interfaceName = null,
            dnsServers = emptyList(),
            statusMessage = "Not connected to a Wi-Fi network. Connect your phone to your VR300 V2 Wi-Fi."
        )

        val linkProps = cm.getLinkProperties(wifiNetwork)
            ?: return WifiGatewayContext(
                isWifiConnected = true,
                wifiNetwork = wifiNetwork,
                gatewayIp = null,
                localDeviceIp = null,
                interfaceName = null,
                dnsServers = emptyList(),
                statusMessage = "Wi-Fi detected, but LinkProperties are not yet available."
            )

        val routeGateway = linkProps.routes
            .firstOrNull { route ->
                route.isDefaultRoute && route.gateway is Inet4Address
            }
            ?.gateway
            ?.hostAddress

        val dhcpGateway = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            (linkProps.dhcpServerAddress as? Inet4Address)?.hostAddress
        } else {
            null
        }

        val resolvedGateway = routeGateway ?: dhcpGateway

        val localIpv4 = linkProps.linkAddresses
            .map { it.address }
            .filterIsInstance<Inet4Address>()
            .firstOrNull()
            ?.hostAddress

        val dnsList = linkProps.dnsServers
            .mapNotNull { it.hostAddress }

        val message = if (resolvedGateway != null) {
            "Wi-Fi active on ${linkProps.interfaceName ?: "wlan"} — Gateway detected: $resolvedGateway"
        } else {
            "Wi-Fi active, but no IPv4 gateway route was reported by Android."
        }

        return WifiGatewayContext(
            isWifiConnected = true,
            wifiNetwork = wifiNetwork,
            gatewayIp = resolvedGateway,
            localDeviceIp = localIpv4,
            interfaceName = linkProps.interfaceName,
            dnsServers = dnsList,
            statusMessage = message
        )
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/core/network/LocalRouterHttpClientFactory.kt": r'''
package com.vr300manager.app.core.network

import android.net.Network
import okhttp3.Dns
import okhttp3.OkHttpClient
import java.net.InetAddress
import java.util.concurrent.TimeUnit

object LocalRouterHttpClientFactory {

    fun create(wifiNetwork: Network?): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectTimeout(5, TimeUnit.SECONDS)
            .readTimeout(8, TimeUnit.SECONDS)
            .writeTimeout(5, TimeUnit.SECONDS)
            .followRedirects(false)
            .followSslRedirects(false)
            .retryOnConnectionFailure(false)

        if (wifiNetwork != null) {
            builder.socketFactory(wifiNetwork.socketFactory)
            builder.dns(object : Dns {
                override fun lookup(hostname: String): List<InetAddress> {
                    return wifiNetwork.getAllByName(hostname).toList()
                }
            })
        }

        return builder.build()
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/inspector/model/ProtocolInspectionReport.kt": r'''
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
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/inspector/data/ProtocolInspectorRepository.kt": r'''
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
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/inspector/ui/ProtocolInspectorViewModel.kt": r'''
package com.vr300manager.app.feature.inspector.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.network.WifiNetworkGatewayLocator
import com.vr300manager.app.feature.inspector.data.ProtocolInspectorRepository
import com.vr300manager.app.feature.inspector.model.ProtocolInspectionReport
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ProtocolInspectorUiState(
    val gatewayContext: WifiGatewayContext,
    val targetHostInput: String,
    val isInspecting: Boolean = false,
    val progressMessage: String = "",
    val errorMessage: String? = null,
    val report: ProtocolInspectionReport? = null
)

class ProtocolInspectorViewModel(application: Application) : AndroidViewModel(application) {

    private val gatewayLocator = WifiNetworkGatewayLocator(application.applicationContext)
    private val repository = ProtocolInspectorRepository()

    private val _uiState: MutableStateFlow<ProtocolInspectorUiState>

    init {
        val initialContext = gatewayLocator.inspectActiveWifi()
        _uiState = MutableStateFlow(
            ProtocolInspectorUiState(
                gatewayContext = initialContext,
                targetHostInput = initialContext.gatewayIp ?: "192.168.1.1"
            )
        )
    }

    val uiState: StateFlow<ProtocolInspectorUiState> = _uiState.asStateFlow()

    fun refreshWifiGateway() {
        val updated = gatewayLocator.inspectActiveWifi()
        _uiState.update { state ->
            state.copy(
                gatewayContext = updated,
                targetHostInput = updated.gatewayIp ?: state.targetHostInput,
                errorMessage = null
            )
        }
    }

    fun updateTargetHost(newValue: String) {
        _uiState.update { it.copy(targetHostInput = newValue, errorMessage = null) }
    }

    fun runInspection() {
        val currentGateway = gatewayLocator.inspectActiveWifi()
        _uiState.update {
            it.copy(
                gatewayContext = currentGateway,
                isInspecting = true,
                progressMessage = "Initializing Wi-Fi socket...",
                errorMessage = null
            )
        }

        if (!currentGateway.isWifiConnected) {
            _uiState.update {
                it.copy(
                    isInspecting = false,
                    progressMessage = "",
                    errorMessage = currentGateway.statusMessage
                )
            }
            return
        }

        val target = _uiState.value.targetHostInput
        viewModelScope.launch {
            val result = repository.runReadOnlyInspection(
                rawHostOrUrl = target,
                gatewayContext = currentGateway,
                onProgress = { step ->
                    _uiState.update { it.copy(progressMessage = step) }
                }
            )

            result.fold(
                onSuccess = { report ->
                    _uiState.update {
                        it.copy(
                            isInspecting = false,
                            progressMessage = "",
                            report = report,
                            errorMessage = null
                        )
                    }
                },
                onFailure = { throwable ->
                    _uiState.update {
                        it.copy(
                            isInspecting = false,
                            progressMessage = "",
                            errorMessage = throwable.message ?: "Inspection failed."
                        )
                    }
                }
            )
        }
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/inspector/ui/ProtocolInspectorScreen.kt": r'''
package com.vr300manager.app.feature.inspector.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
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
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.feature.inspector.model.EndpointProbeResult
import com.vr300manager.app.feature.inspector.model.ProtocolInspectionReport
import com.vr300manager.app.feature.inspector.model.PublicScriptAnalysis
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProtocolInspectorScreen(
    viewModel: ProtocolInspectorViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("VR300 V2 Manager", style = MaterialTheme.typography.titleLarge)
                        Text(
                            "Milestone 0 • Read-Only Protocol Inspector",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                },
                actions = {
                    IconButton(onClick = viewModel::refreshWifiGateway) {
                        Icon(Icons.Rounded.Refresh, contentDescription = "Refresh Wi-Fi Gateway")
                    }
                }
            )
        },
        snackbarHost = { SnackbarHost(snackbarHostState) }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            item {
                Spacer(modifier = Modifier.height(4.dp))
                SafetyPolicyBanner()
            }

            item {
                WifiConnectionCard(
                    uiState = uiState,
                    onTargetChanged = viewModel::updateTargetHost,
                    onRunInspection = viewModel::runInspection
                )
            }

            if (uiState.errorMessage != null) {
                item {
                    ErrorCard(message = uiState.errorMessage!!)
                }
            }

            uiState.report?.let { report ->
                item {
                    ClassificationCard(
                        report = report,
                        onCopyReport = {
                            copyToClipboard(context, report.plainTextReport)
                            scope.launch {
                                snackbarHostState.showSnackbar("Protocol report copied to clipboard.")
                            }
                        },
                        onShareReport = {
                            sharePlainText(context, report.plainTextReport)
                        }
                    )
                }

                item {
                    Text(
                        "Endpoint Probe Results",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                }

                items(report.endpointProbes) { probe ->
                    EndpointProbeCard(probe)
                }

                item {
                    Text(
                        "Public JavaScript Crypto & Auth Analysis",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold
                    )
                }

                if (report.scriptAnalyses.isEmpty()) {
                    item {
                        Card(modifier = Modifier.fillMaxWidth()) {
                            Text(
                                "No public .js files returned HTTP 200.",
                                modifier = Modifier.padding(16.dp),
                                style = MaterialTheme.typography.bodyMedium
                            )
                        }
                    }
                } else {
                    items(report.scriptAnalyses) { script ->
                        ScriptAnalysisCard(script)
                    }
                }
            }

            item { Spacer(modifier = Modifier.height(24.dp)) }
        }
    }
}

@Composable
private fun SafetyPolicyBanner() {
    Surface(
        color = MaterialTheme.colorScheme.secondaryContainer,
        shape = MaterialTheme.shapes.medium,
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(
            modifier = Modifier.padding(12.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Icon(
                imageVector = Icons.Rounded.Security,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onSecondaryContainer
            )
            Spacer(modifier = Modifier.width(12.dp))
            Text(
                text = "Read-only pre-authentication check. No password is requested, no login request is sent, and no cookies or tokens are generated.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSecondaryContainer
            )
        }
    }
}

@Composable
private fun WifiConnectionCard(
    uiState: ProtocolInspectorUiState,
    onTargetChanged: (String) -> Unit,
    onRunInspection: () -> Unit
) {
    val gw = uiState.gatewayContext
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    imageVector = Icons.Rounded.Wifi,
                    contentDescription = null,
                    tint = if (gw.isWifiConnected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = if (gw.isWifiConnected) "Local Wi-Fi Connected" else "Wi-Fi Disconnected",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold
                )
            }

            Text(
                text = gw.statusMessage,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )

            if (gw.isWifiConnected) {
                Text(
                    text = "Phone IP: ${gw.localDeviceIp ?: "Unknown"}  •  DNS: ${gw.dnsServers.joinToString().ifBlank { "None" }}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }

            OutlinedTextField(
                value = uiState.targetHostInput,
                onValueChange = onTargetChanged,
                label = { Text("Router Gateway IP / Local Host") },
                placeholder = { Text("192.168.1.1") },
                singleLine = true,
                enabled = !uiState.isInspecting,
                modifier = Modifier.fillMaxWidth()
            )

            if (uiState.isInspecting) {
                LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                Text(
                    text = uiState.progressMessage,
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.primary
                )
            }

            Button(
                onClick = onRunInspection,
                enabled = !uiState.isInspecting,
                modifier = Modifier.fillMaxWidth()
            ) {
                if (uiState.isInspecting) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(18.dp),
                        strokeWidth = 2.dp,
                        color = MaterialTheme.colorScheme.onPrimary
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Inspecting Router...")
                } else {
                    Icon(Icons.Rounded.Search, contentDescription = null)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Inspect Firmware Protocol")
                }
            }
        }
    }
}

@Composable
private fun ErrorCard(message: String) {
    Card(
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(
                Icons.Rounded.Warning,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.onErrorContainer
            )
            Spacer(modifier = Modifier.width(10.dp))
            Text(
                text = message,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onErrorContainer
            )
        }
    }
}

@Composable
private fun ClassificationCard(
    report: ProtocolInspectionReport,
    onCopyReport: () -> Unit,
    onShareReport: () -> Unit
) {
    Card(
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(
                    Icons.Rounded.CheckCircle,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimaryContainer
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text(
                    text = "Observed Firmware Fingerprint",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onPrimaryContainer
                )
            }

            Text(
                text = report.classification.label,
                style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onPrimaryContainer
            )

            Text(
                text = "HTML Title: ${report.htmlTitle ?: "None"} • Scripts found: ${report.discoveredScriptPaths.size}",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onPrimaryContainer
            )

            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                Button(onClick = onCopyReport, modifier = Modifier.weight(1f)) {
                    Icon(Icons.Rounded.ContentCopy, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Copy Report")
                }
                OutlinedButton(onClick = onShareReport, modifier = Modifier.weight(1f)) {
                    Icon(Icons.Rounded.Share, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Share")
                }
            }
        }
    }
}

@Composable
private fun EndpointProbeCard(probe: EndpointProbeResult) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "${probe.method} ${probe.path}",
                    style = MaterialTheme.typography.titleSmall,
                    fontFamily = FontFamily.Monospace
                )
                AssistChip(
                    onClick = {},
                    label = {
                        Text(probe.httpCode?.let { "HTTP $it" } ?: "ERROR")
                    }
                )
            }
            if (probe.summaryBody.isNotBlank()) {
                Text(
                    text = probe.summaryBody,
                    style = MaterialTheme.typography.bodySmall,
                    fontFamily = FontFamily.Monospace
                )
            }
            if (probe.importantHeaders.isNotEmpty()) {
                Text(
                    text = "Headers: ${probe.importantHeaders.entries.joinToString { "${it.key}=${it.value}" }}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
            }
            if (probe.error != null) {
                Text(
                    text = probe.error,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            }
        }
    }
}

@Composable
private fun ScriptAnalysisCard(script: PublicScriptAnalysis) {
    var expanded by remember { mutableStateOf(false) }

    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(
                text = "${script.path} (${script.byteSize} bytes)",
                style = MaterialTheme.typography.titleSmall,
                fontFamily = FontFamily.Monospace
            )
            Text(
                text = "Markers: ${script.detectedMarkers.joinToString(", ").ifBlank { "None matched" }}",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.primary
            )
            if (script.relevantLines.isNotEmpty()) {
                val displayed = if (expanded) script.relevantLines else script.relevantLines.take(12)
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = MaterialTheme.shapes.small,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = displayed.joinToString("\n"),
                        modifier = Modifier.padding(8.dp),
                        style = MaterialTheme.typography.labelSmall,
                        fontFamily = FontFamily.Monospace
                    )
                }
                if (script.relevantLines.size > 12) {
                    TextButton(onClick = { expanded = !expanded }) {
                        Text(
                            if (expanded) "Show fewer lines"
                            else "Show all ${script.relevantLines.size} lines"
                        )
                    }
                }
            }
            if (script.error != null) {
                Text(
                    text = script.error,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error
                )
            }
        }
    }
}

private fun copyToClipboard(context: Context, text: String) {
    val clipboard = context.getSystemService(ClipboardManager::class.java)
    clipboard?.setPrimaryClip(ClipData.newPlainText("VR300 V2 Protocol Report", text))
}

private fun sharePlainText(context: Context, text: String) {
    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_SUBJECT, "VR300 V2 Protocol Inspection Report")
        putExtra(Intent.EXTRA_TEXT, text)
    }
    context.startActivity(Intent.createChooser(intent, "Share Protocol Report"))
}
'''[1:],
}


def main() -> int:
    root = Path(".")
    created = []
    for rel_path, content in FILES.items():
        target = root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        created.append((rel_path, len(content.encode("utf-8"))))

    required = [
        "settings.gradle.kts",
        "build.gradle.kts",
        "app/build.gradle.kts",
        "app/src/main/AndroidManifest.xml",
        "app/src/main/java/com/vr300manager/app/MainActivity.kt",
    ]
    missing = [p for p in required if not (root / p).is_file()]
    if missing:
        print(f"ERROR: Missing expected files after scaffold: {missing}", file=sys.stderr)
        return 1

    print(f"Successfully generated {len(created)} project files:")
    for path, size in created:
        print(f"  - {path} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

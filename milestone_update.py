from pathlib import Path
import sys

FILES: dict[str, str] = {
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
        versionCode = 2
        versionName = "0.2.0-milestone2"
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

    "app/src/main/java/com/vr300manager/app/core/network/LocalRouterHttpClientFactory.kt": r'''
package com.vr300manager.app.core.network

import android.net.Network
import okhttp3.CookieJar
import okhttp3.Dns
import okhttp3.OkHttpClient
import java.net.InetAddress
import java.util.concurrent.TimeUnit

object LocalRouterHttpClientFactory {

    fun create(
        wifiNetwork: Network?,
        cookieJar: CookieJar = CookieJar.NO_COOKIES
    ): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectTimeout(5, TimeUnit.SECONDS)
            .readTimeout(10, TimeUnit.SECONDS)
            .writeTimeout(5, TimeUnit.SECONDS)
            .cookieJar(cookieJar)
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

    "app/src/main/java/com/vr300manager/app/core/router/crypto/Vr300V2CryptoEngine.kt": r'''
package com.vr300manager.app.core.router.crypto

import android.util.Base64
import java.math.BigInteger
import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.spec.IvParameterSpec
import javax.crypto.spec.SecretKeySpec

class Vr300V2CryptoEngine {

    companion object {
        private const val KEY_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        private const val AES_KEY_CHAR_LENGTH = 16
    }

    private val random = SecureRandom()

    var aesKey: String = ""
        private set
    var aesIv: String = ""
        private set
    var credentialMd5Hex: String = ""
        private set

    fun initializeSessionCredentials(username: String, password: String) {
        aesKey = generateRandomAscii(AES_KEY_CHAR_LENGTH)
        aesIv = generateRandomAscii(AES_KEY_CHAR_LENGTH)
        credentialMd5Hex = md5Hex("$username$password")
    }

    fun clearSessionSecrets() {
        aesKey = ""
        aesIv = ""
        credentialMd5Hex = ""
    }

    fun aesEncryptBase64(plaintext: String): String {
        require(aesKey.length == 16 && aesIv.length == 16) {
            "AES session key/IV not initialized."
        }
        val keySpec = SecretKeySpec(aesKey.toByteArray(StandardCharsets.UTF_8), "AES")
        val ivSpec = IvParameterSpec(aesIv.toByteArray(StandardCharsets.UTF_8))
        val cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cipher.init(Cipher.ENCRYPT_MODE, keySpec, ivSpec)
        val encrypted = cipher.doFinal(plaintext.toByteArray(StandardCharsets.UTF_8))
        return Base64.encodeToString(encrypted, Base64.NO_WRAP)
    }

    fun aesDecryptBase64(base64Ciphertext: String): String {
        require(aesKey.length == 16 && aesIv.length == 16) {
            "AES session key/IV not initialized."
        }
        val cipherBytes = Base64.decode(base64Ciphertext.trim(), Base64.DEFAULT)
        val keySpec = SecretKeySpec(aesKey.toByteArray(StandardCharsets.UTF_8), "AES")
        val ivSpec = IvParameterSpec(aesIv.toByteArray(StandardCharsets.UTF_8))
        val cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cipher.init(Cipher.DECRYPT_MODE, keySpec, ivSpec)
        val plainBytes = cipher.doFinal(cipherBytes)
        return String(plainBytes, StandardCharsets.UTF_8)
    }

    fun buildLoginSignature(
        nnHex: String,
        eeHex: String,
        seq: Long,
        encryptedDataLength: Int
    ): String {
        val signaturePlain = "key=$aesKey&iv=$aesIv&h=$credentialMd5Hex&s=${seq + encryptedDataLength}"
        return rsaEncryptNoPaddingHex(signaturePlain, nnHex, eeHex)
    }

    fun buildRequestSignature(
        nnHex: String,
        eeHex: String,
        seq: Long,
        encryptedDataLength: Int
    ): String {
        val signaturePlain = "h=$credentialMd5Hex&s=${seq + encryptedDataLength}"
        return rsaEncryptNoPaddingHex(signaturePlain, nnHex, eeHex)
    }

    /**
     * Matches TP-Link VR300 V2 tpEncrypt.js:
     * rsaEncrypt(plaintext, nn, ee, 512, 0) -> flag=0 selects nopadding with 64-byte blocks.
     */
    fun rsaEncryptNoPaddingHex(plaintext: String, nnHex: String, eeHex: String): String {
        val n = BigInteger(nnHex.trim(), 16)
        val e = BigInteger(eeHex.trim(), 16)
        val modulusBytes = (nnHex.trim().length / 2).coerceAtLeast(64)
        val expectedHexChunkLen = modulusBytes * 2

        val inputBytes = plaintext.toByteArray(StandardCharsets.UTF_8)
        val out = StringBuilder()

        var offset = 0
        while (offset < inputBytes.size || offset == 0) {
            val end = (offset + modulusBytes).coerceAtMost(inputBytes.size)
            val block = ByteArray(modulusBytes)
            val len = end - offset
            if (len > 0) {
                System.arraycopy(inputBytes, offset, block, 0, len)
            }
            val m = BigInteger(1, block)
            val c = m.modPow(e, n)
            val hex = c.toString(16).lowercase()
            if (hex.length < expectedHexChunkLen) {
                out.append("0".repeat(expectedHexChunkLen - hex.length))
            }
            out.append(hex)
            offset = end
            if (offset >= inputBytes.size) break
        }
        return out.toString()
    }

    private fun md5Hex(input: String): String {
        val digest = MessageDigest.getInstance("MD5")
            .digest(input.toByteArray(StandardCharsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }
    }

    private fun generateRandomAscii(length: Int): String {
        return buildString(length) {
            repeat(length) {
                append(KEY_ALPHABET[random.nextInt(KEY_ALPHABET.length)])
            }
        }
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/core/router/mib/MibModelsAndParser.kt": r'''
package com.vr300manager.app.core.router.mib

enum class ActType(val code: Int) {
    GET(1),
    SET(2),
    ADD(3),
    DEL(4),
    GL(5),
    GS(6),
    OP(7),
    CGI(8)
}

data class ActCommand(
    val actType: ActType,
    val oid: String,
    val stack: String = "0,0,0,0,0,0",
    val pStack: String = "0,0,0,0,0,0",
    val attributes: List<String> = emptyList()
)

data class MibObjectInstance(
    val blockIndex: Int,
    val stack: String,
    val properties: Map<String, String>
)

data class MibBatchResponse(
    val instances: List<MibObjectInstance>,
    val errorCode: Int?,
    val rawDecryptedLength: Int
)

object MibCodec {

    private val INSTANCE_HEADER_REGEX = Regex("""^\[([0-9,]+)\](\d+)$""")
    private val ERROR_LINE_REGEX = Regex("""^\[error\](-?\d+)$""")

    fun encodeBatch(commands: List<ActCommand>): String {
        require(commands.isNotEmpty()) { "ACT command batch cannot be empty." }
        return buildString {
            append(commands.joinToString("&") { it.actType.code.toString() })
            append("\r\n")
            commands.forEachIndexed { idx, cmd ->
                if (cmd.actType == ActType.CGI) {
                    append("[cgi]").append(idx).append("\r\n")
                    cmd.attributes.forEach { line ->
                        append(line).append("\r\n")
                    }
                } else {
                    append("[")
                        .append(cmd.oid)
                        .append("#")
                        .append(cmd.stack)
                        .append("#")
                        .append(cmd.pStack)
                        .append("]")
                        .append(idx)
                        .append(",")
                        .append(cmd.attributes.size)
                        .append("\r\n")
                    cmd.attributes.forEach { attr ->
                        append(attr).append("\r\n")
                    }
                }
            }
        }
    }

    fun parseResponse(decryptedText: String): MibBatchResponse {
        val instances = mutableListOf<MibObjectInstance>()
        var currentStack: String? = null
        var currentBlockIndex = -1
        var currentProps = linkedMapOf<String, String>()
        var errorCode: Int? = null

        fun flushCurrent() {
            if (currentStack != null && currentBlockIndex >= 0) {
                instances += MibObjectInstance(
                    blockIndex = currentBlockIndex,
                    stack = currentStack!!,
                    properties = currentProps.toMap()
                )
            }
        }

        for (rawLine in decryptedText.lines()) {
            val line = rawLine.trimEnd('\r')
            if (line.isBlank()) continue

            val errMatch = ERROR_LINE_REGEX.matchEntire(line.trim())
            if (errMatch != null) {
                errorCode = errMatch.groupValues[1].toIntOrNull()
                continue
            }

            val hdrMatch = INSTANCE_HEADER_REGEX.matchEntire(line.trim())
            if (hdrMatch != null) {
                flushCurrent()
                currentStack = hdrMatch.groupValues[1]
                currentBlockIndex = hdrMatch.groupValues[2].toIntOrNull() ?: -1
                currentProps = linkedMapOf()
                continue
            }

            val eqIdx = line.indexOf('=')
            if (eqIdx > 0) {
                val key = line.substring(0, eqIdx).trim()
                val value = line.substring(eqIdx + 1).trim()
                currentProps[key] = value
            }
        }
        flushCurrent()

        return MibBatchResponse(
            instances = instances,
            errorCode = errorCode,
            rawDecryptedLength = decryptedText.length
        )
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/core/router/session/Vr300V2SessionClient.kt": r'''
package com.vr300manager.app.core.router.session

import com.vr300manager.app.core.network.LocalRouterHttpClientFactory
import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.router.crypto.Vr300V2CryptoEngine
import com.vr300manager.app.core.router.mib.ActCommand
import com.vr300manager.app.core.router.mib.ActType
import com.vr300manager.app.core.router.mib.MibBatchResponse
import com.vr300manager.app.core.router.mib.MibCodec
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import okhttp3.Cookie
import okhttp3.CookieJar
import okhttp3.HttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

sealed interface RouterAuthResult {
    data class Authenticated(
        val baseUrl: String,
        val rsaModulusBits: Int,
        val seqInitial: Long,
        val hasJsessionCookie: Boolean,
        val hasTokenId: Boolean
    ) : RouterAuthResult

    data class WrongPassword(
        val code: Int,
        val attemptsUsed: Int?,
        val forbidSeconds: Int?
    ) : RouterAuthResult

    data class LockedOut(
        val forbidSeconds: Int?
    ) : RouterAuthResult

    data class Failed(
        val stage: String,
        val message: String,
        val httpCode: Int? = null,
        val routerRetCode: Int? = null
    ) : RouterAuthResult
}

private class InMemorySessionCookieJar : CookieJar {
    private val cookies = mutableListOf<Cookie>()

    @Synchronized
    override fun saveFromResponse(url: HttpUrl, cookies: List<Cookie>) {
        for (incoming in cookies) {
            this.cookies.removeAll { it.name == incoming.name }
            this.cookies.add(incoming)
        }
    }

    @Synchronized
    override fun loadForRequest(url: HttpUrl): List<Cookie> {
        return cookies.toList()
    }

    @Synchronized
    fun hasCookie(name: String): Boolean = cookies.any { it.name.equals(name, ignoreCase = true) }

    @Synchronized
    fun clear() {
        cookies.clear()
    }
}

class Vr300V2SessionClient {

    companion object {
        private val EE_REGEX = Regex("""ee\s*=\s*["']([0-9a-fA-F]+)["']""")
        private val NN_REGEX = Regex("""nn\s*=\s*["']([0-9a-fA-F]+)["']""")
        private val SEQ_REGEX = Regex("""seq\s*=\s*["']?(\d+)["']?""")
        private val RET_REGEX = Regex("""\$\.ret\s*=\s*(-?\d+)""")
        private val AUTH_TIMES_REGEX = Regex("""currAuthTimes\s*=\s*(\d+)""")
        private val FORBID_TIME_REGEX = Regex("""currForbidTime\s*=\s*(\d+)""")
        private val TOKEN_REGEX = Regex("""var\s+token\s*=\s*["']([^"']+)["']""")
        private val TEXT_PLAIN = "text/plain; charset=utf-8".toMediaType()
    }

    private val mutex = Mutex()
    private val cookieJar = InMemorySessionCookieJar()
    private val crypto = Vr300V2CryptoEngine()

    private var httpClient: OkHttpClient? = null
    private var baseUrl: String = ""
    private var nnHex: String = ""
    private var eeHex: String = ""
    private var seq: Long = 0L
    private var tokenId: String = ""
    private var isAuthenticated: Boolean = false

    suspend fun authenticate(
        rawHostOrUrl: String,
        username: String,
        password: String,
        gatewayContext: WifiGatewayContext
    ): RouterAuthResult = mutex.withLock {
        withContext(Dispatchers.IO) {
            clearInternalState()

            val normalizedUrl = try {
                normalizeLocalUrl(rawHostOrUrl)
            } catch (e: Exception) {
                return@withContext RouterAuthResult.Failed("Target Validation", e.message ?: "Invalid URL")
            }

            baseUrl = normalizedUrl
            val client = LocalRouterHttpClientFactory.create(gatewayContext.wifiNetwork, cookieJar)
            httpClient = client

            // Step 1: Fetch RSA key & initial seq from /cgi/getParm
            val getParmReq = Request.Builder()
                .url("$baseUrl/cgi/getParm?_=${System.currentTimeMillis()}")
                .post("".toRequestBody(null))
                .header("Referer", "$baseUrl/")
                .build()

            val parmBody: String
            try {
                client.newCall(getParmReq).execute().use { resp ->
                    if (!resp.isSuccessful) {
                        return@withContext RouterAuthResult.Failed(
                            stage = "/cgi/getParm",
                            message = "Pre-auth parameter request failed (HTTP ${resp.code})",
                            httpCode = resp.code
                        )
                    }
                    parmBody = resp.body?.string().orEmpty()
                }
            } catch (e: Exception) {
                return@withContext RouterAuthResult.Failed(
                    stage = "/cgi/getParm",
                    message = "${e.javaClass.simpleName}: ${e.message}"
                )
            }

            eeHex = EE_REGEX.find(parmBody)?.groupValues?.getOrNull(1).orEmpty()
            nnHex = NN_REGEX.find(parmBody)?.groupValues?.getOrNull(1).orEmpty()
            val parsedSeq = SEQ_REGEX.find(parmBody)?.groupValues?.getOrNull(1)?.toLongOrNull()

            if (eeHex.isBlank() || nnHex.isBlank() || parsedSeq == null) {
                return@withContext RouterAuthResult.Failed(
                    stage = "/cgi/getParm",
                    message = "Router did not return expected RSA parameters (ee, nn, seq)."
                )
            }
            seq = parsedSeq

            // Step 2: Prepare session AES + MD5 + RSA login payload
            crypto.initializeSessionCredentials(username, password)
            val encryptedCreds = crypto.aesEncryptBase64("$username\n$password")
            val signHex = crypto.buildLoginSignature(
                nnHex = nnHex,
                eeHex = eeHex,
                seq = seq,
                encryptedDataLength = encryptedCreds.length
            )

            val encodedData = URLEncoder.encode(encryptedCreds, StandardCharsets.UTF_8.name())
            val loginUrl = "$baseUrl/cgi/login?data=$encodedData&sign=$signHex&Action=1&LoginStatus=0&isMobile=0&_=${System.currentTimeMillis()}"

            val loginReq = Request.Builder()
                .url(loginUrl)
                .post("".toRequestBody(null))
                .header("Referer", "$baseUrl/")
                .build()

            val loginBody: String
            val loginHttpCode: Int
            try {
                client.newCall(loginReq).execute().use { resp ->
                    loginHttpCode = resp.code
                    loginBody = resp.body?.string().orEmpty()
                }
            } catch (e: Exception) {
                clearInternalState()
                return@withContext RouterAuthResult.Failed(
                    stage = "/cgi/login",
                    message = "${e.javaClass.simpleName}: ${e.message}"
                )
            }

            val retCode = RET_REGEX.find(loginBody)?.groupValues?.getOrNull(1)?.toIntOrNull()
            val attempts = AUTH_TIMES_REGEX.find(loginBody)?.groupValues?.getOrNull(1)?.toIntOrNull()
            val forbidSecs = FORBID_TIME_REGEX.find(loginBody)?.groupValues?.getOrNull(1)?.toIntOrNull()

            if (forbidSecs != null && forbidSecs > 0 && retCode != 0) {
                clearInternalState()
                return@withContext RouterAuthResult.LockedOut(forbidSecs)
            }

            when (retCode) {
                0 -> Unit
                71233 -> {
                    clearInternalState()
                    return@withContext RouterAuthResult.WrongPassword(retCode, attempts, forbidSecs)
                }
                else -> {
                    clearInternalState()
                    return@withContext RouterAuthResult.Failed(
                        stage = "/cgi/login",
                        message = "Login rejected by router (HTTP $loginHttpCode, $.ret=${retCode ?: "unknown"}).",
                        httpCode = loginHttpCode,
                        routerRetCode = retCode
                    )
                }
            }

            // Step 3: Fetch CSRF TokenID from GET /
            val tokenReq = Request.Builder()
                .url("$baseUrl/?_=${System.currentTimeMillis()}")
                .get()
                .header("Referer", "$baseUrl/")
                .build()

            val rootHtml: String
            try {
                client.newCall(tokenReq).execute().use { resp ->
                    if (!resp.isSuccessful) {
                        clearInternalState()
                        return@withContext RouterAuthResult.Failed(
                            stage = "GET / (TokenID)",
                            message = "Failed to fetch TokenID page (HTTP ${resp.code}).",
                            httpCode = resp.code
                        )
                    }
                    rootHtml = resp.body?.string().orEmpty()
                }
            } catch (e: Exception) {
                clearInternalState()
                return@withContext RouterAuthResult.Failed(
                    stage = "GET / (TokenID)",
                    message = "${e.javaClass.simpleName}: ${e.message}"
                )
            }

            val extractedToken = TOKEN_REGEX.find(rootHtml)?.groupValues?.getOrNull(1).orEmpty()
            if (extractedToken.isBlank()) {
                clearInternalState()
                return@withContext RouterAuthResult.Failed(
                    stage = "GET / (TokenID)",
                    message = "Login returned $.ret=0, but CSRF var token=\"...\" was not found in HTML."
                )
            }

            tokenId = extractedToken
            isAuthenticated = true

            RouterAuthResult.Authenticated(
                baseUrl = baseUrl,
                rsaModulusBits = nnHex.length * 4,
                seqInitial = seq,
                hasJsessionCookie = cookieJar.hasCookie("JSESSIONID"),
                hasTokenId = tokenId.isNotBlank()
            )
        }
    }

    suspend fun executeAct(commands: List<ActCommand>): Result<MibBatchResponse> = mutex.withLock {
        withContext(Dispatchers.IO) {
            runCatching {
                val client = httpClient ?: error("Not connected. Authenticate first.")
                check(isAuthenticated && tokenId.isNotBlank()) { "Session is not authenticated." }

                val plaintext = MibCodec.encodeBatch(commands)
                val encryptedData = crypto.aesEncryptBase64(plaintext)
                val signHex = crypto.buildRequestSignature(
                    nnHex = nnHex,
                    eeHex = eeHex,
                    seq = seq,
                    encryptedDataLength = encryptedData.length
                )

                val bodyString = "sign=$signHex\r\ndata=$encryptedData\r\n"
                val request = Request.Builder()
                    .url("$baseUrl/cgi_gdpr?_=${System.currentTimeMillis()}")
                    .post(bodyString.toRequestBody(TEXT_PLAIN))
                    .header("Referer", "$baseUrl/")
                    .header("TokenID", tokenId)
                    .build()

                val rawResponse: String
                client.newCall(request).execute().use { resp ->
                    if (!resp.isSuccessful) {
                        error("Router returned HTTP ${resp.code} on /cgi_gdpr")
                    }
                    rawResponse = resp.body?.string().orEmpty()
                }

                val decrypted = crypto.aesDecryptBase64(rawResponse)
                MibCodec.parseResponse(decrypted)
            }
        }
    }

    suspend fun logout(): Result<Unit> = mutex.withLock {
        withContext(Dispatchers.IO) {
            val result = runCatching {
                val client = httpClient
                if (client != null && isAuthenticated && tokenId.isNotBlank()) {
                    val plaintext = MibCodec.encodeBatch(
                        listOf(ActCommand(ActType.CGI, oid = "cgi", attributes = listOf("/cgi/logout")))
                    )
                    val encryptedData = crypto.aesEncryptBase64(plaintext)
                    val signHex = crypto.buildRequestSignature(
                        nnHex = nnHex,
                        eeHex = eeHex,
                        seq = seq,
                        encryptedDataLength = encryptedData.length
                    )
                    val bodyString = "sign=$signHex\r\ndata=$encryptedData\r\n"
                    val request = Request.Builder()
                        .url("$baseUrl/cgi_gdpr?_=${System.currentTimeMillis()}")
                        .post(bodyString.toRequestBody(TEXT_PLAIN))
                        .header("Referer", "$baseUrl/")
                        .header("TokenID", tokenId)
                        .build()
                    client.newCall(request).execute().close()
                }
            }
            clearInternalState()
            result
        }
    }

    private fun clearInternalState() {
        isAuthenticated = false
        tokenId = ""
        nnHex = ""
        eeHex = ""
        seq = 0L
        crypto.clearSessionSecrets()
        cookieJar.clear()
    }

    private fun normalizeLocalUrl(input: String): String {
        val trimmed = input.trim().removeSuffix("/")
        require(trimmed.isNotEmpty()) { "Router address cannot be empty." }
        val withScheme = when {
            trimmed.startsWith("http://", ignoreCase = true) -> trimmed
            trimmed.startsWith("https://", ignoreCase = true) ->
                throw IllegalArgumentException("VR300 V2 uses http:// locally.")
            else -> "http://$trimmed"
        }
        val uri = java.net.URI(withScheme)
        val host = uri.host ?: throw IllegalArgumentException("Invalid address: $input")
        val isLocal = host.equals("tplinkmodem.net", ignoreCase = true) ||
            host.equals("tplinkwifi.net", ignoreCase = true) ||
            isPrivateIpv4(host)
        require(isLocal) { "Safety block: '$host' is not a private LAN address." }
        val port = if (uri.port != -1) ":${uri.port}" else ""
        return "http://$host$port"
    }

    private fun isPrivateIpv4(host: String): Boolean {
        val parts = host.split(".")
        if (parts.size != 4) return false
        val octets = parts.map { it.toIntOrNull() ?: return false }
        if (octets.any { it !in 0..255 }) return false
        val (a, b, _, _) = octets
        return a == 10 || (a == 172 && b in 16..31) || (a == 192 && b == 168) || (a == 169 && b == 254)
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/validation/data/ReadOnlyRouterValidator.kt": r'''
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

        // If requesting specific attributes returned a non-zero MIB error, retry read-only with 0 attributes (all fields)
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
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/validation/ui/AuthValidationViewModel.kt": r'''
package com.vr300manager.app.feature.validation.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.network.WifiNetworkGatewayLocator
import com.vr300manager.app.core.router.session.RouterAuthResult
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import com.vr300manager.app.feature.validation.data.ReadOnlyRouterValidator
import com.vr300manager.app.feature.validation.data.ReadOnlyValidationOutcome
import com.vr300manager.app.feature.validation.data.ReadOnlyValidationReport
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class AuthValidationUiState(
    val gatewayContext: WifiGatewayContext,
    val hostInput: String,
    val usernameInput: String = "admin",
    val passwordInput: String = "",
    val isRunning: Boolean = false,
    val isSessionActive: Boolean = false,
    val progressMessage: String = "",
    val errorMessage: String? = null,
    val report: ReadOnlyValidationReport? = null
)

class AuthValidationViewModel(application: Application) : AndroidViewModel(application) {

    private val gatewayLocator = WifiNetworkGatewayLocator(application.applicationContext)
    private val sessionClient = Vr300V2SessionClient()
    private val validator = ReadOnlyRouterValidator(sessionClient)

    private val _uiState: MutableStateFlow<AuthValidationUiState>

    init {
        val ctx = gatewayLocator.inspectActiveWifi()
        _uiState = MutableStateFlow(
            AuthValidationUiState(
                gatewayContext = ctx,
                hostInput = ctx.gatewayIp ?: "192.168.1.1"
            )
        )
    }

    val uiState: StateFlow<AuthValidationUiState> = _uiState.asStateFlow()

    fun refreshWifi() {
        val ctx = gatewayLocator.inspectActiveWifi()
        _uiState.update {
            it.copy(
                gatewayContext = ctx,
                hostInput = ctx.gatewayIp ?: it.hostInput,
                errorMessage = null
            )
        }
    }

    fun updateHost(value: String) {
        _uiState.update { it.copy(hostInput = value, errorMessage = null) }
    }

    fun updateUsername(value: String) {
        _uiState.update { it.copy(usernameInput = value, errorMessage = null) }
    }

    fun updatePassword(value: String) {
        _uiState.update { it.copy(passwordInput = value, errorMessage = null) }
    }

    fun runReadOnlyValidation() {
        val currentState = _uiState.value
        val gw = gatewayLocator.inspectActiveWifi()
        if (!gw.isWifiConnected) {
            _uiState.update { it.copy(gatewayContext = gw, errorMessage = gw.statusMessage) }
            return
        }
        if (currentState.passwordInput.isEmpty()) {
            _uiState.update { it.copy(errorMessage = "Enter your router admin password (kept in memory only).") }
            return
        }

        val pwdSnapshot = currentState.passwordInput
        _uiState.update {
            it.copy(
                gatewayContext = gw,
                isRunning = true,
                progressMessage = "Starting safe read-only validation...",
                errorMessage = null
            )
        }

        viewModelScope.launch {
            val res = validator.authenticateAndValidateReadOnly(
                hostInput = currentState.hostInput,
                username = currentState.usernameInput.trim().ifEmpty { "admin" },
                password = pwdSnapshot,
                gatewayContext = gw,
                onProgress = { step ->
                    _uiState.update { it.copy(progressMessage = step) }
                }
            )

            res.fold(
                onSuccess = { outcome ->
                    when (outcome) {
                        is ReadOnlyValidationOutcome.Success -> {
                            _uiState.update {
                                it.copy(
                                    isRunning = false,
                                    isSessionActive = true,
                                    passwordInput = "",
                                    progressMessage = "",
                                    report = outcome.report,
                                    errorMessage = null
                                )
                            }
                        }
                        is ReadOnlyValidationOutcome.AuthFailed -> {
                            val msg = formatAuthFailure(outcome.failure)
                            _uiState.update {
                                it.copy(
                                    isRunning = false,
                                    isSessionActive = false,
                                    progressMessage = "",
                                    errorMessage = msg
                                )
                            }
                        }
                    }
                },
                onFailure = { err ->
                    _uiState.update {
                        it.copy(
                            isRunning = false,
                            isSessionActive = false,
                            progressMessage = "",
                            errorMessage = err.message ?: "Validation error."
                        )
                    }
                }
            )
        }
    }

    fun logoutSession() {
        viewModelScope.launch {
            sessionClient.logout()
            _uiState.update {
                it.copy(
                    isSessionActive = false,
                    progressMessage = "Session logged out and released."
                )
            }
        }
    }

    override fun onCleared() {
        super.onCleared()
        kotlinx.coroutines.CoroutineScope(kotlinx.coroutines.Dispatchers.IO).launch {
            sessionClient.logout()
        }
    }

    private fun formatAuthFailure(failure: RouterAuthResult): String = when (failure) {
        is RouterAuthResult.WrongPassword -> buildString {
            append("Incorrect router password (code ${failure.code}).")
            if (failure.attemptsUsed != null) append(" Attempts used: ${failure.attemptsUsed}.")
            if (failure.forbidSeconds != null && failure.forbidSeconds > 0) {
                append(" Wait ${failure.forbidSeconds}s before retrying.")
            }
        }
        is RouterAuthResult.LockedOut ->
            "Router login temporarily locked (${failure.forbidSeconds ?: "?"}s remaining). Wait before retrying."
        is RouterAuthResult.Failed ->
            "Auth failed at [${failure.stage}]: ${failure.message}"
        is RouterAuthResult.Authenticated -> ""
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/validation/ui/AuthValidationScreen.kt": r'''
package com.vr300manager.app.feature.validation.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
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
import androidx.compose.material.icons.rounded.Cancel
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.ContentCopy
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.PowerSettingsNew
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Security
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material.icons.rounded.Warning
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
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.feature.validation.data.CapabilityProbeRecord
import com.vr300manager.app.feature.validation.data.ProbeStatus
import com.vr300manager.app.feature.validation.data.ReadOnlyValidationReport
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AuthValidationScreen(
    modifier: Modifier = Modifier,
    viewModel: AuthValidationViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    var showPassword by remember { mutableStateOf(false) }

    Scaffold(
        modifier = modifier,
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text("VR300 V2 Manager", style = MaterialTheme.typography.titleLarge)
                        Text(
                            "Milestone 2 • Safe Auth & Read-Only Validation",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                },
                actions = {
                    IconButton(onClick = viewModel::refreshWifi) {
                        Icon(Icons.Rounded.Refresh, contentDescription = "Refresh Wi-Fi")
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
                Surface(
                    color = MaterialTheme.colorScheme.secondaryContainer,
                    shape = MaterialTheme.shapes.medium,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Security, contentDescription = null)
                        Spacer(modifier = Modifier.width(12.dp))
                        Text(
                            text = "Strictly read-only test. Password stays in RAM only (cleared immediately after login) and is never written to logs or shareable reports.",
                            style = MaterialTheme.typography.bodySmall
                        )
                    }
                }
            }

            item {
                Card(modifier = Modifier.fillMaxWidth()) {
                    Column(
                        modifier = Modifier.padding(16.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Text(
                            text = uiState.gatewayContext.statusMessage,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )

                        OutlinedTextField(
                            value = uiState.hostInput,
                            onValueChange = viewModel::updateHost,
                            label = { Text("Router Gateway IP") },
                            singleLine = true,
                            enabled = !uiState.isRunning,
                            modifier = Modifier.fillMaxWidth()
                        )

                        OutlinedTextField(
                            value = uiState.usernameInput,
                            onValueChange = viewModel::updateUsername,
                            label = { Text("Username") },
                            singleLine = true,
                            enabled = !uiState.isRunning,
                            modifier = Modifier.fillMaxWidth()
                        )

                        OutlinedTextField(
                            value = uiState.passwordInput,
                            onValueChange = viewModel::updatePassword,
                            label = { Text("Admin Password") },
                            leadingIcon = { Icon(Icons.Rounded.Lock, contentDescription = null) },
                            trailingIcon = {
                                IconButton(onClick = { showPassword = !showPassword }) {
                                    Icon(
                                        if (showPassword) Icons.Rounded.VisibilityOff else Icons.Rounded.Visibility,
                                        contentDescription = "Toggle password visibility"
                                    )
                                }
                            },
                            visualTransformation = if (showPassword) VisualTransformation.None else PasswordVisualTransformation(),
                            singleLine = true,
                            enabled = !uiState.isRunning,
                            modifier = Modifier.fillMaxWidth()
                        )

                        if (uiState.isRunning) {
                            LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                            Text(
                                text = uiState.progressMessage,
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary
                            )
                        } else if (uiState.progressMessage.isNotBlank()) {
                            Text(
                                text = uiState.progressMessage,
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.secondary
                            )
                        }

                        Button(
                            onClick = viewModel::runReadOnlyValidation,
                            enabled = !uiState.isRunning,
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            if (uiState.isRunning) {
                                CircularProgressIndicator(
                                    modifier = Modifier.size(18.dp),
                                    strokeWidth = 2.dp,
                                    color = MaterialTheme.colorScheme.onPrimary
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Validating...")
                            } else {
                                Icon(Icons.Rounded.VerifiedUser, contentDescription = null)
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Authenticate & Read Router Info")
                            }
                        }

                        if (uiState.isSessionActive) {
                            OutlinedButton(
                                onClick = viewModel::logoutSession,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                Icon(Icons.Rounded.PowerSettingsNew, contentDescription = null)
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Logout & Release Admin Session")
                            }
                        }
                    }
                }
            }

            if (uiState.errorMessage != null) {
                item {
                    Card(
                        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Rounded.Warning, contentDescription = null)
                            Spacer(modifier = Modifier.width(10.dp))
                            Text(
                                text = uiState.errorMessage!!,
                                style = MaterialTheme.typography.bodyMedium,
                                color = MaterialTheme.colorScheme.onErrorContainer
                            )
                        }
                    }
                }
            }

            uiState.report?.let { report ->
                item {
                    ValidationSummaryCard(
                        report = report,
                        onCopyRedacted = {
                            val clipboard = context.getSystemService(ClipboardManager::class.java)
                            clipboard?.setPrimaryClip(
                                ClipData.newPlainText("VR300 V2 Validation Report", report.redactedPlainText)
                            )
                            scope.launch {
                                snackbarHostState.showSnackbar("Redacted validation report copied.")
                            }
                        }
                    )
                }

                items(report.probes) { probe ->
                    ProbeResultCard(probe)
                }
            }

            item { Spacer(modifier = Modifier.height(24.dp)) }
        }
    }
}

@Composable
private fun ValidationSummaryCard(
    report: ReadOnlyValidationReport,
    onCopyRedacted: () -> Unit
) {
    val verifiedCount = report.probes.count { it.status == ProbeStatus.VERIFIED }
    Card(
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.primaryContainer),
        modifier = Modifier.fillMaxWidth()
    ) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                text = "Authenticated Session Verified",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold
            )
            Text(
                text = "RSA-${report.authDetails.rsaModulusBits} • Cookie=${report.authDetails.hasJsessionCookie} • TokenID=${report.authDetails.hasTokenId}",
                style = MaterialTheme.typography.bodySmall
            )
            Text(
                text = "Read-only endpoints verified: $verifiedCount / ${report.probes.size}",
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.SemiBold
            )
            Button(onClick = onCopyRedacted, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Rounded.ContentCopy, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(modifier = Modifier.width(8.dp))
                Text("Copy Redacted Report")
            }
        }
    }
}

@Composable
private fun ProbeResultCard(probe: CapabilityProbeRecord) {
    val isOk = probe.status == ProbeStatus.VERIFIED
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(
                        imageVector = if (isOk) Icons.Rounded.CheckCircle else Icons.Rounded.Cancel,
                        contentDescription = null,
                        tint = if (isOk) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(probe.title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
                }
                AssistChip(
                    onClick = {},
                    label = { Text(if (isOk) "Verified" else "Unavailable") }
                )
            }
            Text(
                text = "${probe.oidQuery} — ${probe.note}",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            if (probe.summaryLines.isNotEmpty()) {
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = MaterialTheme.shapes.small,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = probe.summaryLines.joinToString("\n"),
                        modifier = Modifier.padding(8.dp),
                        style = MaterialTheme.typography.labelSmall,
                        fontFamily = FontFamily.Monospace
                    )
                }
            }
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
    modifier: Modifier = Modifier,
    viewModel: ProtocolInspectorViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    Scaffold(
        modifier = modifier,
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

    "app/src/main/java/com/vr300manager/app/MainActivity.kt": r'''
package com.vr300manager.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Build
import androidx.compose.material.icons.rounded.VerifiedUser
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import com.vr300manager.app.feature.inspector.ui.ProtocolInspectorScreen
import com.vr300manager.app.feature.validation.ui.AuthValidationScreen
import com.vr300manager.app.ui.theme.VR300ManagerTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            VR300ManagerTheme {
                var selectedTab by rememberSaveable { mutableIntStateOf(0) }

                Scaffold(
                    modifier = Modifier.fillMaxSize(),
                    bottomBar = {
                        NavigationBar {
                            NavigationBarItem(
                                selected = selectedTab == 0,
                                onClick = { selectedTab = 0 },
                                icon = { Icon(Icons.Rounded.VerifiedUser, contentDescription = null) },
                                label = { Text("Auth & Validate") }
                            )
                            NavigationBarItem(
                                selected = selectedTab == 1,
                                onClick = { selectedTab = 1 },
                                icon = { Icon(Icons.Rounded.Build, contentDescription = null) },
                                label = { Text("Inspector") }
                            )
                        }
                    }
                ) { innerPadding ->
                    when (selectedTab) {
                        0 -> AuthValidationScreen(modifier = Modifier.padding(innerPadding))
                        else -> ProtocolInspectorScreen(modifier = Modifier.padding(innerPadding))
                    }
                }
            }
        }
    }
}
'''[1:],
}


def main() -> int:
    root = Path(".")
    for rel_path, content in FILES.items():
        target = root / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        print(f"Updated: {rel_path} ({len(content.encode('utf-8'))} bytes)")

    required = [
        "app/src/main/java/com/vr300manager/app/core/router/crypto/Vr300V2CryptoEngine.kt",
        "app/src/main/java/com/vr300manager/app/core/router/session/Vr300V2SessionClient.kt",
        "app/src/main/java/com/vr300manager/app/feature/validation/data/ReadOnlyRouterValidator.kt",
        "app/src/main/java/com/vr300manager/app/MainActivity.kt",
    ]
    missing = [p for p in required if not (root / p).is_file()]
    if missing:
        print(f"ERROR: Missing expected files: {missing}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())33

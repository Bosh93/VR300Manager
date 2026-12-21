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
        versionCode = 5
        versionName = "1.0.0"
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

    "app/src/main/res/values/strings.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<resources>
    <string name="app_name">VR300 V2 Manager</string>
</resources>
'''[1:],

    "app/src/main/res/drawable/ic_launcher_background.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#005AC1"
        android:pathData="M0,0h108v108h-108z" />
</vector>
'''[1:],

    "app/src/main/res/drawable/ic_launcher_foreground.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path
        android:fillColor="#00000000"
        android:pathData="M33,46 C44.6,34.4 63.4,34.4 75,46"
        android:strokeWidth="4.5"
        android:strokeColor="#FFFFFF"
        android:strokeLineCap="round" />
    <path
        android:fillColor="#00000000"
        android:pathData="M41,53 C48.2,45.8 59.8,45.8 67,53"
        android:strokeWidth="4.5"
        android:strokeColor="#FFFFFF"
        android:strokeLineCap="round" />
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M54,59 m-3.2,0 a3.2,3.2 0 1,0 6.4,0 a3.2,3.2 0 1,0 -6.4,0" />
    <path
        android:fillColor="#FFFFFF"
        android:pathData="M32,67 H76 A3,3 0 0 1 79,70 V76 A3,3 0 0 1 76,79 H32 A3,3 0 0 1 29,76 V70 A3,3 0 0 1 32,67 Z" />
    <path
        android:fillColor="#005AC1"
        android:pathData="M37,73 m-2,0 a2,2 0 1,0 4,0 a2,2 0 1,0 -4,0" />
</vector>
'''[1:],

    "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
'''[1:],

    "app/src/main/res/mipmap-anydpi-v26/ic_launcher_round.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@drawable/ic_launcher_background" />
    <foreground android:drawable="@drawable/ic_launcher_foreground" />
</adaptive-icon>
'''[1:],

    "app/src/main/AndroidManifest.xml": r'''
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />
    <uses-permission android:name="android.permission.ACCESS_WIFI_STATE" />
    <uses-permission android:name="android.permission.CHANGE_WIFI_STATE" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.NEARBY_WIFI_DEVICES" />

    <application
        android:name=".VR300Application"
        android:allowBackup="false"
        android:icon="@mipmap/ic_launcher"
        android:label="@string/app_name"
        android:networkSecurityConfig="@xml/network_security_config"
        android:roundIcon="@mipmap/ic_launcher_round"
        android:supportsRtl="true"
        android:theme="@style/Theme.VR300Manager">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:label="@string/app_name"
            android:windowSoftInputMode="adjustResize">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>

</manifest>
'''[1:],

    "app/src/main/java/com/vr300manager/app/core/network/LocalRouterHttpClientFactory.kt": r'''
package com.vr300manager.app.core.network

import android.net.Network
import okhttp3.ConnectionPool
import okhttp3.CookieJar
import okhttp3.Dns
import okhttp3.OkHttpClient
import java.net.InetAddress
import java.util.concurrent.TimeUnit

object LocalRouterHttpClientFactory {

    private val sharedConnectionPool = ConnectionPool(4, 60, TimeUnit.SECONDS)

    fun create(
        wifiNetwork: Network?,
        cookieJar: CookieJar = CookieJar.NO_COOKIES
    ): OkHttpClient {
        val builder = OkHttpClient.Builder()
            .connectionPool(sharedConnectionPool)
            .connectTimeout(3, TimeUnit.SECONDS)
            .readTimeout(8, TimeUnit.SECONDS)
            .writeTimeout(4, TimeUnit.SECONDS)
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

    private var cachedKeySpec: SecretKeySpec? = null
    private var cachedIvSpec: IvParameterSpec? = null
    private var encryptCipher: Cipher? = null
    private var decryptCipher: Cipher? = null
    private var cachedNnHex: String = ""
    private var cachedEeHex: String = ""
    private var cachedN: BigInteger? = null
    private var cachedE: BigInteger? = null
    private var cachedModulusBytes: Int = 64

    fun initializeSessionCredentials(username: String, password: String) {
        aesKey = generateRandomAscii(AES_KEY_CHAR_LENGTH)
        aesIv = generateRandomAscii(AES_KEY_CHAR_LENGTH)
        credentialMd5Hex = md5Hex("$username$password")
        cachedKeySpec = SecretKeySpec(aesKey.toByteArray(StandardCharsets.UTF_8), "AES")
        cachedIvSpec = IvParameterSpec(aesIv.toByteArray(StandardCharsets.UTF_8))
        encryptCipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        decryptCipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
    }

    fun clearSessionSecrets() {
        aesKey = ""
        aesIv = ""
        credentialMd5Hex = ""
        cachedKeySpec = null
        cachedIvSpec = null
        encryptCipher = null
        decryptCipher = null
        cachedNnHex = ""
        cachedEeHex = ""
        cachedN = null
        cachedE = null
    }

    fun aesEncryptBase64(plaintext: String): String {
        val keySpec = cachedKeySpec ?: error("AES session key not initialized.")
        val ivSpec = cachedIvSpec ?: error("AES session IV not initialized.")
        val cipher = encryptCipher ?: Cipher.getInstance("AES/CBC/PKCS5Padding").also { encryptCipher = it }
        cipher.init(Cipher.ENCRYPT_MODE, keySpec, ivSpec)
        val encrypted = cipher.doFinal(plaintext.toByteArray(StandardCharsets.UTF_8))
        return Base64.encodeToString(encrypted, Base64.NO_WRAP)
    }

    fun aesDecryptBase64(base64Ciphertext: String): String {
        val keySpec = cachedKeySpec ?: error("AES session key not initialized.")
        val ivSpec = cachedIvSpec ?: error("AES session IV not initialized.")
        val cipher = decryptCipher ?: Cipher.getInstance("AES/CBC/PKCS5Padding").also { decryptCipher = it }
        cipher.init(Cipher.DECRYPT_MODE, keySpec, ivSpec)
        val cipherBytes = Base64.decode(base64Ciphertext.trim(), Base64.DEFAULT)
        val plainBytes = cipher.doFinal(cipherBytes)
        return String(plainBytes, StandardCharsets.UTF_8)
    }

    fun buildLoginSignature(nnHex: String, eeHex: String, seq: Long, encryptedDataLength: Int): String {
        val signaturePlain = "key=$aesKey&iv=$aesIv&h=$credentialMd5Hex&s=${seq + encryptedDataLength}"
        return rsaEncryptNoPaddingHex(signaturePlain, nnHex, eeHex)
    }

    fun buildRequestSignature(nnHex: String, eeHex: String, seq: Long, encryptedDataLength: Int): String {
        val signaturePlain = "h=$credentialMd5Hex&s=${seq + encryptedDataLength}"
        return rsaEncryptNoPaddingHex(signaturePlain, nnHex, eeHex)
    }

    fun rsaEncryptNoPaddingHex(plaintext: String, nnHex: String, eeHex: String): String {
        val cleanNn = nnHex.trim()
        val cleanEe = eeHex.trim()
        if (cleanNn != cachedNnHex || cleanEe != cachedEeHex || cachedN == null || cachedE == null) {
            cachedNnHex = cleanNn
            cachedEeHex = cleanEe
            cachedN = BigInteger(cleanNn, 16)
            cachedE = BigInteger(cleanEe, 16)
            cachedModulusBytes = (cleanNn.length / 2).coerceAtLeast(64)
        }
        val n = cachedN!!
        val e = cachedE!!
        val modulusBytes = cachedModulusBytes
        val expectedHexChunkLen = modulusBytes * 2

        val inputBytes = plaintext.toByteArray(StandardCharsets.UTF_8)
        val out = StringBuilder(expectedHexChunkLen * 2)

        var offset = 0
        while (offset < inputBytes.size || offset == 0) {
            val end = (offset + modulusBytes).coerceAtMost(inputBytes.size)
            val block = ByteArray(modulusBytes)
            val len = end - offset
            if (len > 0) System.arraycopy(inputBytes, offset, block, 0, len)
            val m = BigInteger(1, block)
            val c = m.modPow(e, n)
            val hex = c.toString(16).lowercase()
            if (hex.length < expectedHexChunkLen) out.append("0".repeat(expectedHexChunkLen - hex.length))
            out.append(hex)
            offset = end
            if (offset >= inputBytes.size) break
        }
        return out.toString()
    }

    private fun md5Hex(input: String): String {
        val digest = MessageDigest.getInstance("MD5").digest(input.toByteArray(StandardCharsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }
    }

    private fun generateRandomAscii(length: Int): String = buildString(length) {
        repeat(length) { append(KEY_ALPHABET[random.nextInt(KEY_ALPHABET.length)]) }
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
    val attributes: List<String> = emptyList(),
    val setValues: Map<String, String> = emptyMap()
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
                    cmd.attributes.forEach { append(it).append("\r\n") }
                } else {
                    val lines = if (cmd.setValues.isNotEmpty()) {
                        cmd.setValues.entries.map { "${it.key}=${it.value}" }
                    } else {
                        cmd.attributes
                    }
                    append("[")
                        .append(cmd.oid)
                        .append("#")
                        .append(cmd.stack)
                        .append("#")
                        .append(cmd.pStack)
                        .append("]")
                        .append(idx)
                        .append(",")
                        .append(lines.size)
                        .append("\r\n")
                    lines.forEach { append(it).append("\r\n") }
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
                currentProps[line.substring(0, eqIdx).trim()] = line.substring(eqIdx + 1).trim()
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
    override fun loadForRequest(url: HttpUrl): List<Cookie> = cookies.toList()

    @Synchronized
    fun hasCookie(name: String): Boolean = cookies.any { it.name.equals(name, ignoreCase = true) }

    @Synchronized
    fun clear() = cookies.clear()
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

    fun currentBaseUrl(): String = baseUrl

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

            val getParmReq = Request.Builder()
                .url("$baseUrl/cgi/getParm?_=${System.currentTimeMillis()}")
                .post("".toRequestBody(null))
                .header("Referer", "$baseUrl/")
                .build()

            val parmBody = try {
                client.newCall(getParmReq).execute().use { resp ->
                    if (!resp.isSuccessful) {
                        return@withContext RouterAuthResult.Failed(
                            "/cgi/getParm",
                            "Pre-auth parameter request failed (HTTP ${resp.code})",
                            resp.code
                        )
                    }
                    resp.body?.string().orEmpty()
                }
            } catch (e: Exception) {
                return@withContext RouterAuthResult.Failed("/cgi/getParm", "${e.javaClass.simpleName}: ${e.message}")
            }

            eeHex = EE_REGEX.find(parmBody)?.groupValues?.getOrNull(1).orEmpty()
            nnHex = NN_REGEX.find(parmBody)?.groupValues?.getOrNull(1).orEmpty()
            val parsedSeq = SEQ_REGEX.find(parmBody)?.groupValues?.getOrNull(1)?.toLongOrNull()

            if (eeHex.isBlank() || nnHex.isBlank() || parsedSeq == null) {
                return@withContext RouterAuthResult.Failed("/cgi/getParm", "Missing RSA parameters (ee, nn, seq).")
            }
            seq = parsedSeq

            crypto.initializeSessionCredentials(username, password)
            val encryptedCreds = crypto.aesEncryptBase64("$username\n$password")
            val signHex = crypto.buildLoginSignature(nnHex, eeHex, seq, encryptedCreds.length)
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
                return@withContext RouterAuthResult.Failed("/cgi/login", "${e.javaClass.simpleName}: ${e.message}")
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
                        "/cgi/login",
                        "Login rejected (HTTP $loginHttpCode, $.ret=${retCode ?: "unknown"}).",
                        loginHttpCode,
                        retCode
                    )
                }
            }

            val tokenReq = Request.Builder()
                .url("$baseUrl/?_=${System.currentTimeMillis()}")
                .get()
                .header("Referer", "$baseUrl/")
                .build()

            val rootHtml = try {
                client.newCall(tokenReq).execute().use { resp ->
                    if (!resp.isSuccessful) {
                        clearInternalState()
                        return@withContext RouterAuthResult.Failed("GET /", "HTTP ${resp.code}", resp.code)
                    }
                    resp.body?.string().orEmpty()
                }
            } catch (e: Exception) {
                clearInternalState()
                return@withContext RouterAuthResult.Failed("GET /", "${e.javaClass.simpleName}: ${e.message}")
            }

            val extractedToken = TOKEN_REGEX.find(rootHtml)?.groupValues?.getOrNull(1).orEmpty()
            if (extractedToken.isBlank()) {
                clearInternalState()
                return@withContext RouterAuthResult.Failed("GET /", "CSRF TokenID not found in HTML.")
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
                val client = httpClient ?: error("Not connected.")
                check(isAuthenticated && tokenId.isNotBlank()) { "Session not authenticated." }

                val plaintext = MibCodec.encodeBatch(commands)
                val encryptedData = crypto.aesEncryptBase64(plaintext)
                val signHex = crypto.buildRequestSignature(nnHex, eeHex, seq, encryptedData.length)
                val bodyString = "sign=$signHex\r\ndata=$encryptedData\r\n"

                val request = Request.Builder()
                    .url("$baseUrl/cgi_gdpr?_=${System.currentTimeMillis()}")
                    .post(bodyString.toRequestBody(TEXT_PLAIN))
                    .header("Referer", "$baseUrl/")
                    .header("TokenID", tokenId)
                    .build()

                val rawResponse = client.newCall(request).execute().use { resp ->
                    if (!resp.isSuccessful) error("Router HTTP ${resp.code} on /cgi_gdpr")
                    resp.body?.string().orEmpty()
                }
                val decrypted = crypto.aesDecryptBase64(rawResponse)
                MibCodec.parseResponse(decrypted)
            }
        }
    }

    suspend fun fetchAuthenticatedBytes(path: String): Result<ByteArray> = mutex.withLock {
        withContext(Dispatchers.IO) {
            runCatching {
                val client = httpClient ?: error("Not connected.")
                check(isAuthenticated && tokenId.isNotBlank()) { "Session not authenticated." }
                val cleanPath = if (path.startsWith("/")) path else "/$path"
                val req = Request.Builder()
                    .url("$baseUrl$cleanPath")
                    .get()
                    .header("Referer", "$baseUrl/")
                    .header("TokenID", tokenId)
                    .build()
                client.newCall(req).execute().use { resp ->
                    if (!resp.isSuccessful) error("HTTP ${resp.code} fetching $cleanPath")
                    resp.body?.bytes() ?: ByteArray(0)
                }
            }
        }
    }

    suspend fun logout(): Result<Unit> = mutex.withLock {
        withContext(Dispatchers.IO) {
            val res = runCatching {
                val client = httpClient
                if (client != null && isAuthenticated && tokenId.isNotBlank()) {
                    val plaintext = MibCodec.encodeBatch(
                        listOf(ActCommand(ActType.CGI, oid = "cgi", attributes = listOf("/cgi/logout")))
                    )
                    val encryptedData = crypto.aesEncryptBase64(plaintext)
                    val signHex = crypto.buildRequestSignature(nnHex, eeHex, seq, encryptedData.length)
                    val req = Request.Builder()
                        .url("$baseUrl/cgi_gdpr?_=${System.currentTimeMillis()}")
                        .post("sign=$signHex\r\ndata=$encryptedData\r\n".toRequestBody(TEXT_PLAIN))
                        .header("Referer", "$baseUrl/")
                        .header("TokenID", tokenId)
                        .build()
                    client.newCall(req).execute().close()
                }
            }
            clearInternalState()
            res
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

    "app/src/main/java/com/vr300manager/app/core/router/history/ChangeHistoryStore.kt": r'''
package com.vr300manager.app.core.router.history

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

data class ConfigChangeRecord(
    val timestampUtc: String,
    val category: String,
    val summary: String,
    val beforeSnapshot: String,
    val afterSnapshot: String,
    val verifiedByReadBack: Boolean
)

data class LocalBackupRecord(
    val timestampUtc: String,
    val fileName: String,
    val sha256: String,
    val sizeBytes: Int,
    val routerModel: String,
    val hardwareVersion: String,
    val firmwareVersion: String
)

class ChangeHistoryStore(context: Context) {

    private val prefs = context.getSharedPreferences("vr300_change_journal", Context.MODE_PRIVATE)

    fun recordChange(record: ConfigChangeRecord) {
        val arr = readJsonArray("changes")
        val obj = JSONObject()
            .put("ts", record.timestampUtc)
            .put("cat", record.category)
            .put("sum", record.summary)
            .put("before", record.beforeSnapshot)
            .put("after", record.afterSnapshot)
            .put("verified", record.verifiedByReadBack)
        val updated = JSONArray().put(obj)
        for (i in 0 until minOf(arr.length(), 49)) {
            updated.put(arr.getJSONObject(i))
        }
        prefs.edit().putString("changes", updated.toString()).apply()
    }

    fun getChanges(): List<ConfigChangeRecord> {
        val arr = readJsonArray("changes")
        return buildList {
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                add(
                    ConfigChangeRecord(
                        timestampUtc = o.optString("ts"),
                        category = o.optString("cat"),
                        summary = o.optString("sum"),
                        beforeSnapshot = o.optString("before"),
                        afterSnapshot = o.optString("after"),
                        verifiedByReadBack = o.optBoolean("verified", false)
                    )
                )
            }
        }
    }

    fun recordBackup(backup: LocalBackupRecord) {
        val arr = readJsonArray("backups")
        val obj = JSONObject()
            .put("ts", backup.timestampUtc)
            .put("name", backup.fileName)
            .put("sha", backup.sha256)
            .put("size", backup.sizeBytes)
            .put("model", backup.routerModel)
            .put("hw", backup.hardwareVersion)
            .put("fw", backup.firmwareVersion)
        val updated = JSONArray().put(obj)
        for (i in 0 until minOf(arr.length(), 19)) {
            updated.put(arr.getJSONObject(i))
        }
        prefs.edit().putString("backups", updated.toString()).apply()
    }

    fun getBackups(): List<LocalBackupRecord> {
        val arr = readJsonArray("backups")
        return buildList {
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                add(
                    LocalBackupRecord(
                        timestampUtc = o.optString("ts"),
                        fileName = o.optString("name"),
                        sha256 = o.optString("sha"),
                        sizeBytes = o.optInt("size"),
                        routerModel = o.optString("model"),
                        hardwareVersion = o.optString("hw"),
                        firmwareVersion = o.optString("fw")
                    )
                )
            }
        }
    }

    fun nowUtc(): String = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

    private fun readJsonArray(key: String): JSONArray {
        val raw = prefs.getString(key, null) ?: return JSONArray()
        return runCatching { JSONArray(raw) }.getOrElse { JSONArray() }
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/core/router/history/CapabilityCacheStore.kt": r'''
package com.vr300manager.app.core.router.history

import android.content.Context
import org.json.JSONObject

data class CachedCapabilities(
    val firmwareKey: String,
    val dslStatsSupported: Boolean,
    val lanIpSupported: Boolean,
    val lanDhcpSupported: Boolean,
    val wlanSupported: Boolean,
    val guestWlanSupported: Boolean,
    val connTypeSupported: Boolean
)

class CapabilityCacheStore(context: Context) {

    private val prefs = context.getSharedPreferences("vr300_capability_cache", Context.MODE_PRIVATE)

    fun load(firmwareKey: String): CachedCapabilities? {
        val raw = prefs.getString("caps", null) ?: return null
        return runCatching {
            val o = JSONObject(raw)
            if (o.optString("fw") != firmwareKey) return null
            CachedCapabilities(
                firmwareKey = firmwareKey,
                dslStatsSupported = o.optBoolean("dslStats", false),
                lanIpSupported = o.optBoolean("lanIp", false),
                lanDhcpSupported = o.optBoolean("lanDhcp", false),
                wlanSupported = o.optBoolean("wlan", false),
                guestWlanSupported = o.optBoolean("guest", false),
                connTypeSupported = o.optBoolean("connType", false)
            )
        }.getOrNull()
    }

    fun save(caps: CachedCapabilities) {
        val o = JSONObject()
            .put("fw", caps.firmwareKey)
            .put("dslStats", caps.dslStatsSupported)
            .put("lanIp", caps.lanIpSupported)
            .put("lanDhcp", caps.lanDhcpSupported)
            .put("wlan", caps.wlanSupported)
            .put("guest", caps.guestWlanSupported)
            .put("connType", caps.connTypeSupported)
        prefs.edit().putString("caps", o.toString()).apply()
    }

    fun clear() {
        prefs.edit().clear().apply()
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/VR300Application.kt": r'''
package com.vr300manager.app

import android.app.Application
import com.vr300manager.app.core.network.WifiNetworkGatewayLocator
import com.vr300manager.app.core.router.history.CapabilityCacheStore
import com.vr300manager.app.core.router.history.ChangeHistoryStore
import com.vr300manager.app.core.router.session.RouterSessionRepository
import com.vr300manager.app.core.router.session.Vr300V2SessionClient
import com.vr300manager.app.feature.dashboard.data.DashboardRepository

class AppContainer(application: Application) {
    val gatewayLocator = WifiNetworkGatewayLocator(application.applicationContext)
    val sessionClient = Vr300V2SessionClient()
    val sessionRepository = RouterSessionRepository(sessionClient, gatewayLocator)
    val historyStore = ChangeHistoryStore(application.applicationContext)
    val capabilityCache = CapabilityCacheStore(application.applicationContext)
    val dashboardRepository = DashboardRepository(sessionClient, capabilityCache)
}

class VR300Application : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/model/DashboardModels.kt": r'''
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
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/data/DashboardRepository.kt": r'''
package com.vr300manager.app.feature.dashboard.data

import com.vr300manager.app.core.router.history.CachedCapabilities
import com.vr300manager.app.core.router.history.CapabilityCacheStore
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

class DashboardRepository(
    private val client: Vr300V2SessionClient,
    private val capabilityCache: CapabilityCacheStore
) {
    private var memoryCaps: CachedCapabilities? = null

    fun resetCapabilityCache() {
        memoryCaps = null
    }

    suspend fun fetchDashboardProgressive(
        onCoreReady: (DashboardSnapshot) -> Unit
    ): DashboardSnapshot {
        val startMs = System.currentTimeMillis()
        val cached = memoryCaps
        if (cached != null) return fetchSingleFastBatch(cached, startMs)

        val coreCommands = listOf(
            ActCommand(ActType.GET, "IGD_DEV_INFO", attributes = listOf("modelName", "hardwareVersion", "softwareVersion", "upTime")),
            ActCommand(ActType.GET, "SYS_MODE", attributes = listOf("mode")),
            ActCommand(ActType.GL, "WAN_PPP_CONN", attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")),
            ActCommand(ActType.GL, "WAN_IP_CONN", attributes = listOf("name", "enable", "connectionStatus", "externalIPAddress", "defaultGateway", "DNSServers")),
            ActCommand(ActType.GL, "WAN_DSL_INTF_CFG", attributes = listOf("status", "modulationType", "downstreamCurrRate", "upstreamCurrRate", "downstreamMaxRate", "upstreamMaxRate", "downstreamNoiseMargin", "upstreamNoiseMargin", "downstreamAttenuation", "upstreamAttenuation")),
            ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "active"))
        )

        val coreRes = client.executeAct(coreCommands)
        val coreBatch = coreRes.getOrNull()
        val nowUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

        if (coreBatch == null || coreBatch.errorCode != 0) {
            val errMsg = coreRes.exceptionOrNull()?.message ?: "Batch returned [error]${coreBatch?.errorCode}"
            val unavail = FeatureState.Unavailable(errMsg, LimitationSource.NETWORK)
            return DashboardSnapshot(nowUtc, System.currentTimeMillis() - startMs, unavail, unavail, unavail, unavail, unavail, unavail)
        }

        val byBlock = coreBatch.instances.groupBy { it.blockIndex }
        val identity = buildIdentity(byBlock[0].orEmpty(), byBlock[1].orEmpty())
        val opMode = (identity as? FeatureState.Available)?.data?.operationMode ?: "Unknown"
        val fwKey = (identity as? FeatureState.Available)?.data?.firmwareVersion ?: "vr300v2"

        val loadingState = FeatureState.Unavailable("Loading extended modules...", LimitationSource.NETWORK)
        val coreSnapshot = DashboardSnapshot(
            refreshedAtUtc = nowUtc,
            loadDurationMs = System.currentTimeMillis() - startMs,
            identity = identity,
            wan = buildWan(byBlock[2].orEmpty(), byBlock[3].orEmpty()),
            dsl = buildDsl(opMode, byBlock[4].orEmpty(), emptyList()),
            lan = loadingState,
            wireless = loadingState,
            clients = buildClients(byBlock[5].orEmpty(), connTypeSupported = false)
        )

        val diskCaps = capabilityCache.load(fwKey)
        if (diskCaps != null) {
            memoryCaps = diskCaps
            onCoreReady(coreSnapshot)
            return fetchSingleFastBatch(diskCaps, startMs)
        }

        onCoreReady(coreSnapshot)
        val resolved = resolveOptionalCapabilities(fwKey)
        memoryCaps = resolved
        capabilityCache.save(resolved)
        return fetchSingleFastBatch(resolved, startMs)
    }

    private suspend fun fetchSingleFastBatch(caps: CachedCapabilities, startMs: Long): DashboardSnapshot {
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

        val hostAttrs = if (caps.connTypeSupported) listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")
        else listOf("hostName", "IPAddress", "MACAddress", "active")
        addCmd("HOSTS", ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = hostAttrs))

        if (caps.dslStatsSupported) addCmd("DSL_STATS", ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors")))
        if (caps.lanIpSupported) addCmd("LAN_IP", ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")))
        if (caps.lanDhcpSupported) addCmd("DHCP", ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable")))
        if (caps.wlanSupported) addCmd("WLAN", ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel")))
        if (caps.guestWlanSupported) addCmd("GUEST", ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name")))

        val batchResult = client.executeAct(commands)
        val batch = batchResult.getOrNull()
        val nowUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

        if (batch == null || batch.errorCode != 0) {
            val errMsg = batchResult.exceptionOrNull()?.message ?: "Batch returned [error]${batch?.errorCode}"
            val unavail = FeatureState.Unavailable(errMsg, LimitationSource.NETWORK)
            return DashboardSnapshot(nowUtc, System.currentTimeMillis() - startMs, unavail, unavail, unavail, unavail, unavail, unavail)
        }

        val byBlock = batch.instances.groupBy { it.blockIndex }
        val identity = buildIdentity(keyMap["DEV"]?.let { byBlock[it] }.orEmpty(), keyMap["MODE"]?.let { byBlock[it] }.orEmpty())
        val opMode = (identity as? FeatureState.Available)?.data?.operationMode ?: "Unknown"

        return DashboardSnapshot(
            refreshedAtUtc = nowUtc,
            loadDurationMs = System.currentTimeMillis() - startMs,
            identity = identity,
            wan = buildWan(keyMap["PPP"]?.let { byBlock[it] }.orEmpty(), keyMap["IP"]?.let { byBlock[it] }.orEmpty()),
            dsl = buildDsl(opMode, keyMap["DSL"]?.let { byBlock[it] }.orEmpty(), keyMap["DSL_STATS"]?.let { byBlock[it] }.orEmpty()),
            lan = buildLan(caps, keyMap["LAN_IP"]?.let { byBlock[it] }.orEmpty(), keyMap["DHCP"]?.let { byBlock[it] }.orEmpty()),
            wireless = buildWireless(caps, keyMap["WLAN"]?.let { byBlock[it] }.orEmpty(), keyMap["GUEST"]?.let { byBlock[it] }.orEmpty()),
            clients = buildClients(keyMap["HOSTS"]?.let { byBlock[it] }.orEmpty(), caps.connTypeSupported)
        )
    }

    private suspend fun resolveOptionalCapabilities(fwKey: String): CachedCapabilities {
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
            return CachedCapabilities(fwKey, true, true, true, true, true, true)
        }

        return CachedCapabilities(
            firmwareKey = fwKey,
            dslStatsSupported = probeSingle(ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors"))),
            lanIpSupported = probeSingle(ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress"))),
            lanDhcpSupported = probeSingle(ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable"))),
            wlanSupported = probeSingle(ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel"))),
            guestWlanSupported = probeSingle(ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name"))),
            connTypeSupported = probeSingle(ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")))
        )
    }

    private suspend fun probeSingle(cmd: ActCommand): Boolean {
        val res = client.executeAct(listOf(cmd)).getOrNull()
        return res != null && res.errorCode == 0
    }

    private fun buildIdentity(devList: List<MibObjectInstance>, modeList: List<MibObjectInstance>): FeatureState<DeviceIdentity> {
        val p = devList.firstOrNull()?.properties ?: return FeatureState.Unavailable("IGD_DEV_INFO empty.", LimitationSource.FIRMWARE)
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

    private fun buildWan(pppList: List<MibObjectInstance>, ipList: List<MibObjectInstance>): FeatureState<WanSummary> {
        val activePpp = pppList.firstOrNull { it.properties["connectionStatus"].equals("Connected", true) } ?: pppList.firstOrNull()
        val activeIp = ipList.firstOrNull { it.properties["connectionStatus"].equals("Connected", true) } ?: ipList.firstOrNull()
        val chosen = when {
            activePpp != null && activePpp.properties["connectionStatus"].equals("Connected", true) -> "PPPoE" to activePpp.properties
            activeIp != null && activeIp.properties["connectionStatus"].equals("Connected", true) -> "IPoE/DHCP" to activeIp.properties
            activePpp != null -> "PPPoE" to activePpp.properties
            activeIp != null -> "IPoE/DHCP" to activeIp.properties
            else -> null
        } ?: return FeatureState.Unavailable("No configured WAN connections.", LimitationSource.FIRMWARE)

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

    private fun buildDsl(opMode: String, dslList: List<MibObjectInstance>, statsList: List<MibObjectInstance>): FeatureState<DslSummary> {
        if (!opMode.equals("DSL", ignoreCase = true) && !opMode.equals("Unknown", ignoreCase = true)) {
            return FeatureState.Unavailable("Router is in $opMode mode.", LimitationSource.MODE)
        }
        val active = dslList.firstOrNull {
            val st = it.properties["status"].orEmpty()
            st.isNotBlank() && !st.equals("Disabled", ignoreCase = true)
        } ?: dslList.firstOrNull() ?: return FeatureState.Unavailable("No DSL slots.", LimitationSource.HARDWARE)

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

    private fun buildLan(caps: CachedCapabilities, lanIpList: List<MibObjectInstance>, dhcpList: List<MibObjectInstance>): FeatureState<LanSummary> {
        if (!caps.lanIpSupported) return FeatureState.Unavailable("LAN_IP_INTF unavailable on this firmware.", LimitationSource.FIRMWARE)
        val p = lanIpList.firstOrNull()?.properties ?: return FeatureState.Unavailable("No LAN_IP_INTF instances.", LimitationSource.FIRMWARE)
        val dhcp = dhcpList.firstOrNull()?.properties?.get("DHCPServerEnable")?.let { it == "1" }
        return FeatureState.Available(LanSummary(p["IPInterfaceIPAddress"] ?: "Unknown", p["IPInterfaceSubnetMask"] ?: "Unknown", p["X_TP_MACAddress"], dhcp))
    }

    private fun buildWireless(caps: CachedCapabilities, wlanList: List<MibObjectInstance>, guestList: List<MibObjectInstance>): FeatureState<WirelessSummary> {
        if (!caps.wlanSupported) return FeatureState.Unavailable("LAN_WLAN unavailable on this firmware.", LimitationSource.FIRMWARE)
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

    private fun buildClients(hostsList: List<MibObjectInstance>, connTypeSupported: Boolean): FeatureState<ClientsSummary> {
        val activeItems = hostsList.filter { it.properties["active"] == "1" }
        val wired = if (connTypeSupported) {
            activeItems.count {
                val t = it.properties["X_TP_ConnType"].orEmpty()
                t.contains("Eth", ignoreCase = true) || t == "0"
            }
        } else null
        val wireless = if (wired != null) (activeItems.size - wired).coerceAtLeast(0) else null
        return FeatureState.Available(ClientsSummary(hostsList.size, activeItems.size, wired, wireless))
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/data/TroubleshootingEngine.kt": r'''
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
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/ui/DashboardViewModel.kt": r'''
package com.vr300manager.app.feature.dashboard.ui

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.vr300manager.app.VR300Application
import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.router.session.RouterAuthResult
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.feature.dashboard.data.DiagnosticFinding
import com.vr300manager.app.feature.dashboard.data.TroubleshootingEngine
import com.vr300manager.app.feature.dashboard.model.DashboardSnapshot
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class DashboardUiState(
    val gatewayContext: WifiGatewayContext,
    val hostInput: String,
    val usernameInput: String = "admin",
    val passwordInput: String = "",
    val sessionStatus: RouterSessionStatus = RouterSessionStatus.Disconnected,
    val isRefreshing: Boolean = false,
    val snapshot: DashboardSnapshot? = null,
    val findings: List<DiagnosticFinding> = emptyList()
)

class DashboardViewModel(application: Application) : AndroidViewModel(application) {

    private val container = (application as VR300Application).container
    private val sessionRepo = container.sessionRepository
    private val dashboardRepo = container.dashboardRepository
    private val troubleshooter = TroubleshootingEngine()

    private val _uiState: MutableStateFlow<DashboardUiState>

    init {
        val gw = sessionRepo.currentGateway()
        _uiState = MutableStateFlow(
            DashboardUiState(
                gatewayContext = gw,
                hostInput = gw.gatewayIp ?: "192.168.1.1"
            )
        )

        viewModelScope.launch {
            sessionRepo.sessionStatus.collect { status ->
                _uiState.update { it.copy(sessionStatus = status) }
            }
        }
    }

    val uiState: StateFlow<DashboardUiState> = _uiState.asStateFlow()

    fun refreshGateway() {
        val gw = sessionRepo.currentGateway()
        _uiState.update { it.copy(gatewayContext = gw, hostInput = gw.gatewayIp ?: it.hostInput) }
    }

    fun updateHost(value: String) = _uiState.update { it.copy(hostInput = value) }
    fun updateUsername(value: String) = _uiState.update { it.copy(usernameInput = value) }
    fun updatePassword(value: String) = _uiState.update { it.copy(passwordInput = value) }

    fun connectAndLoad() {
        val state = _uiState.value
        if (state.passwordInput.isEmpty()) return
        val pwd = state.passwordInput

        viewModelScope.launch {
            val auth = sessionRepo.connect(state.hostInput, state.usernameInput, pwd)
            if (auth is RouterAuthResult.Authenticated) {
                _uiState.update { it.copy(passwordInput = "") }
                refreshDashboard()
            }
        }
    }

    fun refreshDashboard() {
        if (sessionRepo.sessionStatus.value !is RouterSessionStatus.Connected) return
        viewModelScope.launch {
            _uiState.update { it.copy(isRefreshing = true) }
            val fullSnap = dashboardRepo.fetchDashboardProgressive { coreSnap ->
                val coreFindings = troubleshooter.analyze(coreSnap)
                _uiState.update { it.copy(snapshot = coreSnap, findings = coreFindings) }
            }
            val findings = troubleshooter.analyze(fullSnap)
            _uiState.update { it.copy(isRefreshing = false, snapshot = fullSnap, findings = findings) }
        }
    }

    fun logout() {
        viewModelScope.launch {
            sessionRepo.disconnect()
            dashboardRepo.resetCapabilityCache()
            troubleshooter.reset()
            _uiState.update { it.copy(snapshot = null, findings = emptyList(), isRefreshing = false) }
        }
    }
}
'''[1:],

    "app/src/main/java/com/vr300manager/app/feature/dashboard/ui/DashboardScreen.kt": r'''
package com.vr300manager.app.feature.dashboard.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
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
import androidx.compose.material.icons.rounded.CloudDone
import androidx.compose.material.icons.rounded.CloudOff
import androidx.compose.material.icons.rounded.Devices
import androidx.compose.material.icons.rounded.Info
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.PowerSettingsNew
import androidx.compose.material.icons.rounded.Refresh
import androidx.compose.material.icons.rounded.Router
import androidx.compose.material.icons.rounded.Speed
import androidx.compose.material.icons.rounded.Visibility
import androidx.compose.material.icons.rounded.VisibilityOff
import androidx.compose.material.icons.rounded.Warning
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.vr300manager.app.core.router.model.FeatureState
import com.vr300manager.app.core.router.session.RouterSessionStatus
import com.vr300manager.app.feature.dashboard.data.DiagnosticFinding
import com.vr300manager.app.feature.dashboard.data.DiagnosticSeverity
import com.vr300manager.app.feature.dashboard.model.ClientsSummary
import com.vr300manager.app.feature.dashboard.model.DeviceIdentity
import com.vr300manager.app.feature.dashboard.model.DslSummary
import com.vr300manager.app.feature.dashboard.model.LanSummary
import com.vr300manager.app.feature.dashboard.model.WanSummary
import com.vr300manager.app.feature.dashboard.model.WirelessSummary
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    modifier: Modifier = Modifier,
    viewModel: DashboardViewModel = viewModel()
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val isConnected = uiState.sessionStatus is RouterSessionStatus.Connected

    Scaffold(
        modifier = modifier,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        topBar = {
            TopAppBar(
                windowInsets = WindowInsets(0, 0, 0, 0),
                title = {
                    Column {
                        Text("VR300 V2 Manager", style = MaterialTheme.typography.titleLarge)
                        val subtitle = when {
                            !isConnected -> "Not Connected"
                            uiState.snapshot != null -> "Connected • Synced in ${uiState.snapshot!!.loadDurationMs} ms"
                            else -> "Connected • Syncing..."
                        }
                        Text(
                            subtitle,
                            style = MaterialTheme.typography.labelMedium,
                            color = if (isConnected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                },
                actions = {
                    if (isConnected) {
                        IconButton(onClick = viewModel::refreshDashboard, enabled = !uiState.isRefreshing) {
                            Icon(Icons.Rounded.Refresh, contentDescription = "Refresh")
                        }
                        IconButton(onClick = viewModel::logout) {
                            Icon(Icons.Rounded.PowerSettingsNew, contentDescription = "Logout")
                        }
                    } else {
                        IconButton(onClick = viewModel::refreshGateway) {
                            Icon(Icons.Rounded.Refresh, contentDescription = "Refresh Wi-Fi")
                        }
                    }
                }
            )
        }
    ) { innerPadding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            if (!isConnected) {
                item(key = "login") {
                    Spacer(modifier = Modifier.height(4.dp))
                    LoginCard(uiState = uiState, viewModel = viewModel)
                }
            } else {
                if (uiState.isRefreshing) {
                    item(key = "progress") { LinearProgressIndicator(modifier = Modifier.fillMaxWidth()) }
                }
                val snap = uiState.snapshot
                if (snap != null) {
                    item(key = "diag_hdr") { TroubleshootingSectionHeader(uiState.findings) }
                    items(uiState.findings, key = { it.id }) { finding -> DiagnosticFindingCard(finding) }
                    item(key = "identity") { IdentityCard(snap.identity) }
                    item(key = "wan") { WanCard(snap.wan) }
                    item(key = "dsl") { DslCard(snap.dsl) }
                    item(key = "wifi") { WirelessCard(snap.wireless) }
                    item(key = "lan") { LanAndClientsCard(snap.lan, snap.clients) }
                    item(key = "thermal") { ThermalNoteCard() }
                }
            }
            item(key = "bottom_pad") { Spacer(modifier = Modifier.height(16.dp)) }
        }
    }
}

@Composable
private fun TroubleshootingSectionHeader(findings: List<DiagnosticFinding>) {
    Card(
        colors = CardDefaults.cardColors(
            containerColor = if (findings.isEmpty()) MaterialTheme.colorScheme.secondaryContainer else MaterialTheme.colorScheme.tertiaryContainer
        ),
        modifier = Modifier.fillMaxWidth()
    ) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(if (findings.isEmpty()) Icons.Rounded.CheckCircle else Icons.Rounded.Warning, contentDescription = null)
            Spacer(modifier = Modifier.width(10.dp))
            Text(
                text = if (findings.isEmpty()) "Diagnostics: No WAN/DSL anomalies detected."
                else "Diagnostics: ${findings.size} finding(s) detected",
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium
            )
        }
    }
}

@Composable
private fun DiagnosticFindingCard(f: DiagnosticFinding) {
    val container = when (f.severity) {
        DiagnosticSeverity.CRITICAL -> MaterialTheme.colorScheme.errorContainer
        DiagnosticSeverity.WARNING -> MaterialTheme.colorScheme.tertiaryContainer
        DiagnosticSeverity.INFO -> MaterialTheme.colorScheme.surfaceVariant
    }
    Card(colors = CardDefaults.cardColors(containerColor = container), modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Text(f.title, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.Bold)
            Text(f.description, style = MaterialTheme.typography.bodySmall)
            Text("Supporting stats:", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
            f.supportingStats.forEach { Text("• $it", style = MaterialTheme.typography.labelSmall) }
            Text("Possible causes (not confirmed):", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
            f.possibleCauses.forEach { Text("• $it", style = MaterialTheme.typography.labelSmall) }
            Text("Recommended actions:", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
            f.recommendedActions.forEach { Text("• $it", style = MaterialTheme.typography.labelSmall) }
            Text("Expected improvement: ${f.expectedImprovement}", style = MaterialTheme.typography.labelSmall)
            Text("How to verify: ${f.verificationMethod}", style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun ThermalNoteCard() {
    Card(modifier = Modifier.fillMaxWidth()) {
        Row(modifier = Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Rounded.Info, contentDescription = null, modifier = Modifier.size(18.dp))
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                "Thermal Diagnostics: Unavailable (FIRMWARE) — Archer VR300 V2 stock firmware exposes no temperature sensors.",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

@Composable
private fun LoginCard(uiState: DashboardUiState, viewModel: DashboardViewModel) {
    var showPwd by remember { mutableStateOf(false) }
    val isConnecting = uiState.sessionStatus is RouterSessionStatus.Connecting
    val errorMsg = (uiState.sessionStatus as? RouterSessionStatus.Error)?.message

    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Rounded.Router, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                Spacer(modifier = Modifier.width(8.dp))
                Text("Connect to Archer VR300 V2", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            }
            Text(uiState.gatewayContext.statusMessage, style = MaterialTheme.typography.bodySmall)
            OutlinedTextField(value = uiState.hostInput, onValueChange = viewModel::updateHost, label = { Text("Router Gateway IP") }, singleLine = true, enabled = !isConnecting, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(value = uiState.usernameInput, onValueChange = viewModel::updateUsername, label = { Text("Username") }, singleLine = true, enabled = !isConnecting, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(
                value = uiState.passwordInput,
                onValueChange = viewModel::updatePassword,
                label = { Text("Router Admin Password") },
                leadingIcon = { Icon(Icons.Rounded.Lock, contentDescription = null) },
                trailingIcon = {
                    IconButton(onClick = { showPwd = !showPwd }) {
                        Icon(if (showPwd) Icons.Rounded.VisibilityOff else Icons.Rounded.Visibility, contentDescription = "Toggle password")
                    }
                },
                visualTransformation = if (showPwd) VisualTransformation.None else PasswordVisualTransformation(),
                singleLine = true,
                enabled = !isConnecting,
                modifier = Modifier.fillMaxWidth()
            )
            if (errorMsg != null) {
                Card(colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.errorContainer)) {
                    Row(modifier = Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Rounded.Warning, contentDescription = null)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(errorMsg, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onErrorContainer)
                    }
                }
            }
            Button(
                onClick = viewModel::connectAndLoad,
                enabled = !isConnecting && uiState.passwordInput.isNotEmpty(),
                modifier = Modifier.fillMaxWidth()
            ) {
                if (isConnecting) {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("Connecting...")
                } else {
                    Text("Login & Open Dashboard")
                }
            }
        }
    }
}

@Composable
private fun IdentityCard(state: FeatureState<DeviceIdentity>) {
    DashboardSectionCard("Router Status", Icons.Rounded.Router) {
        when (state) {
            is FeatureState.Available -> {
                val d = state.data
                MetricRow("Model", d.modelName)
                MetricRow("Hardware", d.hardwareVersion)
                MetricRow("Firmware", d.firmwareVersion)
                MetricRow("Mode", d.operationMode)
                MetricRow("Uptime", formatUptime(d.uptimeSeconds))
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun WanCard(state: FeatureState<WanSummary>) {
    val connected = (state as? FeatureState.Available)?.data?.status.equals("Connected", true)
    DashboardSectionCard("Internet / WAN", if (connected) Icons.Rounded.CloudDone else Icons.Rounded.CloudOff, (state as? FeatureState.Available)?.data?.status) {
        when (state) {
            is FeatureState.Available -> {
                val w = state.data
                MetricRow("Interface", "${w.activeName} (${w.connectionType})")
                MetricRow("Public IPv4", w.externalIp)
                MetricRow("Gateway", w.gateway)
                MetricRow("DNS Servers", w.dnsServers.joinToString(", ").ifBlank { "None" })
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun DslCard(state: FeatureState<DslSummary>) {
    DashboardSectionCard("DSL Line Statistics", Icons.Rounded.Speed, (state as? FeatureState.Available)?.data?.modulation) {
        when (state) {
            is FeatureState.Available -> {
                val d = state.data
                MetricRow("Line Status", d.status)
                MetricRow("Current Sync", "${formatKbps(d.downstreamKbps)} ↓  /  ${formatKbps(d.upstreamKbps)} ↑")
                if (d.downstreamMaxKbps != null || d.upstreamMaxKbps != null) {
                    MetricRow("Max Attainable", "${formatKbps(d.downstreamMaxKbps)} ↓  /  ${formatKbps(d.upstreamMaxKbps)} ↑")
                }
                MetricRow("SNR Margin", "${formatTenthsDb(d.snrDownTenthsDb)} ↓  /  ${formatTenthsDb(d.snrUpTenthsDb)} ↑")
                MetricRow("Attenuation", "${formatTenthsDb(d.attenDownTenthsDb)} ↓  /  ${formatTenthsDb(d.attenUpTenthsDb)} ↑")
                if (d.crcErrors != null || d.fecErrors != null) {
                    MetricRow("CRC / FEC", "${d.crcErrors ?: "—"} / ${d.fecErrors ?: "—"}")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun WirelessCard(state: FeatureState<WirelessSummary>) {
    DashboardSectionCard("Wireless Networks", Icons.Rounded.Wifi) {
        when (state) {
            is FeatureState.Available -> {
                val w = state.data
                w.radios.forEachIndexed { idx, r ->
                    if (idx > 0) HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                    MetricRow("${r.bandLabel} (${if (r.enabled) "ON" else "OFF"})", "${r.ssid} • Ch ${r.channel}")
                }
                if (w.guest24Enabled != null || w.guest5Enabled != null) {
                    HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                    MetricRow("Guest Wi-Fi", "2.4G: ${if (w.guest24Enabled == true) "ON" else "OFF"} • 5G: ${if (w.guest5Enabled == true) "ON" else "OFF"}")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(state)
        }
    }
}

@Composable
private fun LanAndClientsCard(lanState: FeatureState<LanSummary>, clientsState: FeatureState<ClientsSummary>) {
    DashboardSectionCard("LAN & Connected Devices", Icons.Rounded.Devices) {
        when (lanState) {
            is FeatureState.Available -> {
                val l = lanState.data
                MetricRow("LAN IP / Mask", "${l.gatewayIp} / ${l.subnetMask}")
                l.dhcpEnabled?.let { MetricRow("DHCP Server", if (it) "Enabled" else "Disabled") }
            }
            is FeatureState.Unavailable -> UnavailableNote(lanState)
        }
        HorizontalDivider(modifier = Modifier.padding(vertical = 6.dp))
        when (clientsState) {
            is FeatureState.Available -> {
                val c = clientsState.data
                MetricRow("Active / Known", "${c.activeCount} active / ${c.totalKnown} total")
                if (c.wiredCount != null && c.wirelessCount != null) {
                    MetricRow("Breakdown", "${c.wirelessCount} wireless • ${c.wiredCount} wired")
                }
            }
            is FeatureState.Unavailable -> UnavailableNote(clientsState)
        }
    }
}

@Composable
private fun DashboardSectionCard(title: String, icon: ImageVector, badge: String? = null, content: @Composable () -> Unit) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                }
                if (!badge.isNullOrBlank()) AssistChip(onClick = {}, label = { Text(badge) })
            }
            content()
        }
    }
}

@Composable
private fun MetricRow(label: String, value: String) {
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.weight(0.42f))
        Text(value, style = MaterialTheme.typography.bodySmall, fontWeight = FontWeight.Medium, modifier = Modifier.weight(0.58f))
    }
}

@Composable
private fun UnavailableNote(state: FeatureState.Unavailable) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Icon(Icons.Rounded.Info, contentDescription = null, modifier = Modifier.size(16.dp))
        Spacer(modifier = Modifier.width(6.dp))
        Text("Unavailable (${state.source.name}): ${state.reason}", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

private fun formatUptime(seconds: Long): String {
    val d = seconds / 86400
    val h = (seconds % 86400) / 3600
    val m = (seconds % 3600) / 60
    return buildString {
        if (d > 0) append("${d}d ")
        if (h > 0 || d > 0) append("${h}h ")
        append("${m}m")
    }
}

private fun formatKbps(kbps: Long?): String = if (kbps == null) "—" else String.format(Locale.US, "%.2f Mbps", kbps / 1000.0)
private fun formatTenthsDb(tenths: Int?): String = if (tenths == null) "—" else String.format(Locale.US, "%.1f dB", tenths / 10.0)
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
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

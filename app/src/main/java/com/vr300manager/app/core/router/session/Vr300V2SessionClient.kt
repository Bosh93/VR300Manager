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

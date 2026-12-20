from pathlib import Path
import sys

FILES: dict[str, str] = {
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
    }

    fun clearSessionSecrets() {
        aesKey = ""
        aesIv = ""
        credentialMd5Hex = ""
        cachedKeySpec = null
        cachedIvSpec = null
        cachedNnHex = ""
        cachedEeHex = ""
        cachedN = null
        cachedE = null
    }

    fun aesEncryptBase64(plaintext: String): String {
        val keySpec = cachedKeySpec ?: error("AES session key not initialized.")
        val ivSpec = cachedIvSpec ?: error("AES session IV not initialized.")
        val cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cipher.init(Cipher.ENCRYPT_MODE, keySpec, ivSpec)
        val encrypted = cipher.doFinal(plaintext.toByteArray(StandardCharsets.UTF_8))
        return Base64.encodeToString(encrypted, Base64.NO_WRAP)
    }

    fun aesDecryptBase64(base64Ciphertext: String): String {
        val keySpec = cachedKeySpec ?: error("AES session key not initialized.")
        val ivSpec = cachedIvSpec ?: error("AES session IV not initialized.")
        val cipherBytes = Base64.decode(base64Ciphertext.trim(), Base64.DEFAULT)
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

    "app/src/main/java/com/vr300manager/app/feature/dashboard/data/DashboardRepository.kt": r'''
package com.vr300manager.app.feature.dashboard.data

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

class DashboardRepository(private val client: Vr300V2SessionClient) {

    private var capabilitiesResolved = false
    private var dslStatsSupported = false
    private var dslStatsError: String = ""
    private var lanIpSupported = false
    private var lanIpError: String = ""
    private var lanDhcpSupported = false
    private var wlanSupported = false
    private var wlanError: String = ""
    private var guestWlanSupported = false
    private var connTypeSupported = false

    fun resetCapabilityCache() {
        capabilitiesResolved = false
        dslStatsSupported = false
        dslStatsError = ""
        lanIpSupported = false
        lanIpError = ""
        lanDhcpSupported = false
        wlanSupported = false
        wlanError = ""
        guestWlanSupported = false
        connTypeSupported = false
    }

    suspend fun fetchDashboard(): DashboardSnapshot {
        if (!capabilitiesResolved) {
            probeOptionalCapabilitiesOnce()
        }

        // Build a single batched /cgi_gdpr call using only verified OIDs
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

        val hostAttrs = if (connTypeSupported) {
            listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")
        } else {
            listOf("hostName", "IPAddress", "MACAddress", "active")
        }
        addCmd("HOSTS", ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = hostAttrs))

        if (dslStatsSupported) {
            addCmd("DSL_STATS", ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors")))
        }
        if (lanIpSupported) {
            addCmd("LAN_IP", ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")))
        }
        if (lanDhcpSupported) {
            addCmd("DHCP", ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable")))
        }
        if (wlanSupported) {
            addCmd("WLAN", ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel")))
        }
        if (guestWlanSupported) {
            addCmd("GUEST", ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name")))
        }

        val batchResult = client.executeAct(commands)
        val batch = batchResult.getOrNull()
        val nowUtc = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

        if (batch == null || batch.errorCode != 0) {
            val errMsg = batchResult.exceptionOrNull()?.message
                ?: "Batch request returned [error]${batch?.errorCode}"
            val unavail = FeatureState.Unavailable(errMsg, LimitationSource.NETWORK)
            return DashboardSnapshot(nowUtc, unavail, unavail, unavail, unavail, unavail, unavail)
        }

        val byBlock = batch.instances.groupBy { it.blockIndex }

        val devList = keyMap["DEV"]?.let { byBlock[it] }.orEmpty()
        val modeList = keyMap["MODE"]?.let { byBlock[it] }.orEmpty()
        val pppList = keyMap["PPP"]?.let { byBlock[it] }.orEmpty()
        val ipList = keyMap["IP"]?.let { byBlock[it] }.orEmpty()
        val dslList = keyMap["DSL"]?.let { byBlock[it] }.orEmpty()
        val dslStatsList = keyMap["DSL_STATS"]?.let { byBlock[it] }.orEmpty()
        val lanIpList = keyMap["LAN_IP"]?.let { byBlock[it] }.orEmpty()
        val dhcpList = keyMap["DHCP"]?.let { byBlock[it] }.orEmpty()
        val wlanList = keyMap["WLAN"]?.let { byBlock[it] }.orEmpty()
        val guestList = keyMap["GUEST"]?.let { byBlock[it] }.orEmpty()
        val hostsList = keyMap["HOSTS"]?.let { byBlock[it] }.orEmpty()

        val identity = buildIdentity(devList, modeList)
        val opMode = (identity as? FeatureState.Available)?.data?.operationMode ?: "Unknown"

        return DashboardSnapshot(
            refreshedAtUtc = nowUtc,
            identity = identity,
            wan = buildWan(pppList, ipList),
            dsl = buildDsl(opMode, dslList, dslStatsList),
            lan = buildLan(lanIpList, dhcpList),
            wireless = buildWireless(wlanList, guestList),
            clients = buildClients(hostsList)
        )
    }

    private suspend fun probeOptionalCapabilitiesOnce() {
        // 1. Try all optional OIDs together in a single batch first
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
            dslStatsSupported = true
            lanIpSupported = true
            lanDhcpSupported = true
            wlanSupported = true
            guestWlanSupported = true
            connTypeSupported = true
            capabilitiesResolved = true
            return
        }

        // 2. If any optional item caused an error, test individually once and cache the result
        probeSingle("WAN_DSL_INTF_STATS_TOTAL", ActCommand(ActType.GL, "WAN_DSL_INTF_STATS_TOTAL", attributes = listOf("CRCErrors", "FECErrors")))
            .also { (ok, err) -> dslStatsSupported = ok; dslStatsError = err }

        probeSingle("LAN_IP_INTF", ActCommand(ActType.GL, "LAN_IP_INTF", attributes = listOf("IPInterfaceIPAddress", "IPInterfaceSubnetMask", "X_TP_MACAddress")))
            .also { (ok, err) -> lanIpSupported = ok; lanIpError = err }

        probeSingle("LAN_HOST_CFG", ActCommand(ActType.GET, "LAN_HOST_CFG", stack = "1,0,0,0,0,0", attributes = listOf("DHCPServerEnable")))
            .also { (ok, _) -> lanDhcpSupported = ok }

        probeSingle("LAN_WLAN", ActCommand(ActType.GL, "LAN_WLAN", attributes = listOf("enable", "X_TP_Band", "SSID", "channel")))
            .also { (ok, err) -> wlanSupported = ok; wlanError = err }

        probeSingle("LAN_WLAN_GUESTNET", ActCommand(ActType.GL, "LAN_WLAN_GUESTNET", attributes = listOf("enable", "name")))
            .also { (ok, _) -> guestWlanSupported = ok }

        probeSingle("LAN_HOST_ENTRY(X_TP_ConnType)", ActCommand(ActType.GL, "LAN_HOST_ENTRY", attributes = listOf("hostName", "IPAddress", "MACAddress", "X_TP_ConnType", "active")))
            .also { (ok, _) -> connTypeSupported = ok }

        capabilitiesResolved = true
    }

    private suspend fun probeSingle(label: String, cmd: ActCommand): Pair<Boolean, String> {
        val res = client.executeAct(listOf(cmd)).getOrNull()
        return if (res != null && res.errorCode == 0) {
            true to ""
        } else {
            false to "$label returned [error]${res?.errorCode ?: "network"}"
        }
    }

    private fun buildIdentity(
        devList: List<MibObjectInstance>,
        modeList: List<MibObjectInstance>
    ): FeatureState<DeviceIdentity> {
        val p = devList.firstOrNull()?.properties
            ?: return FeatureState.Unavailable("IGD_DEV_INFO returned no instances.", LimitationSource.FIRMWARE)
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

    private fun buildWan(
        pppList: List<MibObjectInstance>,
        ipList: List<MibObjectInstance>
    ): FeatureState<WanSummary> {
        val activePpp = pppList.firstOrNull {
            it.properties["connectionStatus"].equals("Connected", true)
        } ?: pppList.firstOrNull()
        val activeIp = ipList.firstOrNull {
            it.properties["connectionStatus"].equals("Connected", true)
        } ?: ipList.firstOrNull()

        val chosen = when {
            activePpp != null && activePpp.properties["connectionStatus"].equals("Connected", true) -> "PPPoE" to activePpp.properties
            activeIp != null && activeIp.properties["connectionStatus"].equals("Connected", true) -> "IPoE/DHCP" to activeIp.properties
            activePpp != null -> "PPPoE" to activePpp.properties
            activeIp != null -> "IPoE/DHCP" to activeIp.properties
            else -> null
        } ?: return FeatureState.Unavailable("No configured WAN connections found.", LimitationSource.FIRMWARE)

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

    private fun buildDsl(
        opMode: String,
        dslList: List<MibObjectInstance>,
        statsList: List<MibObjectInstance>
    ): FeatureState<DslSummary> {
        if (!opMode.equals("DSL", ignoreCase = true) && !opMode.equals("Unknown", ignoreCase = true)) {
            return FeatureState.Unavailable("Router is in $opMode mode.", LimitationSource.MODE)
        }
        val active = dslList.firstOrNull {
            val st = it.properties["status"].orEmpty()
            st.isNotBlank() && !st.equals("Disabled", ignoreCase = true)
        } ?: dslList.firstOrNull()
            ?: return FeatureState.Unavailable("No DSL interface slots returned.", LimitationSource.HARDWARE)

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

    private fun buildLan(
        lanIpList: List<MibObjectInstance>,
        dhcpList: List<MibObjectInstance>
    ): FeatureState<LanSummary> {
        if (!lanIpSupported) {
            return FeatureState.Unavailable(lanIpError.ifBlank { "LAN_IP_INTF unavailable." }, LimitationSource.FIRMWARE)
        }
        val p = lanIpList.firstOrNull()?.properties
            ?: return FeatureState.Unavailable("No LAN_IP_INTF instances.", LimitationSource.FIRMWARE)
        val dhcp = dhcpList.firstOrNull()?.properties?.get("DHCPServerEnable")?.let { it == "1" }
        return FeatureState.Available(
            LanSummary(
                gatewayIp = p["IPInterfaceIPAddress"] ?: "Unknown",
                subnetMask = p["IPInterfaceSubnetMask"] ?: "Unknown",
                macAddress = p["X_TP_MACAddress"],
                dhcpEnabled = dhcp
            )
        )
    }

    private fun buildWireless(
        wlanList: List<MibObjectInstance>,
        guestList: List<MibObjectInstance>
    ): FeatureState<WirelessSummary> {
        if (!wlanSupported) {
            return FeatureState.Unavailable(wlanError.ifBlank { "LAN_WLAN unavailable." }, LimitationSource.FIRMWARE)
        }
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

    private fun buildClients(hostsList: List<MibObjectInstance>): FeatureState<ClientsSummary> {
        val activeItems = hostsList.filter { it.properties["active"] == "1" }
        val wired = if (connTypeSupported) {
            activeItems.count {
                val t = it.properties["X_TP_ConnType"].orEmpty()
                t.contains("Eth", ignoreCase = true) || t == "0"
            }
        } else null
        val wireless = if (wired != null) (activeItems.size - wired).coerceAtLeast(0) else null
        return FeatureState.Available(
            ClientsSummary(
                totalKnown = hostsList.size,
                activeCount = activeItems.size,
                wiredCount = wired,
                wirelessCount = wireless
            )
        )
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
    val snapshot: DashboardSnapshot? = null
)

class DashboardViewModel(application: Application) : AndroidViewModel(application) {

    private val container = (application as VR300Application).container
    private val sessionRepo = container.sessionRepository
    private val dashboardRepo = container.dashboardRepository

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
        _uiState.update {
            it.copy(
                gatewayContext = gw,
                hostInput = gw.gatewayIp ?: it.hostInput
            )
        }
    }

    fun updateHost(value: String) {
        _uiState.update { it.copy(hostInput = value) }
    }

    fun updateUsername(value: String) {
        _uiState.update { it.copy(usernameInput = value) }
    }

    fun updatePassword(value: String) {
        _uiState.update { it.copy(passwordInput = value) }
    }

    fun connectAndLoad() {
        val state = _uiState.value
        if (state.passwordInput.isEmpty()) return
        val pwd = state.passwordInput

        viewModelScope.launch {
            val auth = sessionRepo.connect(
                hostInput = state.hostInput,
                username = state.usernameInput,
                password = pwd
            )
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
            val snap = dashboardRepo.fetchDashboard()
            _uiState.update { it.copy(isRefreshing = false, snapshot = snap) }
        }
    }

    fun logout() {
        viewModelScope.launch {
            sessionRepo.disconnect()
            dashboardRepo.resetCapabilityCache()
            _uiState.update { it.copy(snapshot = null, isRefreshing = false) }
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
        "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
        "app/src/main/res/drawable/ic_launcher_foreground.xml",
        "app/src/main/AndroidManifest.xml",
    ]
    missing = [p for p in required if not (root / p).is_file()]
    if missing:
        print(f"ERROR: Missing files: {missing}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

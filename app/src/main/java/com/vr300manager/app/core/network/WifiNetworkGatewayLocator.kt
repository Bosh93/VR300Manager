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

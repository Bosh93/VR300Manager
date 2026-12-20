package com.vr300manager.app.core.router.session

import com.vr300manager.app.core.network.WifiGatewayContext
import com.vr300manager.app.core.network.WifiNetworkGatewayLocator
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

sealed interface RouterSessionStatus {
    data object Disconnected : RouterSessionStatus
    data object Connecting : RouterSessionStatus
    data class Connected(val details: RouterAuthResult.Authenticated) : RouterSessionStatus
    data class Error(val message: String) : RouterSessionStatus
}

class RouterSessionRepository(
    val client: Vr300V2SessionClient,
    private val gatewayLocator: WifiNetworkGatewayLocator
) {
    private val _sessionStatus = MutableStateFlow<RouterSessionStatus>(RouterSessionStatus.Disconnected)
    val sessionStatus: StateFlow<RouterSessionStatus> = _sessionStatus.asStateFlow()

    fun currentGateway(): WifiGatewayContext = gatewayLocator.inspectActiveWifi()

    suspend fun connect(
        hostInput: String,
        username: String,
        password: String
    ): RouterAuthResult {
        val gw = gatewayLocator.inspectActiveWifi()
        if (!gw.isWifiConnected) {
            val err = RouterAuthResult.Failed("Wi-Fi", gw.statusMessage)
            _sessionStatus.value = RouterSessionStatus.Error(gw.statusMessage)
            return err
        }

        _sessionStatus.value = RouterSessionStatus.Connecting
        val result = client.authenticate(
            rawHostOrUrl = hostInput,
            username = username.trim().ifEmpty { "admin" },
            password = password,
            gatewayContext = gw
        )

        _sessionStatus.value = when (result) {
            is RouterAuthResult.Authenticated -> RouterSessionStatus.Connected(result)
            is RouterAuthResult.WrongPassword -> RouterSessionStatus.Error(
                buildString {
                    append("Incorrect router password (code ${result.code}).")
                    result.attemptsUsed?.let { append(" Attempts used: $it.") }
                    result.forbidSeconds?.takeIf { it > 0 }?.let { append(" Wait ${it}s.") }
                }
            )
            is RouterAuthResult.LockedOut -> RouterSessionStatus.Error(
                "Router login locked (${result.forbidSeconds ?: "?"}s remaining)."
            )
            is RouterAuthResult.Failed -> RouterSessionStatus.Error(
                "Authentication failed at [${result.stage}]: ${result.message}"
            )
        }
        return result
    }

    suspend fun disconnect() {
        client.logout()
        _sessionStatus.value = RouterSessionStatus.Disconnected
    }
}

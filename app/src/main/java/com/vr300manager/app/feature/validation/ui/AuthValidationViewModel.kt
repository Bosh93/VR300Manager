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

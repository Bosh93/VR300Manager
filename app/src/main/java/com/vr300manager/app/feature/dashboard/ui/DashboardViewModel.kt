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

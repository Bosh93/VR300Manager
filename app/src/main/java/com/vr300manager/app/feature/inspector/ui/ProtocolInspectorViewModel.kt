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

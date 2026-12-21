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

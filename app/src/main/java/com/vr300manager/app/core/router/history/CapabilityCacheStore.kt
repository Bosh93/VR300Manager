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

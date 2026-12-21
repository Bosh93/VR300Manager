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

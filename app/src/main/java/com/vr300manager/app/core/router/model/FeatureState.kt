package com.vr300manager.app.core.router.model

enum class LimitationSource {
    HARDWARE,
    FIRMWARE,
    MODE,
    NETWORK
}

sealed interface FeatureState<out T> {
    data class Available<T>(val data: T) : FeatureState<T>
    data class Unavailable(
        val reason: String,
        val source: LimitationSource
    ) : FeatureState<Nothing>
}

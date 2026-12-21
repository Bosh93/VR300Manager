package com.vr300manager.app.core.router.history

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter

data class ConfigChangeRecord(
    val timestampUtc: String,
    val category: String,
    val summary: String,
    val beforeSnapshot: String,
    val afterSnapshot: String,
    val verifiedByReadBack: Boolean
)

data class LocalBackupRecord(
    val timestampUtc: String,
    val fileName: String,
    val sha256: String,
    val sizeBytes: Int,
    val routerModel: String,
    val hardwareVersion: String,
    val firmwareVersion: String
)

class ChangeHistoryStore(context: Context) {

    private val prefs = context.getSharedPreferences("vr300_change_journal", Context.MODE_PRIVATE)

    fun recordChange(record: ConfigChangeRecord) {
        val arr = readJsonArray("changes")
        val obj = JSONObject()
            .put("ts", record.timestampUtc)
            .put("cat", record.category)
            .put("sum", record.summary)
            .put("before", record.beforeSnapshot)
            .put("after", record.afterSnapshot)
            .put("verified", record.verifiedByReadBack)
        val updated = JSONArray().put(obj)
        for (i in 0 until minOf(arr.length(), 49)) {
            updated.put(arr.getJSONObject(i))
        }
        prefs.edit().putString("changes", updated.toString()).apply()
    }

    fun getChanges(): List<ConfigChangeRecord> {
        val arr = readJsonArray("changes")
        return buildList {
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                add(
                    ConfigChangeRecord(
                        timestampUtc = o.optString("ts"),
                        category = o.optString("cat"),
                        summary = o.optString("sum"),
                        beforeSnapshot = o.optString("before"),
                        afterSnapshot = o.optString("after"),
                        verifiedByReadBack = o.optBoolean("verified", false)
                    )
                )
            }
        }
    }

    fun recordBackup(backup: LocalBackupRecord) {
        val arr = readJsonArray("backups")
        val obj = JSONObject()
            .put("ts", backup.timestampUtc)
            .put("name", backup.fileName)
            .put("sha", backup.sha256)
            .put("size", backup.sizeBytes)
            .put("model", backup.routerModel)
            .put("hw", backup.hardwareVersion)
            .put("fw", backup.firmwareVersion)
        val updated = JSONArray().put(obj)
        for (i in 0 until minOf(arr.length(), 19)) {
            updated.put(arr.getJSONObject(i))
        }
        prefs.edit().putString("backups", updated.toString()).apply()
    }

    fun getBackups(): List<LocalBackupRecord> {
        val arr = readJsonArray("backups")
        return buildList {
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                add(
                    LocalBackupRecord(
                        timestampUtc = o.optString("ts"),
                        fileName = o.optString("name"),
                        sha256 = o.optString("sha"),
                        sizeBytes = o.optInt("size"),
                        routerModel = o.optString("model"),
                        hardwareVersion = o.optString("hw"),
                        firmwareVersion = o.optString("fw")
                    )
                )
            }
        }
    }

    fun nowUtc(): String = DateTimeFormatter.ISO_INSTANT.format(Instant.now().atOffset(ZoneOffset.UTC))

    private fun readJsonArray(key: String): JSONArray {
        val raw = prefs.getString(key, null) ?: return JSONArray()
        return runCatching { JSONArray(raw) }.getOrElse { JSONArray() }
    }
}

package com.vr300manager.app.core.router.mib

enum class ActType(val code: Int) {
    GET(1),
    SET(2),
    ADD(3),
    DEL(4),
    GL(5),
    GS(6),
    OP(7),
    CGI(8)
}

data class ActCommand(
    val actType: ActType,
    val oid: String,
    val stack: String = "0,0,0,0,0,0",
    val pStack: String = "0,0,0,0,0,0",
    val attributes: List<String> = emptyList(),
    val setValues: Map<String, String> = emptyMap()
)

data class MibObjectInstance(
    val blockIndex: Int,
    val stack: String,
    val properties: Map<String, String>
)

data class MibBatchResponse(
    val instances: List<MibObjectInstance>,
    val errorCode: Int?,
    val rawDecryptedLength: Int
)

object MibCodec {

    private val INSTANCE_HEADER_REGEX = Regex("""^\[([0-9,]+)\](\d+)$""")
    private val ERROR_LINE_REGEX = Regex("""^\[error\](-?\d+)$""")

    fun encodeBatch(commands: List<ActCommand>): String {
        require(commands.isNotEmpty()) { "ACT command batch cannot be empty." }
        return buildString {
            append(commands.joinToString("&") { it.actType.code.toString() })
            append("\r\n")
            commands.forEachIndexed { idx, cmd ->
                if (cmd.actType == ActType.CGI) {
                    append("[cgi]").append(idx).append("\r\n")
                    cmd.attributes.forEach { append(it).append("\r\n") }
                } else {
                    val lines = if (cmd.setValues.isNotEmpty()) {
                        cmd.setValues.entries.map { "${it.key}=${it.value}" }
                    } else {
                        cmd.attributes
                    }
                    append("[")
                        .append(cmd.oid)
                        .append("#")
                        .append(cmd.stack)
                        .append("#")
                        .append(cmd.pStack)
                        .append("]")
                        .append(idx)
                        .append(",")
                        .append(lines.size)
                        .append("\r\n")
                    lines.forEach { append(it).append("\r\n") }
                }
            }
        }
    }

    fun parseResponse(decryptedText: String): MibBatchResponse {
        val instances = mutableListOf<MibObjectInstance>()
        var currentStack: String? = null
        var currentBlockIndex = -1
        var currentProps = linkedMapOf<String, String>()
        var errorCode: Int? = null

        fun flushCurrent() {
            if (currentStack != null && currentBlockIndex >= 0) {
                instances += MibObjectInstance(
                    blockIndex = currentBlockIndex,
                    stack = currentStack!!,
                    properties = currentProps.toMap()
                )
            }
        }

        for (rawLine in decryptedText.lines()) {
            val line = rawLine.trimEnd('\r')
            if (line.isBlank()) continue

            val errMatch = ERROR_LINE_REGEX.matchEntire(line.trim())
            if (errMatch != null) {
                errorCode = errMatch.groupValues[1].toIntOrNull()
                continue
            }

            val hdrMatch = INSTANCE_HEADER_REGEX.matchEntire(line.trim())
            if (hdrMatch != null) {
                flushCurrent()
                currentStack = hdrMatch.groupValues[1]
                currentBlockIndex = hdrMatch.groupValues[2].toIntOrNull() ?: -1
                currentProps = linkedMapOf()
                continue
            }

            val eqIdx = line.indexOf('=')
            if (eqIdx > 0) {
                currentProps[line.substring(0, eqIdx).trim()] = line.substring(eqIdx + 1).trim()
            }
        }
        flushCurrent()

        return MibBatchResponse(
            instances = instances,
            errorCode = errorCode,
            rawDecryptedLength = decryptedText.length
        )
    }
}

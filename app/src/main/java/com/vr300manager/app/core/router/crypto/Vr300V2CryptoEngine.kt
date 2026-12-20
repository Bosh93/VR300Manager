package com.vr300manager.app.core.router.crypto

import android.util.Base64
import java.math.BigInteger
import java.nio.charset.StandardCharsets
import java.security.MessageDigest
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.spec.IvParameterSpec
import javax.crypto.spec.SecretKeySpec

class Vr300V2CryptoEngine {

    companion object {
        private const val KEY_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        private const val AES_KEY_CHAR_LENGTH = 16
    }

    private val random = SecureRandom()

    var aesKey: String = ""
        private set
    var aesIv: String = ""
        private set
    var credentialMd5Hex: String = ""
        private set

    fun initializeSessionCredentials(username: String, password: String) {
        aesKey = generateRandomAscii(AES_KEY_CHAR_LENGTH)
        aesIv = generateRandomAscii(AES_KEY_CHAR_LENGTH)
        credentialMd5Hex = md5Hex("$username$password")
    }

    fun clearSessionSecrets() {
        aesKey = ""
        aesIv = ""
        credentialMd5Hex = ""
    }

    fun aesEncryptBase64(plaintext: String): String {
        require(aesKey.length == 16 && aesIv.length == 16) {
            "AES session key/IV not initialized."
        }
        val keySpec = SecretKeySpec(aesKey.toByteArray(StandardCharsets.UTF_8), "AES")
        val ivSpec = IvParameterSpec(aesIv.toByteArray(StandardCharsets.UTF_8))
        val cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cipher.init(Cipher.ENCRYPT_MODE, keySpec, ivSpec)
        val encrypted = cipher.doFinal(plaintext.toByteArray(StandardCharsets.UTF_8))
        return Base64.encodeToString(encrypted, Base64.NO_WRAP)
    }

    fun aesDecryptBase64(base64Ciphertext: String): String {
        require(aesKey.length == 16 && aesIv.length == 16) {
            "AES session key/IV not initialized."
        }
        val cipherBytes = Base64.decode(base64Ciphertext.trim(), Base64.DEFAULT)
        val keySpec = SecretKeySpec(aesKey.toByteArray(StandardCharsets.UTF_8), "AES")
        val ivSpec = IvParameterSpec(aesIv.toByteArray(StandardCharsets.UTF_8))
        val cipher = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cipher.init(Cipher.DECRYPT_MODE, keySpec, ivSpec)
        val plainBytes = cipher.doFinal(cipherBytes)
        return String(plainBytes, StandardCharsets.UTF_8)
    }

    fun buildLoginSignature(
        nnHex: String,
        eeHex: String,
        seq: Long,
        encryptedDataLength: Int
    ): String {
        val signaturePlain = "key=$aesKey&iv=$aesIv&h=$credentialMd5Hex&s=${seq + encryptedDataLength}"
        return rsaEncryptNoPaddingHex(signaturePlain, nnHex, eeHex)
    }

    fun buildRequestSignature(
        nnHex: String,
        eeHex: String,
        seq: Long,
        encryptedDataLength: Int
    ): String {
        val signaturePlain = "h=$credentialMd5Hex&s=${seq + encryptedDataLength}"
        return rsaEncryptNoPaddingHex(signaturePlain, nnHex, eeHex)
    }

    /**
     * Matches TP-Link VR300 V2 tpEncrypt.js:
     * rsaEncrypt(plaintext, nn, ee, 512, 0) -> flag=0 selects nopadding with 64-byte blocks.
     */
    fun rsaEncryptNoPaddingHex(plaintext: String, nnHex: String, eeHex: String): String {
        val n = BigInteger(nnHex.trim(), 16)
        val e = BigInteger(eeHex.trim(), 16)
        val modulusBytes = (nnHex.trim().length / 2).coerceAtLeast(64)
        val expectedHexChunkLen = modulusBytes * 2

        val inputBytes = plaintext.toByteArray(StandardCharsets.UTF_8)
        val out = StringBuilder()

        var offset = 0
        while (offset < inputBytes.size || offset == 0) {
            val end = (offset + modulusBytes).coerceAtMost(inputBytes.size)
            val block = ByteArray(modulusBytes)
            val len = end - offset
            if (len > 0) {
                System.arraycopy(inputBytes, offset, block, 0, len)
            }
            val m = BigInteger(1, block)
            val c = m.modPow(e, n)
            val hex = c.toString(16).lowercase()
            if (hex.length < expectedHexChunkLen) {
                out.append("0".repeat(expectedHexChunkLen - hex.length))
            }
            out.append(hex)
            offset = end
            if (offset >= inputBytes.size) break
        }
        return out.toString()
    }

    private fun md5Hex(input: String): String {
        val digest = MessageDigest.getInstance("MD5")
            .digest(input.toByteArray(StandardCharsets.UTF_8))
        return digest.joinToString("") { "%02x".format(it) }
    }

    private fun generateRandomAscii(length: Int): String {
        return buildString(length) {
            repeat(length) {
                append(KEY_ALPHABET[random.nextInt(KEY_ALPHABET.length)])
            }
        }
    }
}

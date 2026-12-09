package io.github.lck1ng.musicafv

import android.media.MediaCodec
import android.media.MediaExtractor
import android.media.MediaMuxer
import java.io.File
import java.nio.ByteBuffer

/**
 * Une un video sin sonido (.mp4) y un audio (.m4a) en un solo .mp4, SIN volver a codificar
 * (solo copia los pedazos: tarda pocos segundos). Es lo que en la PC hace ffmpeg.
 * Lo llama Python (server.py) con Chaquopy.
 */
object Unir {
    @JvmStatic
    fun unir(video: String, audio: String, salida: String) {
        val mux = MediaMuxer(salida, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4)
        val fuentes = listOf(video to "video/", audio to "audio/").map { (ruta, tipo) ->
            val ex = MediaExtractor()
            ex.setDataSource(ruta)
            val pista = (0 until ex.trackCount).firstOrNull {
                ex.getTrackFormat(it).getString(android.media.MediaFormat.KEY_MIME).orEmpty().startsWith(tipo)
            } ?: run { ex.release(); mux.release(); throw IllegalArgumentException("no hay pista $tipo en $ruta") }
            ex.selectTrack(pista)
            Triple(ex, mux.addTrack(ex.getTrackFormat(pista)), tipo)
        }
        try {
            mux.start()
            val buf = ByteBuffer.allocate(4 * 1024 * 1024)
            val info = MediaCodec.BufferInfo()
            for ((ex, destino, _) in fuentes) {
                while (true) {
                    val n = ex.readSampleData(buf, 0)
                    if (n < 0) break
                    info.set(0, n, ex.sampleTime, if (ex.sampleFlags and MediaExtractor.SAMPLE_FLAG_SYNC != 0) MediaCodec.BUFFER_FLAG_KEY_FRAME else 0)
                    mux.writeSampleData(destino, buf, info)
                    ex.advance()
                }
            }
            mux.stop()
        } catch (e: Exception) {
            File(salida).delete()
            throw e
        } finally {
            fuentes.forEach { it.first.release() }
            runCatching { mux.release() }
        }
    }
}

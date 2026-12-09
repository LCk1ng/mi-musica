package io.github.lck1ng.musicafv

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.content.FileProvider
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.net.HttpURLConnection
import java.net.URL

/**
 * Actualizaciones de la app del celular:
 * 1. Pregunta a GitHub (Releases) si hay una APK con version mas nueva que la instalada.
 * 2. Si el usuario toca "Actualizar", la descarga y abre el instalador de Android.
 * Android solo acepta la APK si esta firmada con la MISMA clave que la instalada (nadie puede colar otra).
 */
class Actualizador(private val act: Activity, private val avisar: (String) -> Unit) {

    @Volatile private var bajando = false
    private val carpeta = File(act.cacheDir, "actualizacion")
    private var pendiente: File? = null   // APK descargada que espera el permiso "instalar apps"

    /** Nombre del archivo que corresponde a esta app: la de 64 bits o la de 32 bits. */
    private val nombreApk = if (BuildConfig.FLAVOR == "bits32") "MusicaFV-Android-32bits.apk" else "MusicaFV-Android.apk"

    private fun codigoInstalado(): Long {
        val info = act.packageManager.getPackageInfo(act.packageName, 0)
        return if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else @Suppress("DEPRECATION") info.versionCode.toLong()
    }

    /** "v1.7.1-android-prueba3" -> 10701 (mismo calculo que build.gradle.kts). */
    private fun codigoDeEtiqueta(tag: String): Long? {
        val m = Regex("""(\d+)\.(\d+)\.(\d+)""").find(tag) ?: return null
        val (a, b, c) = m.destructured
        return a.toLong() * 10000 + b.toLong() * 100 + c.toLong()
    }

    /** Revisa en segundo plano; responde a la pantalla con window.alActualizacionAndroid({...}). */
    fun revisar() {
        carpeta.listFiles()?.forEach { if (it != pendiente) it.delete() }   // limpia descargas viejas
        Thread {
            val r = JSONObject().put("nueva", false)
            val porLista = runCatching {
                val con = URL(LISTA).openConnection() as HttpURLConnection
                con.connectTimeout = 10000; con.readTimeout = 15000
                con.setRequestProperty("Accept", "application/vnd.github+json")
                con.setRequestProperty("User-Agent", "MusicaFV")
                val lista = JSONArray(con.inputStream.bufferedReader().use { it.readText() })
                val actual = codigoInstalado()
                var mejor: Long = actual
                for (i in 0 until lista.length()) {
                    val rel = lista.getJSONObject(i)
                    if (rel.optBoolean("draft")) continue
                    val codigo = codigoDeEtiqueta(rel.optString("tag_name")) ?: continue
                    if (codigo <= mejor) continue
                    val assets = rel.optJSONArray("assets") ?: continue
                    for (j in 0 until assets.length()) {
                        val a = assets.getJSONObject(j)
                        if (a.optString("name") == nombreApk) {
                            mejor = codigo
                            r.put("nueva", true)
                                .put("version", "%d.%d.%d".format(codigo / 10000, codigo / 100 % 100, codigo % 100))
                                .put("titulo", rel.optString("name"))
                                .put("url", a.optString("browser_download_url"))
                                .put("tamano", a.optLong("size"))
                        }
                    }
                }
            }
            // Respaldo: con datos moviles GitHub a veces niega la lista (muchos comparten la misma IP).
            // version.json (servido por otro lado de GitHub, sin ese limite) dice cual es la APK nueva.
            if (!r.optBoolean("nueva")) {
                val respaldo = runCatching { revisarRespaldo(r) }
                if (porLista.isFailure && respaldo.isFailure) r.put("error", true)
            }
            avisar("window.alActualizacionAndroid && window.alActualizacionAndroid(${JSONObject.quote(r.toString())})")
        }.start()
    }

    private fun revisarRespaldo(r: JSONObject) {
        val con = URL(RESPALDO).openConnection() as HttpURLConnection
        con.connectTimeout = 10000; con.readTimeout = 15000
        con.setRequestProperty("User-Agent", "MusicaFV")
        con.setRequestProperty("Cache-Control", "no-cache")
        val v = JSONObject(con.inputStream.bufferedReader().use { it.readText() })
        val etiqueta = v.optString("android")
        val codigo = codigoDeEtiqueta(etiqueta) ?: return
        if (codigo <= codigoInstalado() || !Regex("""^[\w.\-]+$""").matches(etiqueta)) return
        r.put("nueva", true)
            .put("version", "%d.%d.%d".format(codigo / 10000, codigo / 100 % 100, codigo % 100))
            .put("titulo", etiqueta)
            .put("url", "https://github.com/LCk1ng/mi-musica/releases/download/$etiqueta/$nombreApk")
    }

    /** Descarga la APK (solo desde GitHub) mostrando el avance, y abre el instalador. */
    fun instalar(url: String) {
        if (bajando) return
        val host = runCatching { Uri.parse(url).host }.getOrNull()
        if (!url.startsWith("https://") || host != "github.com") { progreso(-1); return }
        bajando = true
        Thread {
            try {
                carpeta.mkdirs()
                val destino = File(carpeta, "MusicaFV-nueva.apk")
                val con = URL(url).openConnection() as HttpURLConnection   // GitHub redirige a su servidor de archivos (https)
                con.connectTimeout = 15000; con.readTimeout = 30000
                con.setRequestProperty("User-Agent", "MusicaFV")
                val total = con.contentLengthLong
                var leido = 0L; var ultimo = -1
                con.inputStream.use { ent ->
                    destino.outputStream().use { sal ->
                        val buf = ByteArray(64 * 1024)
                        while (true) {
                            val n = ent.read(buf); if (n < 0) break
                            sal.write(buf, 0, n); leido += n
                            val pct = if (total > 0) (leido * 100 / total).toInt() else 0
                            if (pct != ultimo) { ultimo = pct; progreso(pct) }
                        }
                    }
                }
                if (total > 0 && leido != total) throw IllegalStateException("descarga incompleta")
                pendiente = destino
                act.runOnUiThread { abrirInstalador() }
            } catch (_: Exception) {
                progreso(-1)
            } finally {
                bajando = false
            }
        }.start()
    }

    /** Al volver de Ajustes (permiso "instalar apps desconocidas"), sigue donde se quedo. */
    fun alVolver() {
        if (pendiente?.exists() == true && puedeInstalar()) abrirInstalador()
    }

    private fun puedeInstalar() = Build.VERSION.SDK_INT < 26 || act.packageManager.canRequestPackageInstalls()

    private fun abrirInstalador() {
        val apk = pendiente ?: return
        if (!puedeInstalar()) {
            // Android 8+: la primera vez hay que permitir que MusicaFV instale actualizaciones
            avisar("window.alProgresoApk && window.alProgresoApk(-2)")
            runCatching {
                act.startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:${act.packageName}")))
            }
            return
        }
        val uri = FileProvider.getUriForFile(act, "${act.packageName}.archivos", apk)
        val i = Intent(Intent.ACTION_VIEW).setDataAndType(uri, "application/vnd.android.package-archive")
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
        if (runCatching { act.startActivity(i) }.isSuccess) {
            pendiente = null
            progreso(101)   // 101 = instalador abierto
        } else progreso(-1)
    }

    private fun progreso(p: Int) = avisar("window.alProgresoApk && window.alProgresoApk($p)")

    companion object {
        private const val LISTA = "https://api.github.com/repos/LCk1ng/mi-musica/releases?per_page=20"
        private const val RESPALDO = "https://raw.githubusercontent.com/LCk1ng/mi-musica/main/version.json"
    }
}

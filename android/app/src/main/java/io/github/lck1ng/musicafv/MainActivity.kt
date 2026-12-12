package io.github.lck1ng.musicafv

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.DownloadManager
import android.content.ComponentName
import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.DocumentsContract
import android.provider.Settings
import android.speech.RecognizerIntent
import android.view.View
import android.view.ViewGroup
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.window.OnBackInvokedDispatcher
import androidx.core.content.ContextCompat
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import java.net.InetSocketAddress
import java.net.Socket
import org.json.JSONObject

class MainActivity : Activity() {

    private lateinit var web: WebView
    private lateinit var raiz: FrameLayout
    private var pantallaCompleta: View? = null
    /** true hasta que la app termina de cargar la primera vez (ahi se olvida la pantalla de "Cargando"). */
    private var olvidarCargando = true
    private var videoLleno = false   // la pantalla pidio pantalla completa para el video
    private var alSalirDePantallaCompleta: WebChromeClient.CustomViewCallback? = null
    private var alElegirFoto: ValueCallback<Array<Uri>>? = null   // la foto de perfil que eligio de la galeria
    private val actualizador by lazy {
        Actualizador(this) { js -> runOnUiThread { if (::web.isInitialized) web.evaluateJavascript(js, null) } }
    }

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        pedirPermisos()
        ContextCompat.startForegroundService(this, Intent(this, MotorService::class.java))

        raiz = FrameLayout(this).apply { setBackgroundColor(FONDO) }
        web = WebView(this).apply {
            setBackgroundColor(FONDO)
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.mediaPlaybackRequiresUserGesture = false
            addJavascriptInterface(Puente(), "MusicaFVApp")
            webViewClient = object : WebViewClient() {
                // Los enlaces de afuera (GitHub, etc.) se abren en el navegador
                override fun shouldOverrideUrlLoading(view: WebView, req: WebResourceRequest): Boolean {
                    if (req.url.host == "127.0.0.1") return false
                    runCatching { startActivity(Intent(Intent.ACTION_VIEW, req.url)) }
                    return true
                }

                // Ya cargo la app: se olvida la pantalla de "Cargando" para que Atras nunca vuelva a ella (pantalla negra).
                // Solo UNA vez: el WebView tambien avisa "termino" despues de abrir el reproductor, la letra, etc.
                // (pushState) y borrar ahi dejaba sin efecto la flecha ⌄ y Atras (sacaba de la app).
                override fun onPageFinished(view: WebView, url: String?) {
                    if (olvidarCargando && url?.startsWith("http://127.0.0.1") == true) {
                        olvidarCargando = false
                        view.clearHistory()
                    }
                }
            }
            webChromeClient = object : WebChromeClient() {
                override fun onShowCustomView(view: View, callback: CustomViewCallback) {
                    pantallaCompleta = view
                    alSalirDePantallaCompleta = callback
                    raiz.addView(view, FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT))
                    web.visibility = View.GONE
                    ViewCompat.requestApplyInsets(raiz)
                }
                override fun onHideCustomView() = salirDePantallaCompleta()

                // Elegir la foto del perfil desde la galeria
                // (y el archivo de la copia de seguridad, en Ajustes > Copia de seguridad)
                override fun onShowFileChooser(view: WebView, cb: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                    alElegirFoto?.onReceiveValue(null)
                    alElegirFoto = cb
                    val foto = params.acceptTypes.any { it.startsWith("image") }
                    val i = Intent(Intent.ACTION_GET_CONTENT).apply { addCategory(Intent.CATEGORY_OPENABLE); type = if (foto) "image/*" else "*/*" }
                    val titulo = if (foto) "Elige tu foto" else "Elige el archivo de tu copia"
                    if (runCatching { startActivityForResult(Intent.createChooser(i, titulo), PEDIDO_FOTO) }.isFailure) {
                        alElegirFoto = null
                        return false
                    }
                    return true
                }
            }
        }
        raiz.addView(web)
        // Que nada quede debajo de la barra de estado, la camara o los botones (Android 15/16 dibujan de borde a borde)
        ViewCompat.setOnApplyWindowInsetsListener(raiz) { v, insets ->
            val b = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            // En pantalla completa el video usa toda la pantalla, tambien el lado de la camara (sin franja negra)
            if (videoLleno || pantallaCompleta != null) v.setPadding(0, 0, 0, 0) else v.setPadding(b.left, b.top, b.right, b.bottom)
            insets
        }
        setContentView(raiz)

        // Boton Atras: Android 13+ usa el sistema nuevo (obligatorio en Android 16); antes, onBackPressed
        if (Build.VERSION.SDK_INT >= 33) {
            onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT) { atras() }
        }

        web.loadData(PANTALLA_CARGANDO, "text/html", "utf-8")
        esperarMotor()

        // Botones de la pantalla bloqueada, la notificacion y los audifonos -> la pantalla de la app
        MotorService.alControl = { accion, valor ->
            runOnUiThread { web.evaluateJavascript("window.alControlMusica && window.alControlMusica('$accion', $valor)", null) }
        }
    }

    override fun onDestroy() {
        MotorService.alControl = null
        MotorService.instancia?.sinPantalla()
        super.onDestroy()
    }

    override fun onStop() {
        super.onStop()
        // El icono de fiesta se cambia con la app en segundo plano y sin musica (algunos celulares cierran la app al cambiarlo)
        if (MotorService.instancia?.estaSonando() != true) IconoFiesta.actualizar(applicationContext)
    }

    override fun onResume() {
        super.onResume()
        actualizador.alVolver()   // por si volvio de dar el permiso de instalar la actualizacion
        // Al volver a la app, la pantalla revisa si hay version nueva (la app nunca se cierra del todo por la musica)
        if (::web.isInitialized) web.evaluateJavascript("window.alVolverApp && window.alVolverApp()", null)
    }

    /** Resultado del dictado por voz de Android: se lo pasa a la pantalla. */
    @Deprecated("Activity simple: sigue funcionando en todas las versiones")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == PEDIDO_FOTO) {
            alElegirFoto?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data))
            alElegirFoto = null
            return
        }
        if (requestCode != PEDIDO_VOZ) return
        val texto = if (resultCode == RESULT_OK)
            data?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)?.firstOrNull().orEmpty() else ""
        web.evaluateJavascript("window.alVoz && window.alVoz(${JSONObject.quote(texto)})", null)
    }

    private fun pedirPermisos() {
        val faltan = mutableListOf<String>()
        if (Build.VERSION.SDK_INT >= 33 && !tiene(Manifest.permission.POST_NOTIFICATIONS)) {
            faltan += Manifest.permission.POST_NOTIFICATIONS
        }
        if (Build.VERSION.SDK_INT <= 29 && !tiene(Manifest.permission.WRITE_EXTERNAL_STORAGE)) {
            faltan += Manifest.permission.WRITE_EXTERNAL_STORAGE   // Android 7 a 10: para guardar descargas
        }
        if (faltan.isNotEmpty()) requestPermissions(faltan.toTypedArray(), 1)
    }

    private fun tiene(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    private fun esperarMotor() {
        Thread {
            while (true) {
                try {
                    Socket().use { it.connect(InetSocketAddress("127.0.0.1", MotorService.PUERTO), 300) }
                    break
                } catch (_: Exception) {
                    Thread.sleep(250)
                }
            }
            runOnUiThread { olvidarCargando = true; web.loadUrl("http://127.0.0.1:${MotorService.PUERTO}/?app=android") }
        }.start()
    }

    private fun salirDePantallaCompleta() {
        pantallaCompleta?.let { raiz.removeView(it) }
        pantallaCompleta = null
        web.visibility = View.VISIBLE
        alSalirDePantallaCompleta?.onCustomViewHidden()
        alSalirDePantallaCompleta = null
        ViewCompat.requestApplyInsets(raiz)
    }

    /** Solo se retrocede dentro de la app (pasos de la pantalla), nunca a la pantalla de "Cargando". */
    private fun puedeVolver(): Boolean {
        if (!web.canGoBack()) return false
        val lista = web.copyBackForwardList()
        val anterior = lista.getItemAtIndex(lista.currentIndex - 1)?.url ?: return false
        return anterior.startsWith("http://127.0.0.1")
    }

    private fun atras() {
        if (pantallaCompleta != null) { salirDePantallaCompleta(); return }
        // Primero la pagina decide (por ejemplo, Ajustes vuelve a la lista o se cierra); si no tiene nada que cerrar, se usa el historial
        if (!::web.isInitialized) { atrasHistorial(); return }
        web.evaluateJavascript("(window.atrasApp && window.atrasApp()) ? 1 : 0") { r -> if (r != "1") atrasHistorial() }
    }

    private fun atrasHistorial() {
        when {
            puedeVolver() -> web.goBack()
            else -> moveTaskToBack(true)   // la musica sigue sonando
        }
    }

    @Deprecated("Solo para Android 12 o anterior")
    override fun onBackPressed() = atras()

    /** Lo que la pantalla (JavaScript) puede pedirle al celular. */
    /** Cada marca trae su propia app de archivos: se prueba de la mas precisa a la mas general. */
    private fun abrirCarpetaEnArchivos(ruta: String) {
        val doc = DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:$ruta")
        val dir = DocumentsContract.Document.MIME_TYPE_DIR
        val intentos = listOf(
            // 1) La app de archivos del celular, directo en la carpeta
            Intent(Intent.ACTION_VIEW).setDataAndType(doc, dir),
            // 2) El explorador de Android (Files / Archivos)
            Intent(Intent.ACTION_VIEW).setDataAndType(doc, dir).setPackage("com.google.android.documentsui"),
            Intent(Intent.ACTION_VIEW).setDataAndType(doc, dir).setPackage("com.android.documentsui"),
            // 3) Al menos la lista de Descargas
            Intent(DownloadManager.ACTION_VIEW_DOWNLOADS),
        )
        for (i in intentos) {
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            if (runCatching { startActivity(i) }.isSuccess) return
        }
    }

    inner class Puente {
        @JavascriptInterface fun marca(): String = Build.MANUFACTURER.lowercase()

        @JavascriptInterface fun androidVersion(): Int = Build.VERSION.SDK_INT

        /** Como se conecta el celular: {"tipo": "wifi" | "datos" | "otro" | "", "kbps": velocidad estimada de bajada, "cobra": si gasta datos}. */
        @JavascriptInterface fun red(): String = runCatching {
            val cm = getSystemService(android.net.ConnectivityManager::class.java)
            val cap = cm.getNetworkCapabilities(cm.activeNetwork)
            val o = JSONObject()
            if (cap == null) return@runCatching o.put("tipo", "").toString()
            val tipo = when {
                cap.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI) ||
                    cap.hasTransport(android.net.NetworkCapabilities.TRANSPORT_ETHERNET) -> "wifi"
                cap.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR) -> "datos"
                else -> "otro"
            }
            o.put("tipo", tipo)
                .put("kbps", cap.linkDownstreamBandwidthKbps)
                .put("cobra", cm.isActiveNetworkMetered)
                .toString()
        }.getOrDefault("{}")

        /** Lo que suena ahora (titulo, artista, portada, segundo, play/pausa) -> pantalla bloqueada y notificacion. */
        @JavascriptInterface fun estadoMusica(json: String) { MotorService.instancia?.actualizar(json) }
        /** El fondo elegido en Ajustes > Apariencia tambien pinta la franja de la hora y de los botones. */
        @JavascriptInterface fun colorFondo(color: String) {
            val c = runCatching { Color.parseColor(color) }.getOrNull() ?: return
            runOnUiThread { raiz.setBackgroundColor(c); if (::web.isInitialized) web.setBackgroundColor(c) }
        }

        /** Copia de seguridad: se guarda en Descargas/MusicaFV/Copias y se abre "Compartir" (WhatsApp, Drive, correo...). */
        @JavascriptInterface fun guardarCopia(texto: String, nombre: String): Boolean {
            if (!Regex("MusicaFV-copia-[0-9-]{10}\\.json").matches(nombre)) return false
            val enDescargas = runCatching {
                val dir = java.io.File(carpetaDescargas(), "Copias").apply { mkdirs() }
                java.io.File(dir, nombre).writeText(texto)
            }.isSuccess
            val paraEnviar = runCatching {
                val dir = java.io.File(cacheDir, "copias").apply { mkdirs(); listFiles()?.forEach { it.delete() } }
                java.io.File(dir, nombre).apply { writeText(texto) }
            }.getOrNull()
            if (paraEnviar != null) runOnUiThread {
                runCatching {
                    val uri = androidx.core.content.FileProvider.getUriForFile(this@MainActivity, "$packageName.archivos", paraEnviar)
                    val enviar = Intent(Intent.ACTION_SEND).apply {
                        type = "application/json"
                        putExtra(Intent.EXTRA_STREAM, uri)
                        putExtra(Intent.EXTRA_SUBJECT, "Mi copia de MusicaFV")
                        addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                    }
                    startActivity(Intent.createChooser(enviar, "Guarda o envía tu copia"))
                }
            }
            return enDescargas || paraEnviar != null
        }

        @JavascriptInterface fun version(): String =
            runCatching { packageManager.getPackageInfo(packageName, 0).versionName ?: "" }.getOrDefault("")

        @JavascriptInterface fun bateriaLibre(): Boolean =
            (getSystemService(POWER_SERVICE) as PowerManager).isIgnoringBatteryOptimizations(packageName)

        /** Abre la ventana de Android: "¿Permitir que MusicaFV funcione en segundo plano?" */
        @SuppressLint("BatteryLife")
        @JavascriptInterface fun pedirBateria() {
            runOnUiThread {
                val i = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName"))
                if (runCatching { startActivity(i) }.isFailure) {
                    runCatching { startActivity(Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)) }
                }
            }
        }

        /** Pantalla completa del video: gira el celular (si el video es horizontal) y esconde las barras de Android. */
        @JavascriptInterface fun pantallaLlena(activar: Boolean, horizontal: Boolean) {
            runOnUiThread {
                val barras = WindowInsetsControllerCompat(window, raiz)
                if (activar) {
                    requestedOrientation = if (horizontal) ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                                           else ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT
                    barras.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
                    barras.hide(WindowInsetsCompat.Type.systemBars())
                } else {
                    requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
                    barras.show(WindowInsetsCompat.Type.systemBars())
                }
                videoLleno = activar
                ViewCompat.requestApplyInsets(raiz)
            }
        }

        /** Abre la carpeta Descargas/MusicaFV/<Canciones|Videos> en la app de archivos del celular. */
        @JavascriptInterface fun abrirCarpeta(tipo: String) {
            val sub = if (tipo == "video") "Videos" else "Canciones"
            runCatching { java.io.File(carpetaDescargas(), sub).mkdirs() }
            runOnUiThread { abrirCarpetaEnArchivos("Download/MusicaFV/$sub") }
        }

        /** Pregunta a GitHub si hay una version nueva (responde con window.alActualizacionAndroid). */
        @JavascriptInterface fun buscarActualizacion() = actualizador.revisar()

        /** Descarga la version nueva y abre el instalador de Android (avance con window.alProgresoApk). */
        @JavascriptInterface fun instalarActualizacion(url: String) = actualizador.instalar(url)

        /** Abre el dictado por voz de Android (no necesita permiso de microfono: lo maneja Android). */
        @JavascriptInterface fun escucharVoz(): Boolean {
            val i = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_PROMPT, "Di el nombre de la canción, el artista o un pedazo de la letra")
                .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
            if (i.resolveActivity(packageManager) == null) return false   // celular sin dictado por voz
            runOnUiThread {
                @Suppress("DEPRECATION")
                if (runCatching { startActivityForResult(i, PEDIDO_VOZ) }.isFailure) {
                    web.evaluateJavascript("window.alVoz && window.alVoz(null)", null)
                }
            }
            return true
        }

        /** Abre el ajuste propio de cada marca para dejar que la app siga activa (inicio automatico). */
        @JavascriptInterface fun abrirAjusteMarca(): Boolean {
            for ((pkg, clase) in AJUSTES_MARCA) {
                val i = Intent().setComponent(ComponentName(pkg, clase)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                if (runCatching { startActivity(i) }.isSuccess) return true
            }
            runCatching {
                startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")))
            }
            return false
        }
    }

    companion object {
        private val FONDO = Color.parseColor("#131318")
        private const val PEDIDO_VOZ = 7
        private const val PEDIDO_FOTO = 8

        /** Pantallas de "inicio automatico / segundo plano" de cada marca (se prueba una por una). */
        private val AJUSTES_MARCA = listOf(
            "com.hihonor.systemmanager" to "com.hihonor.systemmanager.startupmgr.ui.StartupNormalAppListActivity",
            "com.huawei.systemmanager" to "com.huawei.systemmanager.startupmgr.ui.StartupNormalAppListActivity",
            "com.huawei.systemmanager" to "com.huawei.systemmanager.optimize.process.ProtectActivity",
            "com.miui.securitycenter" to "com.miui.permcenter.autostart.AutoStartManagementActivity",
            "com.coloros.safecenter" to "com.coloros.safecenter.permission.startup.StartupAppListActivity",
            "com.coloros.safecenter" to "com.coloros.safecenter.startupapp.StartupAppListActivity",
            "com.oplus.safecenter" to "com.oplus.safecenter.permission.startup.StartupAppListActivity",
            "com.oppo.safe" to "com.oppo.safe.permission.startup.StartupAppListActivity",
            "com.vivo.permissionmanager" to "com.vivo.permissionmanager.activity.BgStartUpManagerActivity",
            "com.iqoo.secure" to "com.iqoo.secure.ui.phoneoptimize.AddWhiteListActivity",
            "com.samsung.android.lool" to "com.samsung.android.sm.battery.ui.BatteryActivity",
            "com.oneplus.security" to "com.oneplus.security.chainlaunch.view.ChainLaunchAppListActivity",
            "com.asus.mobilemanager" to "com.asus.mobilemanager.powersaver.PowerSaverSettings",
            "com.letv.android.letvsafe" to "com.letv.android.letvsafe.AutobootManageActivity",
        )

        private const val PANTALLA_CARGANDO = """
            <html><body style="margin:0;background:#131318;color:#9d9aab;font-family:sans-serif;
            display:flex;align-items:center;justify-content:center;height:100vh">
            <div style="text-align:center"><div style="font-size:22px;font-weight:800;color:#b67cff">MusicaFV</div>
            <div style="margin-top:10px">Encendiendo el motor…</div></div></body></html>
        """
    }
}

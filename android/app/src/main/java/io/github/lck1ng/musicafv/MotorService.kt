package io.github.lck1ng.musicafv

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.os.Build
import android.os.Environment
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import android.os.Process
import android.support.v4.media.MediaMetadataCompat
import android.support.v4.media.session.MediaSessionCompat
import android.support.v4.media.session.PlaybackStateCompat
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject

/**
 * Mantiene vivo el motor (Python + yt-dlp) aunque la pantalla se apague o se cambie de app.
 * El motor atiende en 127.0.0.1:8765 igual que en la PC. Funciona de Android 7 a Android 16.
 *
 * Tambien pone los controles de musica (como cualquier reproductor) en la notificacion,
 * en la pantalla bloqueada, en los audifonos Bluetooth y en el reloj/auto.
 */
class MotorService : Service() {

    companion object {
        const val PUERTO = 8765
        const val CANAL = "reproduccion"
        const val SALIR = "io.github.lck1ng.musicafv.SALIR"
        const val CONTROL = "io.github.lck1ng.musicafv.CONTROL"
        @Volatile var encendido = false
        @Volatile var instancia: MotorService? = null
        /** Lo pone la pantalla: recibe "play", "pause", "sig", "ant", "ir" (con milisegundos), "mas10", "menos10". */
        @Volatile var alControl: ((String, Long) -> Unit)? = null
    }

    private var bloqueo: PowerManager.WakeLock? = null
    private lateinit var sesion: MediaSessionCompat
    private val principal = Handler(Looper.getMainLooper())

    // Lo que suena ahora (lo manda la pantalla)
    private var hayCancion = false
    private var titulo = ""
    private var artista = ""
    private var sonando = false
    fun estaSonando() = hayCancion && sonando
    private var cargando = false
    private var enVivo = false
    private var duracionMs = 0L
    private var posicionMs = 0L
    private var urlPortada = ""
    private var portada: Bitmap? = null
    private var enPrimerPlano = true

    override fun onCreate() {
        super.onCreate()
        instancia = this
        if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager::class.java).createNotificationChannel(
                NotificationChannel(CANAL, "Reproducción", NotificationManager.IMPORTANCE_LOW).apply {
                    setShowBadge(false)
                    lockscreenVisibility = Notification.VISIBILITY_PUBLIC
                },
            )
        }
        crearSesion()
        val tipo = if (Build.VERSION.SDK_INT >= 29) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK else 0
        ServiceCompat.startForeground(this, 1, notificacion(), tipo)

        bloqueo = (getSystemService(POWER_SERVICE) as PowerManager)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "MusicaFV:motor").apply { acquire() }

        if (!encendido) {
            encendido = true
            if (!Python.isStarted()) Python.start(AndroidPlatform(this))
            // Lo descargado va a Descargas/MusicaFV/Canciones y Descargas/MusicaFV/Videos
            val raiz = carpetaDescargas()
            Thread({
                Python.getInstance().getModule("android_main").callAttr(
                    "iniciar", filesDir.absolutePath, cacheDir.absolutePath,
                    "$raiz/Canciones", "$raiz/Videos", PUERTO,
                )
            }, "motor").start()
        }
    }

    /** La "sesion de musica" de Android: es lo que muestran la pantalla bloqueada, los audifonos y el reloj. */
    private fun crearSesion() {
        sesion = MediaSessionCompat(this, "MusicaFV").apply {
            setCallback(object : MediaSessionCompat.Callback() {
                override fun onPlay() = control("play")
                override fun onPause() = control("pause")
                override fun onStop() = control("pause")
                override fun onSkipToNext() = control("sig")
                override fun onSkipToPrevious() = control("ant")
                override fun onFastForward() = control("mas10")
                override fun onRewind() = control("menos10")
                override fun onSeekTo(pos: Long) {
                    posicionMs = pos
                    publicar(false)
                    control("ir", pos)
                }
                override fun onCustomAction(action: String?, extras: android.os.Bundle?) {
                    if (action == "cerrar") cerrarTodo()
                }
            })
            setSessionActivity(abrirApp())
        }
    }

    private fun control(accion: String, valor: Long = 0) {
        val fn = alControl
        if (fn != null) fn(accion, valor)
        else if (accion == "play") runCatching {   // la pantalla no esta: abrir la app
            startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        }
    }

    /** La pantalla avisa que cambio algo (cancion, play/pausa, segundo). Llega desde el hilo de JavaScript. */
    fun actualizar(json: String) {
        val o = runCatching { JSONObject(json) }.getOrNull() ?: return
        principal.post {
            val nuevaPortada = o.optString("portada")
            hayCancion = o.optString("titulo").isNotEmpty()
            titulo = o.optString("titulo")
            artista = o.optString("artista")
            sonando = o.optBoolean("sonando")
            cargando = o.optBoolean("cargando")
            enVivo = o.optBoolean("enVivo")
            duracionMs = (o.optDouble("duracion", 0.0) * 1000).toLong().coerceAtLeast(0)
            posicionMs = (o.optDouble("posicion", 0.0) * 1000).toLong().coerceAtLeast(0)
            if (nuevaPortada != urlPortada) {
                urlPortada = nuevaPortada
                portada = null
                if (nuevaPortada.startsWith("https://")) bajarPortada(nuevaPortada)
            }
            if (!hayCancion) quitarCancion() else publicar(true)
        }
    }

    /** Se quito la cancion (la X del mini reproductor): sin musica no queda notificacion pegada. */
    private fun quitarCancion() {
        sonando = false
        cargando = false
        urlPortada = ""
        portada = null
        if (sesion.isActive) sesion.isActive = false
        enPrimerPlano = false
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
        getSystemService(NotificationManager::class.java).cancel(1)
    }

    /** La pantalla se cerro (la musica se corta con ella): se cierra todo, sin dejar la notificacion pegada. */
    fun sinPantalla() = principal.post {
        sonando = false
        cargando = false
        if (hayCancion) cerrarTodo()
    }

    private fun bajarPortada(url: String) {
        Thread {
            val foto = runCatching {
                val c = URL(url).openConnection() as HttpURLConnection
                c.connectTimeout = 8000
                c.readTimeout = 8000
                c.inputStream.use { BitmapFactory.decodeStream(it) }
            }.getOrNull() ?: return@Thread
            principal.post {
                if (url == urlPortada) {
                    portada = foto
                    publicar(true)
                }
            }
        }.start()
    }

    private fun publicar(conMetadatos: Boolean) {
        if (!hayCancion) return
        if (conMetadatos) {
            val m = MediaMetadataCompat.Builder()
                .putString(MediaMetadataCompat.METADATA_KEY_TITLE, titulo)
                .putString(MediaMetadataCompat.METADATA_KEY_ARTIST, artista)
                .putString(MediaMetadataCompat.METADATA_KEY_DISPLAY_TITLE, titulo)
                .putString(MediaMetadataCompat.METADATA_KEY_DISPLAY_SUBTITLE, artista)
            if (!enVivo && duracionMs > 0) m.putLong(MediaMetadataCompat.METADATA_KEY_DURATION, duracionMs)
            portada?.let { m.putBitmap(MediaMetadataCompat.METADATA_KEY_ALBUM_ART, it) }
            sesion.setMetadata(m.build())
        }
        var acciones = PlaybackStateCompat.ACTION_PLAY or PlaybackStateCompat.ACTION_PAUSE or
            PlaybackStateCompat.ACTION_PLAY_PAUSE or PlaybackStateCompat.ACTION_STOP or
            PlaybackStateCompat.ACTION_SKIP_TO_NEXT or PlaybackStateCompat.ACTION_SKIP_TO_PREVIOUS
        if (!enVivo) acciones = acciones or PlaybackStateCompat.ACTION_SEEK_TO or
            PlaybackStateCompat.ACTION_FAST_FORWARD or PlaybackStateCompat.ACTION_REWIND
        val estado = when {
            cargando -> PlaybackStateCompat.STATE_BUFFERING
            sonando -> PlaybackStateCompat.STATE_PLAYING
            else -> PlaybackStateCompat.STATE_PAUSED
        }
        sesion.setPlaybackState(
            PlaybackStateCompat.Builder()
                .setActions(acciones)
                .setState(estado, if (enVivo) PlaybackStateCompat.PLAYBACK_POSITION_UNKNOWN else posicionMs,
                    if (sonando && !cargando) 1f else 0f)
                .addCustomAction(PlaybackStateCompat.CustomAction.Builder("cerrar", "Cerrar", R.drawable.ic_cerrar).build())
                .build(),
        )
        if (!sesion.isActive) sesion.isActive = true
        ponerNotificacion(conMetadatos)
    }

    /**
     * Sonando: notificacion fija (Android no corta la musica).
     * En pausa: se puede deslizar para quitarla, y al quitarla se cierra todo (como la X).
     */
    private fun ponerNotificacion(siempre: Boolean) {
        val activa = sonando || cargando
        if (activa && !enPrimerPlano) {
            enPrimerPlano = true
            val tipo = if (Build.VERSION.SDK_INT >= 29) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK else 0
            runCatching { ServiceCompat.startForeground(this, 1, notificacion(), tipo) }
                .onFailure { getSystemService(NotificationManager::class.java).notify(1, notificacion()) }
            return
        }
        if (!activa && enPrimerPlano) {
            enPrimerPlano = false
            ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_DETACH)
            getSystemService(NotificationManager::class.java).notify(1, notificacion())
            return
        }
        if (siempre) getSystemService(NotificationManager::class.java).notify(1, notificacion())
    }

    /** El usuario cerro la app desde "Recientes" (la deslizo): se apaga la musica y la notificacion. */
    override fun onTaskRemoved(rootIntent: Intent?) {
        cerrarTodo()
        super.onTaskRemoved(rootIntent)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            SALIR -> cerrarTodo()
            CONTROL -> {
                val accion = intent.getStringExtra("accion").orEmpty()
                if (accion == "playpausa") control(if (sonando || cargando) "pause" else "play") else control(accion)
            }
        }
        return START_STICKY
    }

    private fun cerrarTodo() {
        sesion.isActive = false
        ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
        stopSelf()
        IconoFiesta.actualizar(applicationContext)   // al cerrar del todo tambien se pone el icono de la fiesta
        Process.killProcess(Process.myPid())   // cierra todo: pantalla y motor
    }

    private val flagsPI = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT

    private fun abrirApp() = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), flagsPI)

    private fun boton(codigo: Int, accion: String) = PendingIntent.getService(
        this, codigo, Intent(this, MotorService::class.java).setAction(CONTROL).putExtra("accion", accion), flagsPI,
    )

    private fun notificacion(): Notification {
        val salir = PendingIntent.getService(this, 1, Intent(this, MotorService::class.java).setAction(SALIR), flagsPI)
        val n = NotificationCompat.Builder(this, CANAL)
            .setSmallIcon(R.drawable.ic_nota)
            .setContentIntent(abrirApp())
            .setOngoing(!hayCancion || sonando || cargando)
            .setDeleteIntent(salir)
            .setShowWhen(false)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
        if (!hayCancion) {
            return n.setContentTitle("MusicaFV")
                .setContentText("Listo para sonar")
                .setCategory(NotificationCompat.CATEGORY_SERVICE)
                .addAction(0, "Cerrar", salir)
                .build()
        }
        val pausar = sonando || cargando
        return n.setContentTitle(titulo)
            .setContentText(artista)
            .setLargeIcon(portada)
            .setCategory(NotificationCompat.CATEGORY_TRANSPORT)
            .addAction(R.drawable.ic_anterior, "Anterior", boton(10, "ant"))
            .addAction(if (pausar) R.drawable.ic_pausa else R.drawable.ic_play, if (pausar) "Pausa" else "Reproducir", boton(11, "playpausa"))
            .addAction(R.drawable.ic_siguiente, "Siguiente", boton(12, "sig"))
            .addAction(R.drawable.ic_cerrar, "Cerrar", salir)
            .setStyle(
                androidx.media.app.NotificationCompat.MediaStyle()
                    .setMediaSession(sesion.sessionToken)
                    .setShowActionsInCompactView(0, 1, 2),
            )
            .build()
    }

    override fun onDestroy() {
        instancia = null
        runCatching { sesion.release() }
        bloqueo?.let { if (it.isHeld) it.release() }
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}

/** Carpeta "MusicaFV" dentro de Descargas (Download) del celular. */
@Suppress("DEPRECATION")
fun carpetaDescargas() =
    java.io.File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "MusicaFV")

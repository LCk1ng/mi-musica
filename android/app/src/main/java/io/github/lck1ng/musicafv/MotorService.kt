package io.github.lck1ng.musicafv

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Environment
import android.os.IBinder
import android.os.PowerManager
import android.os.Process
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform

/**
 * Mantiene vivo el motor (Python + yt-dlp) aunque la pantalla se apague o se cambie de app.
 * El motor atiende en 127.0.0.1:8765 igual que en la PC. Funciona de Android 7 a Android 16.
 */
class MotorService : Service() {

    companion object {
        const val PUERTO = 8765
        const val CANAL = "reproduccion"
        const val SALIR = "io.github.lck1ng.musicafv.SALIR"
        @Volatile var encendido = false
    }

    private var bloqueo: PowerManager.WakeLock? = null

    override fun onCreate() {
        super.onCreate()
        if (Build.VERSION.SDK_INT >= 26) {
            getSystemService(NotificationManager::class.java).createNotificationChannel(
                NotificationChannel(CANAL, "Reproducción", NotificationManager.IMPORTANCE_LOW),
            )
        }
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

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == SALIR) {
            ServiceCompat.stopForeground(this, ServiceCompat.STOP_FOREGROUND_REMOVE)
            stopSelf()
            Process.killProcess(Process.myPid())   // cierra todo: pantalla y motor
        }
        return START_STICKY
    }

    private fun notificacion(): Notification {
        val flags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        val abrir = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), flags)
        val salir = PendingIntent.getService(
            this, 1, Intent(this, MotorService::class.java).setAction(SALIR), flags,
        )
        return NotificationCompat.Builder(this, CANAL)
            .setSmallIcon(R.drawable.ic_nota)
            .setContentTitle("MusicaFV")
            .setContentText("Listo para sonar")
            .setContentIntent(abrir)
            .setOngoing(true)
            .setPriority(NotificationCompat.PRIORITY_LOW)
            .setCategory(NotificationCompat.CATEGORY_SERVICE)
            .addAction(0, "Cerrar", salir)
            .build()
    }

    override fun onDestroy() {
        bloqueo?.let { if (it.isHeld) it.release() }
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}

/** Carpeta "MusicaFV" dentro de Descargas (Download) del celular. */
@Suppress("DEPRECATION")
fun carpetaDescargas() =
    java.io.File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS), "MusicaFV")

package io.github.lck1ng.musicafv

import android.content.ComponentName
import android.content.Context
import android.content.pm.PackageManager
import java.util.Calendar

/**
 * El icono de la app en el celular se decora en cada fiesta (las mismas fechas que el logo de adentro, en index.html).
 * El AndroidManifest trae un "acceso" (activity-alias) por icono y aqui se deja encendido solo el que toca hoy.
 * Se cambia cuando la app queda en segundo plano y sin musica, porque algunos celulares cierran la app al cambiar el icono.
 */
object IconoFiesta {
    private val FIESTAS = listOf("navidad", "anionuevo", "sanvalentin", "madre", "padre", "patrias", "halloween", "musica")

    /** El n-esimo domingo del mes (mes: 1-12). */
    private fun domingo(anio: Int, mes: Int, n: Int): Int {
        val c = Calendar.getInstance().apply { clear(); set(anio, mes - 1, 1) }
        val primerDomingo = 1 + (Calendar.SUNDAY - c.get(Calendar.DAY_OF_WEEK) + 7) % 7
        return primerDomingo + (n - 1) * 7
    }

    fun deHoy(hoy: Calendar = Calendar.getInstance()): String? {
        val m = hoy.get(Calendar.MONTH) + 1
        val d = hoy.get(Calendar.DAY_OF_MONTH)
        val a = hoy.get(Calendar.YEAR)
        fun cerca(dia: Int) = d in (dia - 2)..dia   // los 2 dias antes y el mismo dia
        return when {
            (m == 12 && d >= 31) || (m == 1 && d <= 2) -> "anionuevo"
            m == 12 || (m == 1 && d <= 6) -> "navidad"
            m == 2 && d in 12..15 -> "sanvalentin"
            m == 5 && cerca(domingo(a, 5, 2)) -> "madre"
            m == 6 && cerca(domingo(a, 6, 3)) -> "padre"
            m == 7 && d in 26..29 -> "patrias"
            (m == 10 && d >= 29) || (m == 11 && d == 1) -> "halloween"
            m == 11 && d == 22 -> "musica"
            else -> null
        }
    }

    private fun alias(ctx: Context, nombre: String) =
        ComponentName(ctx, "${ctx.packageName}.Icono${nombre.replaceFirstChar { it.uppercase() }}")

    /** Enciende el icono de hoy y apaga los demas (solo si hace falta cambiar algo). */
    fun actualizar(ctx: Context) {
        try {
            val pm = ctx.packageManager
            val hoy = deHoy() ?: "normal"
            val todos = listOf("normal") + FIESTAS
            fun encendido(n: String): Boolean {
                val estado = pm.getComponentEnabledSetting(alias(ctx, n))
                return if (estado == PackageManager.COMPONENT_ENABLED_STATE_DEFAULT) n == "normal" else estado == PackageManager.COMPONENT_ENABLED_STATE_ENABLED
            }
            if (encendido(hoy) && todos.none { it != hoy && encendido(it) }) return
            // Primero se enciende el nuevo (para que nunca quede la app sin icono) y luego se apagan los otros
            pm.setComponentEnabledSetting(alias(ctx, hoy), PackageManager.COMPONENT_ENABLED_STATE_ENABLED, PackageManager.DONT_KILL_APP)
            for (n in todos) if (n != hoy) {
                pm.setComponentEnabledSetting(alias(ctx, n), PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP)
            }
        } catch (_: Exception) {
            // Si el celular no deja cambiar el icono, se queda el que estaba: la app sigue igual
        }
    }
}

import groovy.json.JsonSlurper

plugins {
    id("com.android.application")
    id("com.chaquo.python")
}

// La version sale del mismo version.json que usa la PC (asi PC y celular van juntos)
@Suppress("UNCHECKED_CAST")
val infoVersion = JsonSlurper().parse(rootProject.file("../version.json")) as Map<String, Any>
val nombreVersion = infoVersion["version"] as String
val codigoVersion = nombreVersion.split(".").map { it.toInt() }.let { it[0] * 10000 + it[1] * 100 + it[2] }

android {
    namespace = "io.github.lck1ng.musicafv"
    compileSdk = 37

    defaultConfig {
        applicationId = "io.github.lck1ng.musicafv"
        minSdk = 24   // Android 7.0 en adelante
        targetSdk = 37
        versionCode = codigoVersion
        versionName = nombreVersion
    }

    // Dos versiones: "normal" (64 bits, casi todos los celulares) y "bits32" (celulares economicos de 32 bits).
    // Python 3.12+ ya no existe para 32 bits, por eso esa usa Python 3.11.
    buildFeatures { buildConfig = true }   // BuildConfig.FLAVOR: para bajar la APK correcta al actualizar

    flavorDimensions += "abi"
    productFlavors {
        create("normal") {
            dimension = "abi"
            ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
        }
        create("bits32") {
            dimension = "abi"
            ndk { abiFilters += listOf("armeabi-v7a", "x86") }
        }
    }

    // Clave de firma: vive FUERA del proyecto (~/.gradle/gradle.properties). Sin la misma clave,
    // Android no deja actualizar la app instalada.
    signingConfigs {
        create("musicafv") {
            val archivo = providers.gradleProperty("MUSICAFV_FIRMA_ARCHIVO").orNull
            if (archivo != null) {
                storeFile = file(archivo)
                storePassword = providers.gradleProperty("MUSICAFV_FIRMA_CLAVE").get()
                keyAlias = "musicafv"
                keyPassword = providers.gradleProperty("MUSICAFV_FIRMA_CLAVE").get()
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("musicafv")
        }
    }
}

// Los archivos compartidos con la PC (motor y pantalla) se copian al armar la APK
val copiarCompartido = tasks.register<Sync>("copiarCompartido") {
    from(rootProject.file("..")) {
        include("server.py", "importar.py", "actualizador.py", "version.json", "actualizar.json", "static/**")
    }
    into(layout.buildDirectory.dir("compartido"))
}
tasks.configureEach {
    if (name.contains("PythonSources") || name.contains("PythonRequirements")) dependsOn(copiarCompartido)
}

// Respaldo: cada APK armada se copia a una carpeta por version (nunca se borran solas).
// Solo si se activa en ~/.gradle/gradle.properties con MUSICAFV_RESPALDO_APK=<carpeta> (no va en GitHub).
val carpetaRespaldo = providers.gradleProperty("MUSICAFV_RESPALDO_APK").orNull
if (carpetaRespaldo != null) {
    for ((sabor, nombre) in listOf("normal" to "MusicaFV-Android", "bits32" to "MusicaFV-Android-32bits")) {
        val Sabor = sabor.replaceFirstChar { it.uppercase() }
        val respaldar = tasks.register<Copy>("respaldar${Sabor}Apk") {
            from(layout.buildDirectory.file("outputs/apk/$sabor/release/app-$sabor-release.apk"))
            into(File(carpetaRespaldo, "v$nombreVersion"))
            rename { "$nombre-$nombreVersion.apk" }
        }
        tasks.matching { it.name == "assemble${Sabor}Release" }.configureEach { finalizedBy(respaldar) }
    }
}

chaquopy {
    defaultConfig {
        pip {
            install("yt-dlp")
            install("flask")
            install("waitress")
            install("mutagen")
            install("certifi")
        }
    }
    // Las rutas de Python de esta PC viven en ~/.gradle/gradle.properties (no en el proyecto)
    productFlavors {
        getByName("normal") {
            version = "3.15"
            buildPython(providers.gradleProperty("MUSICAFV_PYTHON_315").getOrElse("python3.15"))
        }
        getByName("bits32") {
            version = "3.11"
            buildPython(providers.gradleProperty("MUSICAFV_PYTHON_311").getOrElse("python3.11"))
        }
    }
    sourceSets {
        getByName("main") {
            srcDir("src/main/python")
            srcDir(layout.buildDirectory.dir("compartido"))
        }
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.19.1")
    implementation("androidx.media:media:1.8.0")
    implementation("androidx.webkit:webkit:1.18.0")
}

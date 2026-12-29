plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

val gdxVersion = "1.13.1"
val natives: Configuration by configurations.creating

android {
    namespace = "com.oussama.zipplop"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.oussama.zipplop"
        minSdk = 21
        targetSdk = 35
        versionCode = 3
        versionName = "0.3"
    }
    signingConfigs {
        getByName("debug") {
            storeFile = file("debug.keystore")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
    sourceSets["main"].jniLibs.srcDir("libs")
}

dependencies {
    implementation("com.badlogicgames.gdx:gdx:$gdxVersion")
    implementation("com.badlogicgames.gdx:gdx-backend-android:$gdxVersion")
    listOf("armeabi-v7a", "arm64-v8a", "x86", "x86_64").forEach {
        natives("com.badlogicgames.gdx:gdx-platform:$gdxVersion:natives-$it")
    }
}

// Unpack the libGDX native libraries into app/libs/<abi>
val copyNatives by tasks.registering {
    doLast {
        natives.files.forEach { jar ->
            val abi = jar.name.substringAfter("natives-").removeSuffix(".jar")
            copy {
                from(zipTree(jar))
                into(layout.projectDirectory.dir("libs/$abi"))
                include("*.so")
            }
        }
    }
}

tasks.matching { it.name.startsWith("merge") && it.name.endsWith("JniLibFolders") }
    .configureEach { dependsOn(copyNatives) }

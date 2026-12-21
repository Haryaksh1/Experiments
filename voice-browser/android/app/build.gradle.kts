plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.haryaksh.voicebrowser"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.haryaksh.voicebrowser"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "4.0-beta"
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    testImplementation("junit:junit:4.13.2")
}

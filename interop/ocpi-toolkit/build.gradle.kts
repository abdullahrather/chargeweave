plugins {
    kotlin("jvm") version "2.2.20"
    application
}

repositories { mavenCentral() }

dependencies {
    implementation("com.izivia:ocpi-2-2-1:1.3.3")
    implementation("com.izivia:ocpi-2-2-1-jackson:1.3.3")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.20.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.10.2")
}

kotlin {
    jvmToolchain(21)
    sourceSets.main { kotlin.srcDir("src") }
}

application { mainClass = "MainKt" }

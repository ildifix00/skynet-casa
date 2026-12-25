# Strumenti per creare l'app, tutti in una sola cartella. Uso: SKYNET_ANDROID=/percorso/strumenti source ambiente.sh
R=${SKYNET_ANDROID:?indica la cartella con jdk, sdk e gradle}
export JAVA_HOME=$R/jdk ANDROID_HOME=$R/sdk ANDROID_USER_HOME=$R/android-home GRADLE_USER_HOME=$R/gradle-home
export PATH="$R/jdk/bin:$R/gradle/bin:$R/sdk/platform-tools:$PATH"

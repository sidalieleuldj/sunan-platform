# Sunan pour Android (coquille Chrome)

Petite application Android qui ouvre l'app Streamlit hébergée dans Chrome
(Trusted Web Activity, bibliothèque `androidbrowserhelper` de Google).
La connexion Google et les téléchargements (rapport PDF, rappel .ics) passent par Chrome ;
chaque mise à jour de l'app Streamlit apparaît directement dans l'application.

## Construire l'APK

Il faut le SDK Android (plateforme 35, build-tools 35) et Java 17 ou plus.

```bash
cd android
gradle assembleDebug   # adresse lue dans gradle.properties (sunanUrl)
# APK : app/build/outputs/apk/debug/app-debug.apk
```

L'APK debug s'installe directement sur un téléphone (autoriser les sources inconnues).
Pour une version signée (Play Store), définir `SUNAN_KEYSTORE`, `SUNAN_KEYSTORE_PASSWORD`,
`SUNAN_KEY_ALIAS`, `SUNAN_KEY_PASSWORD`, puis `gradle assembleRelease`.

## Barre d'adresse

Chrome masque sa barre d'adresse seulement si le site publie `/.well-known/assetlinks.json`
avec l'empreinte de la clé de signature. Streamlit Community Cloud ne permet pas de servir ce fichier,
donc la barre reste visible sur un domaine `*.streamlit.app`.

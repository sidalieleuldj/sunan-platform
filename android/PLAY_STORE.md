# Publier Sunan sur Google Play

## Ce que le dépôt fournit déjà

- **AAB signé** : construit sur GitHub Actions (workflow « Android APK ») dès que les quatre secrets
  de la clé de signature existent ; artefact `sunan-aab-play-store`. Le numéro de version augmente à chaque construction.
- **Cible Android 16 (API 36)** : exigée par Google Play pour les nouvelles apps depuis le 31 août 2026.
- **Fiche** (dossier `android/store/`) : icône 512 × 512, bannière 1024 × 500, une capture de téléphone.
  Google demande au moins **2 captures de téléphone** : à prendre sur le téléphone avec l'app installée.
- **Politique de confidentialité** : la page `?page=privacy` de l'app Streamlit, à donner comme adresse dans la Play Console.

## Créer la clé d'envoi (une seule fois, sur votre ordinateur)

Il faut Java (ou Android Studio, menu *Build > Generate Signed Bundle*, qui crée aussi une clé).

```bash
keytool -genkeypair -v -keystore sunan-upload.keystore -alias sunan -keyalg RSA -keysize 2048 -validity 10000
```

Gardez ce fichier et ses mots de passe en lieu sûr : sans eux, plus de mises à jour avec cette clé
(Google peut la réinitialiser si vous activez la signature des apps par Google Play, proposée par défaut).
Ne mettez jamais ce fichier dans le dépôt (le `.gitignore` exclut `*.keystore`).

Encoder le fichier en base64 :

```powershell
# Windows (PowerShell) : copie le résultat dans le presse-papiers
[Convert]::ToBase64String([IO.File]::ReadAllBytes("sunan-upload.keystore")) | Set-Clipboard
```

```bash
# Linux / macOS
base64 -w0 sunan-upload.keystore
```

Puis, sur GitHub : *Settings > Secrets and variables > Actions > New repository secret*, créer :

| Secret | Valeur |
|---|---|
| `SUNAN_KEYSTORE_BASE64` | le texte base64 du fichier |
| `SUNAN_KEYSTORE_PASSWORD` | le mot de passe du keystore |
| `SUNAN_KEY_ALIAS` | `sunan` |
| `SUNAN_KEY_PASSWORD` | le mot de passe de la clé |

Relancer ensuite le workflow « Android APK » (onglet *Actions > Android APK > Run workflow*).

## Points qui peuvent bloquer chez Google

1. **Apps qui ne font qu'ouvrir un site** : Google retire les apps qui se contentent d'afficher un site
   sans rien apporter de plus (« webview spam »). Sunan est votre propre service avec de vraies fonctions
   (suivi, rapports, groupes), ce qui joue en sa faveur, mais un examinateur peut quand même juger
   qu'il s'agit d'un simple site. La description doit montrer ce que l'app fait.
2. **Barre d'adresse** : Chrome la masque seulement si le site publie `/.well-known/assetlinks.json`.
   Streamlit Community Cloud ne permet pas de servir ce fichier ; il faudrait un nom de domaine à vous
   placé devant l'app. Sans cela, la barre reste visible : ce n'est pas un motif de refus, mais l'app paraît moins finie.
3. **Nouveau compte personnel** : avant la mise en production, un **test fermé avec au moins 12 testeurs
   inscrits pendant 14 jours de suite** est obligatoire (comptes personnels créés après le 13 novembre 2023).
4. **Formulaires de la Play Console** : sécurité des données (l'app utilise la connexion Google et
   enregistre des noms et mesures dans Google Sheets), classification du contenu, public cible, politique de confidentialité.
5. **Réveil du site** : l'app Streamlit gratuite s'endort après une période sans visite ; la première ouverture
   peut alors montrer la page de réveil de Streamlit, ce qu'un examinateur peut prendre pour un écran cassé.

App de código abierto que no está en el catálogo, con el paquete medido en el APK.

| | |
| :-- | :-- |
| Paquete medido en el APK | `org.thoughtcrime.securesms` |
| Repositorio | https://github.com/signalapp/signal-android |
| Estrellas al medir | — |
| Versión medida | v8.37.3 |
| Arquitecturas del APK | arm64-v8a, armeabi-v7a, x86, x86_64 |
| SHA-256 del APK descargado | `0ac3e42d7b6c74acf3275924556d6350515ac0707fdbcea2cfc2b8c95cfb3c96` |
| Digest de la API coincide | sí |
| Firma | v1=sí · v2=sí · v3=sí |
| Veredicto del banco | APTO |

Comprobado antes de enviarlo:

- El `packageName` **no está en ninguna ficha** del catálogo (1500 paquetes distintos): no está.
- El APK se descargó de la release del repositorio y su SHA-256 coincide con el `digest` que publica la API.
- La release se eligió por arquitectura (arm64), no por tamaño: el adjunto más pequeño no siempre es el instalable.
- La licencia y la fecha del último empujón están en el informe de auditoría.

«APTO» no significa «funciona»: significa que es un APK, que trae manifiesto, que está firmado y que
su paquete es el que dice. No lo he ejecutado.

```json
[
  {
    "id": "signal",
    "name": "Signal",
    "description": "Signal: aplicación Android de código abierto.",
    "icon": "",
    "version": "Latest",
    "latestVersion": "Latest",
    "downloadUrl": "#",
    "repoUrl": "https://github.com/signalapp/signal-android",
    "githubRepo": "signalapp/signal-android",
    "gitlabRepo": "",
    "gitlabDomain": "",
    "packageName": "org.thoughtcrime.securesms",
    "category": "Social",
    "platform": "Android",
    "size": "111.0 MB",
    "author": "signalapp",
    "officialSite": "https://github.com/signalapp/signal-android#readme",
    "screenshots": [],
    "releaseKeyword": "apk"
  }
]
```

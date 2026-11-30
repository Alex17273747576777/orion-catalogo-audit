App de código abierto que no está en el catálogo, con el paquete medido en el APK.

| | |
| :-- | :-- |
| Paquete medido en el APK | `org.getlantern.lantern` |
| Repositorio | https://github.com/getlantern/lantern |
| Estrellas al medir | 16978 |
| Versión medida | v11.0.0 |
| Arquitecturas del APK | arm64-v8a |
| SHA-256 del APK descargado | `8c9df61466acf11e082aff0750fa1fcbbf17c56cd72caa99e66f49d85d5b08a7` |
| Digest de la API coincide | sí |
| Firma | v1=no · v2=sí · v3=no |
| Veredicto del banco | APTO (solo arm64-v8a) |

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
    "id": "lantern",
    "name": "Lantern",
    "description": "Open-source VPN for speed, privacy, and censorship circumvention. Free to download on Android, iOS, Windows, macOS, and Linux.",
    "icon": "https://avatars.githubusercontent.com/u/624178?v=4",
    "version": "Latest",
    "latestVersion": "Latest",
    "downloadUrl": "#",
    "repoUrl": "https://github.com/getlantern/lantern",
    "githubRepo": "getlantern/lantern",
    "gitlabRepo": "",
    "gitlabDomain": "",
    "packageName": "org.getlantern.lantern",
    "category": "Utility",
    "platform": "Android",
    "size": "52.6 MB",
    "author": "getlantern",
    "officialSite": "https://github.com/getlantern/lantern#readme",
    "screenshots": [],
    "releaseKeyword": "apk"
  }
]
```

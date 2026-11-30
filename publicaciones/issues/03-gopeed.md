App de código abierto que no está en el catálogo, con el paquete medido en el APK.

| | |
| :-- | :-- |
| Paquete medido en el APK | `com.gopeed.gopeed` |
| Repositorio | https://github.com/gopeedlab/gopeed |
| Estrellas al medir | 28174 |
| Versión medida | v2.0.0 |
| Arquitecturas del APK | arm64-v8a, armeabi-v7a, x86_64 |
| SHA-256 del APK descargado | `8004870f301c0684f38dbb6f62fdb749670ba1eeb720b90cef78713b180ea1ab` |
| Digest de la API coincide | sí |
| Firma | v1=no · v2=sí · v3=no |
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
    "id": "gopeed",
    "name": "Gopeed",
    "description": "A fast, modern download manager for HTTP, BitTorrent, Magnet, HlS(m3u8), FTP and ed2k. Cross-platform, built with Golang and Flutter.",
    "icon": "https://avatars.githubusercontent.com/u/125134399?v=4",
    "version": "Latest",
    "latestVersion": "Latest",
    "downloadUrl": "#",
    "repoUrl": "https://github.com/gopeedlab/gopeed",
    "githubRepo": "gopeedlab/gopeed",
    "gitlabRepo": "",
    "gitlabDomain": "",
    "packageName": "com.gopeed.gopeed",
    "category": "Utility",
    "platform": "Android",
    "size": "101.3 MB",
    "author": "GopeedLab",
    "officialSite": "https://github.com/gopeedlab/gopeed#readme",
    "screenshots": [],
    "releaseKeyword": "apk"
  }
]
```

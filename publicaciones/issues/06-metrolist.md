App de código abierto que no está en el catálogo, con el paquete medido en el APK.

| | |
| :-- | :-- |
| Paquete medido en el APK | `com.metrolist.music` |
| Repositorio | https://github.com/metrolistgroup/metrolist |
| Estrellas al medir | 15425 |
| Versión medida | v14.0.1 |
| Arquitecturas del APK | arm64-v8a, armeabi-v7a, x86, x86_64 |
| SHA-256 del APK descargado | `b19178163a6f76166b1f7779b8d84533285591aaed170ddc20dee2d2ffe07599` |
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
    "id": "metrolist",
    "name": "Metrolist",
    "description": "Material Design YouTube Music client for Android, iOS and desktop",
    "icon": "https://avatars.githubusercontent.com/u/260068764?v=4",
    "version": "Latest",
    "latestVersion": "Latest",
    "downloadUrl": "#",
    "repoUrl": "https://github.com/metrolistgroup/metrolist",
    "githubRepo": "metrolistgroup/metrolist",
    "gitlabRepo": "",
    "gitlabDomain": "",
    "packageName": "com.metrolist.music",
    "category": "Music",
    "platform": "Android",
    "size": "12.8 MB",
    "author": "MetrolistGroup",
    "officialSite": "https://github.com/metrolistgroup/metrolist#readme",
    "screenshots": [],
    "releaseKeyword": "apk"
  }
]
```

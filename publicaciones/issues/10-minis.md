App de código abierto que no está en el catálogo, con el paquete medido en el APK.

| | |
| :-- | :-- |
| Paquete medido en el APK | `com.openminis.app` |
| Repositorio | https://github.com/openminis/openminis |
| Estrellas al medir | — |
| Versión medida | 1.15 |
| Arquitecturas del APK | arm64-v8a |
| SHA-256 del APK descargado | `bff37aefd97c826b88c5b4bca0531baa4ee1e93748b85334295d43d9f0cb171d` |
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
    "id": "minis",
    "name": "Minis",
    "description": "Minis: aplicación Android de código abierto.",
    "icon": "",
    "version": "Latest",
    "latestVersion": "Latest",
    "downloadUrl": "#",
    "repoUrl": "https://github.com/openminis/openminis",
    "githubRepo": "openminis/openminis",
    "gitlabRepo": "",
    "gitlabDomain": "",
    "packageName": "com.openminis.app",
    "category": "Utility",
    "platform": "Android",
    "size": "42.7 MB",
    "author": "openminis",
    "officialSite": "https://github.com/openminis/openminis#readme",
    "screenshots": [],
    "releaseKeyword": "apk"
  }
]
```

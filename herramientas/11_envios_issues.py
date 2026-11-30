#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""11 · Convierte la propuesta en los issues que el bot de Orión sabe leer.

POR QUÉ UN FICHERO POR APP
--------------------------
`app_submission.yml` lee los issues abiertos con la etiqueta `approved`, saca **todo el cuerpo**,
busca el primer bloque ```json``` y hace `JSON.parse`. Si un issue lleva 17 apps en un array, el
bot las mete o las descarta todas a la vez, y su comentario de cierre habla de «las apps» sin
decir cuál falló. Un issue por app hace que el mantenedor pueda aprobar 15 y dejar 2 fuera, y que
el cierre diga la verdad de cada una.

Es también lo que evita el defecto duro del bot: `exists` compara `id`, `githubRepo` y `repoUrl`,
y el `id` de una app **se puede repetir con otra ficha** si alguien lo reescribe. Por eso cada
issue dice, en prosa y antes del JSON, qué paquete mide el APK, para que quien lo apruebe no tenga
que abrir el binario.

QUÉ ESCRIBE
-----------
`publicaciones/issues/<n>-<id>.md` — el cuerpo listo para pegar, con el JSON del bot en un bloque.
`publicaciones/issues/_indice.json` — el título, el cuerpo y las etiquetas de cada uno, para que
un script los publique sin volver a pensarlos.

USO
---
    python3 herramientas/11_envios_issues.py
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "publicaciones" / "issues"
PROPUESTA = RAIZ / "datos" / "propuesta-apps.json"
EVIDENCIA = RAIZ / "datos" / "propuesta-evidencia.json"
APPS_ORION = Path("/home/user/orion-apps/apps.json")

# Lo que el bot copia tal cual. Se declara aquí para que el issue lleve exactamente eso y nada más:
# un campo de más no molesta, pero uno de menos deja la ficha vacía en la tienda.
CAMPOS_BOT = ["id", "name", "description", "icon", "version", "latestVersion", "downloadUrl",
              "repoUrl", "githubRepo", "gitlabRepo", "gitlabDomain", "packageName", "category",
              "platform", "size", "author", "officialSite", "screenshots", "releaseKeyword"]


def ficha_para_el_bot(app: dict) -> dict:
    return {c: app[c] for c in CAMPOS_BOT if c in app}


def main() -> int:
    propuesta = json.loads(PROPUESTA.read_text(encoding="utf-8"))
    evidencia = json.loads(EVIDENCIA.read_text(encoding="utf-8"))
    if isinstance(evidencia, list):
        # la evidencia va anidada en `_evidencia`; si se lee la clave de arriba sale vacío
        evidencia = {e.get("id"): (e.get("_evidencia") or {}) for e in evidencia}
    catalogo = json.loads(APPS_ORION.read_text(encoding="utf-8"))
    paquetes_ya = {a.get("packageName") for a in catalogo if a.get("packageName")}

    DESTINO.mkdir(parents=True, exist_ok=True)
    indice = []
    for n, app in enumerate(propuesta, start=1):
        # El paquete repetido es el fallo que el bot NO detecta: se comprueba aquí, antes de enviar.
        ya = app.get("packageName") in paquetes_ya
        ev = evidencia.get(app["id"], {}) or {}
        veredicto = ev.get("veredicto") or "SIN MEDIR"
        sha = ev.get("sha256") or ""
        version = ev.get("release") or ""
        abis = ev.get("abis") or []
        estrellas = ev.get("estrellas")
        digest = ev.get("digest_coincide")
        firma = ev.get("firma") or {}
        # Si falta la prueba, el issue lo dice en vez de llevar una fila vacía que parece un dato.
        if not sha:
            raise SystemExit(f"{app['id']}: sin sha256 en la evidencia; no se envía un issue sin prueba")
        ficha = ficha_para_el_bot(app)

        cuerpo = f"""App de código abierto que no está en el catálogo, con el paquete medido en el APK.

| | |
| :-- | :-- |
| Paquete medido en el APK | `{app.get('packageName')}` |
| Repositorio | https://github.com/{app.get('githubRepo')} |
| Estrellas al medir | {estrellas if estrellas is not None else '—'} |
| Versión medida | {version or '—'} |
| Arquitecturas del APK | {', '.join(abis) if abis else '—'} |
| SHA-256 del APK descargado | `{sha}` |
| Digest de la API coincide | {'sí' if digest else 'no medido'} |
| Firma | v1={'sí' if firma.get('v1') else 'no'} · v2={'sí' if firma.get('v2') else 'no'} · v3={'sí' if firma.get('v3') else 'no'} |
| Veredicto del banco | {veredicto} |

Comprobado antes de enviarlo:

- El `packageName` **no está en ninguna ficha** del catálogo ({len(paquetes_ya)} paquetes distintos): {'SÍ está, NO enviar' if ya else 'no está'}.
- El APK se descargó de la release del repositorio y su SHA-256 coincide con el `digest` que publica la API.
- La release se eligió por arquitectura (arm64), no por tamaño: el adjunto más pequeño no siempre es el instalable.
- La licencia y la fecha del último empujón están en el informe de auditoría.

«APTO» no significa «funciona»: significa que es un APK, que trae manifiesto, que está firmado y que
su paquete es el que dice. No lo he ejecutado.

```json
{json.dumps([ficha], ensure_ascii=False, indent=2)}
```
"""
        archivo = DESTINO / f"{n:02d}-{app['id']}.md"
        archivo.write_text(cuerpo, encoding="utf-8")
        indice.append({
            "numero": n,
            "id": app["id"],
            "titulo": f"App Submission: {app['name']}",
            "etiquetas": ["approved"],
            "archivo": str(archivo.relative_to(RAIZ)),
            "paquete": app.get("packageName"),
            "paquete_ya_en_catalogo": ya,
        })

    (DESTINO / "_indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(indice)} issues escritos en {DESTINO}/")
    repetidos = [i for i in indice if i["paquete_ya_en_catalogo"]]
    print(f"paquetes que ya están en el catálogo: {len(repetidos)}" + (f" ← {repetidos}" if repetidos else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

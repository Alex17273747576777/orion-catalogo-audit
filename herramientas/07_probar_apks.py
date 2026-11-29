#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""07 · Prueba real: descargar la última release de cada app propuesta y pasarle el banco.

QUÉ SE HACE CON CADA UNA
------------------------
  1. Se pide a la API de la forja la última release y se elige el adjunto `.apk`.
  2. Se descarga (tope 120 MB: si pesa más, se anota y no se descarga).
  3. Se pasa `04_banco_apk.py`: manifiesto, paquete, versión, ABI, firma y permisos.
  4. Se comprueba que el `packageName` del APK es el que la tienda dice que es.
  5. Se comprueba que el SHA-256 del archivo coincide con el `digest` que publica GitHub.

LO QUE ESTO **NO** ES
---------------------
No es «la app funciona». Sin emulador no se puede decir eso. Es «el binario que la tienda
entregaría es instalable, es el que dice ser y su firma está donde tiene que estar». La
diferencia importa: una app puede arrancar hoy y estar rota, y una app puede ser dañina y
pasar este banco entero. Aquí no se opina sobre el comportamiento en ejecución.

SALIDA
------
`datos/pruebas-apk.json` — una fila por app, con veredicto y todos los datos medidos.
Las descargas viven en `pruebas/` (se borran al final: lo que queda es la medición).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "herramientas"))
import importlib.util

_spec = importlib.util.spec_from_file_location("banco", RAIZ / "herramientas" / "04_banco_apk.py")
banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banco)

TOPE = 120 * 1024 * 1024
UA = {"User-Agent": "orion-audit/1.0", "Accept": "application/vnd.github+json"}


def api(url: str, token: str) -> dict | list:
    req = urllib.request.Request(url, headers={**UA, "Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


# Marcas de nombre que delatan una variante que NO sirve como entrada de tienda: o es de otra
# plataforma (TV, Wear, Auto) o está compilada para una sola arquitectura.
NO_GENERICA = ("-tv-", "-tv.", "_tv", "tv-", "wear", "auto-", "arm64", "armeabi", "armv7",
               "x86_64", "-x86", "aarch64")
GENERICA = ("universal", "all", "full")


def elegir_apk(release: dict) -> dict | None:
    """Elige el adjunto que sirve para una tienda: genérico y de teléfono.

    Medido: elegir «el .apk más pequeño» daba la variante equivocada tres veces de doce —
    `ani-tv-6.4.1-armeabi-v7a.apk` (build de televisor, paquete `me.him188.ani.tv`),
    `Gopeed-v2.0.0-android-arm64-v8a.apk` (solo arm64) y `lantern-installer.apk` (un
    instalador, no la app). Un catálogo que propone el adjunto más pequeño propone, sin saberlo,
    la build de TV. Primero se descartan las variantes marcadas y luego se prefiere «universal»;
    a igualdad, el más pequeño.
    """
    apks = [a for a in release.get("assets", []) if a["name"].lower().endswith(".apk")]
    if not apks:
        return None
    # Primero se descartan las variantes marcadas, DESPUÉS se prefiere «universal». El orden
    # importa: `ani-tv-6.4.1-universal.apk` lleva «universal» en el nombre y es la build de
    # televisor; filtrando por «universal» antes que por «tv» se elige justo la que no vale.
    limpias = [a for a in apks if not any(m in a["name"].lower() for m in NO_GENERICA)]
    apks = limpias or apks
    genericas = [a for a in apks if any(g in a["name"].lower() for g in GENERICA)]
    if genericas:
        apks = genericas
    apks.sort(key=lambda a: a["size"])
    return apks[0]


def probar(fila: dict, token: str, carpeta: Path) -> dict:
    repo = fila["repo"]
    salida = {"label": fila["label"], "repo": repo, "package_esperado": fila["package"],
              "veredicto": "SIN RELEASE", "detalle": ""}
    try:
        rel = api(f"https://api.github.com/repos/{repo}/releases/latest", token)
    except Exception as e:                                    # noqa: BLE001
        salida["detalle"] = f"no se pudo leer la release: {type(e).__name__}"
        return salida
    apk = elegir_apk(rel)
    if not apk:
        salida["veredicto"] = "SIN APK"
        salida["detalle"] = f"la release {rel.get('tag_name')} no trae ningún .apk"
        return salida
    salida["release"] = rel.get("tag_name")
    salida["publicada"] = (rel.get("published_at") or "")[:10]
    salida["adjunto"] = apk["name"]
    salida["descargas_adjunto"] = apk.get("download_count")
    if apk["size"] > TOPE:
        salida["veredicto"] = "DEMASIADO GRANDE"
        salida["detalle"] = f"{apk['size']/1048576:.1f} MB > tope de {TOPE//1048576} MB"
        return salida
    destino = carpeta / f"{repo.replace('/', '__')}.apk"
    try:
        req = urllib.request.Request(apk["browser_download_url"], headers=UA)
        with urllib.request.urlopen(req, timeout=180) as r, open(destino, "wb") as f:
            shutil.copyfileobj(r, f)
    except Exception as e:                                    # noqa: BLE001
        salida["detalle"] = f"descarga fallida: {type(e).__name__}"
        return salida
    m = banco.medir(destino)
    m["veredicto"] = banco.veredicto(m, fila["package"] or None)
    salida.update({
        "veredicto": m["veredicto"], "bytes": m["bytes"], "sha256": m["sha256"],
        "abis": m.get("abis", []), "universal": m.get("universal"),
        "firma": m.get("firma"), "paquete_apk": m.get("paquete"),
        "version_apk": m.get("version_name"),
        "permisos_peligrosos": m.get("permisos_peligrosos", []),
        "problemas": m.get("problemas", []),
    })
    esperado = (apk.get("digest") or "").replace("sha256:", "")
    if esperado:
        salida["digest_coincide"] = esperado == m["sha256"]
        if not salida["digest_coincide"]:
            salida["problemas"] = salida["problemas"] + ["el SHA-256 no coincide con el que publica GitHub"]
    destino.unlink(missing_ok=True)
    return salida


def main() -> int:
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        print("falta GH_TOKEN", file=sys.stderr)
        return 2
    ranking = json.loads((RAIZ / "datos" / "ranking.json").read_text(encoding="utf-8"))["filas"]
    limite = int(os.environ.get("LIMITE", "40"))
    cuales = os.environ.get("REPOS", "")
    if cuales:
        quiero = {r.lower() for r in cuales.split(",")}
        filas = [f for f in ranking if f["repo"].lower() in quiero]
    else:
        filas = ranking[:limite]
    carpeta = RAIZ / "pruebas"
    carpeta.mkdir(exist_ok=True)
    salida = []
    for i, f in enumerate(filas, 1):
        r = probar(f, token, carpeta)
        r["puntos"] = f.get("puntos")
        salida.append(r)
        print(f"{i:3}/{len(filas)} {r['veredicto']:22} {r['label'][:26]:28} {r['repo'][:34]:36} {r['detalle'][:40]}", flush=True)
    # Se FUSIONA con lo ya probado en pasadas anteriores: si no, una pasada con REPOS= borraba
    # las doce mediciones anteriores y el informe quedaba con una fila. Lo vi al releer el JSON.
    previo = {}
    destino_json = RAIZ / "datos" / "pruebas-apk.json"
    if destino_json.exists():
        for r in json.loads(destino_json.read_text(encoding="utf-8")):
            previo[r["repo"]] = r
    for r in salida:
        previo[r["repo"]] = r
    destino_json.write_text(json.dumps(list(previo.values()), ensure_ascii=False, indent=1),
                            encoding="utf-8")
    from collections import Counter
    print("\n", dict(Counter(r["veredicto"] for r in salida)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

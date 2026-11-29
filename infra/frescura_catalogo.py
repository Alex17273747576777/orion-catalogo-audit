#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frescura_catalogo.py · ¿está viva la fuente de cada ficha del catálogo?

POR QUÉ EXISTE
--------------
El motivo original de todo este trabajo: «la lista está muy obsoleta». El `data_guard` mide el
formato del plano de datos y las compuertas nuevas miden el contenido, pero **ninguna mira si la
fuente de cada ficha sigue existiendo**. Medido el 2026-11-29 sobre los 1 417 repositorios que
sirve el catálogo:

  · 5 repositorios con 404 (8 fichas)
  · 28 archivados por su autor (29 fichas)
  · 23 sin ninguna release (23 fichas)
  · 30 sin un solo empujón en 12 meses (32 fichas)

En total **92 fichas** que un usuario abre para descargar algo que ya no está. No es una
emergencia —el 5 %—, pero nadie lo estaba contando, y crece sin que nada avise.

QUÉ HACE
--------
Lee una instantánea de las fuentes (la deja `--medir`, o se le pasa una hecha) y clasifica cada
ficha. No llama a la red si no se le pide: así puede correr en la CI sin token y sin depender de
GitHub.

    python3 scripts/frescura_catalogo.py --medir --salida fuentes.json   # con red y GH_TOKEN
    python3 scripts/frescura_catalogo.py --fuentes fuentes.json --limite 0   # compuerta
    python3 scripts/frescura_catalogo.py --fuentes fuentes.json --limite 120 # tolerancia

El modo compuerta falla si el número de fichas con la fuente muerta **supera** un límite. Con
`--limite` alto hoy no rompe; con `--limite 120` deja margen para crecer un poco y avisa cuando
el problema pase de ahí. Igual que las otras compuertas: no arregla el pasado, impide que
empeore sin que nadie lo vea.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
HOY = date.today()
GQL = "https://api.github.com/graphql"
CAMPOS = ("nameWithOwner pushedAt isArchived isFork latestRelease{tagName publishedAt} "
          "releases(last:1){totalCount} starCount:stargazerCount")


def norm_repo(valor: str) -> str:
    """Acepta URL de GitHub y también `owner/repo` a secas.

    Lo segundo no es un lujo: `apps.json` guarda `githubRepo` casi siempre como `owner/repo` y
    solo a veces como URL. La primera versión de esta función solo entendía URLs, así que
    clasificaba **1 344 fichas vivas como «sin repositorio»**. Se vio al cruzar el recuento con
    el de `datos/orion-fuentes.json`, que sí las había medido: 1 417 repos, no 73.
    """
    v = (valor or "").strip()
    if not v:
        return ""
    m = re.match(r"https?://(?:www\.)?github\.com/([^/]+)/([^/?#]+)", v, re.I)
    if m:
        return f"{m.group(1)}/{m.group(2).removesuffix('.git')}"
    if re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", v):
        return v.removesuffix(".git")
    return ""


def medir(catalogo: list[dict], token: str) -> dict[str, dict]:
    repos = sorted({r for a in catalogo
                    for r in (norm_repo(a.get("githubRepo") or ""), norm_repo(a.get("repoUrl") or ""))
                    if r})
    datos: dict[str, dict] = {}
    for i in range(0, len(repos), 100):
        trozo = repos[i:i + 100]
        alias = " ".join(
            f'r{j}: repository(owner:"{r.split("/")[0]}", name:"{r.split("/")[1]}") {{ {CAMPOS} }}'
            for j, r in enumerate(trozo))
        for intento in range(4):
            try:
                req = urllib.request.Request(
                    GQL, data=json.dumps({"query": "query{" + alias + "}"}).encode(),
                    headers={"Authorization": "Bearer " + token,
                             "Content-Type": "application/json", "User-Agent": "orion-frescura/1"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    cuerpo = json.load(r)
                break
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
                time.sleep(5 * (intento + 1))
        else:
            print(f"  lote {i}: no se pudo consultar", file=sys.stderr)
            continue
        datos_lote = cuerpo.get("data") or {}
        for j, r in enumerate(trozo):
            v = datos_lote.get(f"r{j}")
            datos[r.lower()] = {"estado": "ok", **v} if v else {"estado": "no_existe"}
        print(f"  {min(i+100, len(repos))}/{len(repos)}", flush=True)
        time.sleep(0.3)
    return datos


def clasificar(catalogo: list[dict], fuentes: dict) -> tuple[list[dict], Counter]:
    filas = []
    cuenta = Counter()
    for a in catalogo:
        repo = norm_repo(a.get("githubRepo") or "") or norm_repo(a.get("repoUrl") or "")
        ficha = {"id": a.get("id"), "name": a.get("name"), "platform": a.get("platform"),
                 "repo": repo, "estado": "", "detalle": ""}
        if not repo:
            ficha["estado"] = "sin repositorio"
            cuenta["sin repositorio"] += 1
            filas.append(ficha)
            continue
        f = fuentes.get(repo.lower()) or {}
        if f.get("estado") == "no_existe":
            ficha["estado"] = "repositorio borrado"
            cuenta["repositorio borrado"] += 1
        elif f.get("isArchived"):
            ficha["estado"] = "archivado"
            cuenta["archivado"] += 1
        elif not (f.get("latestRelease") or {}).get("publishedAt") and not (f.get("releases") or {}).get("totalCount"):
            ficha["estado"] = "sin release"
            cuenta["sin release"] += 1
        elif (f.get("pushedAt") or "") < f"{HOY.year - 1}-{HOY.month:02d}-{HOY.day:02d}":
            ficha["estado"] = "sin empujón en 12 meses"
            ficha["detalle"] = (f.get("pushedAt") or "")[:10]
            cuenta["sin empujón en 12 meses"] += 1
        else:
            ficha["estado"] = "viva"
            cuenta["viva"] += 1
        filas.append(ficha)
    return filas, cuenta


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalogo", default=str(RAIZ / "apps.json"))
    ap.add_argument("--fuentes", help="instantánea ya medida")
    ap.add_argument("--medir", action="store_true", help="mide contra GitHub (necesita GH_TOKEN)")
    ap.add_argument("--salida", default="fuentes.json")
    # `default=None`, NO 0: con 0 el `if args.limite:` lo tomaba por «sin límite» y la compuerta
    # salía siempre en verde. Es el mismo patrón que ya mordió en el banco de APK (un cero que
    # significa «apagado» en vez de «cero»). Con None, «no se comprueba» se dice aparte.
    ap.add_argument("--limite", type=int, default=None,
                    help="falla si hay más fichas con la fuente muerta que este número")
    ap.add_argument("--json", help="escribe el desglose a un archivo")
    args = ap.parse_args(argv[1:])

    catalogo = json.loads(Path(args.catalogo).read_text(encoding="utf-8"))
    if args.medir:
        token = os.environ.get("GH_TOKEN", "")
        if not token:
            print("falta GH_TOKEN para --medir", file=sys.stderr)
            return 2
        fuentes = medir(catalogo, token)
        Path(args.salida).write_text(json.dumps(fuentes, ensure_ascii=False), encoding="utf-8")
    elif args.fuentes:
        fuentes = json.loads(Path(args.fuentes).read_text(encoding="utf-8"))
    else:
        print("o --medir o --fuentes", file=sys.stderr)
        return 2

    filas, cuenta = clasificar(catalogo, fuentes)
    muertas = sum(v for k, v in cuenta.items()
                  if k in ("repositorio borrado", "archivado", "sin release"))
    print(f"{Path(args.catalogo).name}: {len(catalogo)} fichas")
    for k, v in cuenta.most_common():
        print(f"  {v:5}  {k}")
    print(f"\nfuente muerta (borrado + archivado + sin release): {muertas}")
    if args.json:
        Path(args.json).write_text(json.dumps({"cuenta": dict(cuenta), "filas": filas},
                                              ensure_ascii=False, indent=1), encoding="utf-8")
    if args.limite is not None:
        if muertas > args.limite:
            print(f"\n✗ {muertas} fichas con la fuente muerta superan el límite de {args.limite}")
            return 1
        print(f"\n✓ dentro del límite ({muertas} ≤ {args.limite})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

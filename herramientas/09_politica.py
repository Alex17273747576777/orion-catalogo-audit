#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""09 · Política del catálogo: los criterios que el mantenedor ya aplicó, convertidos en filtros.

POR QUÉ EXISTE
--------------
El 2026-11-29, revisando el historial de `apps.json`, salieron los motivos con los que el
mantenedor retira listings:

  · «Remove 41 AI slop apps from the catalog»  → 36 fichas
  · «Remove 10 recent apps by technicalnihilist-lgtm» → 10
  · «Remove komi-store (app store, not allowed per store policy)» → 1
  · «Remove Palleria (blacklisted: Pixiv client, adult content)» → 1
  · cuerpo de la app de menos de X KB, cero estrellas, release automática diaria sin código

Esa política existe, pero solo en la cabeza de quien la aplica: no está escrita en ningún
archivo, así que cada lote se vuelve a discutir. Aquí se escribe, se aplica a las 3 492
candidatas y se deja el resultado a la vista, para que se pueda corregir.

REGLAS (todas medibles con lo que ya hay en `datos/`)
----------------------------------------------------
  P1 · tienda de apps, no app            → se excluye por nombre y descripción
  P2 · contenido adulto o blacklist      → se excluye por tema declarado del repositorio
  P3 · app de relleno («slop»)           → **dos señales a la vez**: casi nadie la usa
                                           (≤ 5 estrellas) Y no tiene recorrido (≤ 2
                                           releases o sin issues). La primera versión de esta
                                           regla marcaba «relleno» por descripción corta y
                                           tumbaba a Magisk, Signal y AntennaPod: una política
                                           que excluye a Magisk está mal escrita, no es
                                           estricta. Se corrigió al verla correr.
  P4 · build automático sin código       → repositorio que solo publica binarios ajenos:
                                           se detecta por el nombre («builds», «auto-build»,
                                           «release»…) y porque su lenguaje principal no es
                                           de la app
  P5 · ya retirada a propósito           → la lista de `datos/envios-historial.json`

CADA REGLA ES UNA OPINIÓN, Y SE PUEDE APAGAR
---------------------------------------------
`--solo P3,P5` aplica solo esas. `--explicar` dice cuántas caen por cada regla y con qué
ejemplo. El objetivo no es que el filtro decida: es que la decisión esté escrita y sea la
misma dos veces seguidas.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

TIENDA = ("app store", "appstore", "store for", "f-droid client", "marketplace", "repo client",
          "appteka", "komi", "aurora store", "droid-ify", "obtainium")
ADULTO = ("adult", "nsfw", "hentai", "porn", "18+", "ecchi", "doujin", "pixiv", "nhentai")
RELLENO_NOMBRE = ("ai ", "gpt", "chatbot", "wallpaper", "ringtone", "calculator", "converter free",
                  "downloader free", "status saver", "qr code scan")
BUILD = ("builds", "auto-build", "autobuild", "release", "mirror", "binaries", "prebuilt",
         "nightly")


def cargar(nombre: str):
    return json.loads((RAIZ / "datos" / nombre).read_text(encoding="utf-8"))


def reglas(fila: dict, info: dict, medido: dict, vetados: dict) -> list[str]:
    """Devuelve la lista de reglas que la candidata incumple (vacía = pasa).

    `info` viene de GraphQL (descripción, temas, lenguaje) y `medido` de `medidos.json`
    (estrellas, releases, issues, tamaño). Se usan las dos fuentes porque ninguna sola alcanza.
    """
    fallos = []
    texto = f"{fila.get('label','')} {info.get('description') or ''}".lower()
    repo = (fila.get("repo") or "").lower()
    estrellas = medido.get("stargazerCount") if medido.get("stargazerCount") is not None else (info.get("stargazerCount") or 0)
    releases = medido.get("releases") or 0
    issues = ((medido.get("openIssues") or {}).get("totalCount") or 0)
    temas = [n["topic"]["name"].lower() for n in ((info.get("repositoryTopics") or {}).get("nodes") or [])]

    if any(k in texto for k in TIENDA):
        fallos.append("P1 tienda de apps")
    if any(k in texto for k in ADULTO) or any(k in temas for k in ADULTO):
        fallos.append("P2 adulto/blacklist")
    # Dos señales a la vez, no una: sin usuarios Y sin recorrido.
    if estrellas <= 5 and (releases <= 2 or issues == 0):
        fallos.append("P3 relleno")
    if any(k in repo for k in BUILD) and (info.get("primaryLanguage") or {}).get("name") in (None, "Shell", "Dockerfile", "Batchfile"):
        fallos.append("P4 build automático sin código")
    nombre_repo = repo.split("/")[-1] if "/" in repo else repo
    if nombre_repo in vetados or (fila.get("package") or "").lower() in vetados:
        fallos.append("P5 ya retirada a propósito")
    return fallos


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", help="lista de reglas a aplicar, p. ej. P3,P5")
    ap.add_argument("--explicar", action="store_true")
    args = ap.parse_args()

    ranking = cargar("ranking.json")["filas"]
    info = cargar("info-repos.json")
    medidos = cargar("medidos.json")["repos"]
    hist = cargar("envios-historial.json")
    vetados = set()
    for h in hist:
        if h.get("repo"):
            vetados.add(h["repo"].split("/")[-1].lower())
        if h.get("package"):
            vetados.add((h["package"] or "").lower())

    activas = set(args.solo.split(",")) if args.solo else {"P1", "P2", "P3", "P4", "P5"}
    pasan, caen = [], defaultdict(list)
    for f in ranking:
        i = info.get(f["repo"].lower()) or info.get(f["repo"]) or {}
        m = medidos.get(f["repo"].lower(), {}).get("crudo") or {}
        fallos = [r for r in reglas(f, i, m, vetados) if r.split()[0] in activas]
        if fallos:
            for r in fallos:
                caen[r].append(f)
        else:
            pasan.append(f)

    print(f"candidatas: {len(ranking)} · pasan la política: {len(pasan)} · caen: {len(ranking)-len(pasan)}")
    print(f"reglas activas: {','.join(sorted(activas))}")
    for r, lista in sorted(caen.items(), key=lambda kv: -len(kv[1])):
        print(f"  {len(lista):5}  {r}")
        if args.explicar:
            for f in lista[:3]:
                print(f"         p. ej. {f['label'][:28]:30} ★{f['estrellas']:<6} {f['repo'][:38]}")

    # la propuesta vigente, filtrada por la política
    prop = json.loads((RAIZ / "datos" / "propuesta-limpia.json").read_text(encoding="utf-8"))
    supervivientes, fuera = [], []
    for p in prop:
        i = info.get(p["githubRepo"].lower()) or {}
        m = medidos.get(p["githubRepo"].lower(), {}).get("crudo") or {}
        falso = {"label": p["name"], "repo": p["githubRepo"], "package": p["packageName"]}
        fallos = [r for r in reglas(falso, i, m, vetados) if r.split()[0] in activas]
        (fuera if fallos else supervivientes).append((p, fallos))
    print(f"\npropuesta vigente: {len(prop)} · sobrevive a la política: {len(supervivientes)}")
    for p, fallos in fuera:
        print(f"  fuera {p['name'][:26]:28} por {', '.join(fallos)}")
    (RAIZ / "datos" / "propuesta-politica.json").write_text(
        json.dumps([p for p, _ in supervivientes], ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

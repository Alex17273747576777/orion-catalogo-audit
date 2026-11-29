#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""03 · Medir en fuente primaria cada repositorio candidato (GitHub GraphQL por lotes).

POR QUÉ ASÍ Y NO DE UNA EN UNA
------------------------------
8 784 repositorios por REST son 8 784 peticiones: casi dos horas de límite y ~2 h de reloj.
GraphQL permite 100 alias en UNA consulta, y el coste medido es **1 punto por lote**. Los
8 784 salen en ~88 peticiones y ~9 minutos, y el límite del token (5 000/h) ni se roza.

QUÉ SE MIDE (y nada más: lo que no se mide no se escribe)
---------------------------------------------------------
  stars · pushedAt · createdAt · isArchived · isFork · licenseInfo.spdxId ·
  latestRelease(tag, fecha) · openIssues · diskUsage · primaryLanguage

Un `source_url` de Appteka no siempre es un repositorio: hay entradas con texto pegado
(«warpgen/varvara (не исходный код, просто место где скачать апк)»). Esos se descartan por
forma antes de consultar, y se cuentan aparte: no son un fallo de red, son datos sucios en
la fuente.

SALIDA
------
`datos/medidos.json` — una fila por repositorio, con `estado` explícito:
`ok`, `no_existe` (la forja dice 404), `forma_invalida` (no es owner/repo).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GQL = "https://api.github.com/graphql"
FORMA = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
CAMPOS = ("nameWithOwner stargazerCount pushedAt createdAt isArchived isFork diskUsage "
          "licenseInfo{spdxId} primaryLanguage{name} latestRelease{tagName publishedAt} "
          "openIssues:issues(states:OPEN){totalCount}")

CONSULTA = """
query($lote: [String!]!) { rateLimit { cost remaining } %s }
"""


def gql(token: str, consulta: str, variables: dict | None = None) -> dict:
    cuerpo = {"query": consulta}
    if variables:
        cuerpo["variables"] = variables
    req = urllib.request.Request(GQL, data=json.dumps(cuerpo).encode(),
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json",
                                          "User-Agent": "orion-audit/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def main() -> int:
    token = os.environ.get("GH_TOKEN") or os.environ.get("LBT") or ""
    if not token:
        print("falta el token en el entorno (GH_TOKEN)", file=sys.stderr)
        return 2
    cruce = json.loads((RAIZ / "datos" / "cruce.json").read_text(encoding="utf-8"))
    candidatas = cruce["candidatas"]
    repos, forma_invalida = [], []
    for c in candidatas:
        r = c["repo"]
        if not r.startswith("github:"):
            continue
        ruta = r[len("github:"):]
        (repos if FORMA.match(ruta) else forma_invalida).append(ruta if FORMA.match(ruta) else r)
    repos = sorted(set(repos))
    print(f"candidatas: {len(candidatas)} · github válidos: {len(repos)} · forma inválida: {len(forma_invalida)}")

    medidos: dict[str, dict] = {}
    lote = 100
    for i in range(0, len(repos), lote):
        trozo = repos[i:i + lote]
        alias = " ".join(
            f'r{j}: repository(owner:"{r.split("/")[0]}", name:"{r.split("/")[1]}") {{ {CAMPOS} }}'
            for j, r in enumerate(trozo))
        try:
            d = gql(token, "query{rateLimit{cost remaining} " + alias + "}")
        except Exception as e:                                    # noqa: BLE001
            print(f"  lote {i}: {type(e).__name__} — se reintenta una vez")
            time.sleep(10)
            d = gql(token, "query{rateLimit{cost remaining} " + alias + "}")
        datos = d.get("data") or {}
        nulos = {e["path"][0]: e for e in (d.get("errors") or []) if e.get("path")}
        for j, r in enumerate(trozo):
            v = datos.get(f"r{j}")
            medidos[r.lower()] = {"repo": r, "estado": "ok", "crudo": v} if v else \
                {"repo": r, "estado": "no_existe", "motivo": (nulos.get(f"r{j}", {}) or {}).get("message", "")}
        rl = datos.get("rateLimit") or {}
        print(f"  {min(i+lote, len(repos))}/{len(repos)} · coste {rl.get('cost')} · quedan {rl.get('remaining')}", flush=True)
        time.sleep(0.5)

    salida = {"medido_en": "2026-11-29", "consultado": len(repos),
              "forma_invalida": forma_invalida, "repos": medidos}
    (RAIZ / "datos" / "medidos.json").write_text(json.dumps(salida, ensure_ascii=False), encoding="utf-8")
    ok = sum(1 for v in medidos.values() if v["estado"] == "ok")
    print(f"\nmedidos OK: {ok} · no existe: {len(medidos)-ok} · forma inválida: {len(forma_invalida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

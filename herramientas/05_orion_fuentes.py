#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""05 · ¿Está viva la fuente de cada ficha que Orión ya publica?

POR QUÉ EXISTE
--------------
«La lista está obsoleta» se puede medir de dos maneras: por lo que falta y por lo que sobra.
Esto mide lo segundo: de las 1 747 fichas de Orión, ¿cuántas apuntan a un repositorio que ya
no existe, que está archivado o que no publica nada desde hace años?

Es el mismo criterio que ya usa el registro de la casa (`la-bandita-archivo`, campo
`frescura.estado` = `sin_objeto`): un repositorio con 404 cuya última evidencia es anterior a
su desaparición no es una fecha falsa, es un objeto que ya no está.

SALIDA
------
`datos/orion-fuentes.json` — por repositorio: existe o no, archivado, último empujón,
última release. Y un resumen por veredicto.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
GQL = "https://api.github.com/graphql"
CAMPOS = ("nameWithOwner stargazerCount pushedAt isArchived isFork licenseInfo{spdxId} "
          "latestRelease{tagName publishedAt}")


def norm(u: str) -> str:
    m = re.match(r"https?://(?:www\.)?github\.com/([^/]+)/([^/?#]+)", (u or "").strip(), re.I)
    return f"{m.group(1)}/{m.group(2).removesuffix('.git')}" if m else ""


def gql(token: str, q: str, intentos: int = 4) -> dict:
    """Con reintento: GitHub devuelve 502/504 en lotes grandes de forma intermitente.

    Medido: un lote de 100 con cinco campos murió con `HTTP 504 Gateway Timeout`. No es un
    fallo del dato, es del servidor; reintentar el mismo lote funciona.
    """
    for intento in range(intentos):
        try:
            req = urllib.request.Request(GQL, data=json.dumps({"query": q}).encode(),
                                         headers={"Authorization": "Bearer " + token,
                                                  "Content-Type": "application/json",
                                                  "User-Agent": "orion-audit/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (502, 503, 504) or e.code == 429:
                time.sleep(5 * (intento + 1))
                continue
            raise
        except Exception:                                     # noqa: BLE001
            time.sleep(5 * (intento + 1))
    raise RuntimeError("lote no se pudo consultar tras %d intentos" % intentos)


def main() -> int:
    token = os.environ.get("GH_TOKEN", "")
    if not token:
        print("falta GH_TOKEN", file=sys.stderr)
        return 2
    orion = json.loads((RAIZ.parent / "orion-apps" / "apps.json").read_text(encoding="utf-8"))
    por_repo: dict[str, list[str]] = {}
    for a in orion:
        for campo in ("githubRepo", "repoUrl"):
            r = norm(a.get(campo) or "")
            if r:
                por_repo.setdefault(r.lower(), []).append(a["id"])
    repos = sorted(por_repo)
    print(f"fichas: {len(orion)} · repositorios GitHub distintos: {len(repos)}")

    datos: dict[str, dict] = {}
    for i in range(0, len(repos), 100):
        trozo = repos[i:i + 100]
        alias = " ".join(
            f'r{j}: repository(owner:"{r.split("/")[0]}", name:"{r.split("/")[1]}") {{ {CAMPOS} }}'
            for j, r in enumerate(trozo))
        d = gql(token, "query{rateLimit{cost} " + alias + "}")
        cuerpo = d.get("data") or {}
        for j, r in enumerate(trozo):
            v = cuerpo.get(f"r{j}")
            datos[r] = ({"estado": "ok", "fichas": por_repo[r], **v} if v
                        else {"estado": "no_existe", "fichas": por_repo[r]})
        print(f"  {min(i+100, len(repos))}/{len(repos)}", flush=True)
        time.sleep(0.4)

    (RAIZ / "datos" / "orion-fuentes.json").write_text(
        json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")

    no_existe = {k: v for k, v in datos.items() if v["estado"] == "no_existe"}
    archivados = {k: v for k, v in datos.items() if v["estado"] == "ok" and v.get("isArchived")}
    sin_release = {k: v for k, v in datos.items() if v["estado"] == "ok" and not v.get("latestRelease")}
    viejos = {k: v for k, v in datos.items() if v["estado"] == "ok"
              and (v.get("pushedAt") or "") < "2025-11-29"}
    print(f"\n404 (repositorio desaparecido): {len(no_existe)} repos · "
          f"{sum(len(v['fichas']) for v in no_existe.values())} fichas")
    print(f"archivados:                     {len(archivados)} repos · "
          f"{sum(len(v['fichas']) for v in archivados.values())} fichas")
    print(f"sin ninguna release:            {len(sin_release)} repos · "
          f"{sum(len(v['fichas']) for v in sin_release.values())} fichas")
    print(f"sin empujón en 12 meses:        {len(viejos)} repos · "
          f"{sum(len(v['fichas']) for v in viejos.values())} fichas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

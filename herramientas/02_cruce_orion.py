#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""02 · Cruce Appteka (código abierto) contra el catálogo de Orión Store.

POR QUÉ EXISTE
--------------
«La lista de Orión está obsoleta» es una impresión. Antes de proponer nada hay que saber
cuántas de las apps de código abierto que la gente instala de verdad ya están dentro, y
cuáles no. Y hay que cruzar por **tres llaves**, no por una, porque un mismo programa
aparece con distinto nombre en cada sitio:

  · `packageName`   — la más fiable: el identificador Android no cambia aunque cambie el nombre.
  · `githubRepo` / `repoUrl` / `gitlabRepo` — el repositorio, normalizado a `forja:owner/repo`.
  · `id`/`name`     — el nombre, solo como último recurso y nunca como prueba única.

Una app cuenta como YA PRESENTE si coincide por paquete o por repositorio. Coincidir solo por
nombre no cuenta: hay decenas de «Notes» y de «Gallery».

QUÉ PRODUCE
-----------
`datos/cruce.json` con cuatro montones:

  · `presentes`      — está en Orión (y por qué llave se supo).
  · `candidatas`     — no está por paquete ni por repositorio: candidata de verdad.
  · `orion_sin_repo` — fichas de Orión sin repositorio: no se pueden verificar en fuente.
  · `orion_duplicado`— fichas de Orión que comparten `packageName` con otra ficha.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
FORJAS = ("github", "gitlab", "codeberg", "bitbucket", "sourceforge", "framagit", "invent.kde.org")


def norm_repo(url: str) -> str:
    """`https://github.com/Owner/Repo/` → `github:owner/repo`. Devuelve '' si no es un repo."""
    u = (url or "").strip().rstrip("/")
    if not u:
        return ""
    m = re.match(r"https?://(?:www\.)?(github|gitlab|codeberg|bitbucket|sourceforge)\.(?:com|org)/([^/]+)/([^/?#]+)", u, re.I)
    if m:
        forja = m.group(1).lower()
        return f"{forja}:{m.group(2).lower()}/{m.group(3).lower().removesuffix('.git')}"
    return ""


SUFIJOS = (" beta", " premium", " pro", " rebuild", " plus", " lite", " fork", " mod", " next")


def norm_nombre(n: str) -> str:
    """Nombre comparable: sin acentos ni signos, sin sufijos de build, en minúsculas.

    Motivo medido: Orión tiene «SmartTube» y Appteka sirve «SmartTube beta» del mismo
    repositorio. Con igualdad estricta se colaba como candidata limpia; con esta
    normalización, «smarttube beta» → «smarttube» y coincide.
    """
    import unicodedata
    n = unicodedata.normalize("NFKD", (n or "").lower())
    n = "".join(c for c in n if not unicodedata.combining(c))
    n = re.sub(r"[^a-z0-9 ]+", " ", n).strip()
    n = re.sub(r"\s+", " ", n)
    for suf in SUFIJOS:
        if n.endswith(suf):
            n = n[: -len(suf)].strip()
    return n


def repos_de_orion(app: dict) -> set[str]:
    out = set()
    for campo in ("githubRepo", "gitlabRepo", "codebergRepo", "repoUrl"):
        v = (app.get(campo) or "").strip()
        if not v:
            continue
        if campo == "gitlabRepo" and "/" not in v and (app.get("gitlabDomain") or ""):
            v = f"https://gitlab.com/{v}"
        r = norm_repo(v)
        if r:
            out.add(r)
    return out


def main() -> int:
    orion = json.loads((RAIZ.parent / "orion-apps" / "apps.json").read_text(encoding="utf-8"))
    appteka = json.loads((RAIZ / "datos" / "appteka-open-source.json").read_text(encoding="utf-8"))

    pkg_orion: dict[str, list[str]] = {}
    repo_orion: dict[str, list[str]] = {}
    nombre_orion: dict[str, list[str]] = {}
    for a in orion:
        p = (a.get("packageName") or "").strip()
        if p:
            pkg_orion.setdefault(p.lower(), []).append(a["id"])
        for r in repos_de_orion(a):
            repo_orion.setdefault(r, []).append(a["id"])
        nombre_orion.setdefault(norm_nombre(a.get("name") or ""), []).append(a["id"])

    # dominio de la web oficial de cada ficha de Orión: cuarta llave del cruce
    dominio_en_orion_map: dict[str, list[str]] = {}
    for a in orion:
        for campo in ("officialSite", "repoUrl"):
            v = (a.get(campo) or "").strip()
            if "://" in v and "github.com" not in v and "gitlab.com" not in v:
                dominio_en_orion_map.setdefault(v.split("/")[2].lower(), []).append(a["id"])

    presentes, candidatas, candidatas_dudosas = [], [], []
    for e in appteka:
        p = (e.get("package") or "").strip().lower()
        r = norm_repo(e.get("source_url") or "")
        por = []
        if p and p in pkg_orion:
            por.append({"llave": "packageName", "orion": pkg_orion[p]})
        if r and r in repo_orion:
            por.append({"llave": "repo", "repo": r, "orion": repo_orion[r]})
        fila = {
            "appteka_id": e["app_id"], "label": e["label"], "package": e.get("package", ""),
            "repo": r, "source_url": e.get("source_url", ""), "ver_name": e.get("ver_name"),
            "ver_code": e.get("ver_code"), "size": e.get("size"), "downloads": e.get("downloads", 0),
            "rating": e.get("rating", 0), "abi": e.get("abi") or [],
            "categoria": ((e.get("category") or {}).get("name") or {}).get("en", ""),
        }
        if por:
            presentes.append({**fila, "presente_por": por})
            continue
        # Tercera y cuarta llave, que la primera versión no tenía: el NOMBRE y el DOMINIO.
        # Motivo medido: Orión tiene «SmartTube» con `repoUrl: https://smarttubeapp.github.io/`
        # y sin `githubRepo`, así que cruzar solo por repositorio lo daba por ausente y la
        # propuesta habría sido un duplicado. Una candidata que coincide por nombre o dominio
        # no se descarta —el nombre puede coincidir sin ser la misma app— pero deja de ser
        # «limpia» y pasa a «dudosa», para que la revise una persona.
        # Coincidencia de nombre en dos grados, y el segundo medido antes de dejarlo:
        #  · exacta (tras quitar sufijos de build): «smarttube beta» → «smarttube».
        #  · prefijo por palabra, con 6 caracteres o más: «koodo reader x» → «koodo reader».
        # La contención libre que probé antes («cualquier subcadena») marcaba 1 725 apps como
        # dudosas en vez de 368 y tardaba dos minutos: metía «notes» dentro de «noteshelf».
        nn = norm_nombre(e.get("label") or "")
        nombre_igual = list(nombre_orion.get(nn, []))
        if len(nn) >= 6:
            nombre_igual.extend(i for nom, ids in nombre_orion.items()
                                if len(nom) >= 6 and nn.startswith(nom + " ") or (len(nn) >= 6 and nom.startswith(nn + " "))
                                for i in ids if i not in nombre_igual)
        dominio = ""
        if "://" in (e.get("source_url") or ""):
            dominio = e["source_url"].split("/")[2].lower()
        dominio_en_orion = dominio_en_orion_map.get(dominio, []) if dominio else []
        if nombre_igual or dominio_en_orion:
            fila["dudosa"] = {"por_nombre": nombre_igual, "por_dominio": dominio_en_orion}
            candidatas_dudosas.append(fila)
        else:
            candidatas.append(fila)

    duplicados = {p: ids for p, ids in pkg_orion.items() if len(ids) > 1}
    sin_repo = [a["id"] for a in orion
                if not (a.get("githubRepo") or "").strip()
                and not (a.get("gitlabRepo") or "").strip()
                and not (a.get("codebergRepo") or "").strip()
                and norm_repo(a.get("repoUrl") or "") == ""]

    salida = {
        "medido_en": "2026-11-29",
        "orion": {"apps": len(orion), "paquetes": len(pkg_orion), "repos": len(repo_orion)},
        "appteka_open_source": {"apps": len(appteka),
                                "repos": len({norm_repo(e.get("source_url") or "") for e in appteka} - {""}),
                                "de_github": sum(1 for e in appteka if "github.com" in (e.get("source_url") or ""))},
        "presentes": presentes,
        "candidatas": candidatas,
        "candidatas_dudosas": candidatas_dudosas,
        "orion_duplicado": duplicados,
        "orion_sin_repo": sin_repo,
    }
    (RAIZ / "datos" / "cruce.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")

    n_pres, n_cand = len(presentes), len(candidatas)
    print(f"Orión: {len(orion)} fichas · {len(pkg_orion)} paquetes · {len(repo_orion)} repos")
    print(f"Appteka (código abierto): {len(appteka)} apps")
    print(f"  YA en Orión : {n_pres}  ({100*n_pres/len(appteka):.1f} %)")
    print(f"  NO están    : {n_cand}  ({100*n_cand/len(appteka):.1f} %)")
    print(f"  dudosas     : {len(candidatas_dudosas)}  (coinciden por nombre o dominio con una ficha de Orión)")
    print(f"  · por paquete: {sum(1 for p in presentes if any(x['llave']=='packageName' for x in p['presente_por']))}")
    print(f"  · por repo   : {sum(1 for p in presentes if any(x['llave']=='repo' for x in p['presente_por']))}")
    print(f"\nOrión: {len(duplicados)} paquetes repetidos · {len(sin_repo)} fichas sin repositorio")
    print("\nTop categorías de las que NO están:", Counter(c["categoria"] for c in candidatas).most_common(10))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

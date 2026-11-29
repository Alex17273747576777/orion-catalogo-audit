#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""06 · Ranking de candidatas: puntuación continua, sin empates y sin duplicados.

DOS FALLOS DE LA PRIMERA VERSIÓN, Y CÓMO SE VEN
-----------------------------------------------
1. **Se saturaba.** Con pesos enteros (25/20/20/20/15) y estrellas ≥ 500 valiendo el máximo,
   las veinte primeras candidatas empataban a 100,0. Un ranking donde todo empata no ordena
   nada. Ahora las estrellas puntúan en escala logarítmica (de 1 a 40) y la frescura es
   continua (de 0 a 20 según los días), así que dos apps vivas no empatan por estar vivas.
2. **Repetía apps.** «CodeAssist», «CodeAssist NDK» y «CodeAssist C# Plugin» son tres
   paquetes del MISMO repositorio (`tyron12233/codeassist`), y «Appteka Rebuild» y «Appteka
   Premium» son dos builds de `solkin/appteka-android`. Proponer cuatro veces la misma app es
   exactamente el ruido que el desarrollador no necesita: se agrupa por repositorio y se
   propone **una** entrada por repositorio, la de más descargas, anotando las variantes.

CRITERIOS (los de la casa, no inventados aquí)
----------------------------------------------
  · release publicada · licencia SPDX reconocida (ni `NOASSERTION` ni vacía) · no archivado
  · no es un fork · último empujón en 365 días · no está ya en Orión (por paquete ni por repo)

PUNTUACIÓN (100)
----------------
  estrellas     40 · log10(stars+1)/log10(50 000), tope 1        — cuánta gente lo usa
  frescura      20 · 1 − días/365                                — se sigue tocando
  adopción      15 · log10(descargas Appteka+1)/log10(20 000)    — se sigue instalando
  licencia      10 · GPL/AGPL/MIT/Apache/MPL = 10 · otras = 5    — cuanto más clara, mejor
  release       10 · publicada hace menos de un año              — la tienda puede servirla
  casa           5 · ya tiene ficha vigente en la bandita        — no hay que medirla de cero
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
HOY = date(2026, 11, 29)

LICENCIAS_CLARAS = {"GPL-3.0", "GPL-2.0", "AGPL-3.0", "MIT", "Apache-2.0", "MPL-2.0",
                    "LGPL-3.0", "LGPL-2.1", "BSD-3-Clause", "Unlicense", "CC0-1.0", "ISC"}

# Categorías de Appteka → categorías que Orión usa hoy en `apps.json`.
CATEGORIA = {
    "Tools": "Utility", "Root & System": "Utility", "AI": "Utility", "Personalization": "Customization",
    "Music & Audio": "Music", "Entertainment": "Media", "Video Players & Editors": "Media",
    "TV": "TV", "Communication": "Social", "Social": "Social", "Security & Privacy": "Privacy",
    "Productivity": "Productivity", "Books & Reference": "Reading", "Games": "Games",
    "Education": "Education", "Health & Fitness": "Health", "Photography": "Media",
    "Art & Design": "Media", "Browsers": "Browsers", "Development": "Development",
    "Maps & Navigation": "Utility", "Finance": "Utility", "Shopping": "Utility",
    "Food & Drink": "Health", "Travel & Local": "Utility", "Lifestyle": "Utility",
}


def dias(iso: str | None) -> int | None:
    if not iso:
        return None
    try:
        return (HOY - datetime.fromisoformat(iso.replace("Z", "+00:00")).date()).days
    except ValueError:
        return None


def escala(valor: float, techo: float) -> float:
    """log10 normalizado a [0,1] con techo declarado."""
    if valor <= 0:
        return 0.0
    return min(1.0, math.log10(valor + 1) / math.log10(techo))


def main() -> int:
    cruce = json.loads((RAIZ / "datos" / "cruce.json").read_text(encoding="utf-8"))
    medidos = json.loads((RAIZ / "datos" / "medidos.json").read_text(encoding="utf-8"))["repos"]
    casa = json.loads((RAIZ / "datos" / "bandita-registro.json").read_text(encoding="utf-8"))

    por_repo: dict[str, list[dict]] = defaultdict(list)
    for c in cruce["candidatas"]:
        r = c["repo"]
        if not r.startswith("github:"):
            continue
        m = medidos.get(r[len("github:"):].lower())
        if not m or m["estado"] != "ok":
            continue
        d = m["crudo"] or {}
        lic = ((d.get("licenseInfo") or {}).get("spdxId") or "")
        rel = d.get("latestRelease") or {}
        push = dias(d.get("pushedAt"))
        if d.get("isArchived") or d.get("isFork") or lic in ("", "NOASSERTION", "other"):
            continue
        if not rel.get("publishedAt") or push is None or push > 365:
            continue
        casa_ficha = casa.get(r[len("github:"):].lower())
        vigente = bool(casa_ficha and casa_ficha.get("frescura") == "vigente")
        rdias = dias(rel.get("publishedAt")) or 999
        puntos = (40 * escala(d.get("stargazerCount") or 0, 50_000)
                  + 20 * max(0.0, 1 - push / 365)
                  + 15 * escala(c.get("downloads") or 0, 20_000)
                  + (10 if lic in LICENCIAS_CLARAS else 5)
                  + (10 if rdias <= 365 else 0)
                  + (5 if vigente else 0))
        por_repo[r].append({
            "label": c["label"], "package": c["package"], "repo": r[len("github:"):],
            "appteka_id": c["appteka_id"], "categoria_appteka": c["categoria"],
            "categoria_orion": CATEGORIA.get(c["categoria"], "Utility"),
            "descargas": c["downloads"], "ver_name": c["ver_name"], "tamano": c["size"],
            "abi": c["abi"], "licencia": lic, "estrellas": d.get("stargazerCount") or 0,
            "dias_sin_empujon": push, "release": rel.get("tagName"),
            "release_fecha": (rel.get("publishedAt") or "")[:10],
            "issues_abiertas": ((d.get("openIssues") or {}).get("totalCount")),
            "lenguaje": ((d.get("primaryLanguage") or {}).get("name")),
            "en_la_casa": vigente, "puntos": round(puntos, 2),
        })

    # Una entrada por repositorio: la de más descargas (la build que la gente usa).
    filas = []
    for repo, variantes in por_repo.items():
        variantes.sort(key=lambda v: -v["descargas"])
        elegida = dict(variantes[0])
        if len(variantes) > 1:
            elegida["variantes"] = [{"label": v["label"], "package": v["package"],
                                     "descargas": v["descargas"]} for v in variantes[1:]]
        filas.append(elegida)

    filas.sort(key=lambda f: -f["puntos"])
    por_cat = defaultdict(list)
    for f in filas:
        por_cat[f["categoria_orion"]].append(f)

    (RAIZ / "datos" / "ranking.json").write_text(json.dumps(
        {"fecha": "2026-11-29", "total_repos_unicos": len(filas), "filas": filas},
        ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"repositorios únicos que pasan los criterios: {len(filas)}")
    print("por categoría de Orión:", dict(Counter(f["categoria_orion"] for f in filas).most_common()))
    print(f"\ncon variantes agrupadas: {sum(1 for f in filas if f.get('variantes'))} repos")
    print("\nlas 30 primeras (sin empates):")
    for f in filas[:30]:
        print(f"  {f['puntos']:5.1f}  {f['label'][:28]:30} {f['licencia']:11} ★{f['estrellas']:<6} "
              f"{f['descargas']:>6} desc  {f['repo'][:34]}")
    print("\nlas 10 mejores de categorías que Orión tiene flojas:")
    for cat in ("Reading", "Privacy", "Development", "Browsers", "Health", "Education", "TV"):
        if por_cat[cat]:
            f = por_cat[cat][0]
            print(f"  {cat:12} {f['puntos']:5.1f}  {f['label'][:26]:28} ★{f['estrellas']:<6} {f['repo'][:32]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

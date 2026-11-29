#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""08 · Escribe la propuesta en el formato exacto que el workflow de Orión acepta.

FORMATO (leído de `.github/workflows/app_submission.yml`, no supuesto)
---------------------------------------------------------------------
El bot lee el cuerpo del issue, saca el primer bloque ```json y hace `JSON.parse` como array.
De cada objeto copia EXACTAMENTEcampos todos estos campos (y tira el resto):

    id, name, description, icon, version, latestVersion, downloadUrl, repoUrl,
    githubRepo, gitlabRepo, gitlabDomain, packageName, category, platform, size,
    author, officialSite, screenshots · releaseKeyword (opcional)

Y descarta el objeto si su `id`, su `githubRepo` o su `repoUrl` ya existen en `apps.json`.
Ojo: NO compara `packageName`. Por eso el paquete tiene que estar bien puesto a mano.

El JSON va ordenado como el bot lo escribe (mismo esquema, mismas claves) para que el diff
del PR sea mínimo y el mantenedor pueda revisarlo de un vistazo.
"""
from __future__ import annotations

import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

NOMBRE_CATEGORIA = {  # categorías que ya existen en apps.json, para no inventar vocabulario
    "Utility": "Utility", "Media": "Media", "Music": "Music", "Social": "Social",
    "Games": "Games", "Privacy": "Privacy", "Productivity": "Productivity", "TV": "TV",
    "Health": "Health", "Customization": "Customization", "Reading": "Reading",
    "Education": "Education",
}


def fila(app: dict, medida: dict | None, info: dict | None = None) -> dict:
    repo = app["repo"]
    pkg = (medida or {}).get("paquete_apk") or app.get("package") or ""
    version = (medida or {}).get("version_apk") or app.get("ver_name") or "Latest"
    info = info or {}
    lic = app.get("licencia") or ((info.get("licenseInfo") or {}).get("spdxId") or "")
    desc = (info.get("description") or "").strip()
    estrellas = app.get("estrellas") or info.get("stargazerCount") or 0
    autor = (info.get("nameWithOwner") or repo).split("/")[0]
    return {
        "id": (app["label"].lower().replace(" ", "-").replace("_", "-") or repo.split("/")[1]).strip("-"),
        "name": app["label"],
        # Descripción real del repositorio; si no hay, se dice exactamente eso y nada más.
        "description": (desc or f"{app['label']}: aplicación Android de código abierto.")[:300],
        "icon": ((info.get("owner") or {}).get("avatarUrl") or ""),
        "version": "Latest",
        "latestVersion": "Latest",
        "downloadUrl": "#",
        "repoUrl": f"https://github.com/{repo}",
        "githubRepo": repo,
        "gitlabRepo": "",
        "gitlabDomain": "",
        "packageName": pkg,
        "category": NOMBRE_CATEGORIA.get(app["categoria_orion"], "Utility"),
        "platform": "Android",
        "size": f"{round((medida or {}).get('bytes', 0)/1048576, 1)} MB" if (medida or {}).get("bytes") else "Varies",
        "author": autor,
        "officialSite": f"https://github.com/{repo}#readme",
        "screenshots": [],
        "releaseKeyword": "apk",
    }


def main() -> int:
    ranking = json.loads((RAIZ / "datos" / "ranking.json").read_text(encoding="utf-8"))["filas"]
    pruebas = {r["repo"]: r for r in json.loads((RAIZ / "datos" / "pruebas-apk.json").read_text(encoding="utf-8"))}
    perdidas = {r["repo"]: r for r in json.loads((RAIZ / "datos" / "pruebas-perdidas.json").read_text(encoding="utf-8"))
                if r.get("repo")}

    # 1 · las aprobadas y ausentes que además pasaron el banco
    recuperables = []
    for repo, pr in perdidas.items():
        if not pr["veredicto"].startswith("APTO") or not pr.get("paquete_apk"):
            continue
        recuperables.append({
            "label": pr["label"], "repo": repo, "package": pr["package_apk"] if "package_apk" in pr else pr.get("paquete_apk"),
            "ver_name": pr.get("version_apk"), "licencia": "", "estrellas": 0,
            "categoria_orion": "Utility",
        })
    # 2 · las mejores del ranking que pasaron el banco y NO son dudosas
    nuevas = []
    for r in ranking:
        pr = pruebas.get(r["repo"])
        if not pr or not pr["veredicto"].startswith("APTO"):
            continue
        nuevas.append(r)

    # dentro de cada montón, orden por puntos (las recuperables no tienen puntos: van por orden de issue)
    seleccion = [("recuperar", x, perdidas[x["repo"]]) for x in recuperables] + \
                [("nueva", x, pruebas[x["repo"]]) for x in nuevas]
    info = json.loads((RAIZ / "datos" / "info-repos.json").read_text(encoding="utf-8"))
    salida = []
    for tipo, app, medida in seleccion:
        f = fila(app, medida, info.get(app["repo"].lower()) or info.get(app["repo"]))
        f["_tipo"] = tipo
        f["_evidencia"] = {
            "veredicto": medida["veredicto"], "release": medida.get("release"),
            "sha256": medida.get("sha256"), "abis": medida.get("abis"),
            "firma": medida.get("firma"),
            "digest_coincide": medida.get("digest_coincide"),
            "estrellas": (info.get(app["repo"].lower()) or info.get(app["repo"]) or {}).get("stargazerCount"),
        }
        salida.append(f)

    # Orden por mérito: primero lo que alguien ya pidió y se perdió (su envío está cerrado como
    # aprobado), y dentro de cada montón por estrellas. El orden no cambia el contenido.
    def merito(f):
        return (0 if f["_tipo"] == "recuperar" else 1,
                -(f["_evidencia"].get("estrellas") or 0))
    salida.sort(key=merito)
    fuera_json = [{k: v for k, v in f.items() if not k.startswith("_")} for f in salida]
    (RAIZ / "datos" / "propuesta-apps.json").write_text(
        json.dumps(fuera_json, ensure_ascii=False, indent=2), encoding="utf-8")
    (RAIZ / "datos" / "propuesta-evidencia.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"propuesta: {len(fuera_json)} apps · recuperadas {sum(1 for f in salida if f['_tipo']=='recuperar')} · "
          f"nuevas {sum(1 for f in salida if f['_tipo']=='nueva')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

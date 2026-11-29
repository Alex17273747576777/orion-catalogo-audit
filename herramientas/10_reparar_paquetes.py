#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""10 · Arregla las fichas cuyo `packageName` no es un paquete, midiendo el APK de verdad.

EL PROBLEMA
-----------
44 fichas de `apps.json` tienen `packageName` que no es un nombre de paquete:

  22 de PC      'GIMP', 'qBittorrent', '9NTM2QC6QWS7' (el id de Microsoft Store)…
                En PC el campo es un identificador de tienda y ahí es correcto. Se dejan.
  22 de Android y TV  con basura real:
                'app:Birday package:com.minar.birday Launcher:…'   ← la salida de `aapt dump badging`
                '`org.woheller69.gptassist`'                        ← con comillas invertidas
                'app-release.apk', 'v1.*.0.apk', 'Relay-1.0.9.exe'   ← el nombre del archivo
                'deve.luca.birthdawn\ndeve.luca.birthdawn'           ← dos veces y con salto de línea
                'com. buddyapps.atmosplayer', 'com. revera. app'     ← espacios
                'Net-Merge', 'Aniverse', 'music-assistant'          ← el nombre de la app

QUÉ HACE
--------
Para cada ficha Android/TV con paquete inválido:
  1. Mira si una de las candidatas (nombre de archivo, prefijo `package:`, la propia cadena
     limpiada) ya **es** el paquete. Ahí no hace falta descargar nada: es un arreglo de texto
     demostrable, y se marca como `de_texto`.
  2. Si no, descarga el `.apk` de la última release (tope 200 MB), le pasa el banco
     (`04_banco_apk.py`, que lee el manifiesto AXML de verdad) y toma el paquete medido.
     Se marca como `medido_en_apk`, con el `archivo`, el SHA-256 y la URL de origen.
  3. Si no hay APK descargable (`Relay-1.0.9.exe` es un instalador de Windows en una ficha
     marcada Android), **no inventa**: la ficha se marca `sin_apk` y se propone corregir su
     plataforma a mano.

Lo que no puede pasar: que la herramienta escriba un paquete que no haya visto. Cada valor de
salida lleva su prueba (`archivo` + `sha256`) o su origen de texto.

SALIDA
------
`datos/paquetes-reparados.json` — una fila por ficha tocada, con `antes`, `despues`, `como`.
`datos/apps-parche.json` — **solo** las fichas que cambian, con la ficha entera ya corregida, en
el formato de `apps.json` para aplicarlas con un parche pequeño en vez de subir el archivo entero.

USO
---
    python3 herramientas/10_reparar_paquetes.py            # solo analiza, no descarga nada
    GH_TOKEN=… python3 herramientas/10_reparar_paquetes.py --descargar
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CACHE = RAIZ / "datos" / "apk-cache.json"   # mediciones ya hechas: no se repiten en cada pasada
APPS = Path(os.environ.get("ORION_APPS", "/home/user/orion-apps/apps.json"))
sys.path.insert(0, str(RAIZ / "herramientas"))
from importlib import import_module  # noqa: E402

banco = import_module("04_banco_apk") if (RAIZ / "herramientas" / "04_banco_apk.py").exists() else None
if banco is None:  # importable como módulo aunque el nombre empiece por número
    import importlib.util
    spec = importlib.util.spec_from_file_location("banco", RAIZ / "herramientas" / "04_banco_apk.py")
    banco = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(banco)

PAQUETE_OK = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")
TOPE = 200 * 1024 * 1024


def es_android(ficha: dict) -> bool:
    return (ficha.get("platform") or "").strip().lower() in ("android", "tv")


def candidatos_de_texto(valor: str) -> list[str]:
    """Saca todos los paquetes que la propia cadena ya contiene. No inventa: solo recorta."""
    salida = []
    # PRIMERO la cadena tal cual con los espacios alrededor de los puntos quitados: si de ahí sale
    # un paquete válido, es la lectura más fiel. Sin este orden, 'com. buddyapps.atmosplayer' daba
    # 'buddyapps.atmosplayer', porque al partir por espacios el primer trozo válido es el segundo.
    compacto = re.sub(r"\s*\.\s*", ".", valor).strip().strip("`'\"")
    if PAQUETE_OK.fullmatch(compacto):
        salida.append(compacto)
    for trozo in re.split(r"[\s,;|]+", valor.replace("\\n", "\n")):
        t = trozo.strip().strip("`'\"()[]")
        t = t.removeprefix("package:").removeprefix("paquete:")
        t = t.strip().strip("`'\"")
        if PAQUETE_OK.fullmatch(t):
            salida.append(t)
    # el caso 'com.duorhythm.app\ncom.duorhythm.app' y 'com.akosdevhu.QuickWallet\n'
    for linea in valor.replace("\\n", "\n").split("\n"):
        t = linea.strip().strip("`'\"")
        if PAQUETE_OK.fullmatch(t):
            salida.append(t)
    vistos, unicos = set(), []
    for c in salida:
        if c not in vistos:
            vistos.add(c)
            unicos.append(c)
    return unicos


def repo_de(ficha: dict) -> str:
    for clave in ("githubRepo", "repoUrl"):
        v = (ficha.get(clave) or "").strip()
        m = re.match(r"https?://(?:www\.)?github\.com/([^/]+)/([^/?#]+)", v, re.I)
        if m:
            return f"{m.group(1)}/{m.group(2).removesuffix('.git')}"
        if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", v):
            return v
    return ""


def api(url: str) -> dict:
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "orion-audit",
        **({"Authorization": f"Bearer {os.environ['GH_TOKEN']}"} if os.environ.get("GH_TOKEN") else {}),
    })
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def elegir_apk(release: dict) -> dict | None:
    """Elige el adjunto que un teléfono arm64 puede instalar.

    Reglas, en orden, aprendidas de las 13 releases de este lote:
      · `vetro-arm64-v8a.apk` gana a `app-release.apk` (que puede ser universal o no serlo).
      · `net-merge_0.4.2_aarch64.apk` gana a los ocho `.apk` de otras arquitecturas: un `armhf`
        o un `x86_64` no se instala en un teléfono.
      · `app-debug.apk` se acepta solo si no hay nada mejor, y se anota: una build de depuración
        no es lo que debe entregar una tienda.
      · Nada de excluir por la palabra `tv` en el nombre: `tvOS-Launcher` es un lanzador de
        Android TV y su APK es el bueno. Antes lo excluía y la ficha quedaba sin arreglar.
    """
    candidatos = [a for a in release.get("assets", []) if a["name"].lower().endswith(".apk")]
    if not candidatos:
        return None

    def puntua(a):
        n = a["name"].lower()
        p = 0
        if any(x in n for x in ("arm64", "aarch64")):
            p += 100
        if "universal" in n or "fdroid" in n or "foss" in n:
            p += 20
        if any(x in n for x in ("armv7", "armeabi", "armhf", "x86", "ppc64", "s390x",
                                "riscv", "loongarch")):
            p -= 50
        if "debug" in n:
            p -= 30
        return (p, a["size"])

    return max(candidatos, key=puntua)


def medir_remoto(repo: str) -> dict:
    """Mide el APK de la última release. Cachea por repo, así una segunda pasada no gasta API."""
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    if repo.lower() in cache:
        return {**cache[repo.lower()], "de_cache": True}
    r = _medir_remoto(repo)
    if r.get("paquete"):
        cache[repo.lower()] = r
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def _medir_remoto(repo: str) -> dict:
    # Sin token también funciona: la API pública da 60 peticiones por hora y aquí sobran. El token,
    # si está en el entorno, solo sube el límite — no es un requisito para arreglar 13 fichas.
    try:
        rel = api(f"https://api.github.com/repos/{repo}/releases/latest")
    except urllib.error.HTTPError as e:
        if e.code == 403 and "rate limit" in str(e).lower() + str(e.headers.get("x-ratelimit-remaining", "")):
            reset = e.headers.get("x-ratelimit-reset")
            return {"error": "límite de la API agotado", "reintentar_en": reset,
                    "no_es_un_defecto_de_la_ficha": True}
        return {"error": f"release: HTTP {e.code}"}
    except Exception as e:
        return {"error": f"release: {e}"}
    apk = elegir_apk(rel)
    if not apk:
        # No todo lo que está en una ficha Android es una app de Android. Si la release solo trae
        # .exe/.dmg/.deb/.rpm/.pkg.tar.zst, lo que falla no es el `packageName`: es la plataforma.
        tipos = sorted({a["name"].rsplit(".", 1)[-1].lower() for a in rel.get("assets", []) if "." in a["name"]})
        return {"error": "la última release no trae .apk", "assets": tipos,
                "plataforma_sospechosa": bool(tipos) and not any(t == "apk" for t in tipos)}
    if apk["size"] > TOPE:
        return {"error": f"demasiado grande ({apk['size'] // 1048576} MB)"}
    destino = Path(tempfile.mkdtemp()) / apk["name"]
    try:
        req = urllib.request.Request(apk["browser_download_url"],
                                     headers={"User-Agent": "orion-audit"})
        with urllib.request.urlopen(req, timeout=300) as r, open(destino, "wb") as f:
            while trozo := r.read(1 << 20):
                f.write(trozo)
    except Exception as e:
        return {"error": f"descarga: {e}"}
    m = banco.medir(destino)
    sha = hashlib.sha256(destino.read_bytes()).hexdigest()
    destino.unlink(missing_ok=True)
    return {
        "paquete": m.get("paquete"), "version": m.get("version_name"),
        "abis": m.get("abis"), "archivo": apk["name"], "sha256": sha,
        "url": apk["browser_download_url"], "digest_api": apk.get("digest"),
        "digest_coincide": (apk.get("digest") or "").replace("sha256:", "") == sha,
        "bytes": apk["size"],
    }


def main(argv: list[str]) -> int:
    descargar = "--descargar" in argv
    apps = json.loads(APPS.read_text(encoding="utf-8"))
    filas, parche = [], {}
    for ficha in apps:
        valor = (ficha.get("packageName") or "").strip()
        if not valor or PAQUETE_OK.fullmatch(valor):
            continue
        fila = {"id": ficha.get("id"), "nombre": ficha.get("name"),
                "plataforma": ficha.get("platform"), "antes": valor}
        if not es_android(ficha):
            fila["como"] = "no aplica (PC: el campo es un id de tienda, no un paquete Android)"
            filas.append(fila)
            continue
        textos = candidatos_de_texto(valor)
        if textos:
            fila.update(despues=textos[0], como="de_texto", nota="el paquete ya estaba en la cadena")
        elif descargar:
            repo = repo_de(ficha)
            if not repo:
                fila["como"] = "sin_repo"
            else:
                r = medir_remoto(repo)
                if r.get("paquete") and PAQUETE_OK.fullmatch(r["paquete"]):
                    fila.update(despues=r["paquete"], como="medido_en_apk", **r)
                else:
                    fila.update(como="sin_apk", error=r.get("error") or "el APK no declara paquete")
                    if r.get("assets"):
                        fila["assets"] = r["assets"]
                    if r.get("plataforma_sospechosa"):
                        fila["plataforma_sospechosa"] = True
        else:
            fila["como"] = "pendiente (correr con --descargar)"
        filas.append(fila)
        if fila.get("despues"):
            corregida = dict(ficha)
            corregida["packageName"] = fila["despues"]
            parche[ficha["id"]] = corregida

    (RAIZ / "datos" / "paquetes-reparados.json").write_text(
        json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    (RAIZ / "datos" / "apps-parche.json").write_text(
        json.dumps(list(parche.values()), ensure_ascii=False, indent=1), encoding="utf-8")

    for f in filas:
        marca = {"de_texto": "TEXTO ", "medido_en_apk": "MEDIDO", "sin_apk": "SIN APK",
                 "sin_repo": "SIN REPO", "no aplica (PC: el campo es un id de tienda, no un paquete Android)": "PC    ",
                 "pendiente (correr con --descargar)": "PEND  "}.get(f.get("como"), "?     ")
        print(f"{marca} {str(f['id'])[:30]:32} {str(f['antes'])[:46]:48} → {f.get('despues') or f.get('error') or ''}")
    from collections import Counter
    print("\n", dict(Counter(f["como"] for f in filas)))
    print(f"\n{len(parche)} fichas corregidas · datos/paquetes-reparados.json · datos/apps-parche.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

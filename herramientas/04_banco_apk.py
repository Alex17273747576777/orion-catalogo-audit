#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""04 · El banco: pasar por la vara de la casa un APK antes de proponerlo.

POR QUÉ EXISTE
--------------
Se pidió «probarla tú para asegurar su funcionamiento». Un APK no se «prueba» como se prueba
una web: no hay navegador ni emulador en este entorno. Lo que sí se puede hacer —y es lo que
ninguna tienda de estas hace antes de publicar— es **abrir el binario y medirlo**:

  · ¿qué declara su manifiesto? paquete, versión, SDK mínimo y objetivo, permisos peligrosos
  · ¿para qué arquitecturas está compilado? (`lib/<abi>/`) — si no trae `arm64-v8a`, no se
    instala en la mayoría de los teléfonos de 2026
  · ¿dónde está firmado? firma v1 (JAR) · v2/v3 (bloque APK Signing Block) — sin firma no instala
  · ¿es un APK de verdad o un zip con otro nombre? (`AndroidManifest.xml` existe y empieza por
    el formato binario de AXML, no por XML de texto)
  · ¿su contenido coincide con lo anunciado? hash SHA-256 del archivo descargado

El método de arquitecturas y empaquetado es el de `censo_apk.py` de mi propio proyecto
`gltools-reborn` (dos ejes: nativas almacenadas o comprimidas, datos comprimidos o no), que
existe justo porque una release se publicó prometiendo «universal» sin que nadie lo midiera.

QUÉ NO HACE (y hay que decirlo)
-------------------------------
  · NO ejecuta la app. Sin emulador no hay forma honesta de decir «funciona».
  · NO analiza código malicioso. Lee el manifiesto y la firma; no descompila ni busca cargas
    dinámicas. Una app puede ser dañina y pasar este banco entero.

USO
---
    python3 herramientas/04_banco_apk.py archivo.apk [archivo.apk ...]
    python3 herramientas/04_banco_apk.py --json  salida.json  archivo.apk
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path

# Android exige que existan al menos estas para instalar en un teléfono ARM de 64 bits.
ABI_ESPERADAS = ("arm64-v8a", "armeabi-v7a")
ABI_TODAS = ("arm64-v8a", "armeabi-v7a", "x86", "x86_64")

# Permisos que conceden acceso a datos del usuario o a control del aparato. No son «malos»:
# son los que hay que justificar al proponer una app.
PELIGROSOS = {
    "android.permission.READ_SMS", "android.permission.SEND_SMS", "android.permission.RECEIVE_SMS",
    "android.permission.READ_CALL_LOG", "android.permission.CALL_PHONE",
    "android.permission.READ_CONTACTS", "android.permission.WRITE_CONTACTS",
    "android.permission.ACCESS_FINE_LOCATION", "android.permission.ACCESS_BACKGROUND_LOCATION",
    "android.permission.CAMERA", "android.permission.RECORD_AUDIO",
    "android.permission.READ_EXTERNAL_STORAGE", "android.permission.WRITE_EXTERNAL_STORAGE",
    "android.permission.MANAGE_EXTERNAL_STORAGE", "android.permission.QUERY_ALL_PACKAGES",
    "android.permission.SYSTEM_ALERT_WINDOW", "android.permission.REQUEST_INSTALL_PACKAGES",
    "android.permission.BIND_ACCESSIBILITY_SERVICE", "android.permission.POST_NOTIFICATIONS",
}
RED = {"android.permission.INTERNET", "android.permission.ACCESS_NETWORK_STATE"}

# El manifiesto dentro de un APK es AXML (XML binario de Android), no texto.
MAGIA_AXML = b"\x03\x00\x08\x00"


def _uleb(buf: bytes, pos: int) -> tuple[int, int]:
    resultado = 0
    desplazamiento = 0
    while True:
        b = buf[pos]
        pos += 1
        resultado |= (b & 0x7F) << desplazamiento
        if not b & 0x80:
            return resultado, pos
        desplazamiento += 7


def leer_strings_axml(buf: bytes) -> list[str]:
    """Saca la tabla de cadenas del AXML. Con eso se leen paquete, versión y permisos.

    Formato medido, no supuesto: en UTF-16 el largo es un `uint16` little-endian (con bit
    0x8000 para las cadenas de más de 32 767), NO un varint. La primera versión de esta
    función usaba ULEB128 y devolvía «琀栀攀洀攀» donde el archivo dice «theme»: el fallo se vio
    porque el banco no encontró ni un permiso en un APK que pide cuatro.
    """
    if len(buf) < 8 or buf[:4] != MAGIA_AXML:
        return []
    pos = 8
    while pos + 8 <= len(buf):
        tipo, cab, tam = struct.unpack_from("<HHI", buf, pos)
        if tam <= 0:
            break
        if tipo == 0x0001:                                  # RES_STRING_POOL_TYPE
            n, _estilos, flags, strings_start, _ = struct.unpack_from("<IIIII", buf, pos + 8)
            utf8 = bool(flags & 0x100)
            base = pos + strings_start
            offs = struct.unpack_from("<%dI" % n, buf, pos + cab)
            fuera: list[str] = []
            for o in offs:
                p = base + o
                if utf8:
                    # dos largos: longitud utf-16 y longitud utf-8
                    ln16 = buf[p]; p += 1
                    if ln16 & 0x80:
                        ln16 = ((ln16 & 0x7F) << 8) | buf[p]; p += 1
                    ln8 = buf[p]; p += 1
                    if ln8 & 0x80:
                        ln8 = ((ln8 & 0x7F) << 8) | buf[p]; p += 1
                    fuera.append(buf[p:p + ln8].decode("utf-8", "replace"))
                else:
                    ln = struct.unpack_from("<H", buf, p)[0]; p += 2
                    if ln & 0x8000:
                        ln = ((ln & 0x7FFF) << 16) | struct.unpack_from("<H", buf, p)[0]; p += 2
                    fuera.append(buf[p:p + ln * 2].decode("utf-16-le", "replace"))
            return fuera
        pos += tam
    return []


# Tipos de chunk del XML binario de Android que hacen falta aquí.
RES_XML_START_ELEMENT = 0x0102


def atributos_manifiesto(buf: bytes, cadenas: list[str]) -> dict[str, str]:
    """Lee los atributos del primer elemento `<manifest>`: `package`, `versionName`, etc.

    Por qué no basta con buscar en la tabla de cadenas: la primera versión de este banco
    intentaba adivinar el paquete por el prefijo común de las clases, y devolvía
    `com.pichillilorenzo.flutter_inappwebview_android.chrome_custom_tabs` (una librería) en vez
    de `com.gopeed.gopeed`. Un manifiesto AXML dice el paquete en un atributo con nombre
    `package`; leerlo es exacto, adivinarlo no. Aquí se lee.
    """
    salida: dict[str, str] = {}
    if len(buf) < 8 or buf[:4] != MAGIA_AXML:
        return salida
    pos = 8
    while pos + 8 <= len(buf):
        tipo, cab, tam = struct.unpack_from("<HHI", buf, pos)
        if tam <= 0 or pos + tam > len(buf):
            break
        if tipo == RES_XML_START_ELEMENT:
            # nodo: linea(4) comentario(4) ns(4) nombre(4) atributoInicio(2) atributoTam(2)
            #       atributoConteo(2) idConteo(2) claseConteo(2) estiloConteo(2)
            base = pos + cab
            ns, nombre, attr_inicio, attr_tam, attr_conteo = struct.unpack_from("<IIHHH", buf, base)
            nombre_el = cadenas[nombre] if nombre < len(cadenas) else ""
            if nombre_el == "manifest":
                for k in range(attr_conteo):
                    off = base + attr_inicio + k * attr_tam
                    _ns, n_idx, raw, _sz, _r0, _tipo_v, _dato = struct.unpack_from("<IIIHBBI", buf, off)
                    clave = cadenas[n_idx] if n_idx < len(cadenas) else ""
                    if raw != 0xFFFFFFFF and raw < len(cadenas):
                        salida[clave] = cadenas[raw]
                return salida
        pos += tam
    return salida


def firma(apk: zipfile.ZipFile, crudo: bytes) -> dict:
    """Firma v1 = META-INF/*.RSA|DSA|EC; v2/v3 = bloque de firma antes del directorio central."""
    v1 = [n for n in apk.namelist() if n.upper().startswith("META-INF/")
          and n.upper().endswith((".RSA", ".DSA", ".EC"))]
    v2 = v3 = False
    try:
        # El APK Signing Block está justo antes del EOCD; su magia es "APK Sig Block 42".
        eocd = crudo.rfind(b"PK\x05\x06")
        if eocd > 0:
            cd_off = struct.unpack_from("<I", crudo, eocd + 16)[0]
            if crudo[cd_off - 16:cd_off] == b"APK Sig Block 42":
                tam_bloque = struct.unpack_from("<Q", crudo, cd_off - 24)[0]
                inicio = cd_off - 8 - tam_bloque
                p = inicio + 8
                while p < cd_off - 24:
                    par_tam = struct.unpack_from("<Q", crudo, p)[0]
                    par_id = struct.unpack_from("<I", crudo, p + 8)[0]
                    if par_id == 0x7109871A:
                        v2 = True
                    elif par_id in (0xF05368C0, 0x1B93AD61):
                        v3 = True
                    p += 8 + par_tam
    except Exception:                                        # noqa: BLE001
        pass
    return {"v1": bool(v1), "v2": v2, "v3": v3,
            "alguna": bool(v1) or v2 or v3}


def medir(ruta: Path) -> dict:
    crudo = ruta.read_bytes()
    salida: dict = {
        "archivo": ruta.name,
        "bytes": len(crudo),
        "sha256": hashlib.sha256(crudo).hexdigest(),
        "es_zip": zipfile.is_zipfile(ruta),
        "problemas": [],
    }
    if not salida["es_zip"]:
        salida["problemas"].append("no es un ZIP: no es un APK")
        return salida
    with zipfile.ZipFile(ruta) as z:
        nombres = z.namelist()
        salida["entradas"] = len(nombres)
        tiene_manifest = "AndroidManifest.xml" in nombres
        salida["tiene_manifiesto"] = tiene_manifest
        if not tiene_manifest:
            salida["problemas"].append("sin AndroidManifest.xml: no es un APK")
        else:
            axml = z.read("AndroidManifest.xml")
            salida["manifiesto_axml"] = axml[:4] == MAGIA_AXML
            if not salida["manifiesto_axml"]:
                salida["problemas"].append("el manifiesto no es AXML binario")
            cadenas = leer_strings_axml(axml)
            perms = sorted({c for c in cadenas if c.startswith("android.permission.")}
                           | {c for c in cadenas if c.lower().startswith("com.") and c.endswith(".permission.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION")})
            salida["permisos"] = perms
            salida["permisos_peligrosos"] = [p for p in perms if p in PELIGROSOS]
            salida["pide_red"] = any(p in RED for p in perms)
            # El paquete es `<paquete>.<Algo>` (Actividad, App, Servicio) o
            # `<paquete>.DYNAMIC_RECEIVER_...`; se busca el PREFIJO COMÚN que comparten esas
            # clases. Buscar «la cadena que parece un paquete» devolvía «2.2.1», que también
            # tiene puntos: aquí se mide, no se adivina.
            atributos = atributos_manifiesto(axml, cadenas)
            salida["paquete"] = atributos.get("package")
            salida["version_name"] = atributos.get("versionName")
            salida["version_code"] = atributos.get("versionCode")
            salida["atributos_manifiesto"] = atributos
        libs = [n for n in nombres if n.startswith("lib/") and n.endswith(".so")]
        abis = sorted({n.split("/")[1] for n in libs})
        salida["abis"] = abis
        salida["nativas"] = len(libs)
        salida["universal"] = all(a in abis for a in ABI_ESPERADAS)
        if not salida["universal"] and libs:
            salida["problemas"].append("le faltan arquitecturas: %s" % (set(ABI_ESPERADAS) - set(abis)))
        # empaquetado de las nativas: almacenadas (moderno) o comprimidas (heredado)
        almacenadas = sum(1 for i in z.infolist()
                          if i.filename in libs and i.compress_type == zipfile.ZIP_STORED)
        salida["nativas_almacenadas"] = almacenadas
        salida["nativas_comprimidas"] = len(libs) - almacenadas
        salida["firma"] = firma(z, crudo)
        if not salida["firma"]["alguna"]:
            salida["problemas"].append("sin firma: Android no lo instala")
        salida["dex"] = sorted(n for n in nombres if n.endswith(".dex"))
    return salida


def veredicto(m: dict, paquete_esperado: str | None = None) -> str:
    """APTO no significa «funciona»: significa «es un APK instalable y es el que dice ser»."""
    if paquete_esperado and m.get("paquete") and m["paquete"].lower() != paquete_esperado.lower():
        return "PAQUETE NO COINCIDE"
    if not m.get("es_zip") or not m.get("tiene_manifiesto"):
        return "NO ES UN APK"
    if not m["firma"]["alguna"]:
        return "NO INSTALA (sin firma)"
    if m["nativas"] and "arm64-v8a" not in m["abis"]:
        # En 2026 casi todos los teléfonos son arm64: un APK sin arm64 no se instala en ellos.
        return "NO INSTALA EN ARM64"
    if not m["universal"] and m["nativas"]:
        # Le falta alguna arquitectura pero tiene arm64: se instala en un teléfono moderno.
        # No es un defecto; es una nota que la ficha tiene que decir.
        return "APTO (solo %s)" % ",".join(m["abis"])
    return "APTO"


def main(argv: list[str]) -> int:
    destino = None
    if "--json" in argv:
        i = argv.index("--json")
        destino = Path(argv[i + 1])
        del argv[i:i + 2]
    esperado = None
    if "--paquete" in argv:
        i = argv.index("--paquete")
        esperado = argv[i + 1]
        del argv[i:i + 2]
    rutas = [Path(a) for a in argv[1:]]
    if not rutas:
        print(__doc__)
        return 2
    filas = []
    for r in rutas:
        m = medir(r)
        m["veredicto"] = veredicto(m, esperado)
        filas.append(m)
        print(f"{m['veredicto']:24} {m['archivo'][:44]:46} "
              f"{m['bytes']/1048576:6.2f} MB · abis={','.join(m.get('abis') or []) or '—'} · "
              f"firma v1={m.get('firma',{}).get('v1')} v2={m.get('firma',{}).get('v2')} "
              f"v3={m.get('firma',{}).get('v3')} · pkg={m.get('paquete')} {m.get('version_name') or ''}")
        for p in m["problemas"]:
            print(f"    ! {p}")
        if m.get("permisos_peligrosos"):
            print(f"    · permisos a justificar: {', '.join(x.split('.')[-1] for x in m['permisos_peligrosos'])}")
    if destino:
        destino.write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\n{destino}")
    return 0 if all(f["veredicto"] == "APTO" for f in filas) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

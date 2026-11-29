#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""El banco tiene que morder: un APK roto tiene que salir rojo, y un APK sano verde.

POR QUÉ EXISTE ESTA PRUEBA
--------------------------
El banco se escribió rápido y se equivocó tres veces seguidas, siempre en la misma dirección:
dando por bueno lo que no había medido.

  1. Leía el largo de las cadenas del manifiesto como varint cuando es `uint16`: devolvía
     «琀栀攀洀攀» donde el archivo dice «theme», y no encontraba ni un permiso.
  2. Adivinaba el paquete por el prefijo de las clases y devolvía el paquete de una librería
     de Flutter (`com.pichillilorenzo.flutter_inappwebview_android...`) en vez del de la app.
  3. Elegía el `.apk` más pequeño del release, que era la build de televisor.

Las tres se cazaron a mano, con APKs reales. Esta prueba las fija para que no vuelvan: se
construyen APKs sintéticos con un manifiesto AXML mínimo y se exige el veredicto.

Se construye el AXML a mano, byte a byte, porque el punto es justamente que el lector se
equivoque de formato. Con un XML de texto la prueba no probaría nada.
"""
import importlib.util
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("banco", RAIZ / "herramientas" / "04_banco_apk.py")
banco = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(banco)

PAQUETE = "com.ejemplo.prueba"


def tabla_cadenas(cadenas: list[str]) -> bytes:
    """RES_STRING_POOL_TYPE en UTF-16, que es lo que escribe AAPT para el manifiesto."""
    datos = b""
    offs = []
    for c in cadenas:
        offs.append(len(datos))
        datos += struct.pack("<H", len(c)) + c.encode("utf-16-le") + b"\x00\x00"
    while len(datos) % 4:
        datos += b"\x00"
    cabecera = 28
    inicio = cabecera + 4 * len(cadenas)
    cuerpo = struct.pack("<%dI" % len(cadenas), *offs) + datos
    total = 8 + cabecera + len(cuerpo) - 8
    return (struct.pack("<HHI", 0x0001, cabecera, 8 + cabecera + len(cuerpo) - 8)
            + struct.pack("<IIIII", len(cadenas), 0, 0, inicio, 0) + cuerpo)


def elemento_manifest(cadenas: list[str], paquete: str, version: str) -> bytes:
    """Un RES_XML_START_ELEMENT con nombre `manifest` y dos atributos con valor literal."""
    idx = {c: i for i, c in enumerate(cadenas)}
    atributos = b""
    for clave, valor in (("package", paquete), ("versionName", version)):
        atributos += struct.pack("<IIIHBBI", 0xFFFFFFFF, idx[clave], idx[valor],
                                 len(valor), 0, 0x03, idx[valor])
    tam_atributos = len(atributos) // 2
    cuerpo = (struct.pack("<II", 0, 0)                      # linea, comentario
              + struct.pack("<II", 0xFFFFFFFF, idx["manifest"])
              + struct.pack("<HHHHHH", 20, 20, 2, 0, 0, 0)
              + atributos)
    return struct.pack("<HHI", 0x0102, 16, 8 + len(cuerpo)) + cuerpo


def axml(paquete: str, version: str, permisos: list[str]) -> bytes:
    cadenas = ["manifest", "package", "versionName", paquete, version,
               "android.permission.INTERNET"] + permisos
    cabecera = struct.pack("<HHI", 0x0003, 8, 0)            # se recalcula al final
    cuerpo = tabla_cadenas(cadenas) + elemento_manifest(cadenas, paquete, version)
    total = 8 + len(cuerpo)
    return struct.pack("<HHI", 0x0003, 8, total) + cuerpo


def construir(ruta: Path, paquete: str = PAQUETE, version: str = "1.2.3",
              abis=("arm64-v8a", "armeabi-v7a"), con_manifiesto=True, firmado=True) -> Path:
    with zipfile.ZipFile(ruta, "w") as z:
        if con_manifiesto:
            z.writestr("AndroidManifest.xml", axml(paquete, version,
                                                   ["android.permission.CAMERA"]))
        for abi in abis:
            z.writestr(zipfile.ZipInfo("lib/%s/libnativa.so" % abi), b"\x7fELF" + b"\0" * 600)
    if firmado:
        # Bloque de firma v2 sintético, en el orden que exige el formato:
        #   [contenido] [tamaño del par][par: tamaño(8) + id(4) + valor] [tamaño del bloque(8)]
        #   [magia de 16 bytes] [directorio central] [EOCD]
        # El tamaño del bloque cuenta desde el primer tamaño de par hasta la magia inclusive.
        original = ruta.read_bytes()
        eocd_off = len(original) - 22
        cd_off = struct.unpack_from("<I", original, eocd_off + 16)[0]
        par_valor = b"\x00" * 8
        par = struct.pack("<QI", len(par_valor) + 4, 0x7109871A) + par_valor
        tam_bloque = len(par) + 8 + 16
        bloque = struct.pack("<Q", len(par)) + par + struct.pack("<Q", tam_bloque) + b"APK Sig Block 42"
        nuevo_cd = cd_off + len(bloque)
        cuerpo = original[:cd_off] + bloque + original[cd_off:]
        fin = len(cuerpo) - 22
        cuerpo = cuerpo[:fin + 16] + struct.pack("<I", nuevo_cd) + cuerpo[fin + 20:]
        ruta.write_bytes(cuerpo)
    return ruta


class BancoTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    # --- lo que el banco TIENE que aceptar ---------------------------------------------
    def test_un_apk_sano_sale_apto_y_con_el_paquete_del_manifiesto(self):
        m = banco.medir(construir(self.d / "sano.apk"))
        self.assertEqual(m["paquete"], PAQUETE, "el paquete se lee del atributo, no se adivina")
        self.assertEqual(m["version_name"], "1.2.3")
        self.assertEqual(m["veredicto"] if "veredicto" in m else banco.veredicto(m), "APTO")
        self.assertIn("android.permission.CAMERA", m["permisos"])

    # --- lo que TIENE que rechazar ----------------------------------------------------
    def test_sin_manifiesto_no_es_un_apk(self):
        m = banco.medir(construir(self.d / "sin.apk", con_manifiesto=False))
        self.assertEqual(banco.veredicto(m), "NO ES UN APK")

    def test_un_zip_que_no_es_zip_no_es_un_apk(self):
        ruta = self.d / "falso.apk"
        ruta.write_bytes(b"esto no es un zip")
        self.assertEqual(banco.veredicto(banco.medir(ruta)), "NO ES UN APK")

    def test_sin_firma_no_instala(self):
        m = banco.medir(construir(self.d / "nofirma.apk", firmado=False))
        self.assertFalse(m["firma"]["alguna"])
        self.assertEqual(banco.veredicto(m), "NO INSTALA (sin firma)")

    def test_sin_arm64_no_instala_en_un_telefono_de_2026(self):
        m = banco.medir(construir(self.d / "armv7.apk", abis=("armeabi-v7a",)))
        self.assertEqual(banco.veredicto(m), "NO INSTALA EN ARM64")

    def test_solo_arm64_es_apto_con_nota(self):
        m = banco.medir(construir(self.d / "arm64.apk", abis=("arm64-v8a",)))
        self.assertTrue(banco.veredicto(m).startswith("APTO"))
        self.assertIn("arm64-v8a", banco.veredicto(m))

    def test_un_apk_que_no_es_el_que_la_tienda_dice(self):
        m = banco.medir(construir(self.d / "otro.apk", paquete="com.otro.cosa"))
        self.assertEqual(banco.veredicto(m, PAQUETE), "PAQUETE NO COINCIDE")

    # --- la regresión concreta del lector de cadenas ----------------------------------
    def test_el_largo_de_las_cadenas_es_uint16_y_no_varint(self):
        """La primera versión leía varint y devolvía «琀栀攀洀攀» en vez de «theme»."""
        crudo = axml(PAQUETE, "9.9.9", [])
        cadenas = banco.leer_strings_axml(crudo)
        self.assertIn("manifest", cadenas)
        self.assertIn(PAQUETE, cadenas)
        for c in cadenas:
            self.assertNotIn("琀", c, "si aparece un ideograma, se está leyendo mal el largo")

    def test_el_atributo_package_gana_a_la_heuristica_del_prefijo(self):
        """Con clases de librería dentro, el paquete sigue siendo el del atributo `<manifest>`."""
        crudo = axml(PAQUETE, "1.0", ["com.pichillilorenzo.flutter_inappwebview.Plugin"])
        m = banco.medir(construir(self.d / "libs.apk"))
        self.assertEqual(m["paquete"], PAQUETE)


if __name__ == "__main__":
    unittest.main(verbosity=2)

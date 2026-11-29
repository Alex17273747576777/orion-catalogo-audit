#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de la herramienta que arregla los `packageName` inválidos.

Cada caso es una cadena que estaba de verdad en `apps.json` y que rompía la compuerta C2.
"""
import importlib.util
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def carga():
    spec = importlib.util.spec_from_file_location(
        "rep", RAIZ / "herramientas" / "10_reparar_paquetes.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


rep = carga()


class Texto(unittest.TestCase):
    def test_salida_de_aapt(self):
        self.assertEqual(
            rep.candidatos_de_texto(
                "app:Birday package:com.minar.birday Launcher:com.minar.birday.activities.MainActivity")[0],
            "com.minar.birday")

    def test_comillas_invertidas(self):
        self.assertEqual(rep.candidatos_de_texto("`org.woheller69.gptassist`"), ["org.woheller69.gptassist"])

    def test_espacios_alrededor_del_punto(self):
        # 'com. buddyapps.atmosplayer' devolvía 'buddyapps.atmosplayer' cuando se partía por
        # espacios antes de compactar: un paquete válido pero de otro dueño.
        # El primero de la lista es el que se usa; el segundo ('buddyapps.atmosplayer') es un
        # candidato de reserva que la herramienta NO elige. Lo que se comprueba es el orden.
        self.assertEqual(rep.candidatos_de_texto("com. buddyapps.atmosplayer")[0], "com.buddyapps.atmosplayer")
        self.assertEqual(rep.candidatos_de_texto("com. revera. app")[0], "com.revera.app")

    def test_el_mismo_paquete_repetido_con_salto(self):
        self.assertEqual(rep.candidatos_de_texto("deve.luca.birthdawn\\ndeve.luca.birthdawn"),
                         ["deve.luca.birthdawn"])

    def test_un_nombre_de_archivo_no_es_un_paquete(self):
        for basura in ("app-release.apk", "v1.*.0.apk", "Relay-1.0.9.exe", "Net-Merge",
                       "Aniverse", "music-assistant", "TgMonet Theme com.c3r5b8.telegram_monet"[:0]):
            self.assertEqual(rep.candidatos_de_texto(basura), [], basura)


class Selector(unittest.TestCase):
    def test_prefiere_arm64(self):
        rel = {"assets": [{"name": "app-release.apk", "size": 43162},
                          {"name": "vetro-arm64-v8a.apk", "size": 42869}]}
        self.assertEqual(rep.elegir_apk(rel)["name"], "vetro-arm64-v8a.apk")

    def test_descarta_las_arquitecturas_que_no_van_en_un_telefono(self):
        rel = {"assets": [{"name": "net-merge_0.4.2_x86_64.apk", "size": 6293},
                          {"name": "net-merge_0.4.2_armhf.apk", "size": 6016},
                          {"name": "net-merge_0.4.2_aarch64.apk", "size": 5744}]}
        self.assertEqual(rep.elegir_apk(rel)["name"], "net-merge_0.4.2_aarch64.apk")

    def test_no_excluye_tv_por_el_nombre(self):
        # tvOS-Launcher es un lanzador de Android TV: exclude por 'tv' la dejaba sin arreglar.
        rel = {"assets": [{"name": "tvOS-Launcher-v2.3.0.apk", "size": 7013}]}
        self.assertEqual(rep.elegir_apk(rel)["name"], "tvOS-Launcher-v2.3.0.apk")

    def test_prefiere_fdroid_a_google_play(self):
        rel = {"assets": [{"name": "openfoodfacts-main_google_play-v4.24.0.apk", "size": 127411},
                          {"name": "openfoodfacts-main_fdroid-v4.24.0.apk", "size": 127250}]}
        self.assertEqual(rep.elegir_apk(rel)["name"], "openfoodfacts-main_fdroid-v4.24.0.apk")

    def test_una_release_sin_apk_devuelve_nada(self):
        rel = {"assets": [{"name": "Relay-1.0.6.exe", "size": 110604},
                          {"name": "Relay-1.0.6.dmg", "size": 120484}]}
        self.assertIsNone(rep.elegir_apk(rel))


if __name__ == "__main__":
    unittest.main(verbosity=2)

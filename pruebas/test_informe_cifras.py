#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Las cifras que afirma el informe, recalculadas desde los datos.

Existe por un motivo concreto: hoy el informe decía **19 apps** con Droid-ify y Appteka
dentro mientras `datos/propuesta-apps.json` ya tenía **17**. El texto y los datos se habían
separado sin que nada avisara. Una cifra escrita a mano en un informe es una promesa sin
prueba; esto la convierte en una prueba que falla.

No comprueba la prosa: comprueba los números que la prosa afirma.
"""
import importlib.util
import json
import re
import unittest
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
INFORME = RAIZ / "informe" / "INFORME-ORION.md"
APPS = Path("/home/user/orion-apps/apps.json")


def carga(nombre):
    with open(RAIZ / "datos" / nombre, encoding="utf-8") as f:
        return json.load(f)


def norm_repo(valor):
    v = (valor or "").strip()
    m = re.match(r"https?://(?:www\.)?github\.com/([^/]+)/([^/?#]+)", v, re.I)
    if m:
        return f"{m.group(1)}/{m.group(2).removesuffix('.git')}".lower()
    if re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", v):
        return v.removesuffix(".git").lower()
    return ""


@unittest.skipUnless(APPS.exists(), "hace falta la copia del catálogo en /home/user/orion-apps")
class CifrasDelInforme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.texto = INFORME.read_text(encoding="utf-8")
        cls.apps = json.loads(APPS.read_text(encoding="utf-8"))
        cls.propuesta = carga("propuesta-apps.json")

    def afirma(self, patron, valor, que):
        """Busca `patron` en el informe y exige que el número sea `valor`."""
        m = re.search(patron, self.texto)
        self.assertIsNotNone(m, f"el informe ya no afirma nada sobre {que}: se cambió la redacción")
        leido = int(m.group(1).replace(" ", ""))
        self.assertEqual(leido, valor, f"{que}: el informe dice {leido}, los datos dicen {valor}")

    def test_la_propuesta_es_del_tamano_que_dice_el_informe(self):
        self.afirma(r"La propuesta: (\d+) apps que nunca estuvieron", len(self.propuesta),
                    "tamaño de la propuesta")
        self.afirma(r"`datos/propuesta-apps\.json` — \*\*(\d+) objetos\*\*", len(self.propuesta),
                    "objetos del JSON de propuesta")

    def test_ninguna_app_propuesta_repite_paquete_del_catalogo(self):
        ya = {a.get("packageName") for a in self.apps if a.get("packageName")}
        choques = [p.get("packageName") for p in self.propuesta if p.get("packageName") in ya]
        self.assertEqual(choques, [], f"el informe dice 0 duplicadas y hay {choques}")
        self.assertIn("**0 duplicadas**", self.texto)

    def test_las_cifras_del_catalogo(self):
        self.afirma(r"\*\*([\d ]+) fichas\*\* de `apps.json`", len(self.apps), "fichas")
        sin_paquete = [a for a in self.apps if not a.get("packageName")]
        android_sin = [a for a in sin_paquete if (a.get("platform") or "").lower() == "android"]
        self.afirma(r"\*\*([\d ]+) fichas sin `packageName`\*\*", len(sin_paquete), "sin paquete")
        self.assertEqual(android_sin, [], "el informe afirma 0 Android sin paquete")
        paquetes = Counter(a["packageName"] for a in self.apps if a.get("packageName"))
        repes = sum(1 for n in paquetes.values() if n > 1)
        self.afirma(r"(\d+) paquetes declarados por dos fichas", repes, "paquetes repetidos")

    def test_la_frescura_cuadra_con_la_foto_de_fuentes(self):
        spec = importlib.util.spec_from_file_location("fr", RAIZ / "scripts" / "frescura_catalogo.py")
        fr = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fr)
        fuentes = carga("orion-fuentes.json")
        filas, _ = fr.clasificar(self.apps, fuentes)
        muertas = [f for f in filas if f["estado"] in ("repositorio borrado", "archivado", "sin release")]
        self.afirma(r"\*\*Fuente muerta = (\d+) fichas\*\*", len(muertas), "fuentes muertas")
        android = [f for f in muertas if (f["platform"] or "").lower() == "android"]
        self.afirma(r"(\d+) Android y \d+ de PC", len(android), "fuentes muertas Android")
        self.afirma(r"\d+ Android y (\d+) de PC",
                    len(muertas) - len(android), "fuentes muertas de PC")
        borrados = sum(1 for f in filas if f["estado"] == "repositorio borrado")
        self.afirma(r"repositorio borrado \(404\) \| \*\*(\d+)\*\*", borrados, "borrados")

    def test_la_politica_cuadra_con_sus_datos(self):
        pol = carga("propuesta-politica.json")
        self.assertEqual({p.get("packageName") for p in pol},
                         {p.get("packageName") for p in self.propuesta},
                         "la propuesta publicada y la que pasa la política no son las mismas apps")
        for motivo, n in (("P1", 26), ("P2", 24), ("P3", 899), ("P4", 1), ("P5", 17)):
            fila = re.search(rf"\| {motivo} \|[^|]+\| (\d+) \|", self.texto)
            self.assertIsNotNone(fila, f"el informe no da cifra de {motivo}")
            self.assertEqual(int(fila.group(1)), n, f"{motivo}")

    def test_el_parche_de_paquetes_cuadra(self):
        rep = carga("paquetes-reparados.json")
        parche = carga("apps-parche.json")
        corregidas = [f for f in rep if f.get("despues")]
        self.assertEqual(len(corregidas), len(parche),
                         "el informe dice 17 arregladas: coincide con el parche")
        self.assertIn("20 fichas Android/TV cuyo `packageName` no es un paquete, 17 se pueden",
                      self.texto)
        # cada paquete medido tiene que llevar su sha256; un paquete sin prueba no entra
        for f in rep:
            if f.get("como") == "medido_en_apk":
                self.assertTrue(f.get("sha256"), f"{f['id']} sin sha256")
                self.assertTrue(f.get("url"), f"{f['id']} sin url")
        # y el parche no puede introducir un paquete que ya esté en otra ficha
        apps = self.apps
        del_parche = {f["id"] for f in parche}
        usados = {}
        for a in apps:
            if a.get("packageName") and a["id"] not in del_parche:
                usados.setdefault(a["packageName"], set()).add(a["id"])
        for f in parche:
            otros = usados.get(f.get("packageName"), set())
            self.assertEqual(otros, set(), f"{f['id']} repetiría {f['packageName']} con {otros}")

    def test_no_quedan_restos_de_la_version_de_19(self):
        self.assertNotIn("Droid-ify | 7 832", self.texto, "la tabla sigue teniendo Droid-ify")
        self.assertNotIn("Appteka | 1 474", self.texto, "la tabla sigue teniendo Appteka")


if __name__ == "__main__":
    unittest.main(verbosity=2)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pruebas de la compuerta de frescura. Cada caso es un estado real del catálogo de hoy."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SCRIPT = RAIZ / "scripts" / "frescura_catalogo.py"


def corre(catalogo, fuentes, limite=0):
    with tempfile.TemporaryDirectory() as d:
        c = Path(d) / "apps.json"
        f = Path(d) / "fuentes.json"
        c.write_text(json.dumps(catalogo), encoding="utf-8")
        f.write_text(json.dumps(fuentes), encoding="utf-8")
        r = subprocess.run([sys.executable, str(SCRIPT), "--catalogo", str(c),
                            "--fuentes", str(f), "--limite", str(limite)],
                           capture_output=True, text=True)
        return r.returncode, r.stdout


def app(i, repo=None):
    a = {"id": i, "name": i, "platform": "Android"}
    if repo:
        a["githubRepo"] = repo
    return a


VIVA = {"estado": "ok", "isArchived": False, "pushedAt": "2026-11-20T00:00:00Z",
        "latestRelease": {"tagName": "v1", "publishedAt": "2026-11-01T00:00:00Z"},
        "releases": {"totalCount": 3}}


class FrescuraTest(unittest.TestCase):
    def test_un_catalogo_con_todas_las_fuentes_vivas_pasa(self):
        rc, out = corre([app("a", "Acme/A")], {"acme/a": VIVA}, limite=0)
        self.assertEqual(rc, 0, out)
        self.assertIn("fuente muerta", out)
        self.assertIn("0", out)

    def test_un_repositorio_borrado_cuenta_como_fuente_muerta(self):
        rc, out = corre([app("a", "Acme/A")], {"acme/a": {"estado": "no_existe"}}, limite=0)
        self.assertEqual(rc, 1, "con límite 0, una sola ficha muerta ya corta")
        self.assertIn("repositorio borrado", out)

    def test_archivado_sin_release_y_borrado_se_suman(self):
        fuentes = {
            "acme/a": {"estado": "ok", **VIVA, "isArchived": True},
            "acme/b": {"estado": "ok", **VIVA, "latestRelease": None, "releases": {"totalCount": 0}},
            "acme/c": {"estado": "no_existe"},
        }
        catalogo = [app("a", "Acme/A"), app("b", "Acme/B"), app("c", "Acme/C")]
        rc, out = corre(catalogo, fuentes, limite=3)
        self.assertEqual(rc, 0, out)
        self.assertIn("3", out)

    def test_una_ficha_sin_repositorio_no_cuenta_como_muerta(self):
        # 320 fichas de apps.json no declaran repositorio: son de PC y no es lo mismo que muerta
        rc, out = corre([app("pc")], {}, limite=0)
        self.assertEqual(rc, 0, out)
        self.assertIn("sin repositorio", out)

    def test_sin_empujon_en_12_meses_se_informa_pero_no_cuenta(self):
        viejo = {"estado": "ok", **VIVA, "pushedAt": "2022-01-01T00:00:00Z"}
        rc, out = corre([app("a", "Acme/A")], {"acme/a": viejo}, limite=0)
        self.assertEqual(rc, 0, "una app estable no es una app muerta")
        self.assertIn("sin empujón en 12 meses", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)

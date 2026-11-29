#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""01 · Cosecha de las apps de código abierto de Appteka.

POR QUÉ EXISTE
--------------
La lista de Orión Store tiene 1 747 fichas y el desarrollador la ve obsoleta. Decidir «qué
falta» mirando la tienda a ojo no es medir: es opinar. Appteka sirve su catálogo por una API
JSON pública —la misma que usa su cliente Android, `solkin/appteka-android`, que es abierto—
y esa API acepta el filtro `open_source=true`, que es exactamente el criterio que se pidió.

CÓMO
----
`GET /api/1/app/top/list?locale=en&open_source=true` devuelve 96 entradas y un `total`. El
total NO sirve: la API dice `total: 344608` con filtro y sin filtro, o sea que `total` es el
catálogo entero y el filtro no lo ajusta. Paginar con `offset` tampoco: `top/list` ignora
`offset` (`offset=500` devuelve una lista vacía). La única paginación que funciona es
`app_id=<último id recibido>`, que devuelve la página siguiente. Se para cuando la página
vuelve vacía.

RESULTADO (2026-11-29)
----------------------
101 páginas · **9 671 apps de código abierto** · las 9 671 con `source_url` (8 830 de GitHub).
De las 344 608 apps del catálogo, el 2,8 % declara código abierto.

Cada entrada trae ya `package`, `ver_name`, `ver_code`, `abi[]`, `size`, `downloads`,
`category`, `rating` y `source_url`: es decir, el paquete y el repositorio, que es justo lo
que hay que cruzar contra Orión.
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "datos" / "appteka-open-source.json"
BASE = "https://appteka.store/api/1/app/top/list?locale=en&open_source=true"


def pagina(app_id: str | None) -> dict:
    url = BASE if not app_id else f"{BASE}&app_id={app_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "orion-audit/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["result"]


def main() -> int:
    apps: dict[str, dict] = {}
    primero = pagina(None)
    res, cursor, paginas = primero, None, 0
    while True:
        for e in res["entries"]:
            apps[e["app_id"]] = e
        paginas += 1
        if len(res["entries"]) < 96:
            break
        cursor = res["entries"][-1]["app_id"]
        res = pagina(cursor)
        time.sleep(0.15)
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(list(apps.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{paginas} páginas · {len(apps)} apps de código abierto → {DESTINO.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

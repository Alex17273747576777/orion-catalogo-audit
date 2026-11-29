# orion-catalogo-audit

**Auditoría medible del catálogo de [Orion Store](https://github.com/RookieEnough/Orion-Data).**
Cosecha las apps de código abierto de las tiendas que enlazan a repositorios, las cruza contra
el catálogo por cuatro llaves, verifica cada candidata en su fuente primaria, **descarga y mide
el APK** antes de proponerla, y trae dos compuertas para que el flujo de envíos deje de decir
«aprobado» de apps que no están.

No es una lista de apps. Es el método y lo que lo mide.

---

## Por qué existe

El 2026-11-29 alguien pidió ayuda para actualizar el catálogo de Orion Store porque «la lista
está obsoleta». Antes de proponer una sola app se midió el flujo, y salió esto:

- De **88** envíos cerrados con «✅ Submission Approved» cuyas apps no están en `apps.json`,
  **85 fueron retirados a propósito** por el mantenedor (41 por «AI slop», 10 por un autor
  concreto, 1 por política de tienda, 1 por petición del propio desarrollador…). Solo 3 nunca
  entraron. El bot no pierde apps: **dice que las aprobó después de retirarlas**.
- La lista no está obsoleta por tener basura: tiene **232 fichas sin `packageName`**, 57 sin
  repositorio ni web, 11 paquetes declarados por dos fichas.
- Faltan apps: **8 259** de las 9 671 de código abierto que sirve Appteka no están, y **3 492**
  de ellas pasan los criterios de la casa.

El PR con el arreglo del flujo: **RookieEnough/Orion-Data#3698**.

---

## Las herramientas

| # | qué hace | salida |
| :-: | :-- | :-- |
| 01 | Cosecha las apps de **código abierto** de Appteka por su API pública (101 páginas, 9 671 apps) | `datos/appteka-open-source.json` |
| 02 | Cruza contra Orión por **cuatro llaves**: paquete, repositorio normalizado, nombre y dominio | `datos/cruce.json` |
| 03 | Mide 7 563 repos en fuente primaria por **GraphQL en lotes de 100** (1 punto por lote) | `datos/medidos.json` |
| 04 | **Banco de APK**: lee el manifiesto AXML de verdad, ABI, firma v1/v2/v3 y permisos | — |
| 05 | ¿Está viva la fuente de cada ficha que Orión ya publica? | `datos/orion-fuentes.json` |
| 06 | Ranking con criterios declarados, puntuación continua y sin duplicados por repositorio | `datos/ranking.json` |
| 07 | Descarga la última release y pasa el banco; verifica el SHA-256 contra el `digest` | `datos/pruebas-apk.json` |
| 08 | Escribe la propuesta en el **formato exacto** que acepta el bot de Orión | `datos/propuesta-apps.json` |
| 09 | Las reglas con las que el mantenedor retira apps (P1–P5), convertidas en filtros con recuento | `datos/propuesta-politica.json` |
| 10 | Arregla las fichas cuyo `packageName` no es un paquete: 7 recortando la cadena, 10 midiendo el APK real | `datos/paquetes-reparados.json`, `datos/apps-parche.json` |

Y en `infra/`, lo que va al PR #3698: `procesar_envios.js` (la lógica de los dos flujos, con
12 pruebas), `verificar_catalogo.py` (compuertas de contenido con baseline), `frescura_catalogo.py`
(fuentes vivas, archivadas, borradas y sin release, sin red) y las pruebas.

`scripts/verificar_catalogo.py` acepta `--parche` para medir una corrección sin tocar `apps.json`,
y `--guardar-baseline` para escribir el baseline con las claves que luego compara.

`pruebas/test_informe_cifras.py` es la prueba que evita lo que ya pasó una vez: el informe decía
**19 apps** mientras el JSON tenía **17**. Recalcula cada cifra que el informe afirma —tamaño de la
propuesta, fuentes muertas, reparto Android/PC, motivos de la política, repetidos del catálogo— y
falla si el texto y los datos se separan.

---

## Los tres errores del banco, y sus pruebas

El banco de APK se equivocó tres veces mientras se escribía, **siempre en la misma dirección:
dando por bueno lo que no había medido**.

1. Leía el largo de las cadenas del manifiesto como varint cuando el formato dice `uint16`:
   devolvía «琀栀攀洀攀» donde el archivo dice «theme», y no encontraba ni un permiso.
2. Adivinaba el paquete por el prefijo de las clases y devolvía
   `com.pichillilorenzo.flutter_inappwebview_android...` en vez de `com.gopeed.gopeed`. Ahora
   se lee el atributo `package` del elemento `<manifest>`.
3. Elegía el `.apk` más pequeño del release: `ani-tv-6.4.1-universal.apk` (build de televisor,
   paquete `me.him188.ani.tv`), `Gopeed-...-arm64-v8a.apk`, `lantern-installer.apk`.

Las tres están fijadas en `pruebas/test_banco_apk.py`, y las pruebas **muerden**: con el lector
varint fallan 4, adivinando el paquete fallan 3, sin la regla de arm64 falla 1.

---

## Cómo se corre

```bash
python3 herramientas/01_cosechar_appteka.py           # ~5 min, 101 páginas
GH_TOKEN=… python3 herramientas/02_cruce_orion.py     # necesita ../orion-apps/apps.json
GH_TOKEN=… python3 herramientas/03_medir_repos.py     # ~10 min, 1 punto por lote de 100
GH_TOKEN=… python3 herramientas/05_orion_fuentes.py
python3 herramientas/06_ranking.py
GH_TOKEN=… python3 herramientas/07_probar_apks.py     # descarga y mide cada APK
python3 herramientas/08_propuesta.py
python3 herramientas/09_politica.py --explicar         # P1–P5 sobre las 3 492 candidatas
python3 -m unittest discover -s pruebas               # 30 pruebas: banco de APK, frescura, cifras y parche
node --test infra/                                    # flujos de envío
```

`datos/appteka-open-source.json` (28 MB) es el censo crudo de Appteka. Todo lo demás se puede
regenerar desde ahí sin volver a tocar la red.

---

## Lo que este trabajo NO demuestra

- **No ejecuta ninguna app.** «APTO» significa: es un APK, tiene manifiesto, está firmado, trae
  `arm64-v8a` y su paquete es el que dice. Nada sobre si funciona o si es dañina; una app
  maliciosa pasa el banco entero.
- Los 7 563 repos se midieron por API (estrellas, licencia, último empujón, release). El README
  y la calidad del código solo se miraron en las 118 apps que se probaron.
- **518 candidatas quedaron «dudosas»** (coinciden por nombre o dominio con una ficha de Orión)
  y no se proponen.

## Licencia

GPL-3.0, la misma que el proyecto al que sirve.

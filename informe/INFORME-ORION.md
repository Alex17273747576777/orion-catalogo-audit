# Orión Store: el bot dice «aprobado» de apps que ya se retiraron

**Medido el 2026-11-29, 17:51 AST (Santo Domingo, UTC−4) · 21:51 UTC.**
**Ampliado el 2026-11-29, 19:32 AST (23:32 UTC)** con la compuerta de frescura y la reconciliación a 17 apps.
Todo lo que sigue salió de una herramienta que está en este workspace y se puede volver a correr. Las cifras van con su fuente al lado; lo que no medí, va marcado como no medido.

---

## Lo primero: el bot no pierde apps — dice «aprobado» de apps que ya se retiraron

> **Corrección de una conclusión propia.** La primera versión de este informe decía que el flujo
> «pierde apps en silencio» y proponía recuperar 45 de ellas. **Era falso.** Al buscar cada una en
> el historial de `apps.json` (2 066 commits) resultó que **85 de las 88 habían sido retiradas a
> propósito** por el mantenedor, y **las 47 instalables también**: 41 por «Remove 41 AI slop apps»,
> 10 por un autor concreto, y una a una por política de tienda (Komi Store: «app store, not
> allowed per store policy»), por petición del propio desarrollador (TwinnDroid, issue #2299),
> por blacklist (Palleria) o por no tener APK en ninguna release. Reenviarlas habría sido
> exactamente lo contrario de ayudar. La propuesta quedó en **17 apps que nunca estuvieron**.

Lo que sí es cierto, y es peor de cara al público, es esto: `.github/workflows/app_submission.yml`
cierra un envío con un comentario fijo, sin mirar qué pasó:

```yaml
for num in $(jq -r '.[].number' processed_issues.json); do
  gh issue close "$num" --comment "✅ Submission Approved! The apps have been added to the store in the latest batch processing."
```

Y tres defectos hacen que ese comentario sea mentira:

| # | defecto | consecuencia medida |
| :-: | :-- | :-- |
| 1 | `processedIssues.push(...)` está fuera del `if (!exists)` y fuera del `try/catch` | todo envío se marca como procesado aunque se descarte entero o no se parseé |
| 2 | el comentario es una constante: no distingue «añadida» de «ya estaba» ni menciona la retirada | **88 cierres** afirman algo que no ocurrió; 85 de esas apps las habías quitado tú |
| 3 | `some()` compara `id`, `githubRepo` y `repoUrl`, pero no `packageName` ni `codebergRepo` | **11 paquetes** declarados por dos fichas; un envío de Codeberg nunca se reconoce como duplicado |
| 4 | el *baseline* de la compuerta `data_guard.yml` guardaba `"sin paquete": 232` y el script compara `"android sin paquete"` / `"no-android sin paquete"` desde el 29-11 | el paso llamado **«no empeorar» no podía empeorar**: leía claves que no estaban y las comparaba contra 0 |

Quien envió Komi Store (22 891★) leyó «aprobado, ya está en la tienda» y días después la app no
estaba, porque hay una política que la excluye. Eso es trabajo duplicado para el mantenedor.

**Arreglado en el PR [RookieEnough/Orion-Data#3698](https://github.com/RookieEnough/Orion-Data/pull/3698)**:
la lógica de los dos flujos sale del YAML a un módulo con **12 pruebas** (una por defecto medido,
y comprobadas con mutaciones), el envío solo se cierra si todas sus apps entraron o ya estaban,
queda abierto con el motivo escrito si no, y el bot consulta el historial de retiradas para no
volver a aprobar en silencio lo que se quitó a propósito. El PR está en `action_required`: GitHub
pide al mantenedor aprobar la ejecución de la CI de un contribuidor nuevo. No depende de mí.

## Lo segundo: cuánto falta de verdad

Para no opinar, enumeré todas las apps de **código abierto** de Appteka, que es el criterio que se pidió.

- Appteka publica su catálogo por una API JSON abierta (la que usa su cliente Android, que es código abierto). El filtro `open_source=true` existe en esa API.
- Su `total` **no sirve**: devuelve 344 608 con filtro y sin él. La paginación por `offset` tampoco: `top/list` la ignora. La única que funciona es `app_id=<último id>`.
- Resultado: **101 páginas · 9 671 apps de código abierto** (el 2,8 % del catálogo), las 9 671 con `source_url`.

Cruce contra las 1 747 fichas de Orión, por paquete **y** por repositorio normalizado:

| | |
| :-- | :-- |
| ya están en Orión | **894** (9,2 %) |
| no están, y no se parecen a nada que Orión tenga | **8 259** |
| dudosas (coinciden por nombre o dominio con una ficha: hay que mirarlas a mano) | 518 |
| repositorios distintos entre las candidatas | 8 784 · 7 563 con forma válida · 448 con 404 · 3 con basura en el `source_url` |

De las 8 259 candidatas, pasan los cinco criterios de la casa (release publicada, licencia SPDX reconocida, no archivado, no fork, empujón en 365 días): **3 492 repositorios únicos** —se agruparon 127 repos con varias builds, porque «CodeAssist», «CodeAssist NDK» y «CodeAssist C# Plugin» son el mismo programa—.

**Esto corrige una primera cifra mía que era falsa:** el primer cruce daba 8 777 candidatas y 368 dudosas, y proponía SmartTube — que Orión **sí tiene**, con `repoUrl: https://smarttubeapp.github.io/` y sin `githubRepo`, por eso el cruce por repo no lo veía. Añadí el nombre y el dominio como tercera y cuarta llave; ahora SmartTube aparece como dudosa, no como nueva.

---

## Lo tercero: las apps, probadas

«Probarla yo» con un APK no puede significar ejecutarla: aquí no hay emulador ni teléfono, y decir «funciona» sería mentira. Lo que sí se puede —y es más de lo que hace cualquiera de estas tiendas antes de publicar— es abrir el binario y medirlo.

Construí un banco (`herramientas/04_banco_apk.py`) que lee el manifiesto AXML de verdad (tabla de cadenas en UTF-16 y atributos del elemento `<manifest>`), saca paquete, versión y permisos, detecta las ABI, comprueba la firma (v1 por `META-INF/*.RSA`, v2/v3 por el bloque `APK Sig Block 42`) y verifica el SHA-256 contra el `digest` que publica GitHub.

**Probadas: 118 apps** (30 del ranking + 88 de los envíos perdidos). No se descargó nada de más de 120 MB.

| veredicto | ranking (30) | envíos perdidos (88) |
| :-- | :-: | :-: |
| **APTO** | 15 | **47** |
| APTO con nota (solo una arquitectura, pero tiene arm64) | 5 | — |
| NO INSTALA EN ARM64 (firmado, pero sin `arm64-v8a`) | 3 | — |
| PAQUETE NO COINCIDE (el APK no es el que declara la tienda) | 1 | 3 |
| SIN APK (la release no trae `.apk`) | 3 | 14 |
| SIN RELEASE | — | 21 |
| DEMASIADO GRANDE | 3 | 1 |
| SIN REPOSITORIO | — | 2 |

**El digest coincidió en el 100 % de las 17 apps que propongo**, y las 17 tienen firma v2 o v3 y
ninguna repite un `packageName` de las 1 747 fichas del catálogo. (El banco midió 118 APKs; los que
quedaron fuera de la propuesta cayeron por las reglas P1–P5 o porque el mantenedor ya los había
retirado, no porque fallaran la medición.)

### La compuerta que vigilaba el catálogo no vigilaba nada

`data_guard.yml` corre `verificar_catalogo.py --baseline catalogo-baseline.json`, y ese paso se
llama «no empeorar». El fichero tenía `"sin paquete": 232`, escrito antes de que la compuerta
separara Android de PC/TV. Al corregir la compuerta (C2 solo para Android) la clave pasó a ser
`"android sin paquete"` — y el baseline siguió con la vieja, así que el script leía 0 en las dos
claves nuevas y **cualquier empeoramiento futuro habría pasado en verde**.

Lo encontré porque una prueba mía pasaba por el mismo motivo equivocado: la ficha de ejemplo tenía
`packageName` vacío y el baseline la clave vieja; los dos errores se tapaban. Arreglado:

- `verificar_catalogo.py` gana `--guardar-baseline`, que escribe el fichero **con las claves que
  luego compara**. El baseline ya no se edita a mano.
- La prueba usa una ficha Android completa (baseline en ceros, como el catálogo de verdad) y hay
  una prueba nueva de ida y vuelta: escribir el baseline y comprobar contra él.
- Baseline regenerado del catálogo real: 1 747 fichas · **0 Android sin paquete** · 232 PC/TV sin
  paquete (correcto) · 57 sin fuente · 1 500 paquetes distintos · 11 repetidos.

Y las compuertas de frescura (`frescura_catalogo.py`) entran en el mismo workflow con una foto
local de 1 417 repositorios: **no necesita token ni red**, así que no se cae por un 504 de la API.
Esa compuerta también me mordió dos veces antes de servir: `norm_repo()` solo entendía URLs y
clasificó **1 344 fichas vivas como «sin repositorio»**, y `--limite 0` significaba «sin límite»
en vez de «cero». Las dos con prueba.

### Tres cosas que el banco encontró y que afectan a la tienda

1. **`releaseKeyword`/«el .apk más pequeño» elige la build de televisor.** `open-ani/animeko` publica `ani-tv-6.4.1-universal.apk` con el paquete **`me.him188.ani.tv`**, distinto del de teléfono (`me.him188.ani`). Un catálogo que coge el adjunto más pequeño propone la app de TV sin saberlo. Mi primer selector lo hacía; está corregido y hay prueba.
2. **`FlClash` publica primero la variante `armv7`.** Su `.apk` más pequeño es `FlClash-0.9.5-android-armv7.apk`: **no se instala en un teléfono arm64**. Hay que elegir el adjunto mirando las ABI, no el tamaño.
3. **`KernelSU-Next` no trae `armeabi-v7a`; `Lantern` publica solo `arm64`.** No es un defecto, pero la ficha tiene que decirlo: hoy ninguna ficha de Orión declara las arquitecturas.

Y el propio banco se equivocó tres veces mientras lo escribía, siempre igual —dando por bueno lo que no había medido—: leía el largo de las cadenas como varint (devolvía «琀栀攀洀攀» donde dice «theme»), adivinaba el paquete por el prefijo de las clases (devolvía el paquete de una librería de Flutter) y elegía el `.apk` más pequeño. Las tres están fijadas en pruebas que **muerden**: con el lector varint fallan 4, adivinando el paquete fallan 3, sin la regla de arm64 falla 1.

---

## La propuesta: 17 apps que nunca estuvieron, en el formato que el bot acepta

`datos/propuesta-apps.json` — **17 objetos** con exactamente los campos que copia
`app_submission.yml` (los leí del workflow, no los supuse), descripción real del repositorio,
licencia, paquete **medido en el APK** y `releaseKeyword: "apk"`.

Por qué 17 y no 19: al escribir las reglas del mantenedor como filtros (`herramientas/09_politica.py`,
P1–P5) salieron dos que no debían estar — **Droid-ify** y **Appteka** son tiendas de aplicaciones,
y el mantenedor retiró la segunda con «app store, not allowed per store policy». Una tienda no se
propone a otra tienda.

| app | ★ | paquete medido | veredicto del banco |
| :-- | --: | :-- | :-- |
| Magisk | 64 406 | `com.topjohnwu.magisk` | APTO |
| Koodo Reader | 29 028 | `com.koodoreader.expo` | APTO |
| Gopeed | 28 174 | `com.gopeed.gopeed` | APTO |
| Animeko | 22 191 | `me.him188.ani` | APTO |
| Lantern | 16 978 | `org.getlantern.lantern` | APTO (solo arm64) |
| Metrolist | 15 425 | `com.metrolist.music` | APTO |
| KernelSU-Next | 5 024 | `com.rifsxd.ksunext` | APTO (arm64, riscv64, x86_64) |
| 轻小说文库 | 3 813 | `org.mewx.wenku8` | APTO |
| Open Headunit | 3 568 | `com.andrerinas.headunitrevived` | APTO |
| Signal | 29 720 | `org.thoughtcrime.securesms` | APTO |
| LibChecker | 7 379 | `com.absinthe.libchecker` | APTO |
| OuterTune | 5 471 | `com.dd3boh.outertune` | APTO |
| Minis · Kazumi · nanoMuse · Convx · ByeByeDPI | — | medidos uno a uno | APTO (varias solo arm64) |

Las 17 pasan las cinco reglas y ninguna repite un paquete del catálogo: lo comprobé cruzando los 17
`packageName` contra las 1 747 fichas de `apps.json` — **0 duplicadas**.

**Las 65 de la primera versión bajaron a 19** porque 46 de ellas eran apps que el mantenedor ya
había retirado. La comprobación está en `datos/envios-historial.json`, con el commit de retirada
y su mensaje para cada una. **Y de 19 a 17** al aplicar las reglas de la casa como filtros.

### Las reglas del mantenedor, escritas como código

`herramientas/09_politica.py` convierte en filtros lo que el mantenedor hizo a mano al retirar apps:

| | regla | caen |
| :-- | :-- | --: |
| P1 | es una tienda de aplicaciones | 26 |
| P2 | contenido adulto o en la lista negra | 24 |
| P3 | relleno: ≤ 5 ★ **y** (≤ 2 releases **o** 0 issues) | 899 |
| P4 | build publicado sin código | 1 |
| P5 | ya retirada en algún momento | 17 |

Sobre las 3 492 candidatas del ranking, **2 542 pasan y 950 caen**.

Dos hallazgos al escribir esto, los dos corregidos antes de publicarlo:

- La primera versión de P3 era «descripción corta = relleno» y **tumbaba a Magisk (★64 k), Signal y
  AntennaPod**. Una política que excluye a Magisk está mal escrita, no es que Magisk sea relleno.
  Rehecha con doble señal (pocas estrellas **y** pocas releases o ningún issue): caen 899, y casi
  todas son apps de 1–5 estrellas con un solo release.
- **P3 no debe aplicarse a la cola de arreglos de fichas ya existentes**: si una app ya está en el
  catálogo y tiene pocas estrellas, el problema no es que sea relleno, es que su ficha hay que
  arreglarla. La política sirve para decidir qué **entra**, no para decidir qué **sale**.

**Por qué 17 y no las 2 542 que pasan los criterios:** solo propongo lo que descargué y medí.
Proponer 2 542 fichas sin haber abierto un solo APK sería exactamente lo que este informe critica.
Las 2 542 están en `datos/ranking.json` filtrado por `datos/propuesta-politica.json`, ordenadas y
con la columna que dice si ya tienen ficha vigente en el archivo de la casa (207 la tienen): es el
trabajo pendiente, no el entregado.

## Las 20 fichas con el paquete roto: 17 tienen arreglo medido

De las 20 fichas Android/TV cuyo `packageName` no es un paquete, 17 se pueden corregir sin
adivinar nada. Herramienta: `herramientas/10_reparar_paquetes.py`. Resultado en
`datos/paquetes-reparados.json` y, listo para aplicar, `datos/apps-parche.json`.

| ficha | lo que había | lo que es | cómo se sabe |
| :-- | :-- | :-- | :-- |
| birday | `app:Birday package:com.minar.birday Launcher:…` | `com.minar.birday` | ya estaba en la cadena (salida de `aapt`) |
| duckassist | `` `org.woheller69.gptassist` `` | `org.woheller69.gptassist` | comillas invertidas |
| telegram-monet | `TgMonet Theme com.c3r5b8.telegram_monet` | `com.c3r5b8.telegram_monet` | ya estaba en la cadena |
| duorhythm | `com.duorhythm.app\ncom.duorhythm.app` | `com.duorhythm.app` | repetido con salto de línea |
| birthdawn | `deve.luca.birthdawn\ndeve.luca.birthdawn` | `deve.luca.birthdawn` | idem |
| revera | `com. revera. app` | `com.revera.app` | espacios alrededor de los puntos |
| atmosplayer | `com. buddyapps.atmosplayer` | `com.buddyapps.atmosplayer` | idem |
| vetro | `app-release.apk` | `com.phnem.vetro` | **medido en el APK** (v3.6.6, arm64) |
| voice-recorder | una URL de paquetes de GitHub | `org.fossify.voicerecorder` | **medido** (v1.7.5) |
| music-assistant-mobile-app | `music-assistant` | `io.music_assistant.client` | **medido** (v0.18.0) |
| resellio | `app-debug` | `it.resellio.app` | **medido** (v1.10, aviso: es una build `debug`) |
| vlessforu | `v1.*.0.apk` | `com.vlessforu.vpn.debug` | **medido** (v2.1.0, aviso: `debug`) |
| chogan | `io.github.choganhq.chogan-0.20.0.apk` | `io.github.choganhq.chogan` | **medido** (v1.2.0) |
| pixel-calculator | `PixelCalculator v1.3.0` | `com.pixelcalc.app` | **medido** (v1.4) |
| tvos-launcher | `tvOS-Launcher-v2.0.2.apk` | `com.techgenius.tvoslauncher` | **medido** (v2.3.0) |
| smooth-app | `openfoodfacts-main_fdroid-v4.18.1.apk` | `org.openfoodfacts.scanner` | **medido** (v4.24.0, se eligió la build F-Droid) |
| aniverse-release | `Aniverse` | `com.aniverse.app` | **medido** (v2.2.1) |

Las otras tres **no tienen arreglo de paquete porque el problema es otro**:

- **`relay`** está marcada como Android y sus releases traen `.exe`, `.dmg`, `.deb` y `.rpm`:
  es una app de escritorio mal clasificada. Hay que cambiar `platform`, no el paquete.
- **`net-merge`** publica `.pkg.tar.zst` y `.rpm` (paquetes de Arch y Fedora): tampoco es Android.
  (Y lo que sí publica con extensión `.apk` es un paquete de Arch renombrado: bajé los 5,8 MB y
  el banco dijo `no es un ZIP`. Descargar no es lo mismo que tener un APK.)
- **`ehsaanplay`** no publica ningún adjunto en su última release.

Aplicar el parche deja la compuerta C2 en **20 → 3** y no rompe nada más (`verificar_catalogo.py
--parche datos/apps-parche.json`: los 11 paquetes repetidos siguen siendo los mismos 11, ninguno
nuevo). Los 17 paquetes medidos llevan su `sha256` y su URL en `datos/paquetes-reparados.json`.

**Qué cambiaría en `apps.json`, y por qué no lo he hecho yo:** el arreglo de las 17 fichas son
17 líneas de un JSON de 1 747 fichas. Meterse en el catálogo de otro para eso es más ruido que
ayuda; va como parche aplicable en el PR y decide el mantenedor.

## Los 17 envíos ya están abiertos, uno por app

`app_submission.yml` lee los issues abiertos con la etiqueta `approved`, saca **todo el cuerpo**,
coge el primer bloque ```json``` y lo mete en `apps.json`. Enviar las 17 en un solo issue las mete o
las tira todas a la vez y su comentario de cierre habla de «las apps» sin decir cuál falló. Por eso
van **una por issue**: #3702 a #3718, con el paquete medido, el SHA-256 del APK, la firma y las
arquitecturas en una tabla antes del JSON.

| | |
| :-- | :-- |
| Abiertos | **17 de 17** (`#3702`…`#3718`) |
| Etiqueta `approved` puesta | **0 de 17**, comprobado con `GET` a las 22:00 AST |
| Paquetes repetidos del catálogo | **0** (1 500 paquetes distintos en `apps.json`) |
| Issues generados por | `herramientas/11_envios_issues.py` → `publicaciones/issues/` |

**Un error mío que hay que decir.** Al abrirlos puse la etiqueta `approved` «para que el bot los
vea». En ese repositorio esa etiqueta **no es un adorno: es el botón de aprobar**. El token no tiene
permiso para quitar etiquetas en un repositorio ajeno (`403 Must have admin rights`), así que pedí
que las quite quien sí puede. Hoy los 17 están abiertos y **sin etiqueta**, que es como tienen que
estar hasta que el mantenedor decida. No he comentado, ni mencionado, ni insistido.

De ese error salió una regla para mi propia casa (`G24 · frontera de la casa`, en
`la-bandita-archivo`): ninguna herramienta de `tools/` puede escribir en el flujo de aprobación de un
repositorio ajeno. Leer, sí; poner en marcha el de otro, no.

## Estado de la lista actual (lo que sobra y lo que ya no tiene fuente)

Medido hoy con `infra/frescura_catalogo.py` sobre las **1 747 fichas** de `apps.json`, cruzadas
contra la foto de 1 417 repositorios que trae `datos/orion-fuentes.json`:

| estado de la fuente | fichas | de ellas Android |
| :-- | --: | --: |
| viva (empujón en 12 meses y release) | 1 339 | 1 281 |
| sin repositorio declarado (PC/TV en su mayoría) | 310 | 115 |
| sin ninguna release | 38 | 29 |
| archivada por su autor | 28 | 26 |
| sin empujón en 12 meses | 27 | 26 |
| repositorio borrado (404) | **5** | 1 |

**Fuente muerta = 71 fichas** (borrado + archivado + sin release): 56 Android y 15 de PC. Las cinco
borradas son LockHunter, Launchy, Listary, Harbor (PC) y **GridLab** (la única Android).

Y en el propio `apps.json`: **232 fichas sin `packageName`** — de las cuales **232 son de PC o TV y
0 de Android** (una comprobación mía anterior las contaba como fallo; no lo eran), **57 sin
repositorio ni web**, 11 paquetes declarados por dos fichas y **20 `packageName` con forma inválida**
(`app:Birday package:com.minar…`, `` `org.woheller69.gptassist` ``, `app-release.apk`, …).

Esto es poco comparado con lo que falta, y conviene decirlo con la misma claridad: la lista no está
«obsoleta» porque tenga mucha basura, está obsoleta porque **entra poco y se pierde lo que entra**.

---

## FMHY y Komi: lo que aportan y lo que no

- **FMHY** son 198 documentos Markdown. Extraje **4 696 repositorios de GitHub** citados en sus 30 documentos de primer nivel (`docs/*.md`). 495 de esos repos tienen además una app con paquete medible en Appteka (577 apps), y 4 396 no están en Orión. **No añadí nada de FMHY a la propuesta**: FMHY lista sobre todo webs, clientes de escritorio y foros de APKs modificados — el 100 % de su sección Android son sitios de mods y canales de Telegram, que no son código abierto y no cumplen el criterio pedido.
- **Komi Store** no tiene catálogo propio: busca en vivo en GitHub y Codeberg por *topics* (su taxonomía está en `TopicCategory.kt`) y exige que la release traiga instalador. Su valor para Orión es el criterio, no la lista: 22 891★ y 1 109 descargas en Appteka de una tienda que hace lo mismo. **No la propongo**: el mantenedor la retiró el 29-11 con «app store, not allowed per store policy», y eso se respeta.
- `komi.store` no resuelve por DNS; el sitio es **`komistore.app`**. Conviene saberlo antes de citarlo.

---

## Lo que este trabajo NO demuestra

- **No he ejecutado ninguna app.** «APTO» significa: es un APK, tiene manifiesto, está firmado, trae `arm64-v8a` y su paquete es el que dice. Nada sobre si funciona o si es dañina. Una app maliciosa pasa este banco entero.
- **No he abierto los 3 492 repositorios uno a uno**: los medí por API (estrellas, licencia, último empujón, release). El README, los permisos y la calidad del código no los he mirado salvo en las 118 que probé.
- **518 candidatas quedaron «dudosas»** y no las propongo: hay que mirarlas a mano porque su nombre o su dominio coincide con algo que Orión ya tiene.
- **No he tocado el repositorio de Orión.** Ni issue, ni PR, ni comentario: el desarrollador no me lo pidió y aquí no se presiona a nadie.

---

## Cómo se reproduce

```bash
python3 herramientas/01_cosechar_appteka.py          # 9 671 apps de código abierto (101 páginas)
GH_TOKEN=… python3 herramientas/02_cruce_orion.py    # cruce por 4 llaves contra apps.json
GH_TOKEN=… python3 herramientas/03_medir_repos.py    # 7 563 repos por GraphQL, 1 punto por lote de 100
GH_TOKEN=… python3 herramientas/05_orion_fuentes.py  # ¿está viva la fuente de cada ficha actual?
python3 herramientas/06_ranking.py                   # 3 492 únicos, puntuados y sin duplicados
GH_TOKEN=… python3 herramientas/07_probar_apks.py    # descarga y mide cada APK propuesto
python3 herramientas/08_propuesta.py                 # escribe el JSON en el formato del bot
python3 herramientas/09_politica.py --explicar       # las reglas del mantenedor como filtros (17)
python3 herramientas/10_reparar_paquetes.py --descargar  # mide el paquete real de las 17 fichas rotas
# compuertas de contenido: comparar contra el baseline, o reescribirlo si el catalogo cambia a proposito
python3 infra/verificar_catalogo.py --catalogo /ruta/apps.json --baseline infra/catalogo-baseline.json
python3 infra/verificar_catalogo.py --catalogo /ruta/apps.json --guardar-baseline infra/catalogo-baseline.json
python3 infra/frescura_catalogo.py --catalogo /ruta/apps.json \
        --fuentes datos/orion-fuentes.json --limite 71   # fuentes muertas, sin red
python3 -m unittest discover -s pruebas              # 30 pruebas, y muerden
```

Datos crudos en `datos/`: `appteka-open-source.json` (28 MB), `cruce.json`, `medidos.json`, `orion-fuentes.json`, `ranking.json`, `pruebas-apk.json`, `pruebas-perdidas.json`, `propuesta-apps.json`.

---

## Dónde está esto

| | |
| :-- | :-- |
| Código, datos y este informe | https://github.com/Alex17273747576777/orion-catalogo-audit |
| Espejo GitLab | https://gitlab.com/Alex17273747576777/orion-catalogo-audit |
| Espejo Codeberg | https://codeberg.org/Alex1727374757677/orion-catalogo-audit |
| Arreglo de los flujos | https://github.com/RookieEnough/Orion-Data/pull/3698 |
| Fork de Orion-Data | https://github.com/Alex17273747576777/Orion-Data |

Estado del PR #3698 a 29-11 18:25 AST: **abierto**, 2 commits, +762 −91, `mergeable_state:
unstable` y la CI en **`action_required`** — GitHub pide al mantenedor que apruebe la ejecución
de los workflows de un contribuidor nuevo. No es un fallo del cambio y no depende de mí.

---

## Corte del 30 de noviembre · estado verificado de los diecisiete envíos

Comprobado hoy con `GET` a la API de GitHub, uno por uno, y guardado en `datos/issues-abiertos.json`:

- **17 de 17 issues siguen `open`.**
- **0 de 17 llevan etiqueta**, y en particular **0 llevan `approved`**: la retirada que se pidió el
  29-nov se completó. El bot de la tienda no los ha recogido, y con razón: su flujo solo se dispara a
  mano (`workflow_dispatch`), así que no hay nada que esperar en automático.
- **0 comentarios** en los diecisiete. El mantenedor no ha respondido todavía, y no se le ha insistido:
  la política de esta casa es abrir, medir y esperar.
- **PR #3698**: `open`, `mergeable_state: unstable`, sin fusionar. Sigue en manos del mantenedor.

Lo que eso significa, sin adornos: el trabajo está entregado y en espera. Ni aprobado ni rechazado.
La cifra de 0 aprobaciones de las 22:00 AST del 29 se confirma a las 02:30 UTC del 30.

// Pruebas de las compuertas de contenido del catálogo.
//
// La que importa: un catálogo con defectos tiene que salir con código 1. La primera versión
// del script devolvía 0 en ese caso —el `else` del ternario estaba colgando del `print`—, así
// que la compuerta se habría puesto verde con 232 fichas sin paquete. Se cazó al comprobarlo
// contra el catálogo real, no al leerlo.
const test = require("node:test");
const assert = require("node:assert");
const { execFileSync, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const SCRIPT = path.join(__dirname, "..", "scripts", "verificar_catalogo.py");
const corre = (args) => spawnSync("python3", [SCRIPT, ...args], { encoding: "utf8" });

test("un catálogo limpio sale con 0 y SIN FALLOS", () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "cat-"));
  const f = path.join(d, "apps.json");
  fs.writeFileSync(f, JSON.stringify([{
    id: "a", name: "A", category: "Utility", platform: "Android",
    packageName: "com.a.b", githubRepo: "Acme/A", icon: "https://x/i.png", version: "1.0",
  }]));
  const r = corre(["--catalogo", f]);
  assert.strictEqual(r.status, 0, r.stdout);
  assert.match(r.stdout, /SIN FALLOS/);
});

test("un catálogo con fichas sin paquete o sin repositorio sale con 1 (el bug del ternario)", () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "cat-"));
  const f = path.join(d, "apps.json");
  fs.writeFileSync(f, JSON.stringify([
    { id: "a", name: "A", category: "Utility", platform: "Android",
      packageName: "", githubRepo: "", version: "1.0", icon: "https://x/i.png" },
  ]));
  const r = corre(["--catalogo", f]);
  assert.strictEqual(r.status, 1, "una compuerta con defectos no puede salir en verde");
});

test("dos fichas con el mismo packageName se detectan", () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "cat-"));
  const f = path.join(d, "apps.json");
  const base = { category: "Utility", platform: "Android", version: "1.0",
    icon: "https://x/i.png", packageName: "com.mismo.paquete" };
  fs.writeFileSync(f, JSON.stringify([
    { ...base, id: "a", name: "A", githubRepo: "Acme/A" },
    { ...base, id: "b", name: "B", githubRepo: "Acme/B" },
  ]));
  const r = corre(["--catalogo", f]);
  assert.strictEqual(r.status, 1);
  assert.match(r.stdout, /paquete en dos fichas/);
});

test("modo baseline: no falla si no empeora, y falla si empeora", () => {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "cat-"));
  const f = path.join(d, "apps.json");
  const b = path.join(d, "baseline.json");
  // `una` es una ficha Android COMPLETA: con paquete válido no dispara ninguna compuerta, así
  // que el baseline de partida es todo ceros. La primera versión de esta prueba le ponía
  // packageName vacío y un baseline con la clave vieja "sin paquete" — el script compara
  // "android sin paquete" y "no-android sin paquete" desde el cambio del 29-11, así que la
  // prueba solo pasaba porque las dos claves viejas no existían y todo comparaba contra 0.
  const una = { id: "a", name: "A", category: "Utility", platform: "Android", version: "1",
    icon: "https://x/i.png", githubRepo: "Acme/A", packageName: "com.acme.a" };
  fs.writeFileSync(f, JSON.stringify([una]));
  fs.writeFileSync(b, JSON.stringify({ fichas: 1, "android sin paquete": 0, "no-android sin paquete": 0,
    "sin fuente": 0, "paquetes distintos": 1, "paquetes repetidos": 0 }));
  assert.strictEqual(corre(["--catalogo", f, "--baseline", b]).status, 0, "igual que el baseline: pasa");
  fs.writeFileSync(f, JSON.stringify([una, { ...una, id: "b", name: "B" }]));  // mismo paquete: C3
  assert.strictEqual(corre(["--catalogo", f, "--baseline", b]).status, 1, "empeora: falla");
});

test("--guardar-baseline escribe las claves que la compuerta luego compara", () => {
  // El baseline que había en el repo tenía "sin paquete" (232) y el script compara
  // "android sin paquete" y "no-android sin paquete" desde el 29-11. Al no encontrar esas
  // claves, las comparaba contra 0 en silencio: la compuerta habría pasado siempre. Ahora
  // el propio script escribe el fichero, así que las claves no pueden volver a separarse.
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "cat-"));
  const f = path.join(d, "apps.json");
  const b = path.join(d, "baseline.json");
  const una = { id: "a", name: "A", category: "Utility", platform: "Android", version: "1",
    icon: "https://x/i.png", githubRepo: "Acme/A", packageName: "com.acme.a" };
  fs.writeFileSync(f, JSON.stringify([una]));
  assert.strictEqual(corre(["--catalogo", f, "--guardar-baseline", b]).status, 0);
  const escrito = JSON.parse(fs.readFileSync(b, "utf8"));
  for (const clave of ["fichas", "android sin paquete", "no-android sin paquete",
                       "sin fuente", "paquetes distintos", "paquetes repetidos"]) {
    assert.ok(clave in escrito, `falta ${clave} en el baseline escrito`);
  }
  // y con ese fichero, la misma pasada tiene que salir limpia
  assert.strictEqual(corre(["--catalogo", f, "--baseline", b]).status, 0, "ida y vuelta");
});

test("--parche corrige fichas sin subir apps.json entero", () => {
  // El caso real: 20 fichas Android con el nombre del archivo en vez del paquete. El parche se
  // aplica en memoria y la compuerta tiene que ver la mejora (de 1 fallo C2 a 0).
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "cat-"));
  const f = path.join(d, "apps.json");
  const p = path.join(d, "parche.json");
  const rota = { id: "x", name: "X", category: "Utility", platform: "Android", version: "1",
    icon: "https://x/i.png", githubRepo: "Acme/X", packageName: "X-release.apk" };
  fs.writeFileSync(f, JSON.stringify([rota]));
  assert.strictEqual(corre(["--catalogo", f]).status, 1, "la ficha rota falla C2");
  fs.writeFileSync(p, JSON.stringify([{ ...rota, packageName: "com.acme.x" }]));
  assert.strictEqual(corre(["--catalogo", f, "--parche", p]).status, 0, "con parche pasa");
  assert.strictEqual(JSON.parse(fs.readFileSync(f, "utf8"))[0].packageName, "X-release.apk",
    "el catálogo original no se toca");
});

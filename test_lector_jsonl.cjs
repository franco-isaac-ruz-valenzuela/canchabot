// Ejecutar con Node: node test_lector_jsonl.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {leerJSONL} = require('./frontend/analisis-jsonl.js');
const {metricas} = require('./frontend/metricas.js');
const {metricas: delDashboard} = require('./frontend/monitoreo/monitoreo.js');
const base = path.join(__dirname, 'docs/evidencias/ep3/real');
const texto = fs.readFileSync(path.join(base, 'ejecuciones.jsonl'), 'utf8');
const originales = texto.trim().split('\n').map(JSON.parse);
const importadas = leerJSONL(texto);
const esperado = JSON.parse(fs.readFileSync(path.join(base, 'resumen.json'), 'utf8')).resumen.total;
assert.deepEqual(metricas(importadas), delDashboard(importadas));
for (const [k, v] of Object.entries(esperado)) {
  const actual = metricas(importadas)[k];
  if (v === null) assert.equal(actual, null, k);
  else assert.ok(Math.abs(actual - v) < 1e-8, `${k}: ${actual} != ${v}`);
}
assert.throws(() => leerJSONL(texto + '\n' + texto), /duplicado/);
assert.throws(() => leerJSONL('{"version":1}'), /Línea 1/);
assert.throws(() => leerJSONL('no es json'), /JSON inválido/);
assert.throws(() => leerJSONL('a'.repeat(5_000_001)), /5 MB/);
assert.throws(() => leerJSONL(''), /entre 1 y 2000/);
const corrupta = JSON.parse(JSON.stringify(originales[0]));
corrupta.duracion_ms = -1;
assert.throws(() => leerJSONL(JSON.stringify(corrupta)), /Duración inválida/);
const extra = JSON.parse(JSON.stringify(originales[0]));
extra.tokens = 99999999;
extra.mensaje = '<script>contenido-no-permitido</script>';
extra.eventos[0].argumentos = 'dato-privado';
const limpio = leerJSONL(JSON.stringify(extra))[0];
assert.equal(limpio.tokens, originales[0].tokens);
assert.equal(limpio.mensaje, undefined);
assert.equal(limpio.eventos[0].argumentos, undefined);
console.log('Lector JSONL: paridad de métricas, validación, límites y proyección verificados.');

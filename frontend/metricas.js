(function () {
'use strict';

// Las mismas definiciones de observabilidad.metricas, calculadas tras filtrar.
function metricas(registros) {
  const n = registros.length;
  const evaluadas = registros.filter(r => r.evaluacion !== null);
  const grupos = new Map();
  for (const r of evaluadas) {
    const key = JSON.stringify([r.escenario, r.caso, r.modo, r.modelo]);
    if (!grupos.has(key)) grupos.set(key, []);
    grupos.get(key).push(r.firma);
  }
  const repetidos = [...grupos.values()].filter(v => v.length >= 2);
  const moda = v => Math.max(...Object.values(v.reduce((a, x) => { a[x] = (a[x] || 0) + 1; return a; }, {})));
  const eventos = registros.flatMap(r => r.eventos);
  const conocidos = registros.filter(r => r.tokens !== null);
  const tiempos = registros.map(r => r.duracion_ms).sort((a, b) => a - b);
  const sum = (xs, f) => xs.reduce((a, x) => a + f(x), 0);
  const repeticiones = sum(repetidos, v => v.length);
  return {
    ejecuciones: n, evaluadas: evaluadas.length,
    precision_reglas_pct: evaluadas.length ? 100 * evaluadas.filter(r => Object.values(r.evaluacion).every(Boolean)).length / evaluadas.length : null,
    consistencia_pct: repeticiones ? 100 * sum(repetidos, moda) / repeticiones : null,
    grupos_repetidos: repetidos.length,
    error_ejecucion_pct: n ? 100 * registros.filter(r => r.estado === 'error').length / n : null,
    error_evento_pct: eventos.length ? 100 * eventos.filter(e => e.estado === 'error').length / eventos.length : null,
    latencia_media_ms: n ? sum(registros, r => r.duracion_ms) / n : null,
    latencia_p95_ms: n ? tiempos[Math.ceil(.95 * n) - 1] : null,
    tokens_conocidos: sum(conocidos, r => r.tokens),
    cobertura_tokens_pct: n ? 100 * conocidos.length / n : null,
    cpu_proceso_media_ms: n ? sum(registros, r => r.cpu_proceso_ms) / n : null
  };
}

function duracion(ms) {
  if (ms === null || ms === undefined) return 'Sin dato';
  const segundos = ms >= 1000;
  return new Intl.NumberFormat('es-CL', {maximumFractionDigits: segundos ? 2 : 1}).format(segundos ? ms / 1000 : ms) + (segundos ? ' s' : ' ms');
}

if (typeof module !== 'undefined') module.exports = {metricas, duracion};
else globalThis.CanchaMetricas = {metricas, duracion};


})();

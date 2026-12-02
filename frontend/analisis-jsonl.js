(function () {
  'use strict';
  const limite = 5_000_000;
  const etiqueta = v => String(v ?? '').replace(/[^a-zA-Z0-9_.:/-]/g, '_').slice(0, 100);
  const objeto = v => v !== null && typeof v === 'object' && !Array.isArray(v);
  const numero = v => typeof v === 'number' && Number.isFinite(v) && v >= 0;
  const entero = v => Number.isSafeInteger(v) && v >= 0;
  const exigir = (valido, mensaje) => { if (!valido) throw new Error(mensaje); };
  function validar(r) {
    exigir(objeto(r) && r.version === 1, 'Se requiere una traza versión 1. Selecciona ejecuciones.jsonl.');
    exigir(typeof r.trace_id === 'string' && /^[a-f0-9]{32}$/.test(r.trace_id), 'ID de ejecución inválido.');
    exigir(typeof r.fecha === 'string' && /^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(r.fecha) && Number.isFinite(Date.parse(r.fecha)), 'Fecha de ejecución inválida.');
    const [ano, mes, dia] = r.fecha.slice(0, 10).split('-').map(Number);
    exigir(ano > 0 && mes >= 1 && mes <= 12 && dia >= 1 && dia <= new Date(Date.UTC(ano, mes, 0)).getUTCDate(), 'Fecha de ejecución inválida.');
    exigir(numero(r.duracion_ms) && numero(r.cpu_proceso_ms), 'Duración inválida.');
    exigir(['ok', 'error'].includes(r.estado), 'Estado inválido.');
    const evaluacion = r.evaluacion ?? null;
    exigir(evaluacion === null || (objeto(evaluacion) && Object.keys(evaluacion).length > 0 && Object.keys(evaluacion).length <= 30 && Object.values(evaluacion).every(v => typeof v === 'boolean')), 'Evaluación inválida.');
    exigir(Array.isArray(r.eventos) && r.eventos.length <= 150, 'Eventos inválidos.');
    const eventos = r.eventos.map(e => {
      exigir(objeto(e) && ['modelo', 'herramienta', 'sistema'].includes(e.tipo) && ['ok', 'error'].includes(e.estado), 'Evento inválido.');
      exigir(numero(e.inicio_ms) && numero(e.duracion_ms), 'Tiempo de evento inválido.');
      const t = e.tokens ?? null;
      exigir(t === null || (objeto(t) && ['entrada', 'salida', 'total'].every(k => entero(t[k])) && t.total === t.entrada + t.salida), 'Consumo de tokens inválido.');
      return {tipo: e.tipo, nombre: etiqueta(e.nombre), estado: e.estado, inicio_ms: e.inicio_ms,
        duracion_ms: e.duracion_ms, error_tipo: e.error_tipo ? etiqueta(e.error_tipo) : null,
        tokens: t === null ? null : {entrada: t.entrada, salida: t.salida, total: t.total}};
    });
    const modelos = eventos.filter(e => e.tipo === 'modelo');
    const ev = evaluacion === null ? null : Object.fromEntries(Object.entries(evaluacion).map(([k, v]) => [etiqueta(k), v]));
    // Se compara el contenido canónico, sin confiar en hashes o totales importados.
    const firma = JSON.stringify({pasos: eventos.filter(e => e.tipo === 'herramienta').map(e => [e.nombre, e.estado]),
      evaluacion: ev === null ? null : Object.fromEntries(Object.entries(ev).sort(([a], [b]) => a.localeCompare(b))), estado: r.estado});
    return {version: 1, trace_id: r.trace_id, fecha: r.fecha, escenario: etiqueta(r.escenario),
      caso: etiqueta(r.caso), modo: etiqueta(r.modo), modelo: etiqueta(r.modelo), estado: r.estado,
      duracion_ms: r.duracion_ms, cpu_proceso_ms: r.cpu_proceso_ms, eventos, evaluacion: ev, firma,
      tokens: modelos.every(e => e.tokens !== null) ? modelos.reduce((a, e) => a + e.tokens.total, 0) : null,
      errores_eventos: eventos.filter(e => e.estado === 'error').length};
  }
  function leerJSONL(texto) {
    exigir(new TextEncoder().encode(texto).length <= limite, 'El archivo supera el máximo de 5 MB.');
    const lineas = texto.replace(/^\uFEFF/, '').split(/\r?\n/).filter(l => l.trim());
    exigir(lineas.length > 0 && lineas.length <= 2000, 'El archivo debe contener entre 1 y 2000 trazas.');
    const ids = new Set();
    return lineas.map((l, i) => {
      try {
        const r = validar(JSON.parse(l));
        exigir(!ids.has(r.trace_id), 'ID de ejecución duplicado.');
        ids.add(r.trace_id);
        return r;
      } catch (error) { throw new Error(`Línea ${i + 1}: ${error instanceof SyntaxError ? 'JSON inválido.' : error.message}`); }
    });
  }
  function iniciar() {
    const $ = id => document.getElementById(id);
    if (!$('jsonl-file')) return;
    const {metricas, duracion} = globalThis.CanchaMetricas;
    let registros = [], visibles = [], cantidad = 100, lectura = 0;
    const formato = v => v === null ? 'Sin dato' : new Intl.NumberFormat('es-CL', {maximumFractionDigits: 1}).format(v);
    const pct = v => v === null ? 'Sin dato' : formato(v) + '%';
    const el = (tag, texto, clase) => { const n = document.createElement(tag); if (texto !== undefined) n.textContent = texto; if (clase) n.className = clase; return n; };
    function estado(texto, error = false) { $('jsonl-status').textContent = texto; $('jsonl-status').classList.toggle('jsonl-error', error); }
    function detalle(r) {
      $('jsonl-detail').replaceChildren();
      if (!r) return;
      $('jsonl-detail').append(el('h3', 'Eventos de la ejecución'), el('code', r.trace_id),
        el('p', `${r.escenario} · ${duracion(r.duracion_ms)} · ${formato(r.tokens)} tokens`));
      for (const e of [...r.eventos].sort((a, b) => a.inicio_ms - b.inicio_ms)) {
        const fila = el('div', undefined, 'jsonl-event' + (e.estado === 'error' ? ' failed' : ''));
        fila.append(el('strong', e.nombre), el('span', `${e.tipo} · ${duracion(e.duracion_ms)} · ${e.estado === 'error' ? 'Fallido' : 'Completado'}`));
        if (e.error_tipo) fila.append(el('small', e.error_tipo));
        $('jsonl-detail').append(fila);
      }
      if (!r.eventos.length) $('jsonl-detail').append(el('p', 'Esta ejecución no tiene eventos registrados.'));
    }
    function filas() {
      $('jsonl-rows').replaceChildren();
      for (const r of visibles.slice(0, cantidad)) {
        const fila = el('tr');
        const id = el('td'), b = el('button', r.trace_id.slice(0, 12), 'text-button'); b.type = 'button';
        b.setAttribute('aria-label', `Ver eventos de ${r.trace_id}`); b.onclick = () => detalle(r);
        id.append(b);
        fila.append(id, el('td', r.escenario), el('td', duracion(r.duracion_ms)),
          el('td', formato(r.tokens)), el('td', r.estado === 'error' ? 'Error final' : r.errores_eventos ? 'Fallo controlado' : 'Correcta'));
        $('jsonl-rows').append(fila);
      }
      if (!visibles.length) { const fila = el('tr'), celda = el('td', 'No hay trazas con ese escenario.'); celda.colSpan = 5; fila.append(celda); $('jsonl-rows').append(fila); }
      $('jsonl-more').hidden = cantidad >= visibles.length;
    }
    function render() {
      visibles = registros.filter(r => !$('jsonl-scenario').value || r.escenario === $('jsonl-scenario').value);
      const m = metricas(visibles);
      const cards = [['Ejecuciones', formato(m.ejecuciones)], ['Precisión por reglas', pct(m.precision_reglas_pct)],
        ['Consistencia', pct(m.consistencia_pct)], ['Latencia p95', duracion(m.latencia_p95_ms)],
        ['Tokens reportados', formato(m.tokens_conocidos)], ['Cobertura de tokens', pct(m.cobertura_tokens_pct)]];
      $('jsonl-cards').replaceChildren(...cards.map(([t, v]) => { const n = el('article', undefined, 'jsonl-card'); n.append(el('span', t), el('strong', v)); return n; }));
      cantidad = 100; filas(); detalle(visibles[0]);
    }
    function limpiar() {
      lectura++; registros = []; visibles = [];
      $('jsonl-file').value = ''; $('jsonl-result').hidden = true; $('jsonl-empty').hidden = false;
      $('jsonl-cards').replaceChildren(); $('jsonl-rows').replaceChildren(); $('jsonl-detail').replaceChildren();
      $('jsonl-filename').textContent = ''; $('jsonl-scenario').replaceChildren(new Option('Todos', ''));
      estado('Selecciona un archivo de trazas para comenzar.');
    }
    $('jsonl-file').addEventListener('change', async () => {
      const archivo = $('jsonl-file').files[0]; if (!archivo) return;
      const actual = ++lectura;
      estado('Leyendo y validando el archivo…');
      try {
        exigir(archivo.size <= limite, 'El archivo supera el máximo de 5 MB.');
        const contenido = await archivo.text();
        if (actual !== lectura) return;
        const nuevos = leerJSONL(contenido);
        registros = nuevos;
        $('jsonl-scenario').replaceChildren(new Option('Todos', ''), ...[...new Set(registros.map(r => r.escenario))].sort().map(v => new Option(v.replaceAll('_', ' '), v)));
        $('jsonl-filename').textContent = archivo.name;
        $('jsonl-result').hidden = false; $('jsonl-empty').hidden = true;
        estado(`${registros.length} trazas válidas. El archivo se analizó en tu navegador.`); render();
      } catch (error) { if (actual === lectura) estado(error.message + (registros.length ? ' Se conserva el archivo anterior.' : ''), true); }
      finally { if (actual === lectura) $('jsonl-file').value = ''; }
    });
    $('jsonl-clear').onclick = limpiar;
    $('jsonl-scenario').onchange = render;
    $('jsonl-more').onclick = () => { cantidad += 100; filas(); };
    $('jsonl-dashboard-local').hidden = !['127.0.0.1', 'localhost', '[::1]'].includes(location.hostname);
    globalThis.CanchaJSONL.limpiar = limpiar;
  }
  if (typeof module !== 'undefined') module.exports = {leerJSONL, validar};
  else globalThis.CanchaJSONL = {leerJSONL, iniciar};
})();

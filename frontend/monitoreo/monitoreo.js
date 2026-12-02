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

if (typeof document !== 'undefined') {
  const $ = id => document.getElementById(id);
  const fmt = (v, digits = 1) => v === null || v === undefined ? 'Sin dato' : new Intl.NumberFormat('es-CL', {maximumFractionDigits: digits}).format(v);
  const pct = v => v === null ? 'Sin dato' : fmt(v) + '%';
  let registros = [], filtradas = [], seleccion = null, limite = 60;
  let fuenteActual = null;
  const escenarios = {libre: 'Horario libre', ocupado: 'Horario ocupado', datos_insuficientes: 'Datos insuficientes', fallo_herramienta: 'Fallo de herramienta', herramienta_lenta: 'Herramienta lenta', web: 'Conversación web', consola: 'Consola'};
  const nombreEscenario = nombre => escenarios[nombre] || nombre.replaceAll('_', ' ');
  const el = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  function aviso(text, error = false) {
    $('notice').textContent = text;
    $('notice').classList.toggle('problem', error);
  }
  function opciones(id, campo) {
    const select = $(id);
    select.replaceChildren(new Option('Todos', ''));
    [...new Set(registros.map(r => r[campo]))].sort().forEach(v => select.add(new Option(campo === 'escenario' ? nombreEscenario(v) : v, v)));
  }
  function recibir(datos, fuente) {
    const conservar = fuente === fuenteActual;
    const anteriores = Object.fromEntries(['scenario', 'mode', 'model'].map(id => [id, $(id).value]));
    registros = datos.trazas;
    for (const [id, campo] of [['scenario', 'escenario'], ['mode', 'modo'], ['model', 'modelo']]) {
      opciones(id, campo);
      if (conservar && [...$(id).options].some(o => o.value === anteriores[id])) $(id).value = anteriores[id];
    }
    if (!conservar) { seleccion = null; $('errors').checked = false; $('trace-search').value = ''; }
    fuenteActual = fuente;
    aviso(`${registros.length} ejecuciones · ${fuente} · Actualizado a las ${new Date().toLocaleTimeString('es-CL', {hour: '2-digit', minute: '2-digit'})}.`);
    render();
  }
  async function cargar() {
    try {
      $('refresh').disabled = true;
      const response = await fetch('/monitoreo/datos?fuente=' + encodeURIComponent($('source').value));
      const datos = await response.json();
      if (!response.ok) throw new Error(datos.error || 'No se pudieron leer las trazas.');
      recibir(datos, $('source').selectedOptions[0].text);
    } catch (error) { aviso(error.message, true); }
    finally { $('refresh').disabled = false; }
  }
  function tarjetas() {
    const m = metricas(filtradas);
    const contenidos = [
      ['Precisión por reglas', pct(m.precision_reglas_pct), `${m.evaluadas} de ${m.ejecuciones} evaluadas`],
      ['Consistencia', pct(m.consistencia_pct), `${m.grupos_repetidos} grupos repetidos`],
      ['Error de ejecución', pct(m.error_ejecucion_pct), `Eventos fallidos: ${pct(m.error_evento_pct)}`],
      ['Latencia p95', duracion(m.latencia_p95_ms), `Media: ${duracion(m.latencia_media_ms)}`],
      ['Tokens conocidos', fmt(m.tokens_conocidos, 0), `Cobertura: ${pct(m.cobertura_tokens_pct)}`],
      ['CPU media del proceso', fmt(m.cpu_proceso_media_ms) + (m.cpu_proceso_media_ms === null ? '' : ' ms'), 'No atribuible bajo concurrencia']
    ];
    $('cards').replaceChildren(...contenidos.map(([titulo, valor, nota]) => {
      const card = el('article', undefined, 'card');
      card.append(el('div', titulo, 'label'), el('div', valor, 'value'), el('small', nota));
      return card;
    }));
  }
  function comparar() {
    const grupos = new Map();
    for (const r of filtradas) {
      const key = [r.escenario, r.modo, r.modelo].join(' / ');
      if (!grupos.has(key)) grupos.set(key, []);
      grupos.get(key).push(r);
    }
    const gruposOrdenados = [...grupos.entries()].sort(([a], [b]) => a.localeCompare(b));
    const max = Math.max(1, ...gruposOrdenados.map(([, rs]) => metricas(rs).latencia_media_ms));
    $('comparison').replaceChildren(); $('bars').replaceChildren();
    for (const [key, rs] of gruposOrdenados) {
      const m = metricas(rs), row = el('tr');
      const titulo = el('td', nombreEscenario(rs[0].escenario));
      titulo.append(el('small', `${rs[0].modo} · ${rs[0].modelo}`));
      row.append(titulo, ...[fmt(m.ejecuciones, 0), pct(m.precision_reglas_pct), pct(m.consistencia_pct), pct(m.error_ejecucion_pct), pct(m.error_evento_pct), `${duracion(m.latencia_media_ms)} / ${duracion(m.latencia_p95_ms)}`, `${fmt(m.tokens_conocidos, 0)} (${pct(m.cobertura_tokens_pct)})`].map(v => el('td', v)));
      $('comparison').append(row);
      const barRow = el('div', undefined, 'bar-row');
      const track = el('div', undefined, 'bar-track'), bar = el('div', undefined, 'bar');
      bar.style.width = Math.max(.5, m.latencia_media_ms / max * 100) + '%';
      const etiqueta = el('span', nombreEscenario(rs[0].escenario), 'bar-label');
      etiqueta.title = key;
      track.append(bar); barRow.append(etiqueta, track, el('span', duracion(m.latencia_media_ms)));
      $('bars').append(barRow);
    }
    if (!grupos.size) {
      $('bars').append(el('p', 'No hay ejecuciones con estos filtros.'));
      const row = el('tr'), celda = el('td', 'Prueba con otro escenario o limpia los filtros.', 'empty-row'); celda.colSpan = 8; row.append(celda); $('comparison').append(row);
    }
  }
  function coincideBusqueda(r) {
    const consulta = $('trace-search').value.trim().toLocaleLowerCase('es');
    return !consulta || `${r.trace_id} ${r.escenario} ${nombreEscenario(r.escenario)} ${r.modelo} ${r.error_tipo || ''} ${r.eventos.map(e => e.error_tipo || '').join(' ')}`.toLocaleLowerCase('es').includes(consulta);
  }
  function listado() {
    $('runs').replaceChildren();
    const visibles = filtradas.filter(coincideBusqueda);
    $('count').textContent = `${visibles.length} de ${filtradas.length} ejecuciones`;
    for (const r of visibles.slice(0, limite)) {
      const row = el('tr', undefined, r.trace_id === seleccion?.trace_id ? 'selected' : '');
      const td = el('td'), boton = el('button', r.trace_id.slice(0, 12), 'trace-button');
      boton.setAttribute('aria-label', `Revisar ${r.trace_id}, ${r.escenario}`);
      boton.setAttribute('aria-pressed', String(r.trace_id === seleccion?.trace_id));
      boton.onclick = () => { seleccion = r; listado(); detalle(); if (window.matchMedia('(max-width:1100px)').matches) { $('trace-detail').scrollIntoView({behavior: 'smooth', block: 'start'}); $('trace-detail').focus({preventScroll: true}); } };
      td.append(boton, el('small', nombreEscenario(r.escenario)), el('small', new Date(r.fecha).toLocaleString('es-CL')));
      const status = el('td');
      const indicador = el('span', r.estado === 'error' ? 'Error final' : r.errores_eventos ? 'Fallo controlado' : 'Correcta', 'badge' + (r.estado === 'error' ? ' error' : r.errores_eventos ? ' warning' : ''));
      indicador.title = r.estado === 'error' ? 'La ejecución se interrumpió con una excepción.' : r.errores_eventos ? 'Hubo fallos de herramienta, pero el turno pudo terminar.' : 'El turno terminó sin eventos fallidos. Revisa sus comprobaciones para evaluar calidad.';
      status.append(indicador);
      const tiempo = el('td', duracion(r.duracion_ms)); tiempo.title = fmt(r.duracion_ms, 3) + ' milisegundos';
      row.append(td, tiempo, status); $('runs').append(row);
    }
    if (!visibles.length) { const row = el('tr'), celda = el('td', 'No se encontraron ejecuciones. Prueba otro ID o escenario.', 'empty-row'); celda.colSpan = 3; row.append(celda); $('runs').append(row); }
    $('more').hidden = visibles.length <= limite;
  }
  function detalle() {
    const r = seleccion, container = $('detail'); container.replaceChildren();
    if (!r) { container.append(el('p', 'Selecciona una ejecución para revisar sus eventos.')); return; }
    const meta = el('div', undefined, 'detail-meta');
    meta.append(el('code', r.trace_id), el('p', `${nombreEscenario(r.escenario)} · ${r.modo} · ${r.modelo}`), el('p', `${duracion(r.duracion_ms)} · ${fmt(r.tokens, 0)} tokens · ${r.eventos.length} eventos`));
    container.append(meta);
    if (r.error_tipo) container.append(el('p', `Error final: ${r.error_tipo}`));
    const masLento = [...r.eventos].sort((a, b) => b.duracion_ms - a.duracion_ms)[0];
    if (masLento) container.append(el('p', `Paso más lento: ${masLento.nombre} (${duracion(masLento.duracion_ms)}).`, 'detail-callout'));
    if (r.errores_eventos && r.estado === 'ok') container.append(el('p', r.escenario === 'fallo_herramienta' ? 'Este escenario provoca una falla de herramienta para comprobar cómo la maneja el agente. El turno pudo terminar; revisa las comprobaciones.' : 'La ejecución pudo terminar después de un fallo. Revisa los eventos para entender cómo lo manejó el agente.', 'detail-callout'));
    if (r.evaluacion) {
      const list = el('ul', undefined, 'checks');
      Object.entries(r.evaluacion).forEach(([k, v]) => list.append(el('li', `${v ? 'Cumple' : 'Falla'}: ${k.replaceAll('_', ' ')}`, v ? '' : 'failed')));
      container.append(list);
    } else container.append(el('p', 'Sin evaluación de calidad: este turno no tiene un resultado esperado anotado.'));
    const timeline = el('div', undefined, 'timeline');
    const eventos = r.eventos.filter(e => !$('event-type').value || e.tipo === $('event-type').value);
    for (const e of eventos) {
      const event = el('article', undefined, 'event' + (e.estado === 'error' ? ' error' : ''));
      const heading = el('div', undefined, 'event-heading');
      heading.append(el('span', e.nombre), el('span', duracion(e.duracion_ms)));
      event.append(heading, el('p', `${e.tipo} · inicio +${duracion(e.inicio_ms)} · ${e.estado === 'ok' ? 'completado' : 'fallido'}`));
      if (e.error_tipo) event.append(el('p', `Error: ${e.error_tipo}. El detalle privado fue omitido.`));
      if (e.tipo === 'modelo') event.append(el('p', 'Tokens: ' + (e.tokens ? `${e.tokens.entrada} entrada + ${e.tokens.salida} salida` : 'sin dato del proveedor')));
      const track = el('div', undefined, 'track'), fill = el('div', undefined, 'fill');
      fill.style.width = Math.min(100, e.duracion_ms / Math.max(r.duracion_ms, .001) * 100) + '%';
      track.append(fill); event.append(track); timeline.append(event);
    }
    if (!eventos.length) timeline.append(el('p', 'No hay eventos de ese tipo.'));
    container.append(timeline);
  }
  function render() {
    filtradas = registros.filter(r => (!$('scenario').value || r.escenario === $('scenario').value)
      && (!$('mode').value || r.modo === $('mode').value) && (!$('model').value || r.modelo === $('model').value)
      && (!$('errors').checked || r.estado === 'error' || r.errores_eventos > 0));
    filtradas.sort((a, b) => b.fecha.localeCompare(a.fecha));
    limite = 60;
    if (!filtradas.some(r => r.trace_id === seleccion?.trace_id && coincideBusqueda(r))) seleccion = filtradas.find(coincideBusqueda) || null;
    tarjetas(); comparar(); listado(); detalle();
  }
  for (const id of ['scenario', 'mode', 'model', 'errors']) $(id).addEventListener('change', render);
  $('event-type').addEventListener('change', detalle);
  $('source').addEventListener('change', cargar);
  $('refresh').addEventListener('click', cargar);
  $('more').addEventListener('click', () => { limite += 60; listado(); });
  $('trace-search').addEventListener('input', () => {
    limite = 60;
    if (!seleccion || !coincideBusqueda(seleccion)) seleccion = filtradas.find(coincideBusqueda) || null;
    listado(); detalle();
  });
  $('reset-filters').addEventListener('click', () => {
    for (const id of ['scenario', 'mode', 'model']) $(id).value = '';
    $('errors').checked = false; $('trace-search').value = ''; render();
  });
  $('toggle-campaign').addEventListener('click', () => {
    $('groq-panel').open = true;
    $('groq-panel').scrollIntoView({behavior: 'smooth', block: 'start'});
    $('groq-scenario').focus({preventScroll: true});
  });
  $('file').addEventListener('change', async () => {
    const archivo = $('file').files[0]; if (!archivo) return;
    try {
      if (archivo.size > 5000000) throw new Error('El archivo supera los 5 MB.');
      const response = await fetch('/monitoreo/analizar', {method: 'POST', headers: {'Content-Type': 'text/plain;charset=UTF-8'}, body: await archivo.text()});
      const datos = await response.json();
      if (!response.ok) throw new Error(datos.error || 'Archivo inválido.');
      recibir(datos, 'archivo importado temporalmente');
    } catch (error) { aviso(error.message, true); }
    finally { $('file').value = ''; }
  });
  let sondeoGroq = null;
  const erroresGroq = {
    GroqNoConfigurado: 'Falta configurar GROQ_API_KEY en el servidor.',
    ObservabilidadDesactivada: 'Activa OBSERVABILIDAD_ACTIVA para conservar las trazas.',
    RateLimitError: 'Groq alcanzó un límite de cuota. Los resultados parciales se conservaron.',
    APIConnectionError: 'No se pudo conectar con Groq. Revisa la conexión y los certificados del equipo.',
    AuthenticationError: 'Groq rechazó la clave configurada.'
  };
  async function consultarGroq(refrescarAlTerminar = false) {
    try {
      const response = await fetch('/monitoreo/groq/estado');
      if (response.status === 404) {
        $('groq-status').textContent = 'Reinicia dashboard_ep3.py para habilitar la ejecución con Groq.';
        return;
      }
      if (!response.ok) throw new Error('No se pudo consultar la campaña.');
      const estado = await response.json();
      const activa = estado.estado === 'ejecutando';
      $('run-groq').disabled = activa;
      if (activa) {
        $('groq-status').textContent = `Groq en ejecución: ${estado.completadas}/${estado.total} turnos · ${estado.escenario_actual || 'preparando'} · ${fmt(estado.tokens || 0, 0)} tokens reportados.`;
        clearTimeout(sondeoGroq);
        sondeoGroq = setTimeout(() => consultarGroq(true), 2000);
      } else if (estado.estado === 'error') {
        $('groq-status').textContent = erroresGroq[estado.error_tipo] || `La campaña terminó con ${estado.error_tipo}. Revisa la traza conservada.`;
      } else if (estado.estado.startsWith('completada')) {
        $('groq-status').textContent = `${estado.completadas} turnos con Groq · ${fmt(estado.tokens || 0, 0)} tokens. ${estado.estado === 'completada_con_hallazgos' ? 'Hay comprobaciones fallidas: revisa las trazas.' : 'Campaña completada.'}`;
      }
      if (!activa && refrescarAlTerminar) {
        $('source').value = 'real';
        await cargar();
      }
    } catch (error) {
      $('run-groq').disabled = false;
      $('groq-status').textContent = error.message;
    }
  }
  $('run-groq').addEventListener('click', async () => {
    $('run-groq').disabled = true;
    $('groq-status').textContent = 'Iniciando el agente con Groq…';
    try {
      const response = await fetch('/monitoreo/groq/ejecutar', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({escenario: $('groq-scenario').value, repeticiones: Number($('groq-repetitions').value)})
      });
      if (response.status === 404) throw new Error('Reinicia dashboard_ep3.py para habilitar la ejecución con Groq.');
      const datos = await response.json();
      if (!response.ok && response.status !== 409) throw new Error(datos.error || 'No se pudo iniciar la campaña.');
      await consultarGroq(true);
    } catch (error) {
      $('run-groq').disabled = false;
      $('groq-status').textContent = error.message;
    }
  });
  cargar();
  consultarGroq();
}

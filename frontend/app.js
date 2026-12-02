const $ = id => document.getElementById(id);
let state = {}, pendingCancel = null, firebaseAuth = null, authSdk = null, registro = false;
function el(tag, text, cls) { const n=document.createElement(tag); if(text!==undefined)n.textContent=text; if(cls)n.className=cls; return n; }
let currentView='inicio',reservationFilter='activa',bookingOpen=false,sesionLista=false;
const money=n=>new Intl.NumberFormat('es-CL',{style:'currency',currency:'CLP'}).format(n);
for(let h=8;h<23;h++)for(let m of ['00','30']) { let v=String(h).padStart(2,'0')+':'+m; let o=el('option',v);o.value=v;$('time').append(o); }
$('time').value='19:00';

async function api(path,data) {
 const user=firebaseAuth?.currentUser;
 const headers={};
 if(user)headers.Authorization='Bearer '+await user.getIdToken();
 if(data)headers['Content-Type']='application/json';
 const r=await fetch('/api/'+path,{method:data?'POST':'GET',headers,...(data?{body:JSON.stringify(data)}:{})});
 if(user && user.uid!==firebaseAuth?.currentUser?.uid)throw Error('La sesión cambió.');
 const type=r.headers.get('content-type')||'';
 if(!type.includes('application/json'))throw Error('El servidor de reservas todavía no está disponible.');
 const j=await r.json();
 if(!r.ok)throw Error(j.error||'No se pudo completar la solicitud.');
 return j;
}
const opcionesChat=[
 ['Precios','¿Cuánto cuesta cada cancha?'],
 ['Horarios','¿Qué horarios tienen las canchas?'],
 ['Disponibilidad','Quiero consultar disponibilidad para reservar una cancha.'],
 ['Mis reservas','Muéstrame mis reservas'],
 ['Cancelar reserva','¿Cómo puedo cancelar una reserva?']
];
let chatEnCurso=false;
function bubble(text,rol,acciones=[]){
 if(rol==='assistant' && (!Array.isArray(acciones)||!acciones.length) && text.includes('Te ayudo a preparar tu reserva.')){
  acciones=[{destino:'elegir-cancha',etiqueta:'Elegir cancha'},{destino:'elegir-horario',etiqueta:'Elegir fecha y hora'},{destino:'elegir-duracion',etiqueta:'Elegir duración'}];
 }
 for(const opciones of document.querySelectorAll('#messages .chat-options, #messages .booking-choice'))opciones.remove();
 const mensaje=el('div',text,'bubble '+(rol==='user'?'user':''));
 if(rol==='assistant')for(const accion of acciones){
  const vistas={contacto:'contacto',inicio:'inicio',cuenta:'inicio',ayuda:'ayuda',canchas:'canchas',reservas:'reservas',historial:'reservas'};
  const politicas=['aviso','terminos','confirmaciones','pagos','objetos','cancelaciones'];
  if(vistas[accion.destino]){
   const enlace=el('a',accion.etiqueta,'chat-cancel-option');enlace.href='/#'+vistas[accion.destino];
   enlace.onclick=e=>{e.preventDefault();cerrarChat();if(accion.destino==='historial')$('footer-history').click();else navegar(vistas[accion.destino]);};mensaje.append(enlace);
  }else if(politicas.includes(accion.destino)){
   const boton=el('button',accion.etiqueta,'chat-cancel-option');boton.type='button';
   boton.onclick=()=>document.querySelector('[data-policy="'+accion.destino+'"]').click();mensaje.append(boton);
  }else if(['consulta','propuesta','elegir-cancha','elegir-horario','elegir-duracion'].includes(accion.destino)){
   const boton=el('button',accion.etiqueta,'chat-cancel-option booking-choice');boton.type='button';
   boton.onclick=()=>{
    if(chatEnCurso)return;
    if(accion.destino==='consulta' && typeof accion.mensaje==='string')return enviarMensajeChat(accion.mensaje);
    if(accion.destino==='propuesta'){
     if(!state.propuesta)return bubble('Esta propuesta ya no está vigente. Consulta un nuevo horario.','assistant');
     cerrarChat();mostrarReserva(state.propuesta.cancha);$('proposal').scrollIntoView({behavior:'smooth',block:'center'});return;
    }
    if(accion.destino==='elegir-horario'){
     for(const anterior of document.querySelectorAll('#messages .chat-options'))anterior.remove();
     const form=el('form',undefined,'chat-options chat-date-options');
     const fechaLabel=el('label','Fecha'),horaLabel=el('label','Hora de inicio');
     const fecha=el('input');fecha.type='date';fecha.required=true;fecha.min=state.fecha;fecha.value=state.contexto?.fecha||state.fecha;
     const hora=el('select');hora.required=true;
     for(const opcion of $('time').options)hora.append(opcion.cloneNode(true));hora.value=state.contexto?.hora||'19:00';
     fechaLabel.append(fecha);horaLabel.append(hora);
     const continuar=el('button','Usar esta fecha y hora');continuar.type='submit';continuar.setAttribute('aria-label','Usar esta fecha y hora');form.append(fechaLabel,horaLabel,continuar);
     form.onsubmit=e=>{e.preventDefault();enviarMensajeChat('Quiero jugar el '+fecha.value+' a las '+hora.value+'. Conserva la cancha y duración elegidas.');};
     mensaje.append(form);$('messages').scrollTop=$('messages').scrollHeight;fecha.focus();return;
    }
    const opciones=el('div',undefined,'chat-options');
    const valores=accion.destino==='elegir-cancha'?Object.entries(courtDetails).map(([id,c])=>[c.nombre,'Quiero consultar la cancha '+id+'. Conserva los otros datos que ya te indiqué y revisa disponibilidad.']):[60,90,120].map(n=>[n+' minutos','Quiero una duración de '+n+' minutos. Conserva los otros datos que ya te indiqué y revisa disponibilidad.']);
    for(const [nombre,consulta] of valores){const b=el('button',nombre);b.type='button';b.setAttribute('aria-label',nombre);b.onclick=()=>enviarMensajeChat(consulta);opciones.append(b);}
    for(const anterior of document.querySelectorAll('#messages .chat-options'))anterior.remove();mensaje.append(opciones);$('messages').scrollTop=$('messages').scrollHeight;
   };mensaje.append(boton);
  }
 }
 if(rol==='assistant' && text.startsWith('Para reportar un objeto perdido')){
  const contacto=el('button','Reportar objeto perdido','chat-cancel-option');contacto.type='button';
  contacto.onclick=()=>{cerrarChat();navegar('contacto');$('support-topic').value='Objetos olvidados';$('support-message').focus();};
  mensaje.append(contacto);
 }
 if(rol==='assistant' && (text.includes('solo puedo ayudarte con las canchas') || text.startsWith('¡Hola! Te ayudo'))){
  const opciones=el('div',undefined,'chat-options');
  opciones.setAttribute('role','group');opciones.setAttribute('aria-label','Elige qué quieres consultar');
  for(const [etiqueta,consulta] of opcionesChat){
   const boton=el('button',etiqueta);boton.type='button';boton.disabled=chatEnCurso;boton.setAttribute('aria-label',etiqueta);
   boton.onclick=()=>enviarMensajeChat(consulta);opciones.append(boton);
  }
  mensaje.append(opciones);
 }
 $('messages').append(mensaje);$('messages').scrollTop=$('messages').scrollHeight;
}
async function enviarMensajeChat(text){
 text=text.trim();if(!text||chatEnCurso)return;
 chatEnCurso=true;const enviar=$('chat').querySelector('button');enviar.disabled=true;
 $('chat').setAttribute('aria-busy','true');
 bubble(text,'user');$('message').value='';
 const espera=el('div',undefined,'typing-indicator');espera.setAttribute('role','status');
 const puntos=el('span',undefined,'typing-dots');puntos.setAttribute('aria-hidden','true');
 puntos.append(el('i'),el('i'),el('i'));espera.append(puntos,el('span','CanchaBot está respondiendo…'));
 $('messages').append(espera);$('messages').scrollTop=$('messages').scrollHeight;
 try{
  const r=await api('chat',{mensaje:text});espera.remove();bubble(r.respuesta,'assistant',r.acciones||[]);
  await refresh();sincronizarFormulario();
  if(/cancel/i.test(text))mostrarCancelacionesChat();
 }catch(err){espera.remove();bubble(err.message,'assistant');}
 finally{
  espera.remove();
  chatEnCurso=false;enviar.disabled=false;$('chat').removeAttribute('aria-busy');
  for(const boton of document.querySelectorAll('#messages .chat-options button'))boton.disabled=false;
  if(!$('chat-popup').hidden)$('message').focus();
 }
}
function mostrarCancelacionesChat(){
 const activas=(state.reservas||[]).filter(r=>r.estado==='activa');
 const card=el('div',undefined,'bubble cancellation-options');
 card.append(el('strong',activas.length?'Selecciona la reserva que quieres cancelar':'No tienes reservas activas para cancelar.'));
 for(const r of activas){
  const b=el('button',courtDetails[r.cancha].nombre+' · '+r.inicio,'chat-cancel-option');
  b.type='button';b.onclick=()=>abrirCancelacion(r.id);card.append(b);
 }
 $('messages').append(card);$('messages').scrollTop=$('messages').scrollHeight;
}
let cotizacionCancelacion=null;
async function abrirCancelacion(codigo){
 pendingCancel=codigo;cotizacionCancelacion=null;
 const dialog=$('cancel-dialog'),boton=$('cancel-yes');
 dialog.querySelector('p').textContent='Consultando las condiciones de tu reserva…';boton.disabled=true;boton.textContent='Consultar cargo';dialog.showModal();
 try{
  const q=await api('cancelacion-cotizar',{codigo});if(pendingCancel!==codigo||!dialog.open)return;
  cotizacionCancelacion=q;
  dialog.querySelector('p').textContent=q.monto?`Faltan menos de 4 horas. El cargo por cancelar es ${money(q.monto)} (20% de la reserva), adicional al pago del partido si ya lo realizaste. El pago es de prueba, sin cobros reales. La reserva se cancelará cuando Webpay confirme el cargo. No se realiza una devolución automática del pago del partido.`:'Cancelación sin cargo: faltan 4 horas o más. El horario volverá a estar disponible. Si ya pagaste el partido, esta acción no realiza una devolución automática.';
  boton.textContent=q.monto?`Pagar ${money(q.monto)} y cancelar (prueba)`:'Confirmar cancelación gratis';boton.disabled=false;
 }catch(error){dialog.querySelector('p').textContent=error.message;}
}
function avisoCorreo(n){
 const mensajes={aceptado:' El aviso fue enviado al servicio de correo.',fallido:' No se pudo enviar el correo; tu reserva está guardada.',verificar_correo:' El aviso por correo no está disponible para esta cuenta.',solo_prueba:' El envío está en prueba: solo admite el correo del administrador.',sin_configurar:' Los avisos por correo aún no están habilitados.',desactivado:''};
 return mensajes[n?.estado]||'';
}
async function pagarReserva(codigo,concepto='reserva'){
 try{
  const pago=await api(concepto==='cancelacion'?'cancelacion-pagar':'webpay-crear',{codigo});
  const destino=new URL(pago.url);
  if(pago.ambiente!=='integracion'||destino.origin!=='https://webpay3gint.transbank.cl')throw Error('Dirección de pago de prueba inválida.');
  const formulario=el('form');formulario.method='POST';formulario.action=destino.href;
  const token=el('input');token.type='hidden';token.name='token_ws';token.value=pago.token;
  formulario.append(token);document.body.append(formulario);formulario.submit();
 }catch(error){
  $('webpay-result').hidden=false;
  $('webpay-result').textContent='Tu reserva sigue guardada. '+error.message;
  navegar('reservas');
 }
}
async function revisarPago(codigo,concepto='reserva'){
 try{await api('webpay-estado',{codigo,concepto});await refresh();$('webpay-result').textContent='Estado del pago de prueba actualizado.';}
 catch(error){$('webpay-result').textContent=error.message;}
 $('webpay-result').hidden=false;
}
function render(){
 $('reservation-count').textContent=state.reservas.filter(r=>r.estado==='activa').length+' activas';
 $('mode').textContent='Reservas en línea';
 $('chat-mode').textContent=state.modo.startsWith('Demo')?'Chat de demostración. La conexión con el LLM está pendiente.':'Solo canchas y reservas: precios, horarios, disponibilidad y cancelaciones.';
 $('proposal').replaceChildren();let p=state.propuesta;
 if(p){
  mostrarReserva(p.cancha,false);const card=el('div',undefined,'proposal');
  const heading=el('div',undefined,'checkout-heading');
  heading.append(el('span','Horario disponible','availability-label'),el('h3','Revisa tu reserva'));
  const summary=el('dl',undefined,'checkout-summary');
  for(const [label,value] of [['Cancha',courtDetails[p.cancha].nombre],['Fecha y hora',p.inicio],['Duración',p.duracion+' minutos']]){
   const item=el('div');item.append(el('dt',label),el('dd',value));summary.append(item);
  }
  const total=el('div',undefined,'checkout-total');total.append(el('span','Total a pagar'),el('strong',money(p.precio_clp)),el('small','CLP'));
  card.append(heading,summary,total);
  if(state.webpay?.habilitado){
   const pagar=el('button','Confirmar y pagar con Webpay (prueba)','webpay-button');
   pagar.onclick=()=>run(pagar,async()=>{
    const r=await api('confirmar',{token:p.token});
    if(r.error){$('notice').textContent=r.error;await refresh();return;}
    await refresh();await pagarReserva(r.codigo);
   });
   const payment=el('div',undefined,'checkout-payment');
   const paymentHeading=el('div',undefined,'payment-heading');paymentHeading.append(el('strong','Webpay'),el('span','MODO PRUEBA','test-label'));
   payment.append(paymentHeading,el('p','Continúa a Webpay para realizar un pago de prueba.'),pagar,el('p','Sin cobros reales. Tu reserva se mantiene si no completas el pago.','payment-note'));
   card.append(payment);
  }else card.append(el('p','Webpay de prueba no está disponible en este momento. Intenta más tarde.','subtle'));
  $('proposal').append(card);
 }
 $('reservations').replaceChildren();
 const filas=state.reservas.filter(r=>reservationFilter==='todas'||r.estado==='activa');
 if(!filas.length){
  const vacio=el('div',undefined,'empty-state');
  vacio.append(el('h3',reservationFilter==='activa'?'Tu próximo partido está por organizarse':'Tu agenda empieza aquí'),el('p',reservationFilter==='activa'?'Elige una cancha y consulta un horario para tu equipo.':'Cuando confirmes una reserva, podrás revisarla en este espacio.'));
  const buscar=el('button','Explorar canchas','primary');buscar.type='button';buscar.onclick=()=>navegar('canchas');vacio.append(buscar);$('reservations').append(vacio);
 }
 const estadosPago={pagado_prueba:'Pago aprobado en pruebas',pendiente:'Pago de prueba pendiente',verificando:'Pago de prueba en verificación',creando:'Preparando pago de prueba',rechazado:'Pago de prueba rechazado',error_creacion:'No se inició el pago de prueba'};
 for(const r of filas){
  const row=el('div',undefined,'reservation'),info=el('div'),pago=state.pagos?.[r.id];
  info.append(el('strong',courtDetails[r.cancha].nombre+' · '+r.inicio),el('small',r.inicio.slice(11)+' – '+r.fin.slice(11)+' · '+money(r.precio)+' · Código '+r.id),el('span',r.estado==='activa'?'Confirmada':'Cancelada','status'));
  if(pago)info.append(el('small',estadosPago[pago.estado]||'Pago de prueba pendiente','payment-status'));
  const cargo=state.pagos?.['cancelacion_'+r.id];
  if(cargo)info.append(el('small','Cargo de cancelación: '+money(cargo.monto)+' · '+(estadosPago[cargo.estado]||'Pendiente'),'payment-status'));
  row.append(info);
  if(r.estado==='activa'){
   const acciones=el('div',undefined,'reservation-actions');
   if(cargo){const revisar=el('button','Revisar cargo de cancelación','webpay-button');revisar.onclick=()=>run(revisar,()=>revisarPago(r.id,'cancelacion'));acciones.append(revisar);}
   if(state.webpay?.habilitado && pago?.estado!=='pagado_prueba' && r.inicio>state.fecha+' 00:00'){
    const pagar=el('button',pago?.estado==='verificando'?'Revisar pago de prueba':'Pagar con Webpay (prueba)','webpay-button');
    pagar.onclick=()=>run(pagar,()=>pago?.estado==='verificando'?revisarPago(r.id):pagarReserva(r.id));acciones.append(pagar);
   }
   const b=el('button','Cancelar','cancel');b.onclick=()=>abrirCancelacion(r.id);acciones.append(b);row.append(acciones);
  }
  $('reservations').append(row);
 }
 if(new URLSearchParams(location.search).has('webpay') && !$('webpay-result').textContent){
  $('webpay-result').hidden=false;
  $('webpay-result').textContent='Volviste de Webpay de prueba. El estado verificado aparece en cada reserva; si está pendiente, puedes revisarlo antes de continuar.';
 }
}
async function refresh(){state=await api('estado');render();}
async function run(button,fn){
 const texto=button.textContent;button.disabled=true;button.textContent='Procesando…';button.setAttribute('aria-busy','true');
 try{await fn();}catch(e){$('notice').textContent=e.message;}
 finally{button.disabled=false;button.textContent=texto;button.removeAttribute('aria-busy');}
}
async function propose(cancha,inicio,duracion){
 $('notice').textContent='';$('alternatives').replaceChildren();
 let r=await api('proponer',{cancha,inicio,duracion});
 if(r.error){$('notice').textContent='Ese horario está ocupado. Estas opciones están disponibles:';if(!r.alternativas?.length)$('notice').textContent+=' Prueba otra fecha.';for(let a of r.alternativas||[]){let b=el('button','Cancha '+a.cancha+' · '+a.inicio+' · '+money(a.precio_clp),'alternative');b.onclick=()=>run(b,()=>propose(a.cancha,a.inicio,a.duracion));$('alternatives').append(b);}}
 await refresh();sincronizarFormulario();
}
function sincronizarFormulario(){
 $('date').value=state.contexto.fecha||state.fecha;$('date').min=state.fecha;
 if(state.contexto.hora)$('time').value=state.contexto.hora;
 if(state.contexto.cancha)$('court').value=state.contexto.cancha;
 if(state.contexto.duracion)$('duration').value=state.contexto.duracion;
 actualizarCanchaSeleccionada();
}
const courtDetails={"1": {"nombre": "Cancha Norte", "sector": "Sector Norte", "tipo": "Fútbol 5", "capacidad": "10 jugadores · 5 por equipo", "precio": 25000, "descripcion": "Encuentros de 5 contra 5 en el sector Norte. Elige un horario y prepara tu próximo partido."}, "2": {"nombre": "Cancha Sur", "sector": "Sector Sur", "tipo": "Fútbol 7", "capacidad": "14 jugadores · 7 por equipo", "precio": 35000, "descripcion": "Encuentros de 7 contra 7 en el sector Sur. Elige un horario y prepara tu próximo partido."}, "3": {"nombre": "Cancha Oriente", "sector": "Sector Oriente", "tipo": "Fútbol 5", "capacidad": "10 jugadores · 5 por equipo", "precio": 25000, "descripcion": "Encuentros de 5 contra 5 en el sector Oriente. Elige un horario y prepara tu próximo partido."}, "4": {"nombre": "Cancha Poniente", "sector": "Sector Poniente", "tipo": "Fútbol 7", "capacidad": "14 jugadores · 7 por equipo", "precio": 35000, "descripcion": "Encuentros de 7 contra 7 en el sector Poniente. Elige un horario y prepara tu próximo partido."}, "5": {"nombre": "Cancha Central", "sector": "Sector Central", "tipo": "Fútbol 7", "capacidad": "14 jugadores · 7 por equipo", "precio": 35000, "descripcion": "Encuentros de 7 contra 7 en el sector Central. Elige un horario y prepara tu próximo partido."}};
const courtPhotos=[{"url": "/media/norte.jpg", "alt": "Fotografía referencial de una cancha de fútbol", "source": "https://unsplash.com/photos/zofffK-lhcE"}, {"url": "/media/sur.jpg", "alt": "Fotografía referencial de una cancha de fútbol", "source": "https://unsplash.com/photos/IorqsMssQH0"}, {"url": "/media/oriente.jpg", "alt": "Fotografía referencial de una cancha de fútbol", "source": "https://unsplash.com/photos/PAe2UhGo-S4"}, {"url": "/media/poniente.jpg", "alt": "Fotografía referencial de una cancha de fútbol", "source": "https://www.pexels.com/photo/top-view-of-soccer-field-20559783/"}, {"url": "/media/central.jpg", "alt": "Fotografía referencial de una cancha de fútbol", "source": "https://www.pexels.com/photo/soccer-open-field-2277980/"}];
let selectedCourt=1,photoIndex=0;
function renderPhoto(){const foto=courtPhotos[(selectedCourt-1+photoIndex)%courtPhotos.length];$('gallery-photo').src=foto.url;$('gallery-photo').alt=foto.alt;$('gallery-count').textContent=(photoIndex+1)+' / 2';}
function abrirCancha(id){
 selectedCourt=id;photoIndex=0;const c=courtDetails[id];
 $('court-title').textContent=c.nombre;$('court-sector').textContent=c.sector.toUpperCase();
 $('court-description').textContent=c.descripcion;$('court-format').textContent=c.tipo;
 $('court-capacity').textContent=c.capacidad;$('court-price').textContent=money(c.precio);
 renderPhoto();$('court-dialog').showModal();
}
function actualizarCanchaSeleccionada(){
 const id=Number($('court').value),c=courtDetails[id];$('selected-court').textContent=c.nombre+' · '+c.tipo+' · '+c.sector;
 $('summary-court').textContent=c.nombre;$('summary-format').textContent=c.tipo+' · '+c.capacidad;
 $('summary-photo').src=courtPhotos[id-1].url;
 $('summary-price').textContent=money(c.precio*Number($('duration').value)/60);
 $('summary-duration').textContent='Por '+$('duration').value+' minutos · CLP';
}
function mostrarReserva(id,desplazar=true){
 $('court').value=String(id);actualizarCanchaSeleccionada();bookingOpen=true;
 if(desplazar)navegar('canchas');$('booking-section').hidden=currentView!=='canchas';
 if(desplazar){$('booking-section').scrollIntoView({behavior:'smooth',block:'start'});$('date').focus({preventScroll:true});}
}
for(const b of document.querySelectorAll('[data-court]'))b.onclick=()=>abrirCancha(Number(b.dataset.court));
$('gallery-prev').onclick=()=>{photoIndex=(photoIndex+1)%2;renderPhoto();};
$('gallery-next').onclick=()=>{photoIndex=(photoIndex+1)%2;renderPhoto();};
$('close-court').onclick=()=>$('court-dialog').close();
$('reserve-court').onclick=()=>{$('court-dialog').close();mostrarReserva(selectedCourt);};
$('court').onchange=actualizarCanchaSeleccionada;
$('duration').addEventListener('change',actualizarCanchaSeleccionada);
function cerrarChat(){$('chat-popup').hidden=true;$('chat-launcher').setAttribute('aria-expanded','false');}
$('chat-launcher').onclick=()=>{const abrir=$('chat-popup').hidden;$('chat-popup').hidden=!abrir;$('chat-launcher').setAttribute('aria-expanded',String(abrir));if(abrir){$('messages').scrollTop=$('messages').scrollHeight;$('message').focus();}};
$('close-chat').onclick=()=>{cerrarChat();$('chat-launcher').focus();};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('chat-popup').hidden){cerrarChat();$('chat-launcher').focus();}});

$('booking').onsubmit=e=>{e.preventDefault();run(e.submitter,()=>propose(Number($('court').value),$('date').value+' '+$('time').value,Number($('duration').value)));};
$('chat').onsubmit=e=>{e.preventDefault();enviarMensajeChat($('message').value);};
$('keep').onclick=()=>$('cancel-dialog').close();
$('cancel-yes').onclick=async()=>{
 const b=$('cancel-yes');if(!cotizacionCancelacion)return;b.disabled=true;
 try{
  if(cotizacionCancelacion.monto){$('cancel-dialog').close();await pagarReserva(pendingCancel,'cancelacion');return;}
  const r=await api('cancelar',{codigo:pendingCancel});$('cancel-dialog').close();
  const mensaje=r.cancelada?'Reserva cancelada sin cargo.'+avisoCorreo(r.notificacion):'No se pudo cancelar esta reserva.';
  $('notice').textContent=mensaje;$('webpay-result').hidden=false;$('webpay-result').textContent=mensaje;
  for(const opciones of document.querySelectorAll('.cancellation-options'))opciones.remove();
  if(!$('chat-popup').hidden)bubble(mensaje,'assistant');$('alternatives').replaceChildren();await refresh();
 }catch(error){$('cancel-dialog').querySelector('p').textContent=error.message;}
 finally{b.disabled=false;}
};

function pantallaSesion(user){
 globalThis.CanchaJSONL?.limpiar?.();
 sesionLista=!!user;
 $('main-nav').hidden=!user;$('verification-screen').hidden=true;
 $('chat-launcher').hidden=!user;cerrarChat();$('booking-section').hidden=true;
 if($('court-dialog').open)$('court-dialog').close();
 $('workspace').hidden=!user;$('auth-screen').hidden=!!user;$('logout').hidden=!user;
 $('account').textContent=user?.email||'';
 state={};pendingCancel=null;bookingOpen=false;
 $('support-message').value='';$('support-status').textContent='';
 $('webpay-result').textContent='';$('webpay-result').hidden=true;
 $('messages').replaceChildren();$('reservations').replaceChildren();$('proposal').replaceChildren();$('alternatives').replaceChildren();$('notice').textContent='';
 $('message').value='';$('password').value='';
 if($('cancel-dialog').open)$('cancel-dialog').close();
 if(user){const ball=document.querySelector('.brand-icon');ball.style.animation='none';void ball.offsetWidth;ball.style.animation='';}
 navegar(['inicio','canchas','reservas','ayuda','contacto','monitoreo'].includes(location.hash.slice(1))?location.hash.slice(1):'inicio',false);
}
const errores={
 'auth/invalid-credential':'El correo o la contraseña no son correctos.',
 'auth/email-already-in-use':'Ese correo ya tiene una cuenta. Inicia sesión.',
 'auth/weak-password':'Usa una contraseña de al menos 6 caracteres.',
 'auth/invalid-email':'Revisa el correo electrónico.',
 'auth/too-many-requests':'Demasiados intentos. Espera un momento.',
 'auth/operation-not-allowed':'El acceso por correo todavía no está habilitado.',
 'auth/network-request-failed':'No se pudo conectar con Firebase.'
};
$('toggle-auth').onclick=()=>{registro=!registro;$('registration-note').hidden=!registro;$('auth-title').textContent=registro?'Crea tu cuenta.':'Qué bueno verte.';$('auth-submit').textContent=registro?'Crear cuenta':'Iniciar sesión';$('toggle-auth').textContent=registro?'Ya tengo una cuenta':'Crear una cuenta';$('password').autocomplete=registro?'new-password':'current-password';$('auth-error').textContent='';};
$('auth-form').onsubmit=async e=>{
 e.preventDefault();const button=e.submitter;button.disabled=true;$('auth-error').textContent='';
 try{if(!firebaseAuth)throw Error('La configuración de Firebase está pendiente.');
  const correo=$('email').value.trim(),password=$('password').value;
  if(registro){await authSdk.createUserWithEmailAndPassword(firebaseAuth,correo,password);await prepararSesion(firebaseAuth.currentUser);await solicitarEnlace();}
  else await authSdk.signInWithEmailAndPassword(firebaseAuth,correo,password);
  $('password').value='';
 }catch(error){$('auth-error').textContent=errores[error.code]||error.message||'No se pudo iniciar sesión.';}
 finally{button.disabled=false;}
};
$('show-password').onclick=()=>{const visible=$('password').type==='password';$('password').type=visible?'text':'password';$('show-password').textContent=visible?'Ocultar':'Mostrar';$('show-password').setAttribute('aria-label',visible?'Ocultar contraseña':'Mostrar contraseña');};
$('logout').onclick=async()=>{if(firebaseAuth)await authSdk.signOut(firebaseAuth);};

function navegar(vista,subir=true,guardar=true){
 if(!['inicio','canchas','reservas','ayuda','contacto','monitoreo'].includes(vista))vista='inicio';
 $('contact-page').hidden=vista!=='contacto';
 $('monitor-page').hidden=vista!=='monitoreo';
 if(vista==='monitoreo')$('verification-screen').hidden=true;
 $('workspace').hidden=!sesionLista||['contacto','monitoreo'].includes(vista);
 $('auth-screen').hidden=sesionLista||['contacto','monitoreo'].includes(vista);
 $('support-submit').disabled=!sesionLista;
 $('contact-page').querySelector('.support-panel>.subtle').textContent=sesionLista?'Registra tu consulta y conserva el código para identificarla.':'Inicia sesión para registrar tu consulta y obtener un código de seguimiento.';
 $('support-status').textContent=sesionLista?'':'Inicia sesión para registrar tu consulta.';
 currentView=vista;
 $('home-hero').hidden=vista!=='inicio';$('home-monitor').hidden=vista!=='inicio';$('home-steps').hidden=vista!=='inicio';
 $('court-catalog').hidden=vista!=='canchas';$('home-about').hidden=vista!=='inicio';
 $('reservation-section').hidden=vista!=='reservas';$('help-section').hidden=vista!=='ayuda';
 $('booking-section').hidden=vista!=='canchas'||!bookingOpen;
 for(const b of document.querySelectorAll('#main-nav [data-view]')){b.classList.toggle('active',b.dataset.view===vista);if(b.dataset.view===vista)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');}
 if(guardar && location.hash!=='#'+vista)history.pushState(null,'',location.pathname+location.search+'#'+vista);
 document.title={inicio:'CanchaBot — Tu próximo partido',canchas:'Canchas — CanchaBot',reservas:'Mis reservas — CanchaBot',ayuda:'Ayuda — CanchaBot',contacto:'Contacto — CanchaBot',monitoreo:'Monitoreo — CanchaBot'}[vista];
 for(const section of document.querySelectorAll('#workspace > section')){section.classList.remove('view-enter');if(!section.hidden){void section.offsetWidth;section.classList.add('view-enter');}}
 if(subir)window.scrollTo({top:0,behavior:'smooth'});
}
window.addEventListener('popstate',()=>navegar(location.hash.slice(1),true,false));
window.addEventListener('hashchange',()=>{if(location.hash==='#main-content')return;if(location.hash.slice(1)!==currentView)navegar(location.hash.slice(1),true,false);});
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>navegar(b.dataset.view);
for(const b of document.querySelectorAll('[data-open-chat]'))b.onclick=()=>{if($('chat-popup').hidden)$('chat-launcher').click();else $('message').focus();};
for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{
 for(const otro of document.querySelectorAll('[data-filter]')){otro.classList.toggle('active',otro===b);otro.setAttribute('aria-pressed',String(otro===b));}
 let cantidad=0;for(const tarjeta of document.querySelectorAll('[data-court]')){
 const mostrar=b.dataset.filter==='todos'||courtDetails[tarjeta.dataset.court].tipo==='Fútbol '+b.dataset.filter;
 tarjeta.hidden=!mostrar;if(mostrar)cantidad++;
 }
 $('court-results').textContent=cantidad+' canchas disponibles para consultar';
};
for(const b of document.querySelectorAll('[data-reservation-filter]'))b.onclick=()=>{
 reservationFilter=b.dataset.reservationFilter;
 for(const otro of document.querySelectorAll('[data-reservation-filter]')){otro.classList.toggle('active',otro===b);otro.setAttribute('aria-pressed',String(otro===b));}
 if(state.reservas)render();
};
$('support-form').onsubmit=async e=>{
 e.preventDefault();const b=e.submitter;b.disabled=true;$('support-status').textContent='Registrando tu consulta…';
 try{const r=await api('consulta',{tema:$('support-topic').value,mensaje:$('support-message').value.trim()});$('support-status').textContent='Consulta registrada. Tu código es '+r.codigo+'.';$('support-message').value='';}
 catch(err){$('support-status').textContent=err.message;}
 finally{b.disabled=false;}
};

let verificandoRegistro=false;
async function prepararSesion(user){
 if(!user){pantallaSesion(null);return;}
 try{
  const respuesta=await api('verificacion');
  if(user.uid!==firebaseAuth?.currentUser?.uid)return;
  if(!respuesta.verificado||new URLSearchParams(location.search).has('verificar')){
   pantallaSesion(null);$('auth-screen').hidden=true;$('verification-screen').hidden=false;
   $('verification-email').textContent=user.email;$('account').textContent=user.email;$('mode').textContent='Verifica tu cuenta';
   $('verification-status').textContent='';return;
  }
  pantallaSesion(user);await cargarUsuario();
 }catch(e){pantallaSesion(null);$('auth-error').textContent=e.message;}
}
async function solicitarEnlace(){
 if(verificandoRegistro||!firebaseAuth?.currentUser)return;
 verificandoRegistro=true;$('resend-code').disabled=true;$('verification-status').textContent='Enviando enlace…';
 try{firebaseAuth.languageCode='es';await authSdk.sendEmailVerification(firebaseAuth.currentUser,{url:location.origin+'/#inicio'});$('verification-status').textContent='Enlace enviado. Abre tu correo, verifica la cuenta y vuelve aquí.';$('resend-code').textContent='Reenviar enlace';}
 catch(e){$('verification-status').textContent=errores[e.code]||'No se pudo enviar el enlace. Espera un momento e intenta nuevamente.';}
 finally{verificandoRegistro=false;$('resend-code').disabled=false;}
}
$('resend-code').onclick=solicitarEnlace;
$('verify-email-status').onclick=async()=>{
 const b=$('verify-email-status');b.disabled=true;$('verification-status').textContent='Comprobando verificación…';
 try{const user=firebaseAuth.currentUser;if(!user)throw Error('Inicia sesión nuevamente.');await authSdk.reload(user);await user.getIdToken(true);
 if(!user.emailVerified){$('verification-status').textContent='Todavía falta abrir el enlace que llegó a tu correo. Luego pulsa este botón otra vez.';return;}
 history.replaceState(null,'',location.pathname+'#inicio');await prepararSesion(user);
 }catch(e){$('verification-status').textContent=errores[e.code]||'No pudimos comprobar tu correo. Inténtalo nuevamente.';}
 finally{b.disabled=false;}
};
$('verification-logout').onclick=()=>authSdk.signOut(firebaseAuth);

async function iniciar(){
 try{
  const config=await api('config');
  if(config.demo){pantallaSesion({email:'Demo local'});await cargarUsuario();return;}
  if(!config.firebase.apiKey){$('auth-error').textContent='Estamos terminando la conexión con Firebase. Vuelve a cargar en unos momentos.';$('auth-submit').disabled=true;$('mode').textContent='Configuración pendiente';return;}
  $('mode').textContent='Acceso seguro';
  const [firebase,sdk]=await Promise.all([
   import('https://www.gstatic.com/firebasejs/13.0.0/firebase-app.js'),
   import('https://www.gstatic.com/firebasejs/13.0.0/firebase-auth.js')
  ]);
  authSdk=sdk;firebaseAuth=sdk.getAuth(firebase.initializeApp(config.firebase));
  await sdk.setPersistence(firebaseAuth,sdk.browserLocalPersistence);
  sdk.onAuthStateChanged(firebaseAuth,user=>{prepararSesion(user);});
 }catch(error){$('auth-error').textContent='No se pudo preparar el inicio de sesión. '+error.message;$('mode').textContent='Sin conexión';}
}
async function cargarUsuario(){
 try{await refresh();sincronizarFormulario();if(state.chat.length)for(let m of state.chat)bubble(m.texto,m.rol,m.acciones||[]);else bubble('¡Hola! Te ayudo a reservar tu próximo partido. Tus reservas y tu conversación se guardan en tu cuenta.','assistant');}
 catch(error){$('notice').textContent=error.message;}
}
iniciar();

const informacionSitio={
 aviso:['Aviso legal',['CanchaBot es un proyecto académico para gestionar reservas de canchas. Las fotografías son referenciales y todos los pagos se realizan en un ambiente de prueba, sin cobros reales.','El sitio permite consultar canchas, registrar reservas y gestionar cancelaciones. Las consultas se registran desde Contacto con una cuenta verificada.']],
 terminos:['Términos y condiciones del prototipo',['Para reservar debes iniciar sesión con una cuenta verificada. Cada reserva está asociada a tu cuenta y solo se registra al confirmar una propuesta disponible.','Los precios están expresados en pesos chilenos y dependen de la cancha y la duración. Revisa el total, la fecha y la hora antes de confirmar.','Puedes cancelar sin cargo con 4 horas o más de anticipación. Si faltan menos de 4 horas, debes aprobar un cargo del 20% del valor de la reserva mediante Webpay de prueba. El cargo es adicional si ya pagaste el partido. No puedes cancelar después del inicio.','El prototipo no realiza devoluciones automáticas del pago del partido. No compartas contraseñas ni datos bancarios en el chat o en Contacto.']],
 confirmaciones:['Confirmaciones de reserva',['Este servicio gestiona reservas de canchas; no realiza envíos de productos físicos.','Tu reserva confirmada aparece en Mis reservas con su código, cancha, fecha y horario. El aviso por correo depende de la disponibilidad del servicio de notificaciones; la reserva guardada puede consultarse en tu cuenta.','Una propuesta de horario todavía no es una reserva confirmada. Revisa siempre el resultado antes de organizar tu partido.']],
 pagos:['Pago seguro · modo prueba',['Los pagos se realizan en el formulario de integración de Webpay. No se cobra dinero real. Utiliza únicamente los datos ficticios de prueba de Transbank.','CanchaBot no solicita números de tarjeta ni claves bancarias en el chat o en el formulario de contacto. El estado del pago se verifica con el proveedor desde el servidor.','Si el pago queda pendiente o en verificación, revisa su estado en Mis reservas antes de iniciar otro intento. El pago del partido y el cargo por cancelar se muestran por separado.']],
 objetos:['Objetos olvidados',['Registra una consulta en Contacto y selecciona Objetos olvidados. Indica la cancha, fecha y horario de tu visita, junto con una descripción que permita identificar el objeto.','Conserva el código de tu consulta. Este prototipo registra el aviso, pero no confirma que el objeto haya sido encontrado ni establece plazos de custodia o entrega.']],
 cancelaciones:['Política de cancelación',['Con 4 horas o más de anticipación: cancelación sin cargo.','Con menos de 4 horas y antes del inicio: cargo del 20% del valor total de la reserva. Por ejemplo, una reserva de $25.000 genera un cargo de $5.000.','El monto se calcula en el servidor y aparece antes de confirmar. Si hay cargo, la reserva solo se cancela después de que Webpay de prueba confirme el pago. Si abandonas o se rechaza el pago, permanece activa.','El cargo es adicional si ya pagaste el partido. Cancelar no realiza una devolución automática del pago del partido. Todos los pagos son de prueba, sin cobros reales.']]
};
for(const b of document.querySelectorAll('[data-policy]'))b.onclick=()=>{
 const [titulo,parrafos]=informacionSitio[b.dataset.policy];$('policy-title').textContent=titulo;$('policy-content').replaceChildren(...parrafos.map(t=>el('p',t)));$('policy-dialog').showModal();
};
$('close-policy').onclick=()=>$('policy-dialog').close();
$('policy-contact').onclick=()=>{$('policy-dialog').close();navegar('contacto');};
$('footer-history').onclick=()=>{reservationFilter='todas';for(const b of document.querySelectorAll('[data-reservation-filter]'))b.classList.toggle('active',b.dataset.reservationFilter==='todas');if(state.reservas)render();navegar('reservas');};
for(const b of document.querySelectorAll('[data-filter], [data-reservation-filter]'))b.setAttribute('aria-pressed',String(b.classList.contains('active')));
for(const id of ['court-dialog','policy-dialog','cancel-dialog']){
 const dialog=$(id);
 dialog.addEventListener('click',event=>{
  if(event.target!==dialog)return;
  const r=dialog.getBoundingClientRect();
  if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)dialog.close();
 });
}

// El lector de archivos solo usa memoria del navegador.
globalThis.CanchaJSONL.iniciar();
if(location.hash==='#monitoreo')navegar('monitoreo',false,false);

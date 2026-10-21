const $ = id => document.getElementById(id);
let state = {}, pendingCancel = null, firebaseAuth = null, authSdk = null, registro = false;
function el(tag, text, cls) { const n=document.createElement(tag); if(text!==undefined)n.textContent=text; if(cls)n.className=cls; return n; }
let currentView='inicio',reservationFilter='activa',bookingOpen=false;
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
function bubble(text,rol){$('messages').append(el('div',text,'bubble '+(rol==='user'?'user':'')));$('messages').scrollTop=$('messages').scrollHeight;}
function avisoCorreo(n){
 const mensajes={aceptado:' El aviso fue enviado al servicio de correo.',fallido:' No se pudo enviar el correo; tu reserva está guardada.',verificar_correo:' El aviso por correo no está disponible para esta cuenta.',solo_prueba:' El envío está en prueba: solo admite el correo del administrador.',sin_configurar:' Los avisos por correo aún no están habilitados.',desactivado:''};
 return mensajes[n?.estado]||'';
}
function render(){
 $('reservation-count').textContent=state.reservas.filter(r=>r.estado==='activa').length+' activas';
 $('mode').textContent='Reservas en línea';
 $('chat-mode').textContent=state.modo.startsWith('Demo')?'Chat de demostración. La conexión con el LLM está pendiente.':'Solo canchas y reservas: precios, horarios, disponibilidad y cancelaciones.';
 $('proposal').replaceChildren();let p=state.propuesta;
 if(p){mostrarReserva(p.cancha,false);let card=el('div',undefined,'proposal');card.append(el('strong','Tu cancha está disponible'),el('p',courtDetails[p.cancha].nombre+' · '+p.inicio+' · '+p.duracion+' min'),el('strong',money(p.precio_clp)));let b=el('button','Confirmar reserva','primary');b.onclick=()=>run(b,async()=>{let r=await api('confirmar',{token:p.token});$('notice').textContent=r.error||'¡Reserva confirmada! Código: '+r.codigo+avisoCorreo(r.notificacion);await refresh();});card.append(b);$('proposal').append(card);}
 $('reservations').replaceChildren();
 const filas=state.reservas.filter(r=>reservationFilter==='todas'||r.estado==='activa');
 if(!filas.length)$('reservations').append(el('p',reservationFilter==='activa'?'No tienes próximos partidos. Elige una cancha para empezar.':'Tu historial de reservas aparecerá aquí.','empty-state'));
 for(let r of filas){let row=el('div',undefined,'reservation'),info=el('div');info.append(el('strong',courtDetails[r.cancha].nombre+' · '+r.inicio),el('small',r.inicio.slice(11)+' – '+r.fin.slice(11)+' · '+money(r.precio)+' · Código '+r.id),el('span',r.estado==='activa'?'Confirmada':'Cancelada','status'));row.append(info);if(r.estado==='activa'){let b=el('button','Cancelar','cancel');b.onclick=()=>{pendingCancel=r.id;$('cancel-dialog').showModal();};row.append(b);}$('reservations').append(row);}
}
async function refresh(){state=await api('estado');render();}
async function run(button,fn){button.disabled=true;try{await fn();}catch(e){$('notice').textContent=e.message;}finally{button.disabled=false;}}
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
function actualizarCanchaSeleccionada(){const c=courtDetails[Number($('court').value)];$('selected-court').textContent=c.nombre+' · '+c.tipo+' · '+c.sector;}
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
function cerrarChat(){$('chat-popup').hidden=true;$('chat-launcher').setAttribute('aria-expanded','false');}
$('chat-launcher').onclick=()=>{const abrir=$('chat-popup').hidden;$('chat-popup').hidden=!abrir;$('chat-launcher').setAttribute('aria-expanded',String(abrir));if(abrir){$('messages').scrollTop=$('messages').scrollHeight;$('message').focus();}};
$('close-chat').onclick=()=>{cerrarChat();$('chat-launcher').focus();};
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('chat-popup').hidden){cerrarChat();$('chat-launcher').focus();}});

for(const b of document.querySelectorAll('[data-message]'))b.onclick=()=>{$('message').value=b.dataset.message;$('message').focus();};
$('booking').onsubmit=e=>{e.preventDefault();run(e.submitter,()=>propose(Number($('court').value),$('date').value+' '+$('time').value,Number($('duration').value)));};
$('chat').onsubmit=e=>{e.preventDefault();let text=$('message').value.trim();if(!text)return;run(e.submitter,async()=>{bubble(text,'user');$('message').value='';try{let r=await api('chat',{mensaje:text});bubble(r.respuesta,'assistant');await refresh();sincronizarFormulario();if(state.propuesta){cerrarChat();mostrarReserva(state.propuesta.cancha);}}catch(err){bubble(err.message,'assistant');}});};
$('keep').onclick=()=>$('cancel-dialog').close();
$('cancel-yes').onclick=()=>run($('cancel-yes'),async()=>{let r=await api('cancelar',{codigo:pendingCancel});$('cancel-dialog').close();$('notice').textContent=r.cancelada?'Reserva cancelada.'+avisoCorreo(r.notificacion):'No se pudo cancelar esta reserva.';$('alternatives').replaceChildren();await refresh();});

function pantallaSesion(user){
 $('main-nav').hidden=!user;$('verification-screen').hidden=true;
 $('chat-launcher').hidden=!user;cerrarChat();$('booking-section').hidden=true;
 if($('court-dialog').open)$('court-dialog').close();
 $('workspace').hidden=!user;$('auth-screen').hidden=!!user;$('logout').hidden=!user;
 $('account').textContent=user?.email||'';
 state={};pendingCancel=null;bookingOpen=false;
 $('support-message').value='';$('support-status').textContent='';
 $('messages').replaceChildren();$('reservations').replaceChildren();$('proposal').replaceChildren();$('alternatives').replaceChildren();$('notice').textContent='';
 $('message').value='';$('password').value='';
 if($('cancel-dialog').open)$('cancel-dialog').close();
 if(user){const ball=document.querySelector('.brand-icon');ball.style.animation='none';void ball.offsetWidth;ball.style.animation='';}
 if(user)navegar(['inicio','canchas','reservas','ayuda'].includes(location.hash.slice(1))?location.hash.slice(1):'inicio',false);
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
 if(!['inicio','canchas','reservas','ayuda'].includes(vista))vista='inicio';
 currentView=vista;
 $('home-hero').hidden=vista!=='inicio';$('home-steps').hidden=vista!=='inicio';
 $('court-catalog').hidden=vista!=='canchas';$('home-about').hidden=vista!=='inicio';
 $('reservation-section').hidden=vista!=='reservas';$('help-section').hidden=vista!=='ayuda';
 $('booking-section').hidden=vista!=='canchas'||!bookingOpen;
 for(const b of document.querySelectorAll('#main-nav [data-view]')){b.classList.toggle('active',b.dataset.view===vista);if(b.dataset.view===vista)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');}
 if(guardar && location.hash!=='#'+vista)history.pushState(null,'',location.pathname+location.search+'#'+vista);
 document.title={inicio:'CanchaBot — Tu próximo partido',canchas:'Canchas — CanchaBot',reservas:'Mis reservas — CanchaBot',ayuda:'Ayuda — CanchaBot'}[vista];
 for(const section of document.querySelectorAll('#workspace > section')){section.classList.remove('view-enter');if(!section.hidden){void section.offsetWidth;section.classList.add('view-enter');}}
 if(subir)window.scrollTo({top:0,behavior:'smooth'});
}
window.addEventListener('popstate',()=>navegar(location.hash.slice(1),true,false));
window.addEventListener('hashchange',()=>{if(location.hash.slice(1)!==currentView)navegar(location.hash.slice(1),true,false);});
for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>navegar(b.dataset.view);
for(const b of document.querySelectorAll('[data-open-chat]'))b.onclick=()=>{if($('chat-popup').hidden)$('chat-launcher').click();else $('message').focus();};
for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{
 for(const otro of document.querySelectorAll('[data-filter]'))otro.classList.toggle('active',otro===b);
 let cantidad=0;for(const tarjeta of document.querySelectorAll('[data-court]')){
 const mostrar=b.dataset.filter==='todos'||courtDetails[tarjeta.dataset.court].tipo==='Fútbol '+b.dataset.filter;
 tarjeta.hidden=!mostrar;if(mostrar)cantidad++;
 }
 $('court-results').textContent=cantidad+' canchas disponibles para consultar';
};
for(const b of document.querySelectorAll('[data-reservation-filter]'))b.onclick=()=>{
 reservationFilter=b.dataset.reservationFilter;
 for(const otro of document.querySelectorAll('[data-reservation-filter]'))otro.classList.toggle('active',otro===b);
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
 try{await refresh();sincronizarFormulario();if(state.chat.length)for(let m of state.chat)bubble(m.texto,m.rol);else bubble('¡Hola! Te ayudo a reservar tu próximo partido. Tus reservas y tu conversación se guardan en tu cuenta.','assistant');}
 catch(error){$('notice').textContent=error.message;}
}
iniciar();

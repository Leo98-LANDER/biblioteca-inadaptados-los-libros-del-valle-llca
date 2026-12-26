// Lectores y préstamos: las pantallas #lectores y #lector-<id> de El Concilio.
// Se carga antes que app.js, que le presta sus funciones con Lectores.conectar(...).
// Las reglas (2 libros a la vez, 14 días, insignias, sagas) las decide la API: aquí solo se muestran.
"use strict";
const Lectores = (() => {
const LECTORES_POR_PAGINA = 10;
const LUGARES = 2;  // igual que MAXIMO_LIBROS_SIN_DEVOLVER en app/prestamos.py; solo para dibujar los lugares libres
const GRADOS = ["Secundaria", "Preparatoria", "Universidad"];
const SIN_CONEXION = "La biblioteca no responde. Revisa tu conexión e inténtalo otra vez.";
const ESPERA_DE_BUSQUEDA = 350;

const estado_inicial = () => ({
  aviso: null,            // { texto, error, libros }: lo último que pasó, arriba de la pantalla
  pendiente: null,        // { id, nombre }: el libro que se eligió en el catálogo y falta decir a quién se presta
  ocupado: false,         // hay un préstamo, una devolución o un guardado en camino
  lista: { nombre: "", pagina: 1, lectores: [], total: 0, avisos: [], total_avisos: 0, cargando: true, error: false },
  ficha: { id: null, lector: null, libros: {}, cargando: true, error: "", titulo: "", resultados: null, buscando: false },
  formulario: null,       // null = cerrado; si no, { id, nombre, edad, direccion, grado, errores, aviso }
});
let estado = estado_inicial();
let app = null;
const e = valor => app.escapar(valor);
const por_id = id => document.getElementById(id);
const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

// "2027-01-09" -> "9 de enero de 2027", sin que la zona horaria la mueva un día.
function fecha(texto) {
  const [ano, mes, dia] = texto.split("-").map(Number);
  return new Date(ano, mes - 1, dia).toLocaleDateString("es-MX", { day: "numeric", month: "long", year: "numeric" });
}
function plazo(p) {
  const d = p.dias_restantes;
  if (d < 0) return `Venció hace ${plural(-d, "día", "días")}`;
  if (d === 0) return "Se entrega hoy";
  return `${d === 1 ? "Queda" : "Quedan"} ${plural(d, "día", "días")}`;
}
const clase_plazo = p => p.vencido ? "vencido" : p.por_vencer ? "por-vencer" : "a-tiempo";

// ---------- dibujos de las insignias ----------

const TRAZOS = {
  "Primer paso": "M30 72 38 50 46 60 58 34 72 72M52 26a5 5 0 1 0 .1 0",
  "Viajero de la Comarca": "M26 72V52a24 24 0 0 1 48 0v20ZM50 28v44M57 52h3",
  "Montaraz": "M50 22 56.5 43.5 78 50 56.5 56.5 50 78 43.5 56.5 22 50 43.5 43.5Z",
  "Poseedor del conocimiento": "M50 36Q38 27 24 31v36q14-4 26 5 12-9 26-5V31Q62 27 50 36ZM50 36v36",
  saga: "M50 24 74 32v18q0 18-24 28Q26 68 26 50V32ZM40 50l8 8 14-16",
};
const medalla = nombre => `<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="46" fill="#1b4038" stroke="#e2b655" stroke-width="4"/><path d="${TRAZOS[nombre] || TRAZOS.saga}" fill="none" stroke="#ffe3a1" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

// ---------- piezas que comparten las pantallas ----------

const html_pestanas = actual => `<nav class="pestanas" aria-label="El Concilio">
  <a href="#panel" ${actual === "libros" ? 'aria-current="page"' : ""}>Libros</a>
  <a href="#lectores" ${actual === "lectores" ? 'aria-current="page"' : ""}>Lectores y préstamos</a></nav>`;

function html_aviso() {
  const a = estado.aviso;
  if (!a) return "";
  return `<div class="alerta ${a.error ? "" : "exito"}" role="${a.error ? "alert" : "status"}"><div>
      <p class="aviso-titulo">${e(a.texto)}</p>
      ${a.libros?.length ? `<p class="aviso-texto">Ahora tiene: ${a.libros.map(n => `«${e(n)}»`).join(" y ")}.</p>` : ""}
      ${a.siguiente ? `<p class="aviso-texto">Sigue en la saga: «${e(a.siguiente.nombre)}»${a.siguiente.disponible ? "" : ", que por ahora está prestado"}.</p>
        ${a.siguiente.disponible ? `<button class="boton boton-primario boton-chico" type="button" data-lectores="prestar" data-id="${e(a.siguiente.id)}">Prestarle el siguiente</button>` : ""}` : ""}
    </div><button class="boton-cerrar" type="button" data-lectores="cerrar-aviso" aria-label="Cerrar aviso">×</button></div>`;
}

function html_pendiente(lector) {
  const l = estado.pendiente;
  if (!l) return "";
  return `<div class="alerta pendiente" role="status"><div>
      <p class="aviso-titulo">Vas a prestar «${e(l.nombre)}»</p>
      <p class="aviso-texto">${lector ? `¿Se lo lleva ${e(lector.nombre)}?` : "Elige al lector que se lo lleva, o da de alta uno nuevo."}</p></div>
    <div class="acciones">${lector ? `<button class="boton boton-primario boton-chico" type="button" data-lectores="prestar" data-id="${e(l.id)}" ${estado.ocupado ? "disabled" : ""}>Sí, prestar</button>` : ""}
      <button class="boton boton-secundario boton-chico" type="button" data-lectores="cancelar-pendiente">Cancelar</button></div></div>`;
}

const cargando = texto => `<p class="cargando-texto" role="status">${e(texto)}</p>`;
const fallo = `<section class="vacio" role="alert"><h2>No pudimos cargar esta parte</h2><p>${SIN_CONEXION}</p>
  <button class="boton boton-primario" type="button" data-lectores="recargar">Reintentar</button></section>`;

function html_formulario() {
  const f = estado.formulario;
  if (!f) return "";
  const campo = (id, etiqueta, control) => `<div class="campo"><label for="l-${id}">${etiqueta}</label>${control}
    ${f.errores[id] ? `<p class="error-campo" id="el-${id}">${e(f.errores[id])}</p>` : ""}</div>`;
  const marca = id => `aria-invalid="${!!f.errores[id]}" ${f.errores[id] ? `aria-describedby="el-${id}"` : ""}`;
  return `<section class="formulario-libro formulario-lector ${f.id ? "editando" : ""}" aria-labelledby="titulo-lector">
    <h2 id="titulo-lector">${f.id ? "Editar lector" : "Dar de alta un lector"}</h2>
    ${f.aviso ? `<div class="error-formulario" role="alert">${e(f.aviso)}</div>` : ""}
    <form id="form-lector" novalidate>
      ${campo("nombre", "Nombre completo", `<input class="control" id="l-nombre" type="text" maxlength="100" autocomplete="off" value="${e(f.nombre)}" ${marca("nombre")}>`)}
      ${campo("edad", "Edad", `<input class="control" id="l-edad" type="number" inputmode="numeric" min="1" max="120" value="${e(f.edad)}" ${marca("edad")}>`)}
      ${campo("direccion", "Dirección", `<input class="control" id="l-direccion" type="text" maxlength="200" autocomplete="off" value="${e(f.direccion)}" ${marca("direccion")}>`)}
      ${campo("grado", "Grado (opcional)", `<select class="control" id="l-grado" ${marca("grado")}><option value="">No estudia o no lo sabemos</option>
        ${GRADOS.map(g => `<option ${g === f.grado ? "selected" : ""}>${g}</option>`).join("")}</select>`)}
      <div class="botones-formulario"><button class="boton boton-primario" type="submit" ${estado.ocupado ? "disabled" : ""}>${f.id ? "Guardar cambios" : "Dar de alta"}</button>
        <button class="boton boton-secundario" type="button" data-lectores="cerrar-formulario">Cancelar</button></div>
    </form></section>`;
}

// ---------- #lectores: recordatorios y búsqueda ----------

// Cada carga lleva un número: si se cambia de búsqueda o de pantalla, las respuestas atrasadas se ignoran.
let ultima_carga = 0;

async function cargar_lista() {
  const numero = ++ultima_carga;
  const l = estado.lista;
  l.cargando = true; l.error = false;
  pintar_lista();
  const parametros = new URLSearchParams({ skip: (l.pagina - 1) * LECTORES_POR_PAGINA, limit: LECTORES_POR_PAGINA });
  if (l.nombre.trim()) parametros.set("nombre", l.nombre.trim());
  let lectores = null, avisos = null;
  try {
    [lectores, avisos] = await Promise.all([
      app.pedir("GET", `/lectores?${parametros}`, { con_token: true }),
      app.pedir("GET", "/prestamos?vencidos=true&por_vencer=true&limit=100", { con_token: true }),
    ]);
  } catch { /* sin conexión */ }
  if (numero !== ultima_carga) return;
  l.cargando = false;
  if (lectores?.codigo === 200 && avisos?.codigo === 200) {
    l.lectores = lectores.datos; l.avisos = avisos.datos;
    l.total = Number(lectores.encabezados.get("X-Total-Lectores"));
    l.total_avisos = Number(avisos.encabezados.get("X-Total-Prestamos"));
  } else l.error = true;
  pintar_lista();
}

function html_recordatorio(p) {
  const siguiente = p.siguiente_de_la_saga;
  return `<li class="recordatorio ${clase_plazo(p)}"><span class="plazo">${plazo(p)}</span>
    <div><p><a href="#lector-${e(p.lector_id)}">${e(p.lector_nombre)}</a> tiene «${e(p.libro_nombre)}», para el ${fecha(p.fecha_entrega)}.</p>
      ${siguiente ? `<p class="sugerencia">Al entregarlo, sugiérele «${e(siguiente.nombre)}»${siguiente.disponible ? "" : " (ahora está prestado)"}.</p>` : ""}</div>
    <button class="boton boton-secundario boton-chico" type="button" data-lectores="devolver" data-id="${e(p.id)}" aria-label="Registrar la devolución de ${e(p.libro_nombre)}, de ${e(p.lector_nombre)}" ${estado.ocupado ? "disabled" : ""}>Ya lo devolvió</button></li>`;
}

function html_lectores() {
  const l = estado.lista;
  if (!l.lectores.length) {
    return l.nombre.trim()
      ? `<p class="tabla-vacia">No hay lectores con «${e(l.nombre.trim())}» en su nombre.</p>`
      : '<p class="tabla-vacia">Todavía no hay lectores. Da de alta al primero para poder prestarle libros.</p>';
  }
  const paginas = Math.max(1, Math.ceil(l.total / LECTORES_POR_PAGINA));
  return `<ul class="lista-lectores">${l.lectores.map(x => `<li><a href="#lector-${e(x.id)}">
      <span class="lector-nombre">${e(x.nombre)}${x.lector_frecuente ? ' <span class="frecuente">Lector frecuente</span>' : ""}</span>
      <span class="lector-datos">${e([x.grado, `${x.edad} años`, x.direccion].filter(Boolean).join(" · "))}</span>
      <span class="lector-prestamos">${x.prestamos_activos ? `Tiene ${plural(x.prestamos_activos, "libro", "libros")}` : "Sin préstamos"}</span></a></li>`).join("")}</ul>
    ${paginas > 1 ? `<nav class="paginacion" aria-label="Páginas de lectores">
      <button class="boton boton-secundario" type="button" data-lectores="anterior" ${l.pagina <= 1 || l.cargando ? "disabled" : ""}>Anterior</button>
      <span class="paginacion-actual" aria-live="polite">Página ${l.pagina} de ${paginas}</span>
      <button class="boton boton-primario" type="button" data-lectores="siguiente" ${l.pagina >= paginas || l.cargando ? "disabled" : ""}>Siguiente</button></nav>` : ""}`;
}

function pintar_lista() {
  const l = estado.lista;
  const primera_vez = l.cargando && !l.lectores.length && !l.nombre;
  repintar(`${html_pestanas("lectores")}
    <div class="panel-cabeza"><div class="encabezado"><p class="sobretitulo">El Concilio, panel de la bibliotecaria</p><h1 class="titulo">Lectores y préstamos</h1></div>
      <button class="boton boton-primario" type="button" data-lectores="nuevo">Dar de alta un lector</button></div>
    ${html_aviso()}${html_pendiente(null)}${html_formulario()}
    ${l.error ? fallo : primera_vez ? cargando("Cargando lectores…") : `
    <section class="recordatorios" aria-labelledby="titulo-recordatorios"><h2 id="titulo-recordatorios">Entregas por atender${l.total_avisos ? ` (${l.total_avisos})` : ""}</h2>
      ${l.avisos.length ? `<ul>${l.avisos.map(html_recordatorio).join("")}</ul>
        ${l.total_avisos > l.avisos.length ? `<p>Se muestran las ${l.avisos.length} más urgentes.</p>` : ""}`
        : "<p>Ninguna entrega está vencida ni vence en los próximos 3 días.</p>"}</section>
    <section class="tabla-libros buscador-lectores" aria-labelledby="titulo-buscar"><div class="tabla-cabeza"><h2 id="titulo-buscar">Lectores</h2><span>${plural(l.total, "lector", "lectores")}</span></div>
      <form class="campo" id="form-buscar-lector" role="search"><label for="buscar-lector">Buscar por nombre</label>
        <input class="control" id="buscar-lector" type="search" maxlength="100" autocomplete="off" value="${e(l.nombre)}"></form>
      ${html_lectores()}</section>`}`);
}

// ---------- #lector-<id>: la tarjeta del lector ----------

async function cargar_ficha(id, { en_silencio = false } = {}) {
  const numero = ++ultima_carga;
  if (estado.ficha.id !== id) { estado.ficha = { ...estado_inicial().ficha, id }; estado.formulario = null; }
  const f = estado.ficha;
  f.cargando = !en_silencio; f.error = "";
  pintar_ficha();
  let r = null;
  try {
    await app.asegurar_autores();
    r = await app.pedir("GET", `/lectores/${id}`, { con_token: true });
    if (r.codigo === 200) {
      // El préstamo no trae el ISBN: se pide cada libro (son 2 como mucho) para mostrar su portada.
      const libros = await Promise.all(r.datos.libros_que_tiene.map(p => app.pedir("GET", `/libros/${p.libro_id}`)));
      f.libros = Object.fromEntries(libros.filter(x => x.codigo === 200).map(x => [x.datos.id, x.datos]));
    }
  } catch { r = null; }
  if (numero !== ultima_carga) return;
  f.cargando = false;
  if (r?.codigo === 200) f.lector = r.datos;
  else f.error = r?.codigo === 404 ? "no-existe" : "red";
  pintar_ficha();
}

function html_lugar(p, lugar, lugares) {
  if (!p) return '<li class="lugar libre"><div class="nicho-libre"></div><p>Lugar libre</p></li>';
  const libro = estado.ficha.libros[p.libro_id] || { nombre: p.libro_nombre, isbn: null, categoria: "" };
  // Con dos libros de la misma saga, el siguiente es el mismo: se dice una sola vez, en el último.
  const repetido = lugares.slice(lugar + 1).some(otro => otro && otro.siguiente_de_la_saga?.id === p.siguiente_de_la_saga?.id);
  const s = repetido ? null : p.siguiente_de_la_saga;
  return `<li class="lugar"><span class="miniatura" data-categoria="${e(libro.categoria || "")}" aria-hidden="true"><span class="miniatura-inicial">${e(p.libro_nombre.charAt(0))}</span>${app.html_portada(libro, "miniatura-imagen")}</span>
    <div class="lugar-datos"><h3><a href="#libro-${e(p.libro_id)}">${e(p.libro_nombre)}</a></h3>
      <p><span class="plazo ${clase_plazo(p)}">${plazo(p)}</span></p><p>Se entrega el ${fecha(p.fecha_entrega)}.</p>
      ${s ? `<p class="sugerencia">Después sigue «${e(s.nombre)}»${s.disponible ? "" : ", ahora prestado"}.</p>` : ""}
      <button class="boton boton-secundario boton-chico" type="button" data-lectores="devolver" data-id="${e(p.id)}" aria-label="Registrar la devolución de ${e(p.libro_nombre)}" ${estado.ocupado ? "disabled" : ""}>Ya lo devolvió</button></div></li>`;
}

function html_resultados() {
  const f = estado.ficha;
  if (f.buscando) return cargando("Buscando…");
  if (!f.resultados) return "";
  if (!f.resultados.length) return `<p>No hay libros con «${e(f.titulo.trim())}» en el título.</p>`;
  return `<ul class="resultados">${f.resultados.map(l => `<li><div><strong>${e(l.nombre)}</strong><span>${e(app.nombre_de_autor(l.autor_id))}</span></div>
    ${l.disponible ? `<button class="boton boton-primario boton-chico" type="button" data-lectores="prestar" data-id="${e(l.id)}" aria-label="Prestar ${e(l.nombre)}" ${estado.ocupado ? "disabled" : ""}>Prestar</button>` : '<span class="plazo vencido">Prestado</span>'}</li>`).join("")}</ul>`;
}

function pintar_ficha() {
  const f = estado.ficha;
  const x = f.lector;
  let cuerpo;
  if (f.error === "no-existe") cuerpo = '<section class="vacio" role="alert"><h2>No encontramos a este lector</h2><p>Puede que el enlace esté mal escrito.</p><a class="boton boton-primario" href="#lectores">Ver a los lectores</a></section>';
  else if (f.error) cuerpo = fallo;
  else if (!x) cuerpo = cargando("Buscando la tarjeta del lector…");
  else {
    const lugares = [...x.libros_que_tiene, ...Array(Math.max(0, LUGARES - x.libros_que_tiene.length)).fill(null)];
    const s = x.siguiente_insignia;
    cuerpo = `${html_aviso()}${html_pendiente(x)}${html_formulario()}
    <article class="tarjeta-lector" aria-labelledby="nombre-lector">
      <div class="tarjeta-identidad">${app.html_mellon()}
        <p>Invitado del valle n.º ${e(x.id)}</p><h1 id="nombre-lector">${e(x.nombre)}</h1>
        ${x.lector_frecuente ? '<p class="frecuente">Lector frecuente</p>' : ""}
        <p>${e([x.grado, `${x.edad} años`].filter(Boolean).join(" · "))}<br>${e(x.direccion)}</p>
        <p class="leidos"><strong>${x.libros_leidos}</strong> ${x.libros_leidos === 1 ? "libro leído" : "libros leídos"}</p>
        <button class="boton boton-secundario boton-chico" type="button" data-lectores="editar">Editar datos</button></div>
      <div class="tarjeta-libros"><h2>Tiene ${x.prestamos_activos} de ${LUGARES} libros</h2><ul class="lugares">${lugares.map(html_lugar).join("")}</ul></div>
    </article>
    <section class="caja-lector" aria-labelledby="titulo-prestar"><h2 id="titulo-prestar">Prestarle un libro</h2>
      <form class="campo" id="form-buscar-libro" role="search"><label for="buscar-libro">Busca el libro por su título</label>
        <input class="control" id="buscar-libro" type="search" maxlength="200" autocomplete="off" value="${e(f.titulo)}"></form>
      <div aria-live="polite">${html_resultados()}</div></section>
    <section class="caja-lector" aria-labelledby="titulo-insignias"><h2 id="titulo-insignias">Insignias</h2>
      ${x.insignias.length ? `<ul class="insignias">${x.insignias.map(n => `<li>${medalla(n)}<span>${e(n)}</span></li>`).join("")}</ul>` : ""}
      ${s ? `<p>${s.faltan === 1 ? "Le falta" : "Le faltan"} <strong>${plural(s.faltan, "libro", "libros")}</strong> para «${e(s.nombre)}».</p>` : "<p>Ya tiene todas las insignias por libros leídos.</p>"}
      ${x.sagas.length ? `<h3>Sagas que ha empezado</h3><ul class="sagas">${x.sagas.map(g => `<li><span>${e(g.saga)}</span><progress max="${e(g.total)}" value="${e(g.leidos)}" aria-label="${e(g.saga)}: ${e(g.leidos)} de ${e(g.total)}"></progress><span>${e(g.leidos)} de ${e(g.total)}</span></li>`).join("")}</ul>` : ""}</section>
    <section class="caja-lector" aria-labelledby="titulo-historial"><h2 id="titulo-historial">Libros que ya devolvió</h2>
      ${x.historial.length ? `<ul class="historial">${x.historial.map(p => `<li><a href="#libro-${e(p.libro_id)}">${e(p.libro_nombre)}</a><span>${fecha(p.fecha_devolucion)}</span></li>`).join("")}</ul>` : "<p>Todavía no devuelve ninguno. Su primera devolución le da la insignia «Primer paso».</p>"}</section>`;
  }
  repintar(`${html_pestanas("lectores")}<nav class="migas" aria-label="Ruta"><a href="#lectores">Lectores y préstamos</a><span class="separador" aria-hidden="true">/</span><span class="actual">${x ? e(x.nombre) : "Lector"}</span></nav>${cuerpo}`);
}

// Repinta la pantalla y le regresa el foco (y el cursor) al campo donde se estaba escribiendo.
function repintar(html) {
  const activo = document.activeElement;
  const campo = activo?.id && app.contenido.contains(activo) && activo.matches("input, select") ? activo : null;
  const cursor = campo?.type === "search" || campo?.type === "text" ? [campo.selectionStart, campo.selectionEnd] : null;
  app.contenido.innerHTML = html;
  app.activar_portadas();
  const nuevo = campo && por_id(campo.id);
  if (nuevo) { nuevo.focus({ preventScroll: true }); if (cursor) nuevo.setSelectionRange(...cursor); }
}
const en_ficha = () => /^#lector-\d+$/.test(location.hash);
const pintar = () => en_ficha() ? pintar_ficha() : pintar_lista();
const recargar = opciones => en_ficha() ? cargar_ficha(estado.ficha.id, opciones) : cargar_lista();
function decir(aviso) {
  estado.aviso = aviso;
  pintar();
  app.contenido.querySelector(".alerta")?.scrollIntoView({ block: "center" });
}

// ---------- acciones ----------

// Manda una petición que cambia algo. Devuelve la respuesta, o null si no hay que seguir (sin red o sesión vencida).
async function mandar(metodo, ruta, json) {
  if (estado.ocupado) return null;
  const antes = estado;
  estado.ocupado = true;
  pintar();
  let r = null;
  try { r = await app.pedir(metodo, ruta, { json, con_token: true }); } catch { /* sin conexión */ }
  if (estado !== antes) return null;  // se cerró la sesión mientras tanto
  estado.ocupado = false;
  if (r?.codigo === 401) return null;  // app.js ya llevó a iniciar sesión
  if (!r) { decir({ texto: SIN_CONEXION, error: true }); return null; }
  return r;
}
const detalle_de = r => typeof r.datos?.detail === "string" ? r.datos.detail : "No se pudo completar. Inténtalo otra vez.";

async function prestar(libro_id) {
  const lector = estado.ficha.lector;
  if (!lector) return;
  const r = await mandar("POST", "/prestamos", { lector_id: lector.id, libro_id });
  if (!r) return;
  if (r.codigo === 201) {
    estado.pendiente = null;
    estado.ficha.titulo = ""; estado.ficha.resultados = null;
    decir({ texto: `${r.datos.lector_nombre} se lleva «${r.datos.libro_nombre}». Lo entrega el ${fecha(r.datos.fecha_entrega)}.` });
  } else {
    // En el máximo de libros, el aviso dice cuáles tiene para saber cuál pedirle.
    const lleno = r.codigo === 409 && lector.libros_que_tiene.length >= LUGARES;
    const prestado = r.codigo === 409 && !lleno;
    if (lleno) estado.pendiente = null;
    decir({ texto: prestado ? "Ese libro ya está prestado." : detalle_de(r), error: true, libros: lleno ? lector.libros_que_tiene.map(p => p.libro_nombre) : [] });
    if (prestado) buscar_libros();
  }
  recargar({ en_silencio: true });
}

async function devolver(prestamo_id) {
  const antes = estado.ficha.lector;
  const desde_ficha = en_ficha();
  const r = await mandar("POST", `/prestamos/${prestamo_id}/devolucion`);
  if (!r) return;
  if (r.codigo !== 200) { decir({ texto: r.codigo === 409 ? "Ese préstamo ya se había devuelto." : detalle_de(r), error: true }); recargar({ en_silencio: true }); return; }
  const p = r.datos;
  decir({ texto: `${p.lector_nombre} devolvió «${p.libro_nombre}».`, siguiente: desde_ficha ? p.siguiente_de_la_saga : null });
  // ¿Ganó una insignia? Se compara con las que tenía.
  const previas = desde_ficha ? antes.insignias : null;
  await recargar({ en_silencio: true });
  if (previas && estado.ficha.lector?.id === p.lector_id) {
    const nuevas = estado.ficha.lector.insignias.filter(n => !previas.includes(n));
    if (nuevas.length) app.avisar(nuevas.join(" y "), nuevas.length === 1 ? `¡Nueva insignia para ${p.lector_nombre}!` : `¡Nuevas insignias para ${p.lector_nombre}!`);
  }
}

let temporizador = null;
let ultima_busqueda = 0;
async function buscar_libros() {
  clearTimeout(temporizador);
  const f = estado.ficha;
  const titulo = f.titulo.trim();
  const numero = ++ultima_busqueda;
  if (!titulo) { f.resultados = null; f.buscando = false; pintar(); return; }
  f.buscando = true; pintar();
  let r = null;
  try { r = await app.pedir("GET", `/libros?${new URLSearchParams({ titulo, limit: 8 })}`); } catch { /* sin conexión */ }
  if (numero !== ultima_busqueda || f !== estado.ficha) return;
  f.buscando = false;
  f.resultados = r?.codigo === 200 ? r.datos : null;
  if (!en_ficha()) return;
  if (f.resultados) pintar_ficha(); else decir({ texto: SIN_CONEXION, error: true });
}
function buscar_lectores() {
  clearTimeout(temporizador);
  estado.lista.pagina = 1;
  cargar_lista();
}

function abrir_formulario(lector) {
  estado.formulario = { id: lector?.id ?? null, nombre: lector?.nombre ?? "", edad: lector?.edad ?? "", direccion: lector?.direccion ?? "", grado: lector?.grado ?? "", errores: {}, aviso: "" };
  estado.aviso = null;
  pintar();
  por_id("l-nombre").focus();
}

function validar(f) {
  const errores = {};
  const edad = Number(f.edad);
  if (!f.nombre.trim()) errores.nombre = "Escribe el nombre del lector.";
  if (!Number.isInteger(edad) || edad < 1 || edad > 120) errores.edad = "Escribe una edad entre 1 y 120.";
  if (!f.direccion.trim()) errores.direccion = "Escribe su dirección: ayuda a distinguir a quienes se llaman igual.";
  return errores;
}

async function guardar_lector() {
  const f = estado.formulario;
  f.errores = validar(f); f.aviso = "";
  if (Object.keys(f.errores).length) { pintar(); app.contenido.querySelector('#form-lector [aria-invalid="true"]')?.focus(); return; }
  const datos = { nombre: f.nombre.trim(), edad: Number(f.edad), direccion: f.direccion.trim(), grado: f.grado || null };
  const r = f.id ? await mandar("PUT", `/lectores/${f.id}`, datos) : await mandar("POST", "/lectores", datos);
  if (!r) return;
  if (r.codigo === 200 || r.codigo === 201) {
    estado.formulario = null;
    estado.aviso = { texto: f.id ? "Se guardaron los cambios." : `${r.datos.nombre} ya tiene su tarjeta.`, para: r.datos.id };
    if (f.id) cargar_ficha(f.id, { en_silencio: true });
    else location.hash = `#lector-${r.datos.id}`;
    return;
  }
  for (const error of Array.isArray(r.datos?.detail) ? r.datos.detail : []) f.errores[error.loc?.at(-1)] = "Revisa este dato.";
  f.aviso = r.codigo === 422 ? "No se pudo guardar. Revisa los campos marcados." : detalle_de(r);
  pintar();
}

// ---------- conexión con app.js ----------

function conectar(funciones) {
  app = funciones;
  app.contenido.addEventListener("click", evento => {
    const boton = evento.target.closest("[data-lectores]");
    if (!boton) return;
    const accion = boton.dataset.lectores;
    const id = Number(boton.dataset.id);
    if (accion === "prestar") prestar(id);
    if (accion === "devolver") devolver(id);
    if (accion === "nuevo") abrir_formulario(null);
    if (accion === "editar") abrir_formulario(estado.ficha.lector);
    if (accion === "cerrar-formulario") { estado.formulario = null; pintar(); }
    if (accion === "cerrar-aviso") { estado.aviso = null; pintar(); }
    if (accion === "cancelar-pendiente") { estado.pendiente = null; pintar(); }
    if (accion === "recargar") recargar();
    if (accion === "anterior" || accion === "siguiente") { estado.lista.pagina += accion === "siguiente" ? 1 : -1; cargar_lista(); }
  });
  app.contenido.addEventListener("input", evento => {
    const { id, value } = evento.target;
    if (id === "buscar-lector") { estado.lista.nombre = value; clearTimeout(temporizador); temporizador = setTimeout(buscar_lectores, ESPERA_DE_BUSQUEDA); }
    if (id === "buscar-libro") { estado.ficha.titulo = value; clearTimeout(temporizador); temporizador = setTimeout(buscar_libros, ESPERA_DE_BUSQUEDA); }
    if (estado.formulario && /^l-(nombre|edad|direccion|grado)$/.test(id)) {
      const campo = id.slice(2);
      estado.formulario[campo] = value;
      // Al corregir un campo se quita su aviso, sin repintar el formulario.
      if (estado.formulario.errores[campo]) {
        delete estado.formulario.errores[campo];
        evento.target.setAttribute("aria-invalid", "false");
        por_id(`el-${campo}`)?.remove();
      }
    }
  });
  app.contenido.addEventListener("submit", evento => {
    const acciones = { "form-lector": guardar_lector, "form-buscar-lector": buscar_lectores, "form-buscar-libro": buscar_libros };
    const accion = acciones[evento.target.id];
    if (accion) { evento.preventDefault(); accion(); }
  });
}

// app.js llama a mostrar() al entrar a #lectores (sin id) o a #lector-<id>, y a salir() en las demás pantallas.
function mostrar(id) {
  if (!id || estado.aviso?.para !== id) estado.aviso = null;  // solo el aviso de un alta pasa a la tarjeta nueva
  if (id) cargar_ficha(id); else { estado.formulario = null; cargar_lista(); }
}
function salir() { ultima_carga++; clearTimeout(temporizador); estado.aviso = null; estado.formulario = null; }
// Al cerrar sesión no queda en memoria ningún dato de los lectores.
function olvidar() { ultima_carga++; ultima_busqueda++; clearTimeout(temporizador); estado = estado_inicial(); }
function elegir_lector_para(libro) { estado.pendiente = { id: libro.id, nombre: libro.nombre }; location.hash = "#lectores"; }

return { conectar, mostrar, salir, olvidar, elegir_lector_para, html_pestanas };
})();

// Biblioteca Inadaptados: el front. JavaScript sin build; habla con la API del mismo servidor.
// Rutas por hash: #catalogo, #libro-<id>, #iniciar-sesion, #panel, y #lectores y #lector-<id> (lectores.js).
// El contrato de la API está en docs/contrato-api.md.
"use strict";
{
const LIBROS_POR_PAGINA = 10;
const CLAVE_TOKEN = "biblioteca_token";
const MENSAJE_400_AUTOR = "Ese autor ya no existe: alguien lo dio de baja mientras editabas. Actualizamos la lista; elige otro.";
const MENSAJE_400_EDITORIAL = "Esa editorial ya no existe: alguien la dio de baja mientras editabas. Actualizamos la lista; elige otra.";
const FORMULARIO_VACIO = { id: null, nombre: "", autor_id: "", editorial_id: "" };

const chat_vacio = () => ({ abierto: false, conversacion_id: null, mensajes: [], borrador: "", pensando: false, error: "" });

const estado = {
  autores: [],
  editoriales: [],
  // total: cuántos libros hay con los filtros actuales (lo dice la API); null = todavía no se sabe.
  // titulo: la búsqueda que ya se pidió a la API; busqueda: lo que está escrito en el campo (puede ir adelante).
  catalogo: { filtro: "", titulo: "", busqueda: "", pagina: 1, libros: [], total: null, cargando: true, error: false },
  detalle: { libro: null, cargando: true, no_existe: false, error: false },
  sesion: { aviso_vencida: false, error: "" },
  panel: { libros: [], cargando: true, error: false, formulario: { ...FORMULARIO_VACIO }, errores: {}, aviso_formulario: "", aviso: "", alerta: null, confirmar: null, guardando: false },
  // resultados: null = todavía no se ha pedido nada; [] = la API no encontró libros.
  recomendador: { gusto: "", pensando: false, resultados: null, error: "" },
  chat: chat_vacio(),
};

const contenido = document.getElementById("contenido");
const capa_modal = document.getElementById("capa-modal");

// ---------- utilidades ----------

const escapar = valor => String(valor ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nombre_de = (lista, id) => (lista.find(x => x.id === Number(id)) || {}).nombre || "—";

// Portadas: el marcador de posición se pinta siempre y la imagen va encima. La pide la API a Open Library
// (GET /portadas/<isbn>); con loading="lazy" solo se piden las que se ven, y nada espera a que lleguen.
const html_portada = (libro, clase) => libro.isbn
  ? `<img class="${clase}" src="/portadas/${encodeURIComponent(libro.isbn)}" alt="" loading="lazy" decoding="async" data-portada>`
  : "";

// Si una portada no existe o falla la red, se quita la imagen y queda el marcador.
function activar_portadas() {
  contenido.querySelectorAll("img[data-portada]").forEach(img => {
    if (img.complete && img.naturalWidth === 0) { img.remove(); return; }
    img.addEventListener("error", () => img.remove(), { once: true });
    img.addEventListener("load", () => img.classList.add("cargada"), { once: true });
    if (img.complete && img.naturalWidth > 0) img.classList.add("cargada");
  });
}

const icono_error = '<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--rojo)" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 8v5"/><path d="M12 16h.01"/></svg>';
const icono_libro_abierto = '<svg aria-hidden="true" width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="var(--cian)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5V5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19.5A2 2 0 0 1 6 18h13"/></svg>';
const icono_lupa = '<svg aria-hidden="true" width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="var(--cian)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>';
const icono_sin_conexion = '<svg aria-hidden="true" width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="var(--cian)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M2 8.8a15 15 0 0 1 20 0"/><path d="M5 12.5a10 10 0 0 1 14 0"/><path d="M8.5 16a5 5 0 0 1 7 0"/><path d="M12 20h.01"/><path d="M3 3l18 18"/></svg>';

function obtener_token() {
  try { return sessionStorage.getItem(CLAVE_TOKEN); } catch { return null; }
}
function guardar_token(token) {
  try { token ? sessionStorage.setItem(CLAVE_TOKEN, token) : sessionStorage.removeItem(CLAVE_TOKEN); } catch { /* sin almacenamiento: la sesión dura lo que la página */ }
  token_en_memoria = token;
  estado.chat = chat_vacio();  // cada sesión empieza con el chat limpio
  Lectores.olvidar();          // y sin datos de los lectores en memoria
  pintar_chat();
  revisar_vencimiento();
}
let token_en_memoria = obtener_token();
const hay_sesion = () => !!token_en_memoria;

// El token dice cuándo vence (el campo exp, en segundos). Con eso la página avisa que la sesión venció al cargar,
// al volver a la pestaña o en el momento en que vence, sin esperar a que la API responda 401 a la primera acción.
// La firma no se revisa aquí: eso lo hace la API.
function vencimiento_del_token(token) {
  try {
    const exp = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/"))).exp;
    return typeof exp === "number" ? exp * 1000 : null;
  } catch { return null; }  // un token que no se puede leer lo rechazará la API
}
let temporizador_de_vencimiento = null;
function revisar_vencimiento() {
  clearTimeout(temporizador_de_vencimiento);
  if (!hay_sesion()) return;
  const vence = vencimiento_del_token(token_en_memoria);
  if (vence === null) return;
  const faltan = vence - Date.now();
  if (faltan <= 0) { sesion_vencida(); return; }
  // Un segundo de margen, y como mucho lo que acepta setTimeout (unos 24 días).
  temporizador_de_vencimiento = setTimeout(revisar_vencimiento, Math.min(faltan + 1000, 2 ** 31 - 1));
}

// Una petición a la API. Devuelve { codigo, datos, encabezados }; lanza ErrorDeRed si no hubo respuesta.
class ErrorDeRed extends Error {}
async function pedir(metodo, ruta, { json, formulario, con_token } = {}) {
  const encabezados = {};
  let cuerpo;
  if (json !== undefined) { encabezados["Content-Type"] = "application/json"; cuerpo = JSON.stringify(json); }
  if (formulario !== undefined) { cuerpo = new URLSearchParams(formulario); }
  if (con_token && token_en_memoria) encabezados["Authorization"] = `Bearer ${token_en_memoria}`;
  let respuesta;
  try {
    respuesta = await fetch(ruta, { method: metodo, headers: encabezados, body: cuerpo });
  } catch {
    throw new ErrorDeRed("Sin conexión con la API");
  }
  const texto = await respuesta.text();
  let datos = null;
  try { datos = texto ? JSON.parse(texto) : null; } catch { datos = texto; }
  if (respuesta.status === 401 && con_token) sesion_vencida();
  return { codigo: respuesta.status, datos, encabezados: respuesta.headers };
}

async function cargar_autores_y_editoriales() {
  const [autores, editoriales] = await Promise.all([pedir("GET", "/autores"), pedir("GET", "/editoriales")]);
  // La API los da por id; en las listas se buscan por nombre, así que aquí se ordenan alfabéticamente.
  const por_nombre = (a, b) => a.nombre.localeCompare(b.nombre, "es");
  if (autores.codigo === 200) estado.autores = autores.datos.sort(por_nombre);
  if (editoriales.codigo === 200) estado.editoriales = editoriales.datos.sort(por_nombre);
}

Lectores.conectar({
  pedir, escapar, html_portada, activar_portadas, contenido,
  nombre_de_autor: id => nombre_de(estado.autores, id),
  asegurar_autores: async () => { if (!estado.autores.length) await cargar_autores_y_editoriales(); },
  avisar: Rivendell.avisar, html_mellon: () => Rivendell.html_mellon("mellon"),
});
Rivendell.conectar({ pedir, escapar, html_portada, activar_portadas, nombre_de_autor: id => nombre_de(estado.autores, id) });

// ---------- navegación ----------

function pantalla_actual() {
  const hash = location.hash;
  const libro = /^#libro-(\d+)$/.exec(hash);
  if (libro) return { nombre: "detalle", libro_id: Number(libro[1]) };
  if (hash === "#iniciar-sesion") return { nombre: "login" };
  if (hash === "#panel") return hay_sesion() ? { nombre: "panel" } : { nombre: "login" };
  const lector = /^#lector-(\d+)$/.exec(hash);
  if (hash === "#lectores" || lector) return hay_sesion() ? { nombre: "lectores", lector_id: lector && Number(lector[1]) } : { nombre: "login" };
  return { nombre: "catalogo" };
}

function ir_a(hash) {
  if (location.hash === hash) navegar(); else location.hash = hash;
}

function pintar_cabecera(pantalla) {
  const en_catalogo = pantalla === "catalogo" || pantalla === "detalle";
  document.getElementById("nav-catalogo").toggleAttribute("aria-current", en_catalogo);
  if (en_catalogo) document.getElementById("nav-catalogo").setAttribute("aria-current", "page");
  const nav_panel = document.getElementById("nav-panel");
  nav_panel.hidden = !hay_sesion();
  const en_concilio = pantalla === "panel" || pantalla === "lectores";
  nav_panel.toggleAttribute("aria-current", en_concilio);
  if (en_concilio) nav_panel.setAttribute("aria-current", "page");
  document.getElementById("cerrar-sesion").hidden = !hay_sesion();
  document.getElementById("nav-iniciar-sesion").hidden = hay_sesion();
}

let pantalla_pintada = "";
function navegar() {
  const pantalla = pantalla_actual();
  if (pantalla.nombre === "login" && location.hash !== "#iniciar-sesion") {
    history.replaceState(null, "", "#iniciar-sesion");
  }
  pintar_cabecera(pantalla.nombre);
  Rivendell.mostrar_valle(pantalla.nombre === "catalogo");
  contenido.className = "contenido" + ({ login: " angosto", detalle: " detalle", panel: " panel", lectores: " panel" }[pantalla.nombre] || "");
  if (pantalla.nombre === "catalogo") cargar_catalogo();
  if (pantalla.nombre === "detalle") cargar_detalle(pantalla.libro_id);
  if (pantalla.nombre === "login") pintar_login();
  if (pantalla.nombre === "panel") cargar_panel();
  if (pantalla.nombre === "lectores") Lectores.mostrar(pantalla.lector_id); else Lectores.salir();
  if (pantalla_pintada && pantalla_pintada !== location.hash) { window.scrollTo(0, 0); contenido.focus({ preventScroll: true }); }
  pantalla_pintada = location.hash;
}

// ---------- catálogo ----------

// Cada carga del catálogo lleva un número. Si cambias rápido de autor o de página, las respuestas pueden
// llegar en desorden: solo cuenta la de la última petición, y las atrasadas (datos o errores) se ignoran.
let ultima_peticion_catalogo = 0;

async function cargar_catalogo() {
  const c = estado.catalogo;
  const numero = ++ultima_peticion_catalogo;
  const es_la_vigente = () => numero === ultima_peticion_catalogo;
  c.cargando = true; c.error = false;
  pintar_catalogo();
  let libros = [], total = null, error = false;
  try {
    if (!estado.autores.length) await cargar_autores_y_editoriales();
    const parametros = new URLSearchParams({ skip: (c.pagina - 1) * LIBROS_POR_PAGINA, limit: LIBROS_POR_PAGINA });
    if (c.filtro) parametros.set("autor_id", c.filtro);
    if (c.titulo) parametros.set("titulo", c.titulo);
    const r = await pedir("GET", `/libros?${parametros}`);
    if (r.codigo !== 200) throw new Error("respuesta inesperada");
    libros = r.datos;
    const encabezado = Number.parseInt(r.encabezados.get("X-Total-Libros") ?? "", 10);
    total = Number.isNaN(encabezado) ? null : encabezado;
  } catch {
    error = true;
  }
  if (!es_la_vigente()) return;  // llegó tarde: ya hay una petición más nueva
  c.libros = libros; c.total = total; c.error = error;
  c.cargando = false;
  if (pantalla_actual().nombre === "catalogo") pintar_catalogo();
}

// Cuántas páginas tiene el catálogo con el filtro actual; null si la API no mandó el total.
function paginas_del_catalogo() {
  const c = estado.catalogo;
  return c.total === null ? null : Math.max(1, Math.ceil(c.total / LIBROS_POR_PAGINA));
}

// Con el total se sabe cuál es la última página. Si la API no lo mandó, una página incompleta es la última.
function es_la_ultima_pagina() {
  const c = estado.catalogo;
  const total_paginas = paginas_del_catalogo();
  return total_paginas !== null ? c.pagina >= total_paginas : c.libros.length < LIBROS_POR_PAGINA;
}

function pintar_catalogo() {
  const c = estado.catalogo;
  const vacio = !c.cargando && !c.error && c.libros.length === 0;
  const sin_coincidencias = vacio && c.pagina === 1 && !!c.titulo;
  const catalogo_vacio = vacio && c.pagina === 1 && !c.filtro && !c.titulo;
  const autor_sin_libros = vacio && c.pagina === 1 && !!c.filtro && !c.titulo;
  const sin_resultados_pagina = vacio && c.pagina > 1;
  const total_paginas = paginas_del_catalogo();
  const anterior_desactivado = c.cargando || c.pagina <= 1;
  const es_la_ultima = es_la_ultima_pagina();
  // En la última página, "Siguiente" se cambia por "Volver al inicio". Con una sola página no hay a dónde volver,
  // así que se queda "Siguiente", desactivado.
  const mostrar_volver = es_la_ultima && c.pagina > 1;
  const siguiente_desactivado = c.cargando || c.error || es_la_ultima;
  const de_paginas = total_paginas !== null ? ` de ${total_paginas}` : "";
  const texto_pagina = c.total !== null
    ? `Página ${c.pagina}${de_paginas} · ${c.total} ${c.total === 1 ? "libro" : "libros"}`
    : `Página ${c.pagina} · ${LIBROS_POR_PAGINA} por página`;

  let cuerpo = "";
  if (c.cargando) {
    cuerpo = `<div class="cargando" role="status" aria-live="polite">
      <p class="cargando-texto"><svg class="giro" aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--cian)" stroke-width="3" stroke-linecap="round"><path d="M12 3a9 9 0 1 0 9 9"/></svg>Cargando libros…</p>
      ${'<div class="esqueleto" aria-hidden="true"><span></span><span></span><span></span></div>'.repeat(6)}
    </div>`;
  } else if (c.error) {
    cuerpo = `<section class="vacio" role="alert">${icono_sin_conexion}
      <h2>No pudimos cargar el catálogo</h2>
      <p>La biblioteca no responde en este momento. Revisa tu conexión e inténtalo otra vez.</p>
      <button class="boton boton-primario" type="button" data-accion="reintentar">Reintentar</button></section>`;
  } else if (catalogo_vacio) {
    cuerpo = `<section class="vacio">${icono_libro_abierto}
      <h2>Todavía no hay libros en el catálogo</h2>
      <p>Cuando la bibliotecaria dé de alta los primeros libros, aparecerán aquí.</p></section>`;
  } else if (sin_coincidencias) {
    const de_autor = c.filtro ? ` de ${nombre_de(estado.autores, c.filtro)}` : "";
    cuerpo = `<section class="vacio">${icono_lupa}
      <h2>No encontramos libros${escapar(de_autor)} con «${escapar(c.titulo)}» en el título</h2>
      <p>Revisa cómo lo escribiste o busca solo una parte del título. No importan las mayúsculas ni los acentos.</p>
      <button class="boton boton-primario" type="button" data-accion="quitar-busqueda">Borrar la búsqueda</button></section>`;
  } else if (autor_sin_libros) {
    cuerpo = `<section class="vacio">${icono_lupa}
      <h2>${escapar(nombre_de(estado.autores, c.filtro))} no tiene libros en el catálogo</h2>
      <p>Prueba con otro autor o quita el filtro para ver todos los libros.</p>
      <button class="boton boton-primario" type="button" data-accion="quitar-filtro">Ver todos los autores</button></section>`;
  } else if (sin_resultados_pagina) {
    cuerpo = `<section class="vacio">
      <p class="texto-pagina">Página ${c.pagina} · 0 libros</p>
      <h2>No hay más libros en esta página</h2>
      <p>Llegaste al final del catálogo. Regresa a la página anterior para seguir viendo libros.</p>
      <button class="boton boton-primario" type="button" data-accion="anterior">Ir a la página anterior</button></section>`;
  } else {
    cuerpo = `<ul class="lista-libros" aria-label="Libros">${c.libros.map(l => `<li>
      <a class="ficha" data-categoria="${escapar(l.categoria || "")}" href="#libro-${escapar(l.id)}" aria-label="Ver detalle de ${escapar(l.nombre)}${l.disponible === false ? ", prestado" : ""}">
        <span class="miniatura" aria-hidden="true"><span class="miniatura-inicial">${escapar(l.nombre.charAt(0))}</span>${html_portada(l, "miniatura-imagen")}</span>
        ${l.disponible === false ? '<span class="ficha-prestado">Prestado</span>' : ""}<span class="ficha-nombre">${escapar(l.nombre)}</span>
        <span class="ficha-dato autor"><span class="ficha-etiqueta">AUTOR</span><span class="ficha-valor">${escapar(nombre_de(estado.autores, l.autor_id))}</span></span>
        <span class="ficha-dato editorial"><span class="ficha-etiqueta">EDITORIAL</span><span class="ficha-valor">${escapar(nombre_de(estado.editoriales, l.editorial_id))}</span></span>
        ${l.categoria ? `<span class="ficha-dato categoria"><span class="ficha-etiqueta">CATEGORÍA</span><span class="ficha-valor">${escapar(l.categoria)}${l.nivel_lectura ? ` · ${escapar(l.nivel_lectura)}` : ""}</span></span>` : ""}
        <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="var(--tinta)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg>
      </a></li>`).join("")}</ul>`;
  }

  const paginacion = (catalogo_vacio || autor_sin_libros || sin_coincidencias || c.error) ? "" : `<nav class="paginacion" aria-label="Paginación">
    <button class="boton boton-secundario" type="button" data-accion="anterior" ${anterior_desactivado ? "disabled" : ""}>
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M15 6l-6 6 6 6"/></svg>Anterior</button>
    <span class="paginacion-actual" aria-live="polite">Página ${c.pagina}${de_paginas}</span>
    ${mostrar_volver
      ? `<button class="boton boton-primario" type="button" data-accion="volver-al-inicio" ${c.cargando ? "disabled" : ""}>
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M6 11l6-6 6 6"/></svg>Volver al inicio</button>`
      : `<button class="boton boton-primario" type="button" data-accion="siguiente" ${siguiente_desactivado ? "disabled" : ""}>Siguiente
      <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M9 6l6 6-6 6"/></svg></button>`}
  </nav>`;

  // Repintar cambia el campo de búsqueda por uno nuevo: si se estaba escribiendo ahí, se le regresa el foco y el cursor.
  const busqueda_anterior = document.getElementById("filtro-titulo");
  const cursor = busqueda_anterior && document.activeElement === busqueda_anterior
    ? [busqueda_anterior.selectionStart, busqueda_anterior.selectionEnd] : null;

  contenido.innerHTML = `
    <div class="encabezado"><h1 class="titulo">Catálogo</h1><p class="bajada">Consulta los libros de la biblioteca. No necesitas cuenta.</p></div>
    <div class="barra-filtro">
      <form class="campo" id="form-busqueda" role="search" novalidate><label for="filtro-titulo">Buscar por título</label>
        <input class="control" id="filtro-titulo" type="search" maxlength="200" autocomplete="off" placeholder="Pedro Páramo" value="${escapar(c.busqueda)}"></form>
      <div class="campo"><label for="filtro-autor">Filtrar por autor</label>
        <select class="control" id="filtro-autor" ${c.cargando && !estado.autores.length ? "disabled" : ""}>
          <option value="">Todos los autores</option>
          ${estado.autores.map(a => `<option value="${escapar(a.id)}" ${String(a.id) === c.filtro ? "selected" : ""}>${escapar(a.nombre)}</option>`).join("")}
        </select></div>
      <p class="texto-pagina">${texto_pagina}</p>
    </div>
    ${cuerpo}
    ${paginacion}
    ${c.cargando || c.error || !c.libros.length ? "" : '<section class="estante-alto" id="estante-alto" aria-label="Estante alto"></section>'}`;
  Rivendell.pintar_estante();
  if (cursor) {
    const busqueda = document.getElementById("filtro-titulo");
    busqueda.focus({ preventScroll: true });
    busqueda.setSelectionRange(...cursor);
  }
  activar_portadas();
}

// La búsqueda se pide sola al dejar de escribir un momento, o en seguida con Enter.
const ESPERA_DE_BUSQUEDA = 350;
let temporizador_de_busqueda = null;
function aplicar_busqueda() {
  clearTimeout(temporizador_de_busqueda);
  const c = estado.catalogo;
  if (Rivendell.secreto_de_busqueda(c.busqueda)) {
    c.busqueda = "";
    const campo = document.getElementById("filtro-titulo");
    if (campo) campo.value = "";
  }
  const titulo = c.busqueda.trim();
  if (titulo === c.titulo) return;
  c.titulo = titulo; c.pagina = 1;
  c.total = null;  // el total de antes era de otra búsqueda
  cargar_catalogo();
}

// ---------- detalle ----------

async function cargar_detalle(libro_id) {
  const d = estado.detalle;
  d.cargando = true; d.no_existe = false; d.error = false; d.libro_id = libro_id;
  pintar_detalle();
  try {
    if (!estado.autores.length) await cargar_autores_y_editoriales();
    const r = await pedir("GET", `/libros/${libro_id}`);
    if (r.codigo === 404) d.no_existe = true;
    else if (r.codigo === 200) d.libro = r.datos;
    else throw new Error("respuesta inesperada");
  } catch { d.error = true; }
  d.cargando = false;
  const p = pantalla_actual();
  if (p.nombre === "detalle" && p.libro_id === libro_id) pintar_detalle();
}

function pintar_detalle() {
  const d = estado.detalle;
  const libro = d.libro;
  const miga = d.cargando ? "Cargando…" : (d.no_existe || d.error ? "Libro no encontrado" : libro.nombre);
  let cuerpo;
  if (d.cargando) {
    cuerpo = `<div class="cargando" role="status"><p class="cargando-texto"><svg class="giro" aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--cian)" stroke-width="3" stroke-linecap="round"><path d="M12 3a9 9 0 1 0 9 9"/></svg>Cargando el libro…</p></div>`;
  } else if (d.error) {
    cuerpo = `<section class="vacio" role="alert">${icono_sin_conexion}<h2>No pudimos cargar este libro</h2>
      <p>La biblioteca no responde en este momento. Inténtalo otra vez en un momento.</p>
      <button class="boton boton-primario" type="button" data-accion="reintentar">Reintentar</button></section>`;
  } else if (d.no_existe) {
    cuerpo = `<section class="estado-404" role="alert">
      <p class="codigo">404</p><span class="raya-amarilla" aria-hidden="true"></span>
      <h1>No encontramos este libro</h1>
      <p>No hay ningún libro con el ID <span class="mono">${escapar(d.libro_id)}</span>. Puede que lo hayan dado de baja o que el enlace esté mal escrito.</p>
      <a class="boton boton-primario" href="#catalogo">Volver al catálogo</a></section>`;
  } else {
    const autor = nombre_de(estado.autores, libro.autor_id);
    const lectura = Lecturas.buscar(libro.nombre, autor);
    cuerpo = `<article class="libro">
      <div class="portada" aria-hidden="true"><span class="portada-raya"></span><span class="portada-nombre">${escapar(libro.nombre)}</span><span class="portada-autor">${escapar(autor)}</span>${html_portada(libro, "portada-imagen")}</div>
      <div class="libro-datos">
        <p class="libro-id">ID ${escapar(libro.id)}</p>
        <h1 class="libro-titulo">${escapar(libro.nombre)}</h1>
        <dl class="ficha-tecnica">
          <div><dt>Autor</dt><dd>${escapar(autor)}</dd></div>
          <div><dt>Editorial</dt><dd>${escapar(nombre_de(estado.editoriales, libro.editorial_id))}</dd></div>
          ${libro.categoria ? `<div><dt>Categoría</dt><dd>${escapar(libro.categoria)}</dd></div>` : ""}
          ${libro.nivel_lectura ? `<div><dt>Nivel</dt><dd>${escapar(libro.nivel_lectura)}</dd></div>` : ""}
          ${libro.saga ? `<div><dt>Saga</dt><dd>${escapar(libro.saga)}, libro ${escapar(libro.numero_en_saga)}</dd></div>` : ""}
          <div><dt>Estado</dt><dd><span class="plazo ${libro.disponible ? "a-tiempo" : "vencido"}">${libro.disponible ? "Disponible" : "Prestado"}</span></dd></div>
          ${libro.isbn ? `<div><dt>ISBN</dt><dd class="mono">${escapar(libro.isbn)}</dd></div>` : ""}
        </dl>
        <div class="acciones">
          <a class="boton boton-secundario" href="#catalogo">Volver al catálogo</a>
          ${lectura ? `<a class="boton boton-leer" href="${escapar(lectura.url)}" target="_blank" rel="noopener noreferrer" aria-describedby="nota-lectura">Leer gratis<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"/></svg></a>` : ""}
          ${hay_sesion() ? `${libro.disponible ? '<button class="boton boton-primario" type="button" data-accion="prestar-desde-detalle">Prestar este libro</button>' : ""}
          <button class="boton boton-secundario" type="button" data-accion="editar-desde-detalle">Editar en el panel</button>` : ""}
        </div>
        ${lectura ? `<p class="nota-lectura" id="nota-lectura">Obra clásica de libre lectura. Se abre en ${escapar(lectura.sitio)}, en otra pestaña${lectura.nota ? `. ${escapar(lectura.nota)}` : "."}</p>` : ""}
      </div></article>`;
  }
  contenido.innerHTML = `<nav class="migas" aria-label="Ruta"><a href="#catalogo">Catálogo</a><span class="separador" aria-hidden="true">/</span><span class="actual">${escapar(miga)}</span></nav>${cuerpo}`;
  activar_portadas();
}

// ---------- iniciar sesión ----------

function pintar_login() {
  const s = estado.sesion;
  contenido.innerHTML = `
    ${s.aviso_vencida ? `<div class="aviso-sesion" role="alert">
      <svg aria-hidden="true" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--tinta)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
      <div><p class="aviso-titulo">Tu sesión venció</p><p class="aviso-texto">Por seguridad la cerramos. Vuelve a iniciar sesión para seguir administrando los libros; los cambios que no guardaste se perdieron.</p></div>
    </div>` : ""}
    <section class="tarjeta">
      <div class="encabezado" style="gap:6px"><h1>Iniciar sesión</h1><p class="bajada" style="font-size:16px">Solo para el personal de la biblioteca.</p></div>
      ${s.error ? `<div class="error-formulario" role="alert">${escapar(s.error)}</div>` : ""}
      <form class="formulario" id="form-login" novalidate>
        <div class="campo"><label for="correo">Correo</label>
          <input class="control" id="correo" name="username" type="email" autocomplete="username" placeholder="correo@ejemplo.com" required></div>
        <div class="campo"><label for="contrasena">Contraseña</label>
          <input class="control" id="contrasena" name="password" type="password" autocomplete="current-password" required></div>
        <button class="boton boton-primario boton-entrar" type="submit" id="entrar">Entrar</button>
      </form>
    </section>
    <p class="nota-pie">¿Vienes a consultar libros? No necesitas cuenta: <a class="boton-enlace" href="#catalogo">ve al catálogo</a>.</p>`;
}

async function entrar(evento) {
  evento.preventDefault();
  const correo = document.getElementById("correo").value.trim();
  const contrasena = document.getElementById("contrasena").value;
  const s = estado.sesion;
  if (!correo || !contrasena) { s.error = "Escribe tu correo y tu contraseña."; pintar_login(); return; }
  document.getElementById("entrar").disabled = true;
  try {
    const r = await pedir("POST", "/login", { formulario: { username: correo, password: contrasena } });
    if (r.codigo === 200) {
      guardar_token(r.datos.access_token);
      s.error = ""; s.aviso_vencida = false;
      ir_a("#panel");
      return;
    }
    s.error = r.codigo === 401 ? "Correo o contraseña incorrectos." : "No se pudo iniciar sesión. Inténtalo otra vez.";
  } catch { s.error = "La biblioteca no responde. Revisa tu conexión e inténtalo otra vez."; }
  pintar_login();
  document.getElementById("correo").value = correo;
}

function sesion_vencida() {
  if (!hay_sesion()) return;
  guardar_token(null);
  estado.sesion.aviso_vencida = true;
  estado.sesion.error = "";
  estado.panel.confirmar = null;
  capa_modal.innerHTML = "";
  ir_a("#iniciar-sesion");
}

function cerrar_sesion() {
  guardar_token(null);
  estado.panel.aviso = ""; estado.panel.alerta = null;
  estado.panel.formulario = { ...FORMULARIO_VACIO }; estado.panel.errores = {}; estado.panel.aviso_formulario = "";
  estado.recomendador = { gusto: "", pensando: false, resultados: null, error: "" };
  ir_a("#catalogo");
}

// ---------- panel ----------

async function traer_todos_los_libros() {
  // La API entrega como máximo 100 por petición: se piden tandas hasta que llegue una incompleta.
  const todos = [];
  for (let salto = 0; ; salto += 100) {
    const r = await pedir("GET", `/libros?skip=${salto}&limit=100`);
    if (r.codigo !== 200) throw new Error("respuesta inesperada");
    todos.push(...r.datos);
    if (r.datos.length < 100) return todos;
  }
}

async function cargar_panel() {
  const p = estado.panel;
  p.cargando = !p.libros.length; p.error = false;
  pintar_panel();
  try {
    await cargar_autores_y_editoriales();
    p.libros = await traer_todos_los_libros();
  } catch { p.error = true; }
  p.cargando = false;
  if (pantalla_actual().nombre === "panel") pintar_panel();
}

function texto_alerta(alerta) {
  return `<div class="alerta" role="alert">
    <div class="alerta-cuerpo">
      <svg aria-hidden="true" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="var(--tinta)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5V5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19.5A2 2 0 0 1 6 18h13"/><path d="M12 7v4"/><path d="M12 14h.01"/></svg>
      <div><p class="aviso-titulo">${escapar(alerta.titulo)}</p><p class="aviso-texto">${escapar(alerta.texto)}</p></div>
    </div>
    <button class="boton-cerrar" type="button" data-accion="cerrar-avisos" aria-label="Cerrar aviso">×</button>
  </div>`;
}

function campo_error(id, mensaje) {
  return mensaje ? `<p class="error-campo" id="${id}">${icono_error}<span>${escapar(mensaje)}</span></p>` : "";
}

function pintar_panel() {
  const p = estado.panel;
  const f = p.formulario;
  const e = p.errores;
  const hay_error = !!(e.nombre || e.autor || e.editorial) || !!p.aviso_formulario;
  const clase_formulario = "formulario-libro" + (hay_error ? " con-error" : f.id ? " editando" : "");

  let tabla;
  if (p.cargando) tabla = '<p class="tabla-vacia" role="status">Cargando libros…</p>';
  else if (p.error) tabla = '<p class="tabla-vacia" role="alert">No pudimos cargar los libros. <button class="boton-enlace" type="button" data-accion="reintentar">Reintentar</button></p>';
  else if (!p.libros.length) tabla = '<p class="tabla-vacia">Todavía no hay libros. Da de alta el primero con el formulario.</p>';
  else tabla = `<div class="desplazable"><table>
    <thead><tr><th scope="col">ID</th><th scope="col">NOMBRE</th><th scope="col">AUTOR</th><th scope="col">EDITORIAL</th><th scope="col" class="derecha">ACCIONES</th></tr></thead>
    <tbody>${p.libros.map(l => `<tr class="${f.id === l.id ? "editando" : ""}">
      <td class="id">${escapar(l.id)}</td>
      <td class="nombre">${escapar(l.nombre)}</td>
      <td>${escapar(nombre_de(estado.autores, l.autor_id))}</td>
      <td>${escapar(nombre_de(estado.editoriales, l.editorial_id))}</td>
      <td class="acciones-fila"><div class="botones-fila">
        <button class="boton boton-secundario boton-chico" type="button" data-accion="editar" data-id="${escapar(l.id)}" aria-label="Editar ${escapar(l.nombre)}">Editar</button>
        <button class="boton boton-baja boton-chico" type="button" data-accion="baja" data-id="${escapar(l.id)}" aria-label="Dar de baja ${escapar(l.nombre)}">Dar de baja</button>
      </div></td></tr>`).join("")}</tbody></table></div>`;

  const aviso_formulario = {
    "422": "No se pudo guardar. Revisa el campo marcado.",
    "400-autor": "No se pudo guardar: el autor que elegiste ya no existe.",
    "400-editorial": "No se pudo guardar: la editorial que elegiste ya no existe.",
    "404": "No se pudo guardar: este libro ya no existe. Alguien lo dio de baja mientras lo editabas.",
    "red": "No se pudo guardar: la biblioteca no responde. Inténtalo otra vez.",
  }[p.aviso_formulario];

  contenido.innerHTML = `
    ${Lectores.html_pestanas("libros")}
    <div class="panel-cabeza">
      <div class="encabezado"><p class="sobretitulo">El Concilio, panel de la bibliotecaria</p><h1 class="titulo">Libros</h1></div>
      <button class="boton boton-primario" type="button" data-accion="nuevo">
        <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>Dar de alta un libro</button>
    </div>
    ${p.aviso ? `<div class="alerta exito" role="status">
      <p><svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="var(--verde)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12l5 5 9-10"/></svg>${escapar(p.aviso)}</p>
      <button class="boton-cerrar" type="button" data-accion="cerrar-avisos" aria-label="Cerrar aviso">×</button></div>` : ""}
    ${p.alerta ? texto_alerta(p.alerta) : ""}
    <section class="recomendador" id="recomendador" aria-labelledby="titulo-recomendador">${html_recomendador()}</section>
    <div class="panel-cuerpo">
      <section class="tabla-libros" aria-labelledby="titulo-tabla">
        <div class="tabla-cabeza"><h2 id="titulo-tabla">En el catálogo</h2><span>${p.cargando ? "…" : p.libros.length} ${p.libros.length === 1 ? "libro" : "libros"}</span></div>
        ${tabla}
      </section>
      <aside class="${clase_formulario}" aria-labelledby="titulo-form">
        <div><h2 id="titulo-form">${f.id ? "Editar libro" : "Dar de alta un libro"}</h2>${f.id ? `<p class="libro-id">ID ${escapar(f.id)}</p>` : ""}</div>
        ${aviso_formulario ? `<div class="error-formulario" role="alert">${escapar(aviso_formulario)}</div>` : ""}
        <form class="formulario" id="form-libro" novalidate>
          <div class="campo"><label for="f-nombre">Nombre</label>
            <input class="control control-nombre" id="f-nombre" type="text" maxlength="200" value="${escapar(f.nombre)}" placeholder="Título del libro" aria-invalid="${!!e.nombre}" aria-describedby="e-nombre">
            ${campo_error("e-nombre", e.nombre)}</div>
          <div class="campo"><label for="f-autor">Autor</label>
            <select class="control" id="f-autor" aria-invalid="${!!e.autor}" aria-describedby="e-autor">
              <option value="">Elige un autor</option>
              ${estado.autores.map(a => `<option value="${escapar(a.id)}" ${String(a.id) === String(f.autor_id) ? "selected" : ""}>${escapar(a.nombre)}</option>`).join("")}
            </select>${campo_error("e-autor", e.autor)}</div>
          <div class="campo"><label for="f-editorial">Editorial</label>
            <select class="control" id="f-editorial" aria-invalid="${!!e.editorial}" aria-describedby="e-editorial">
              <option value="">Elige una editorial</option>
              ${estado.editoriales.map(x => `<option value="${escapar(x.id)}" ${String(x.id) === String(f.editorial_id) ? "selected" : ""}>${escapar(x.nombre)}</option>`).join("")}
            </select>${campo_error("e-editorial", e.editorial)}</div>
          <div class="botones-formulario">
            <button class="boton boton-primario" type="submit" ${p.guardando ? "disabled" : ""}>${p.guardando ? "Guardando…" : f.id ? "Guardar cambios" : "Dar de alta"}</button>
            <button class="boton boton-secundario" type="button" data-accion="nuevo">Cancelar</button>
          </div>
        </form>
      </aside>
    </div>`;
}

// Lee el formulario del DOM: así escribir no repinta el panel ni hace perder el foco.
function leer_formulario() {
  const f = estado.panel.formulario;
  f.nombre = document.getElementById("f-nombre").value;
  f.autor_id = document.getElementById("f-autor").value;
  f.editorial_id = document.getElementById("f-editorial").value;
  return f;
}

// Traduce un 422 de la API (mensajes de Pydantic en inglés) a mensajes por campo.
function errores_de_422(detalle) {
  const errores = {};
  for (const error of Array.isArray(detalle) ? detalle : []) {
    const campo = error.loc?.[error.loc.length - 1];
    if (campo === "nombre") {
      errores.nombre = error.type === "string_too_long" ? "El nombre no puede pasar de 200 caracteres."
        : error.type === "value_error" ? "El nombre no puede ser solo espacios."
        : "El nombre es obligatorio.";
    }
    if (campo === "autor_id") errores.autor = "Elige un autor de la lista.";
    if (campo === "editorial_id") errores.editorial = "Elige una editorial de la lista.";
  }
  if (!Object.keys(errores).length) errores.nombre = "Revisa los datos del libro.";
  return errores;
}

function validar(f) {
  const errores = {};
  if (!f.nombre.trim()) errores.nombre = "El nombre es obligatorio.";
  else if (f.nombre.length > 200) errores.nombre = "El nombre no puede pasar de 200 caracteres.";
  if (!f.autor_id) errores.autor = "Elige un autor de la lista.";
  if (!f.editorial_id) errores.editorial = "Elige una editorial de la lista.";
  return errores;
}

async function guardar_libro(evento) {
  evento.preventDefault();
  const p = estado.panel;
  const f = leer_formulario();
  p.aviso = ""; p.alerta = null;
  p.errores = validar(f);
  if (Object.keys(p.errores).length) { p.aviso_formulario = "422"; pintar_panel(); enfocar_primer_error(); return; }
  const datos = { nombre: f.nombre.trim(), autor_id: Number(f.autor_id), editorial_id: Number(f.editorial_id) };
  p.guardando = true; p.aviso_formulario = ""; pintar_panel();
  let r;
  try {
    r = f.id ? await pedir("PUT", `/libros/${f.id}`, { json: datos, con_token: true })
             : await pedir("POST", "/libros", { json: datos, con_token: true });
  } catch {
    p.guardando = false; p.aviso_formulario = "red"; pintar_panel(); return;
  }
  p.guardando = false;
  if (r.codigo === 401) return;  // sesion_vencida() ya llevó a iniciar sesión
  if (r.codigo === 200 || r.codigo === 201) {
    p.formulario = { ...FORMULARIO_VACIO }; p.errores = {};
    p.aviso = `Se guardó «${datos.nombre}».`;
    await cargar_panel();
    return;
  }
  if (r.codigo === 422) { p.errores = errores_de_422(r.datos?.detail); p.aviso_formulario = "422"; }
  else if (r.codigo === 400) {
    // La API revisa primero el autor y luego la editorial (docs/contrato-api.md).
    const es_autor = String(r.datos?.detail || "").startsWith("No existe un autor");
    p.errores = es_autor ? { autor: MENSAJE_400_AUTOR } : { editorial: MENSAJE_400_EDITORIAL };
    if (es_autor) f.autor_id = ""; else f.editorial_id = "";
    p.aviso_formulario = es_autor ? "400-autor" : "400-editorial";
    await cargar_autores_y_editoriales();
  } else if (r.codigo === 404) {
    p.aviso_formulario = "404"; p.formulario = { ...FORMULARIO_VACIO }; p.errores = {};
    await cargar_panel();
    return;
  } else { p.aviso_formulario = "red"; }
  pintar_panel();
  enfocar_primer_error();
}

function enfocar_primer_error() {
  const campo = document.querySelector('#form-libro [aria-invalid="true"]');
  if (campo) campo.focus();
}

function pedir_baja(libro) {
  estado.panel.confirmar = libro;
  estado.panel.aviso = ""; estado.panel.alerta = null;
  pintar_panel();
  capa_modal.innerHTML = `<div class="velo">
    <div class="dialogo" role="alertdialog" aria-modal="true" aria-labelledby="conf-titulo" aria-describedby="conf-texto">
      <span class="dialogo-icono" aria-hidden="true"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="var(--rojo)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16"/><path d="M10 11v6M14 11v6"/><path d="M6 7l1 13h10l1-13"/><path d="M9 7V4h6v3"/></svg></span>
      <h2 id="conf-titulo">¿Dar de baja este libro?</h2>
      <p id="conf-texto">«<strong>${escapar(libro.nombre)}</strong>» dejará de aparecer en el catálogo. Esta acción no se puede deshacer.</p>
      <div class="dialogo-botones">
        <button class="boton boton-secundario" type="button" data-accion="cancelar-baja">Cancelar</button>
        <button class="boton boton-peligro" type="button" data-accion="confirmar-baja">Sí, dar de baja</button>
      </div>
    </div></div>`;
  capa_modal.querySelector('[data-accion="cancelar-baja"]').focus();
}

function cerrar_dialogo() {
  estado.panel.confirmar = null;
  capa_modal.innerHTML = "";
}

async function confirmar_baja() {
  const p = estado.panel;
  const libro = p.confirmar;
  if (!libro) return;
  capa_modal.querySelector('[data-accion="confirmar-baja"]').disabled = true;
  let r;
  try { r = await pedir("DELETE", `/libros/${libro.id}`, { con_token: true }); }
  catch {
    cerrar_dialogo();
    p.alerta = { titulo: `No se pudo dar de baja «${libro.nombre}»`, texto: "La biblioteca no responde. Inténtalo otra vez en un momento." };
    pintar_panel(); return;
  }
  if (r.codigo === 401) return;
  cerrar_dialogo();
  if (r.codigo === 204) {
    p.aviso = `Se dio de baja «${libro.nombre}».`;
    if (p.formulario.id === libro.id) { p.formulario = { ...FORMULARIO_VACIO }; p.errores = {}; p.aviso_formulario = ""; }
  } else if (r.codigo === 409) {
    p.alerta = { titulo: `No se puede dar de baja «${libro.nombre}»`, texto: "Este libro tiene préstamos registrados, así que tiene que seguir en el catálogo para no perder el historial de los lectores, aunque ya lo hayan devuelto." };
  } else if (r.codigo === 404) {
    p.alerta = { titulo: `«${libro.nombre}» ya no estaba en el catálogo`, texto: "Alguien lo dio de baja antes. Actualizamos la lista." };
  } else {
    p.alerta = { titulo: `No se pudo dar de baja «${libro.nombre}»`, texto: "Ocurrió un error inesperado. Inténtalo otra vez." };
  }
  await cargar_panel();
}

// ---------- recomendador del mostrador ----------

function html_recomendador() {
  const r = estado.recomendador;
  let resultado = "";
  if (r.pensando) {
    resultado = `<p class="cargando-texto" role="status"><svg class="giro" aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="var(--cian)" stroke-width="3" stroke-linecap="round"><path d="M12 3a9 9 0 1 0 9 9"/></svg>Pensando…</p>`;
  } else if (r.error) {
    resultado = `<div class="error-formulario" role="alert">${escapar(r.error)}</div>`;
  } else if (r.resultados && !r.resultados.length) {
    resultado = '<p class="recomendaciones-vacio" role="status">No encontramos libros del catálogo para este lector. Prueba a describir su gusto de otra forma.</p>';
  } else if (r.resultados) {
    resultado = `<ol class="recomendaciones" aria-label="Recomendaciones">${r.resultados.map(x => `<li>
      <a class="recomendacion-nombre" href="#libro-${escapar(x.libro_id)}">${escapar(x.nombre)}</a>
      <p class="recomendacion-motivo">${html_mensaje(x.motivo ?? "")}</p></li>`).join("")}</ol>`;
  }
  return `
    <div><h2 id="titulo-recomendador">Recomendar a un lector</h2>
      <p class="recomendador-bajada">Cuenta qué le gusta al lector y te sugerimos hasta 3 libros del catálogo.</p></div>
    <form class="recomendador-form" id="form-recomendador" novalidate>
      <div class="campo"><label for="gusto">¿Qué busca el lector?</label>
        <textarea class="control control-gusto" id="gusto" rows="3" maxlength="300" placeholder="Le gustó Pedro Páramo, quiere algo corto y mexicano" ${r.pensando ? "disabled" : ""}>${escapar(r.gusto)}</textarea></div>
      <button class="boton boton-primario" type="submit" ${r.pensando ? "disabled" : ""}>Recomendar</button>
    </form>
    <div aria-live="polite">${resultado}</div>`;
}

// Repinta solo la caja: así no se pierde lo que esté a medio escribir en el formulario de libros.
function pintar_recomendador() {
  const caja = document.getElementById("recomendador");
  if (caja) caja.innerHTML = html_recomendador();
}

async function pedir_recomendaciones(evento) {
  evento.preventDefault();
  const r = estado.recomendador;
  r.gusto = document.getElementById("gusto").value;
  const largo = r.gusto.trim().length;
  r.resultados = null;
  if (largo < 3 || r.gusto.length > 300) {
    r.error = "Escribe entre 3 y 300 caracteres sobre lo que busca el lector.";
    pintar_recomendador(); document.getElementById("gusto").focus(); return;
  }
  r.error = ""; r.pensando = true;
  pintar_recomendador();
  let respuesta;
  try {
    respuesta = await pedir("POST", "/recomendaciones", { json: { gusto: r.gusto }, con_token: true });
  } catch {
    r.pensando = false;
    r.error = "La biblioteca no responde. Revisa tu conexión e inténtalo otra vez.";
    pintar_recomendador(); return;
  }
  r.pensando = false;
  if (respuesta.codigo === 401) return;  // sesion_vencida() ya llevó a iniciar sesión
  if (respuesta.codigo === 200) r.resultados = respuesta.datos;
  else if (typeof respuesta.datos?.detail === "string") r.error = respuesta.datos.detail;  // 404, 502, 503, 504: el mensaje de la API
  else if (respuesta.codigo === 422) r.error = "Escribe entre 3 y 300 caracteres sobre lo que busca el lector.";
  else r.error = "No se pudo recomendar. Inténtalo otra vez.";
  pintar_recomendador();
}

// ---------- chat del mostrador ----------

// La ventana vive fuera de <main>: la conversación sigue abierta al cambiar de pantalla. El historial que
// lee la IA lo guarda la API (POST /chat); aquí solo está lo que se ve.
const MAXIMO_MENSAJE_CHAT = 500;
const caja_chat = document.getElementById("chat");
const icono_chat = '<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-8 8H4l2-3.2A8 8 0 1 1 21 12z"/></svg>';

// Gemini a veces responde con Markdown, en el chat y en los motivos del recomendador. Primero se escapa todo y
// luego solo se traducen negritas, viñetas y cursivas, en ese orden: así el * de una viñeta no se toma por el inicio
// de una cursiva.
const html_mensaje = texto => escapar(texto.trim())
  .replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>")
  .replace(/^\s*[*-]\s+/gm, "• ")
  .replace(/\*(\S(?:[^*\n]*\S)?)\*/g, "<em>$1</em>");

// ---------- Elrond lleva a los libros ----------

// Los títulos del catálogo, para convertir en enlaces los que mencione Elrond y para entender «llévame a Marianela».
// Se piden al abrir el chat. Si fallan, el chat funciona igual, solo que sin enlaces.
let titulos_del_chat = [];

const sin_acentos = texto => texto.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .replace(/[^a-z0-9]+/g, " ").trim();
const sin_articulo = texto => texto.replace(/^(el|la|los|las|un|una) (?=.)/, "");

async function cargar_titulos_del_chat() {
  try {
    const libros = [];
    for (let skip = 0; ; skip += 100) {
      const r = await pedir("GET", `/libros?skip=${skip}&limit=100`);
      if (r.codigo !== 200) return;
      libros.push(...r.datos);
      if (r.datos.length < 100) break;
    }
    titulos_del_chat = libros.map(l => ({ id: l.id, titulo: sin_acentos(l.nombre) }));
    pintar_mensajes_chat();
  } catch { /* sin conexión: se intenta otra vez la próxima vez que se abra el chat */ }
}

/** El único libro cuyo título cumple la condición, o null si no hay ninguno o hay varios. */
function unico_libro(condicion) {
  const encontrados = titulos_del_chat.filter(condicion);
  return encontrados.length === 1 ? encontrados[0] : null;
}

const libro_por_titulo = texto => {
  const buscado = sin_acentos(texto);
  return buscado ? unico_libro(l => l.titulo === buscado) : null;
};

/** Los títulos que Elrond escribe en cursiva o negrita se vuelven enlaces a su ficha. */
function enlazar_libros(lista) {
  lista.querySelectorAll(".de-ia em, .de-ia strong").forEach(marca => {
    const libro = marca.closest("a") ? null : libro_por_titulo(marca.textContent);
    if (!libro) return;
    const enlace = document.createElement("a");
    enlace.className = "chat-libro";
    enlace.href = `#libro-${libro.id}`;
    marca.replaceWith(enlace);
    enlace.append(marca);
  });
}

/** El libro al que se pide ir («llévame al libro de Marianela»), o null si no es eso o no queda claro cuál. */
function libro_pedido(texto) {
  const pedido = sin_acentos(texto).match(/^(?:elrond )?(?:(?:me )?(?:puedes|podrias|quiero que) )?(?:por favor )?(?:llevame|llevanos|llevarme|me lleves|abre|abreme|abrir|muestrame|mostrarme|ensename|vamos|ve|ir|quiero ir|quiero ver)\b(.*)$/);
  if (!pedido) return null;
  const resto = pedido[1].replace(/ por favor$/, "").trim()
    .replace(/^(?:a |al |hasta )?(?:(?:el |la )?(?:libro|ficha|pagina|novela|obra)(?: de| del)?(?: libro(?: de)?)?(?= |$))?/, "").trim()
    .replace(/^(?:a|al) (?=.)/, "");
  if (/^(?:|el|ella|ese|esa|este|esta|ahi|alli|alla|ese libro|este libro)$/.test(resto)) {
    // «Llévame a ese»: vale si en su última respuesta Elrond habló de un solo libro.
    const ultima = estado.chat.mensajes.findLast(m => m.de === "ia");
    const marcados = ultima ? [...ultima.texto.matchAll(/\*+([^*\n]+)\*+/g)].map(m => libro_por_titulo(m[1])).filter(Boolean) : [];
    return new Set(marcados.map(l => l.id)).size === 1 ? marcados[0] : null;
  }
  const buscado = sin_articulo(resto);
  return unico_libro(l => sin_articulo(l.titulo) === buscado)
    // El título completo con algo más: «Marianela de Galdós».
    || unico_libro(l => ` ${resto} `.startsWith(` ${l.titulo} de `) || ` ${buscado} `.startsWith(` ${sin_articulo(l.titulo)} de `))
    // Una parte del título que solo tenga un libro: «el Quijote».
    || (buscado.length >= 4 ? unico_libro(l => ` ${l.titulo} `.includes(` ${buscado} `)) : null);
}

// En celular el chat ocupa toda la pantalla: se cierra para que se vea el libro. La conversación no se pierde.
function dejar_ver_el_libro() {
  if (matchMedia("(max-width: 600px)").matches && estado.chat.abierto) { estado.chat.abierto = false; pintar_chat(); }
}

// Se muestra solo con sesión: la API la exige, igual que al recomendador.
function pintar_chat() {
  caja_chat.hidden = !hay_sesion();
  document.body.classList.toggle("con-chat", hay_sesion());
  if (!hay_sesion()) { caja_chat.innerHTML = ""; return; }
  if (!estado.chat.abierto) {
    caja_chat.innerHTML = `<button class="boton boton-primario chat-abrir" type="button" data-accion="abrir-chat">${icono_chat}Pregúntale a Elrond</button>`;
    return;
  }
  caja_chat.innerHTML = `<section class="chat-ventana" role="dialog" aria-labelledby="titulo-chat">
    ${Rivendell.html_puertas()}
    <div class="chat-cabeza">
      <div class="chat-titulo"><h2 id="titulo-chat">Elrond</h2><p>Guardián de la biblioteca</p></div>
      <button class="chat-nueva" type="button" data-accion="nueva-conversacion">Empezar de nuevo</button>
      <button class="boton-cerrar" type="button" data-accion="cerrar-chat" aria-label="Cerrar la conversación con Elrond">×</button>
    </div>
    <div class="chat-mensajes" id="chat-mensajes" role="log" aria-live="polite" tabindex="0" aria-label="Conversación"></div>
    <form class="chat-form" id="form-chat" novalidate>
      <label class="solo-lector" for="chat-texto">Tu mensaje</label>
      <textarea class="control chat-texto" id="chat-texto" rows="2" maxlength="${MAXIMO_MENSAJE_CHAT}" placeholder="Habla, amigo">${escapar(estado.chat.borrador)}</textarea>
      <button class="boton boton-primario" type="submit" id="chat-enviar">Enviar</button>
    </form></section>`;
  pintar_mensajes_chat();
}

// Repinta solo los mensajes: así no se pierde el foco ni lo que se esté escribiendo.
function pintar_mensajes_chat() {
  const lista = document.getElementById("chat-mensajes");
  if (!lista) return;
  const ch = estado.chat;
  lista.innerHTML = `
    <p class="chat-mensaje de-ia">Bienvenido, seas quien seas. Pregúntame qué libros guarda esta casa, cuáles están disponibles o cuál te conviene leer. Si me dices «llévame a Marianela», te abro su ficha.</p>
    ${ch.mensajes.map(m => m.de === "aviso"
      ? `<p class="chat-aviso">${escapar(m.texto)}</p>`
      : `<p class="chat-mensaje de-${m.de}"><span class="solo-lector">${m.de === "ia" ? "Elrond:" : "Tú:"} </span>${m.de === "ia" ? html_mensaje(m.texto) : escapar(m.texto)}</p>`).join("")}
    ${ch.pensando ? '<p class="chat-mensaje de-ia">Pensando…</p>' : ""}
    ${ch.error ? `<div class="error-formulario" role="alert">${escapar(ch.error)}</div>` : ""}`;
  enlazar_libros(lista);
  document.getElementById("chat-enviar").disabled = ch.pensando;
  lista.scrollTop = lista.scrollHeight;
}

function abrir_chat(abierto) {
  estado.chat.abierto = abierto;
  pintar_chat();
  if (abierto) cargar_titulos_del_chat();
  (abierto ? document.getElementById("chat-texto") : caja_chat.querySelector(".chat-abrir")).focus();
}

async function enviar_mensaje_chat(evento) {
  evento.preventDefault();
  const ch = estado.chat;
  const texto = ch.borrador.trim();
  if (ch.pensando || !texto) return;
  const caja_texto = document.getElementById("chat-texto");
  const libro = libro_pedido(texto);
  ch.mensajes.push({ de: "persona", texto });
  ch.borrador = ""; caja_texto.value = "";
  ch.error = "";
  // Los secretos los contesta la página: no se mandan a la API ni gastan cuota de Gemini.
  const secreto = Rivendell.secreto_de_chat(texto);
  if (secreto) { ch.mensajes.push({ de: "ia", texto: secreto }); pintar_mensajes_chat(); return; }
  ch.pensando = true;
  pintar_mensajes_chat();
  // La página abre la ficha; el mensaje también va a Elrond, para que recuerde de qué libro se habla.
  if (libro) { ir_a(`#libro-${libro.id}`); dejar_ver_el_libro(); }
  let r = null;
  try {
    r = await pedir("POST", "/chat", { json: { mensaje: texto, conversacion_id: ch.conversacion_id }, con_token: true });
  } catch { /* sin conexión: r se queda en null */ }
  if (estado.chat !== ch) return;  // se empezó otra conversación o se cerró la sesión mientras tanto
  ch.pensando = false;
  if (r?.codigo === 200) {
    // Si la API devuelve otro id, la conversación anterior venció y la IA ya no recuerda lo de arriba.
    if (ch.conversacion_id && r.datos.conversacion_id !== ch.conversacion_id) {
      ch.mensajes.splice(-1, 0, { de: "aviso", texto: "La conversación anterior venció. Empezamos una nueva." });
    }
    ch.conversacion_id = r.datos.conversacion_id;
    ch.mensajes.push({ de: "ia", texto: r.datos.respuesta });
  } else {
    // La API no guardó este mensaje: vuelve al cuadro para reintentar, si no se está escribiendo otro.
    ch.mensajes.pop();
    if (!ch.borrador) {
      ch.borrador = texto;
      const caja_actual = document.getElementById("chat-texto");
      if (caja_actual) caja_actual.value = texto;
    }
    ch.error = !r ? "La biblioteca no responde. Revisa tu conexión e inténtalo otra vez."
      : typeof r.datos?.detail === "string" ? r.datos.detail  // 429, 502, 503, 504: el mensaje de la API
      : "No se pudo enviar el mensaje. Inténtalo otra vez.";
  }
  pintar_mensajes_chat();
}

// ---------- eventos ----------

document.addEventListener("click", evento => {
  if (evento.target.closest(".chat-libro")) { dejar_ver_el_libro(); return; }
  const objetivo = evento.target.closest("[data-accion]");
  if (!objetivo) return;
  const accion = objetivo.dataset.accion;
  const c = estado.catalogo;
  const p = estado.panel;
  const libro_de = () => p.libros.find(l => l.id === Number(objetivo.dataset.id));
  if (accion === "reintentar") navegar();
  if (accion === "quitar-filtro") { c.filtro = ""; c.pagina = 1; c.total = null; cargar_catalogo(); }
  if (accion === "quitar-busqueda") {
    clearTimeout(temporizador_de_busqueda);
    c.titulo = ""; c.busqueda = ""; c.pagina = 1; c.total = null;
    cargar_catalogo();
    document.getElementById("filtro-titulo")?.focus();
  }
  // Mientras carga no se cambia de página: así un doble clic no salta dos páginas ni llega a una vacía.
  if (accion === "anterior" && !c.cargando && c.pagina > 1) { c.pagina -= 1; cargar_catalogo(); }
  if (accion === "siguiente" && !c.cargando && !es_la_ultima_pagina()) { c.pagina += 1; cargar_catalogo(); }
  if (accion === "volver-al-inicio" && !c.cargando && c.pagina > 1) {
    c.pagina = 1;  // el filtro de autor se conserva
    cargar_catalogo();
    contenido.scrollIntoView();
    contenido.focus({ preventScroll: true });
  }
  if (accion === "prestar-desde-detalle" && estado.detalle.libro) Lectores.elegir_lector_para(estado.detalle.libro);
  if (accion === "editar-desde-detalle" && estado.detalle.libro) {
    const l = estado.detalle.libro;
    p.formulario = { id: l.id, nombre: l.nombre, autor_id: String(l.autor_id), editorial_id: String(l.editorial_id) };
    p.errores = {}; p.aviso_formulario = ""; p.aviso = ""; p.alerta = null;
    ir_a("#panel");
  }
  if (accion === "nuevo") { p.formulario = { ...FORMULARIO_VACIO }; p.errores = {}; p.aviso_formulario = ""; pintar_panel(); document.getElementById("f-nombre").focus(); }
  if (accion === "editar") {
    const l = libro_de();
    if (l) { p.formulario = { id: l.id, nombre: l.nombre, autor_id: String(l.autor_id), editorial_id: String(l.editorial_id) }; p.errores = {}; p.aviso_formulario = ""; p.aviso = ""; p.alerta = null; pintar_panel(); document.getElementById("f-nombre").focus(); }
  }
  if (accion === "baja") { const l = libro_de(); if (l) pedir_baja(l); }
  if (accion === "cerrar-avisos") { p.aviso = ""; p.alerta = null; pintar_panel(); }
  if (accion === "cancelar-baja") cerrar_dialogo();
  if (accion === "confirmar-baja") confirmar_baja();
  if (accion === "abrir-chat") abrir_chat(true);
  if (accion === "cerrar-chat") abrir_chat(false);
  if (accion === "nueva-conversacion") { estado.chat = chat_vacio(); abrir_chat(true); }
});

document.addEventListener("change", evento => {
  if (evento.target.id === "filtro-autor") {
    estado.catalogo.filtro = evento.target.value;
    estado.catalogo.pagina = 1;
    estado.catalogo.total = null; // el total de antes era de otro filtro
    cargar_catalogo();
  }
});

// Al corregir un campo con error, se quita su marca sin repintar el formulario.
document.addEventListener("input", evento => {
  // El gusto se guarda al escribir: si el panel se repinta, el texto no se pierde.
  if (evento.target.id === "gusto") { estado.recomendador.gusto = evento.target.value; return; }
  if (evento.target.id === "chat-texto") { estado.chat.borrador = evento.target.value; return; }
  if (evento.target.id === "filtro-titulo") {
    estado.catalogo.busqueda = evento.target.value;
    clearTimeout(temporizador_de_busqueda);
    temporizador_de_busqueda = setTimeout(aplicar_busqueda, ESPERA_DE_BUSQUEDA);
    return;
  }
  const campos = { "f-nombre": "nombre", "f-autor": "autor", "f-editorial": "editorial" };
  const campo = campos[evento.target.id];
  if (!campo || !estado.panel.errores[campo]) return;
  delete estado.panel.errores[campo];
  evento.target.setAttribute("aria-invalid", "false");
  document.getElementById("e-" + campo)?.remove();
});

document.addEventListener("submit", evento => {
  if (evento.target.id === "form-login") entrar(evento);
  if (evento.target.id === "form-libro") guardar_libro(evento);
  if (evento.target.id === "form-recomendador") pedir_recomendaciones(evento);
  if (evento.target.id === "form-chat") enviar_mensaje_chat(evento);
  if (evento.target.id === "form-busqueda") { evento.preventDefault(); aplicar_busqueda(); }
});

document.addEventListener("keydown", evento => {
  if (evento.key === "Escape" && estado.panel.confirmar) cerrar_dialogo();
  else if (evento.key === "Escape" && caja_chat.contains(evento.target) && estado.chat.abierto) abrir_chat(false);
  // Enter envía; Shift+Enter hace un renglón nuevo.
  if (evento.key === "Enter" && evento.target.id === "chat-texto" && !evento.shiftKey && !evento.isComposing) {
    evento.preventDefault();
    evento.target.form.requestSubmit();
  }
});

document.getElementById("cerrar-sesion").addEventListener("click", cerrar_sesion);
window.addEventListener("hashchange", navegar);
// Con la pestaña en segundo plano el navegador puede atrasar el temporizador: al volver se revisa otra vez.
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible") revisar_vencimiento(); });
pintar_chat();
revisar_vencimiento();  // si ya venció, lleva a iniciar sesión con el aviso
navegar();
}

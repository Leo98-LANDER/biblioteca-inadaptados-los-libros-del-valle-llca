// Dónde leer gratis algunos clásicos del catálogo, en sitios externos y autorizados.
// Aquí solo hay enlaces: el proyecto no copia ni guarda el texto de ningún libro.
//
// Criterio para agregar uno: escrito originalmente en español (una traducción tiene sus propios derechos)
// y con más de cien años desde la muerte de su autor, o anónimo antiguo.
// La clave es "nombre|autor", tal como están en el catálogo: así el enlace no depende de la edición.
"use strict";

const Lecturas = (() => {
  const GUTENBERG = "Project Gutenberg", WIKISOURCE = "Wikisource", CERVANTES = "Biblioteca Virtual Miguel de Cervantes";
  const gutenberg = (numero, nota) => ({ sitio: GUTENBERG, url: `https://www.gutenberg.org/ebooks/${numero}`, nota });
  const wikisource = (pagina, nota) => ({ sitio: WIKISOURCE, url: `https://es.wikisource.org/wiki/${encodeURI(pagina)}`, nota });

  const ENLACES = {
    "Don Quijote de la Mancha|Miguel de Cervantes": gutenberg(2000),
    "Lazarillo de Tormes|Anónimo": gutenberg(320),
    "El conde Lucanor|Don Juan Manuel": gutenberg(65738),
    "La vida del Buscón|Francisco de Quevedo": gutenberg(32315),
    "Marianela|Benito Pérez Galdós": gutenberg(17340),
    "La Regenta|Leopoldo Alas «Clarín»": gutenberg(17073),
    "Azul|Rubén Darío": gutenberg(52894),
    "Martín Fierro|José Hernández": gutenberg(14765, "Contiene la primera parte."),
    "La Celestina|Fernando de Rojas": gutenberg(1619),
    "Fuenteovejuna|Lope de Vega": gutenberg(60198),
    "Don Juan Tenorio|José Zorrilla": gutenberg(5201, "Edición bilingüe, en español e inglés."),
    "El sí de las niñas|Leandro Fernández de Moratín": gutenberg(50027),
    "Coplas por la muerte de su padre|Jorge Manrique": wikisource("Coplas_por_la_muerte_de_su_padre"),
    "Primero sueño|Sor Juana Inés de la Cruz": wikisource("Primero_Sueño"),
    "La vida es sueño|Pedro Calderón de la Barca": wikisource("La_vida_es_sueño/I", "Abre en la primera jornada."),
    "El burlador de Sevilla|Tirso de Molina": wikisource("El_burlador_de_Sevilla/Acto_I", "Abre en el primer acto."),
    "Versos sencillos|José Martí": wikisource("Versos_sencillos/I", "Abre en el primer poema."),
    "Rimas y leyendas|Gustavo Adolfo Bécquer": { sitio: CERVANTES, url: "https://www.cervantesvirtual.com/obra/rimas-y-leyendas--0/" },
  };

  /** El enlace para leer gratis el libro, o null si no hay uno. */
  const buscar = (nombre, autor) => ENLACES[`${nombre}|${autor}`] || null;

  return { buscar, total: Object.keys(ENLACES).length };
})();

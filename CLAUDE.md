# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Comandos

`iniciar.py` (en la raíz) es el punto de entrada: crea `backend/.venv` e instala
`requirements.txt` si cambió (guarda un sha256 en `.venv/requisitos_instalados.sha256`), se vuelve a
ejecutar con el Python de `.venv`, crea `backend/.env` desde `.env.example` si falta, crea la base,
migra, siembra (y agrega los clásicos que falten) y levanta uvicorn en 127.0.0.1:8000 (o en `--puerto`).
Antes de crear o borrar la base revisa que el puerto esté libre (`puerto_libre`); si no, lo explica y sale con 1 sin
tocar la base ni imprimir la dirección. `tests/test_iniciar.py` lo prueba sin ninguna base (todo lo de PostgreSQL es falso).

```powershell
py iniciar.py                                # todo lo de arriba (en Windows; `python` puede ser el acceso de la Store)
py iniciar.py --desde-cero                   # además borra y recrea la base de desarrollo (pide confirmación: si o sí)
py iniciar.py --puerto 8001                  # otro puerto, de 1 a 65535 (por omisión 8000); se combina con --desde-cero
```

El resto de los comandos se corre desde `backend/` con `backend\.venv` activado; `pytest.ini`,
`alembic.ini`, `.env` y `requirements.txt` están ahí. `requirements.txt` es un `pip freeze` exacto
de `.venv`: si instalas o actualizas un paquete, regenéralo con
`pip freeze --all --exclude pip > requirements.txt`.

```powershell
cd backend
.venv\Scripts\Activate.ps1                   # activar el entorno (PowerShell)
alembic upgrade head                         # crear o actualizar las tablas
python semilla.py                            # sembrar: agrega los libros que falten, nunca duplica
python verificar_catalogo.py                 # re-verifica datos/catalogo_clasicos.json con Open Library (sale a internet, ~15 min)
uvicorn app.api:app --reload                 # la API con recarga automática
alembic revision --autogenerate -m "..."     # nueva migración a partir de app/modelos.py
pytest                                       # todas las pruebas
pytest tests/test_api.py::test_crear_libro_sin_token_responde_401   # una sola prueba
```

**Configuración**: `app/config.py` define `Configuracion(BaseSettings)`, que lee `backend/.env` (ruta
absoluta, no depende del directorio actual). Las variables del sistema tienen prioridad sobre `.env`.
Una variable desconocida en `.env` es un error (para detectar erratas). Se obtiene con
`obtener_configuracion()`, que la lee una sola vez y la guarda (`lru_cache`). Los secretos son `SecretStr`, también las
dos URL de las bases (llevan la contraseña de PostgreSQL): hay que usar `.get_secret_value()` (así lo hacen
`basedatos.py`, `alembic/env.py`, `conftest.py` e `iniciar.py`). Ningún otro módulo lee `.env` ni `os.environ`.
`CLAVE_SECRETA` no tiene valor por omisión, necesita 32 caracteres o más y no puede ser una de `CLAVES_DE_EJEMPLO`;
`CONTRASENA_BIBLIOTECARIA` no puede pasar de `MAXIMO_BYTES_CONTRASENA` (72 bytes en UTF-8, el límite de bcrypt 5, que
lanza `ValueError` con más; `seguridad.verificar_contrasena` responde `False` sin llamarlo así) ni ser una de
`CONTRASENAS_DE_EJEMPLO` (la de `.env.example`, sin importar mayúsculas
ni espacios; si cambias la plantilla, `test_seguridad.py` te recuerda agregarla). Si algo de `.env` no sirve,
`leer_configuracion()` lanza `ErrorDeConfiguracion`: un mensaje en español que dice qué variable falla y cómo generar
la clave, sin mostrar ningún valor (oculta el error de Pydantic, que sí los repite). `iniciar.py` lo imprime y sale.

**Pruebas**: `tests/conftest.py` pone `URL_BASE_DE_DATOS = URL_BASE_DE_PRUEBAS` en el entorno *antes*
de importar cualquier módulo de `app` que llame a `obtener_configuracion()` (por eso los imports van
después). Se niega a correr si las dos URL son iguales. Crea la base de pruebas si no existe, la
migra y la siembra si está vacía. Cada prueba usa una sesión dentro de una transacción que se deshace
al final (`join_transaction_mode="create_savepoint"` + `dependency_overrides[obtener_sesion]`), así
que nada se acumula entre corridas. Dos excepciones en `tests/test_prestamos.py`: las pruebas de peticiones simultáneas
(fixture `mostrador_real`) usan conexiones de verdad con su propio commit y borran al final los lectores y préstamos que
crearon; y `test_la_migracion_sube_baja_y_vuelve_a_subir` corre Alembic (upgrade → downgrade → upgrade y `alembic check`)
en una base temporal `<base de pruebas>_migraciones` que crea y borra.

## Arquitectura

```
CLAUDE.md · README.md · .gitignore · iniciar.py
docs/                 documentación del proyecto
frontend/             el sitio: index.html, estilos.css, app.js, rivendell.js, lectores.js y lecturas.js (sin build; lo sirve api.py)
backend/
├── app/              el paquete de la API (se importa como app.<módulo>)
├── alembic/          migraciones; alembic.ini junto a esta carpeta
├── datos/            catalogo_clasicos.json: metadatos de ~200 clásicos (sin texto de los libros)
├── cache_portadas/   portadas descargadas de Open Library (en .gitignore; se regenera sola)
├── semilla.py        siembra de datos
├── verificar_catalogo.py   verificación del catálogo contra Open Library → docs/verificacion-catalogo.md
└── tests/
```

`app` es un paquete: los módulos se importan siempre con ruta completa (`from app.basedatos import
...`). Funciona porque `backend/` está en `sys.path`: lo pone `pytest.ini` (`pythonpath = .`), lo
pone `alembic.ini` (`prepend_sys_path = %(here)s`) y lo pone uvicorn cuando se corre desde `backend/`.

- **`app/config.py`**: la configuración (ver arriba).
- **`app/basedatos.py`**: crea el `motor` con la URL de la configuración, el `sessionmaker` `Sesion`
  y la `Base` declarativa. Define `obtener_sesion()` (la dependencia de FastAPI que entrega una sesión
  por petición), `crear_base_si_no_existe(url)` y `borrar_base(url)`. `alembic/env.py` toma la URL de
  `obtener_configuracion()` y crea su propio motor. No usa `config.set_main_option`, porque ahí un `%`
  de la contraseña rompería configparser. El `sqlalchemy.url` de `alembic.ini` es solo un marcador.
- **`app/modelos.py`**: los modelos de SQLAlchemy 2 (`Mapped` / `mapped_column`): `Autor`, `Editorial`, `Libro`,
  `Usuario`, `Prestamo` y `Bibliotecario`. `Libro` tiene además `isbn` (único), `categoria` y `nivel_lectura`,
  los tres opcionales, y `saga` y `numero_en_saga` (opcionales, siempre juntos: `ck_libros_saga_completa`; únicos en
  pareja). `Libro.disponible` es un `column_property` (una subconsulta `NOT EXISTS` con su propio alias de `prestamos`)
  que sale en la misma consulta que el libro. `Usuario` es el **lector** (así se llama en la API; la tabla sigue siendo
  `usuarios`) y tiene `grado` opcional (`GRADOS`, los mismos valores que `NIVELES_DE_LECTURA`; `ck_usuarios_grado`).
  `Prestamo.fecha_devolucion` vacía = sin devolver; el índice único parcial `uq_prestamos_libro_sin_devolver` no deja dos
  préstamos sin devolver del mismo libro. Las reglas de la base se declaran también en `__table_args__` para que
  `--autogenerate` no vea diferencias. `Prestamo` es la tabla intermedia entre `Usuario` y `Libro`, y
  `Libro.usuarios` y `Usuario.libros` son relaciones `viewonly` que pasan por ella. Hay que importar
  este módulo para que las tablas queden registradas en `Base.metadata`, y por eso `alembic/env.py` lo
  importa.
- **`app/esquemas.py`**: los modelos de Pydantic de entrada y salida de la API (`LibroCrear`, `LibroLeer`,
  `LibrosActualizar`, `LibroGuardado` (lo que responden POST y PUT `/libros`: lo mandado más el `id`), `Token`, y los de lectores y préstamos: `LectorCrear`, `LectorEnLista`, `LectorDetalle`,
  `PrestamoPedir` y `PrestamoLeer`). Los textos que se guardan (nombre del libro, nombre y dirección del lector) pasan por
  `_revisar_texto`: sin caracteres nulos (PostgreSQL no los acepta; sin esto era un 500) y no solo espacios. Las
  búsquedas `?titulo=` y `?nombre=` usan `BUSQUEDA_SIN_NULOS`, y todo `skip` tiene `le=MAXIMO_SKIP` (1 000 000): un número
  que no cabe en BIGINT también era un 500. `PrestamoPedir` tiene `extra="forbid"`: el plazo no se elige, así que mandar
  `fecha_entrega` es un 422.
- **`app/catalogo.py`**: `CATEGORIAS` y `NIVELES_DE_LECTURA` (los valores válidos del catálogo), y la clase
  `Catalogo`, la capa de lógica de negocio sobre una sesión. Lanza
  `LibroNoEncontradoError` (de `excepciones.py`), que `api.py` convierte en un HTTP 404. `contiene_sin_acentos(columna,
  texto)` es la búsqueda parcial sin mayúsculas ni acentos; la usan `filtro_por_titulo` y la búsqueda de lectores.
- **`app/seguridad.py`**: hashea contraseñas con bcrypt y genera y valida el JWT (python-jose, HS256;
  clave y minutos de vigencia salen de la configuración).
  `HASH_PARA_CORREOS_QUE_NO_EXISTEN` (una contraseña aleatoria hasheada al arrancar, con el costo de `hashear`): si el
  correo de `/login` no existe, `api.login` verifica igual contra él, para que tarde lo mismo y responda el mismo 401.
  La dependencia `bibliotecario_actual` (el "gafete") saca el bibliotecario del token y responde 401
  en español si falta o no sirve: vencido, alterado, de otra clave, sin `sub` o con un `sub` que no es texto (nunca 500;
  lo prueba `tests/test_seguridad.py`).
- **`app/api.py`**: la app de FastAPI con el CRUD de `/libros` y `/login` (OAuth2 password flow: el
  `username` del formulario es el `correo` del bibliotecario). Las rutas que escriben (POST, PUT y
  DELETE) llevan `dependencies=gafete`; las que leen están abiertas. `GET /libros` filtra por
  `autor_id` y por `titulo` (parcial, sin mayúsculas ni acentos: `catalogo.filtro_por_titulo` usa `translate()` de
  PostgreSQL con `CON_ACENTO`/`SIN_ACENTO`, sin la extensión unaccent, y toma `%` y `_` como letras), ordena por id y luego recorta con `skip` y `limit` (de 1 a 100, por omisión 10); el total con el filtro
  va en el encabezado `X-Total-Libros` (`ENCABEZADO_TOTAL`), y el front lo usa para "Página 1 de 20 · 200 libros" y para
  cambiar "Siguiente" por "Volver al inicio" en la última página (con una sola página, "Siguiente" queda desactivado).
  `GET /autores` y `GET /editoriales` (abiertos, ordenados por id; el front los ordena por nombre para sus listas) existen
  para que el front muestre nombres. El 409 de `DELETE /libros` lo arma `mensaje_libro_con_prestamos` («tiene 1 préstamo»,
  «tiene 2 préstamos»).
  La comprobación de vida es `GET /salud`. Al final del archivo, `app.mount("/", StaticFiles(...))`
  sirve `frontend/` con `FrontSinCache` (un `StaticFiles` que pone `Cache-Control: no-cache`): tiene que quedar
  después de todas las rutas, porque atrapa todo lo que no coincidió.
  El contrato completo (cuerpos, respuestas y mensajes de error exactos) está en `docs/contrato-api.md`:
  si cambias una ruta, un esquema o un mensaje, actualízalo.
- **`app/prestamos.py`**: las reglas del mostrador, en constantes (`MAXIMO_LIBROS_SIN_DEVOLVER = 2`,
  `DIAS_DE_PRESTAMO = 14`, `DIAS_PARA_AVISAR = 3`, `LIBROS_PARA_SER_FRECUENTE = 5`, `INSIGNIAS_POR_LIBROS`,
  `MENSAJE_MAXIMO`), los cálculos sin base (`estado_del_plazo`, `insignias_por_libros`, `siguiente_insignia`,
  `siguiente_de_la_saga`) y la clase `Mostrador`, que lanza `NoEncontradoError` (404) y `ConflictoDePrestamoError` (409).
  **Candados**: `prestar` y `devolver` bloquean primero al lector y luego al libro (`with_for_update`), siempre en ese
  orden, y cuentan con una consulta nueva después de tener los dos; la devolución es un `UPDATE … WHERE fecha_devolucion
  IS NULL`. Si cambias esto, respeta el orden. Las listas (`buscar_lectores`, `prestamos_activos`, `detalle`) hacen un
  número fijo de consultas: subconsultas para los conteos, y `_lecturas` y `_libros_de_sagas` en una sola consulta cada
  una para todas las filas (lo prueba `test_las_listas_no_hacen_una_consulta_por_cada_fila`). Leído = devuelto; las
  insignias y el avance se calculan, no hay tabla.
- **`app/rutas_prestamos.py`**: el `APIRouter` de `/lectores` y `/prestamos`, con el gafete en todo el router. Solo recibe
  los datos, llama a `Mostrador` y traduce sus errores con `_atender`. `api.py` lo incluye antes del front. Los totales
  van en `X-Total-Lectores` y `X-Total-Prestamos`.
- **`app/ia.py`**: `recomendar(gusto, libros)` llama a Gemini con el SDK `google-genai`
  (`models.generate_content`, `response_schema=RespuestaIA`). El límite es de 20 s **en total**: una falla pasajera
  (`CODIGOS_PASAJEROS` 429/500/503 que no sea la cuota "PerDay", o una respuesta mal formada) se reintenta una sola vez
  tras `SEGUNDOS_DE_PAUSA`, con el tiempo que quede; el SDK no reintenta por su cuenta (`attempts=1`). Todo error
  de la librería sale como `ErrorDelProveedorIA` (sin key → 503, tiempo agotado → 504, lo demás → 502), y cada falla
  se anota con `logging` sin la clave. `tests/test_ia.py` prueba el reintento con un Gemini y un reloj falsos;
  `conftest.py` cambia `ia._pausar` para que ninguna prueba espere de verdad.
  `POST /recomendaciones` lo recibe con la dependencia `obtener_recomendador` y descarta los `libro_id`
  que no existan. **Ninguna prueba llama a Gemini**: `conftest.py` bloquea `genai.Client` en todas, y las
  pruebas cambian el recomendador con el fixture `recomendador_falso`. **A Gemini nunca se le manda un dato de los
  lectores**: el recomendador recibe solo id, nombre, autor y editorial de cada libro, y `chat.describir_catalogo` solo
  dice si un libro está prestado (sin devolver, aunque haya pasado su entrega) y hasta cuándo, nunca quién lo tiene.
  `chat.conversar` usa las mismas reglas de tiempo que el recomendador (20 s en total, `attempts=1` en el SDK), pero solo
  reintenta 500 y 503 (`chat.CODIGOS_PASAJEROS`; el 429 se responde como límite de uso). Cada intento corre en un hilo
  de `chat._hilos` y se deja de esperar con `result(timeout=...)`, porque httpx2 aplica el timeout del SDK a cada fase y
  no a la petición completa. `test_chat.py` lo prueba con un reloj falso y con un Gemini que no contesta.
  Las fechas del chat van con palabras (`chat.fecha_en_palabras`: «9 de enero de 2027»), y `INSTRUCCIONES` le dicen que
  la biblioteca sí guarda quién tiene cada libro, pero que no puede compartirlo.
- **`app/portadas.py`**: `obtener_portada(isbn)` devuelve la ruta de la portada en `CARPETA_CACHE`
  (`backend/cache_portadas/`), descargándola la primera vez de la Covers API de Open Library con `requests` (10 s de
  límite). Si Open Library no tiene portada, deja un marcador `<isbn>.sin-portada` y no vuelve a preguntar en una semana.
  Un error de red sale como `ErrorAlDescargarPortada` y no se anota. `GET /portadas/{isbn}` la recibe con la dependencia
  `obtener_buscador_de_portadas`; solo acepta ISBN del catálogo (404 si no) y responde 404 sin portada y 502 si la red
  falla. **Ninguna prueba descarga portadas**: `conftest.py` bloquea `requests.get` y manda la caché a `tmp_path`.
- **`frontend/app.js`**: una sola página con rutas por hash (`#catalogo`, `#libro-<id>`,
  `#iniciar-sesion`, `#panel`, y `#lectores` y `#lector-<id>`, que pinta `lectores.js`). `#panel`, `#lectores` y
  `#lector-<id>` piden sesión: sin token, `pantalla_actual()` manda a `#iniciar-sesion`. Guarda el token en `sessionStorage`; un 401 en una escritura lo borra
  y manda a iniciar sesión. `revisar_vencimiento()` lee el `exp` del token (sin revisar la firma) y avisa que la sesión
  venció al cargar, al volver a la pestaña (`visibilitychange`) o en el momento en que vence (un `setTimeout`).
  El catálogo busca por título mientras se escribe (`aplicar_busqueda`, tras `ESPERA_DE_BUSQUEDA` ms o con Enter) y, al
  repintar, le regresa al campo el foco y el cursor. Traduce los 422 (vienen en inglés) a mensajes en español por campo. Todo
  dato de la API pasa por `escapar()` antes de ir a `innerHTML`. Las portadas son `<img loading="lazy">` a
  `/portadas/<isbn>` encima de un marcador de posición; `activar_portadas()` quita la imagen si no carga.
  `cargar_catalogo()` numera sus peticiones (`ultima_peticion_catalogo`) e ignora la respuesta o el error de cualquiera
  que no sea la última, para que un cambio rápido de autor no muestre libros de otro. Mientras carga, los botones de
  página no hacen nada. En el catálogo, un libro con `disponible: false` lleva la etiqueta «Prestado»; el detalle dice su
  estado y, con sesión y disponible, ofrece «Prestar este libro» (`Lectores.elegir_lector_para`). Todo el código está
  dentro de un bloque `{ … }`: no deja variables globales; las únicas excepciones son `Rivendell` y `Lectores`, que vienen
  de `rivendell.js` y `lectores.js`.
- **`frontend/rivendell.js`**: el diseño «Biblioteca en Rivendell». Se carga antes que `app.js` y expone un solo
  global, `Rivendell`; `app.js` le presta `pedir`, `escapar`, `html_portada`, `activar_portadas` y el nombre de un autor
  con `Rivendell.conectar(...)`. Pinta la portada del valle (solo en `#catalogo`, con `mostrar_valle`), el libro
  destacado, el estante alto con su banquito (`pintar_estante`, un libro al azar con `/libros?limit=1&skip=…`), las
  puertas de la ventana del chat (`html_puertas`) y el pie. También lleva los secretos: `SECRETOS` y
  `encontrar(clave)`, que los anota en `localStorage` (`biblioteca_secretos`) y entrega un premio al juntarlos todos.
  Los de la búsqueda y el chat los resuelve la página (`secreto_de_busqueda`, `secreto_de_chat`): no llegan a la API ni
  gastan cuota de Gemini. Para agregar uno, súmalo a `SECRETOS` y llama a `encontrar("su-clave")` cuando ocurra.
  Expone también `avisar(texto, detalle)` y `html_mellon(clase)`, que usa `lectores.js`.
- **`frontend/lectores.js`**: las pantallas de lectores y préstamos de El Concilio. Se carga después de `rivendell.js` y
  antes de `app.js`, y expone un solo global, `Lectores`; `app.js` le presta `pedir`, `escapar`, `html_portada`,
  `activar_portadas`, `contenido`, el nombre de un autor, `asegurar_autores`, `avisar` y `html_mellon` con
  `Lectores.conectar(...)`, y llama a `mostrar(id)` al entrar a `#lectores` (sin id) o a `#lector-<id>`, y a `salir()` en
  las demás pantallas. `html_pestanas` pinta las pestañas Libros / Lectores y préstamos (también en `#panel`).
  - `#lectores`: «Entregas por atender» (`GET /prestamos?vencidos=true&por_vencer=true`, con «Ya lo devolvió»), la
    búsqueda de lectores (`GET /lectores?nombre=`, paginada con `X-Total-Lectores`) y el alta.
  - `#lector-<id>`: la tarjeta (`GET /lectores/{id}`): sus datos, `LUGARES` (2) lugares para libros con su plazo, un
    buscador para prestarle uno, las insignias, los libros que ya devolvió y el avance por saga.
  - **Insignias**: las decide la API (`app/prestamos.py`); aquí solo se dibujan. `medalla(nombre)` usa el trazo de
    `TRAZOS` con el nombre de la insignia por libros leídos, y el trazo `saga` para todas las «Guardián de la saga: …».
    Una insignia nueva en la API sale con el escudo de saga hasta que se le agregue su trazo. Al devolver un libro,
    `devolver()` compara las insignias de antes y de después y anuncia las nuevas con `avisar`; si el libro es de una
    saga, el aviso ofrece prestar el siguiente (`siguiente_de_la_saga`).
  - Las reglas (2 libros, 14 días) las decide la API: `LUGARES` solo sirve para dibujar los lugares libres, así que si
    cambias `MAXIMO_LIBROS_SIN_DEVOLVER`, cámbialo también ahí. Las respuestas atrasadas se ignoran (`ultima_carga`,
    `ultima_busqueda`), `mandar()` no deja mandar dos cambios a la vez, y al cerrar sesión `olvidar()` borra de memoria todo
    dato de los lectores. Todo dato de la API pasa por `escapar()`.
- **`frontend/lecturas.js`**: el botón «Leer gratis» del detalle. Expone un solo global, `Lecturas`, con
  `buscar(nombre, autor)`: la clave es `"nombre|autor"` tal como están en el catálogo, y cada enlace va a Project
  Gutenberg, Wikisource o la Biblioteca Virtual Miguel de Cervantes. Solo enlaces: el proyecto no guarda el texto de
  ningún libro. Criterio: escrito en español y con más de cien años desde la muerte del autor (o anónimo antiguo).
  `tests/test_lecturas.py` revisa que cada clave sea un libro del catálogo y que los enlaces vayan solo a esos sitios.
- **Nombres del diseño**: el asistente del chat se llama **Elrond** (lo dicen `INSTRUCCIONES` en `app/chat.py`, que le
  piden no actuar escenas ni citar los libros o las películas, y los textos de la ventana en `app.js`). El panel de la
  bibliotecaria (`#panel`) se llama **El Concilio** en la navegación y en su encabezado; la ruta no cambia.
- **Elrond lleva a los libros**: `INSTRUCCIONES` le piden escribir los títulos completos y entre asteriscos. Al abrir el
  chat, `app.js` pide los títulos (`cargar_titulos_del_chat`); `enlazar_libros` convierte en enlace a `#libro-<id>` cada
  marca que coincide con un solo libro, y `libro_pedido` reconoce «llévame a …», «abre …» o «muéstrame …» y abre la
  ficha antes de mandar el mensaje a `/chat`. La API no cambia; `tests/test_chat.py` prueba que las reglas llegan a Gemini.
- **Modo día y noche**: `estilos.css` define todos los colores como variables en `:root[data-tema="dia"]` y
  `:root[data-tema="noche"]`. Un `<script>` en el `<head>` de `index.html` pone `data-tema` antes de pintar (lo
  guardado en `localStorage` `biblioteca_tema` o, si no hay, `prefers-color-scheme`), y el botón `#cambiar-tema` de
  `rivendell.js` lo cambia y lo guarda. Un color nuevo va en las dos listas; en `app.js` se usa como `var(--…)`.
- **`semilla.py`** (fuera de `app/`): `sembrar(sesion)`, si la base está vacía, mete a Rulfo, Garro, sus
  editoriales, 3 libros y a Ximena Ruvalcaba (correo y contraseña de la configuración; la contraseña, hasheada).
  Luego `ampliar_catalogo()` agrega los libros de `datos/catalogo_clasicos.json` que falten (mismo nombre y autor =
  mismo libro) y a los que ya estaban solo les llena ISBN, categoría y nivel si los tenían vacíos. La saga y su número
  salen de la sección `"sagas"` del JSON (`cargar_sagas()`: cada saga es una lista de nombres en orden, con su autor) y
  también se llenan solo si el libro no tiene saga y ese lugar está libre; los libros del JSON no llevan campos de saga,
  así que `cargar_catalogo_clasico()` no cambió. Además cambia un
  ISBN-10 por su ISBN-13 (`portadas.isbn_a_13`) y, si el libro tiene la editorial de relleno `EDITORIAL_DE_RELLENO`
  ("Sin editorial registrada", de versiones anteriores), le pone la editorial y el ISBN del JSON; luego quita esa
  editorial si ya nadie la usa. Lo editado a mano no lo toca. Nunca borra ni
  duplica; devuelve cuántos libros agregó. Lo reusan las pruebas.

Migraciones en `backend/alembic/versions/`: `b86bfae2b544` (esquema inicial) → `0fb6727d3e3d`
(tabla `bibliotecarios`) → `eaa9e6a143b3` (`isbn`, `categoria` y `nivel_lectura` en `libros`) → `1d4792b54cba`
(`usuarios.grado`, `prestamos.fecha_devolucion` con su índice único parcial, `libros.saga` y `libros.numero_en_saga`,
y sus reglas `CHECK`). Solo cambian el esquema; los datos los siembra `semilla.py`. Alembic no
crea la base de datos en sí: si no existe, `app.basedatos.crear_base_si_no_existe()` la crea.

## Reglas del proyecto

- Proyecto escolar del curso de POO de Instituto Inadaptados: la API de una biblioteca con FastAPI,
  SQLAlchemy 2, Alembic, PostgreSQL y pytest. Python 3.14 en Windows.
- Todo el código, los nombres y los mensajes van en español y en snake_case. Excepción: los nombres
  que obliga un estándar (access_token, token_type, username, password).
- El esquema de la base solo cambia con migraciones de Alembic. Nunca Base.metadata.create_all.
- Ningún secreto en el código: la URL de la base, la clave del JWT y la contraseña de la
  bibliotecaria viven en .env, y .env nunca se sube a git.
- No hay Node ni npm en este proyecto. El front es HTML, CSS y JavaScript sin build, servido por
  FastAPI.
- Antes de dar algo por terminado, corre pytest y enséñame el resultado. Si una prueba falla, no la
  borres ni la debilites: arregla el código o pregúntame.
- Al terminar cada tarea, dime qué archivos tocaste y por qué, en máximo cinco viñetas.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Comandos

`iniciar.py` (en la raíz) es el punto de entrada: crea `backend/.venv` e instala
`requirements.txt` si cambió (guarda un sha256 en `.venv/requisitos_instalados.sha256`), se vuelve a
ejecutar con el Python de `.venv`, crea `backend/.env` desde `.env.example` si falta, crea la base,
migra, siembra (y agrega los clásicos que falten) y levanta uvicorn en 127.0.0.1:8000.

```powershell
python iniciar.py                            # todo lo de arriba
python iniciar.py --desde-cero               # además borra y recrea la base de desarrollo (pide confirmación)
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
`obtener_configuracion()`, que la lee una sola vez y la guarda (`lru_cache`). Los secretos son `SecretStr`: hay que
usar `.get_secret_value()`. Ningún otro módulo lee `.env` ni `os.environ`. `CLAVE_SECRETA` no tiene valor por omisión,
necesita 32 caracteres o más y no puede ser una de `CLAVES_DE_EJEMPLO`. Si algo de `.env` no sirve,
`leer_configuracion()` lanza `ErrorDeConfiguracion`: un mensaje en español que dice qué variable falla y cómo generar
la clave, sin mostrar ningún valor (oculta el error de Pydantic, que sí los repite). `iniciar.py` lo imprime y sale.

**Pruebas**: `tests/conftest.py` pone `URL_BASE_DE_DATOS = URL_BASE_DE_PRUEBAS` en el entorno *antes*
de importar cualquier módulo de `app` que llame a `obtener_configuracion()` (por eso los imports van
después). Se niega a correr si las dos URL son iguales. Crea la base de pruebas si no existe, la
migra y la siembra si está vacía. Cada prueba usa una sesión dentro de una transacción que se deshace
al final (`join_transaction_mode="create_savepoint"` + `dependency_overrides[obtener_sesion]`), así
que nada se acumula entre corridas.

## Arquitectura

```
CLAUDE.md · README.md · .gitignore · iniciar.py
docs/                 documentación del proyecto
frontend/             el sitio: index.html, estilos.css, app.js y rivendell.js (sin build; lo sirve api.py)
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
  los tres opcionales. `Prestamo` es la tabla intermedia entre `Usuario` y `Libro`, y
  `Libro.usuarios` y `Usuario.libros` son relaciones `viewonly` que pasan por ella. Hay que importar
  este módulo para que las tablas queden registradas en `Base.metadata`, y por eso `alembic/env.py` lo
  importa.
- **`app/esquemas.py`**: los modelos de Pydantic de entrada y salida de la API (`LibroCrear`, `LibroLeer`,
  `LibrosActualizar`, `Token`).
- **`app/catalogo.py`**: `CATEGORIAS` y `NIVELES_DE_LECTURA` (los valores válidos del catálogo), y la clase
  `Catalogo`, la capa de lógica de negocio sobre una sesión. Lanza
  `LibroNoEncontradoError` (de `excepciones.py`), que `api.py` convierte en un HTTP 404.
- **`app/seguridad.py`**: hashea contraseñas con bcrypt y genera y valida el JWT (python-jose, HS256;
  clave y minutos de vigencia salen de la configuración).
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
  `GET /autores` y `GET /editoriales` (abiertos, en orden alfabético por nombre) existen para que el front muestre nombres.
  La comprobación de vida es `GET /salud`. Al final del archivo, `app.mount("/", StaticFiles(...))`
  sirve `frontend/` con `FrontSinCache` (un `StaticFiles` que pone `Cache-Control: no-cache`): tiene que quedar
  después de todas las rutas, porque atrapa todo lo que no coincidió.
  El contrato completo (cuerpos, respuestas y mensajes de error exactos) está en `docs/contrato-api.md`:
  si cambias una ruta, un esquema o un mensaje, actualízalo.
- **`app/ia.py`**: `recomendar(gusto, libros)` llama a Gemini con el SDK `google-genai`
  (`models.generate_content`, `response_schema=RespuestaIA`). El límite es de 20 s **en total**: una falla pasajera
  (`CODIGOS_PASAJEROS` 429/500/503 que no sea la cuota "PerDay", o una respuesta mal formada) se reintenta una sola vez
  tras `SEGUNDOS_DE_PAUSA`, con el tiempo que quede; el SDK no reintenta por su cuenta (`attempts=1`). Todo error
  de la librería sale como `ErrorDelProveedorIA` (sin key → 503, tiempo agotado → 504, lo demás → 502), y cada falla
  se anota con `logging` sin la clave. `tests/test_ia.py` prueba el reintento con un Gemini y un reloj falsos;
  `conftest.py` cambia `ia._pausar` para que ninguna prueba espere de verdad.
  `POST /recomendaciones` lo recibe con la dependencia `obtener_recomendador` y descarta los `libro_id`
  que no existan. **Ninguna prueba llama a Gemini**: `conftest.py` bloquea `genai.Client` en todas, y las
  pruebas cambian el recomendador con el fixture `recomendador_falso`.
- **`app/portadas.py`**: `obtener_portada(isbn)` devuelve la ruta de la portada en `CARPETA_CACHE`
  (`backend/cache_portadas/`), descargándola la primera vez de la Covers API de Open Library con `requests` (10 s de
  límite). Si Open Library no tiene portada, deja un marcador `<isbn>.sin-portada` y no vuelve a preguntar en una semana.
  Un error de red sale como `ErrorAlDescargarPortada` y no se anota. `GET /portadas/{isbn}` la recibe con la dependencia
  `obtener_buscador_de_portadas`; solo acepta ISBN del catálogo (404 si no) y responde 404 sin portada y 502 si la red
  falla. **Ninguna prueba descarga portadas**: `conftest.py` bloquea `requests.get` y manda la caché a `tmp_path`.
- **`frontend/app.js`**: una sola página con rutas por hash (`#catalogo`, `#libro-<id>`,
  `#iniciar-sesion`, `#panel`). Guarda el token en `sessionStorage`; un 401 en una escritura lo borra
  y manda a iniciar sesión. `revisar_vencimiento()` lee el `exp` del token (sin revisar la firma) y avisa que la sesión
  venció al cargar, al volver a la pestaña (`visibilitychange`) o en el momento en que vence (un `setTimeout`).
  El catálogo busca por título mientras se escribe (`aplicar_busqueda`, tras `ESPERA_DE_BUSQUEDA` ms o con Enter) y, al
  repintar, le regresa al campo el foco y el cursor. Traduce los 422 (vienen en inglés) a mensajes en español por campo. Todo
  dato de la API pasa por `escapar()` antes de ir a `innerHTML`. Las portadas son `<img loading="lazy">` a
  `/portadas/<isbn>` encima de un marcador de posición; `activar_portadas()` quita la imagen si no carga.
  `cargar_catalogo()` numera sus peticiones (`ultima_peticion_catalogo`) e ignora la respuesta o el error de cualquiera
  que no sea la última, para que un cambio rápido de autor no muestre libros de otro. Mientras carga, los botones de
  página no hacen nada. Todo el código está dentro de un bloque `{ … }`: no deja variables globales; la única
  excepción es `Rivendell`, que viene de `rivendell.js`.
- **`frontend/rivendell.js`**: el diseño «Biblioteca en Rivendell». Se carga antes que `app.js` y expone un solo
  global, `Rivendell`; `app.js` le presta `pedir`, `escapar`, `html_portada`, `activar_portadas` y el nombre de un autor
  con `Rivendell.conectar(...)`. Pinta la portada del valle (solo en `#catalogo`, con `mostrar_valle`), el libro
  destacado, el estante alto con su banquito (`pintar_estante`, un libro al azar con `/libros?limit=1&skip=…`), las
  puertas de la ventana del chat (`html_puertas`) y el pie. También lleva los secretos: `SECRETOS` y
  `encontrar(clave)`, que los anota en `localStorage` (`biblioteca_secretos`) y entrega un premio al juntarlos todos.
  Los de la búsqueda y el chat los resuelve la página (`secreto_de_busqueda`, `secreto_de_chat`): no llegan a la API ni
  gastan cuota de Gemini. Para agregar uno, súmalo a `SECRETOS` y llama a `encontrar("su-clave")` cuando ocurra.
- **Nombres del diseño**: el asistente del chat se llama **Elrond** (lo dicen `INSTRUCCIONES` en `app/chat.py`, que le
  piden no actuar escenas ni citar los libros o las películas, y los textos de la ventana en `app.js`). El panel de la
  bibliotecaria (`#panel`) se llama **El Concilio** en la navegación y en su encabezado; la ruta no cambia.
- **Modo día y noche**: `estilos.css` define todos los colores como variables en `:root[data-tema="dia"]` y
  `:root[data-tema="noche"]`. Un `<script>` en el `<head>` de `index.html` pone `data-tema` antes de pintar (lo
  guardado en `localStorage` `biblioteca_tema` o, si no hay, `prefers-color-scheme`), y el botón `#cambiar-tema` de
  `rivendell.js` lo cambia y lo guarda. Un color nuevo va en las dos listas; en `app.js` se usa como `var(--…)`.
- **`semilla.py`** (fuera de `app/`): `sembrar(sesion)`, si la base está vacía, mete a Rulfo, Garro, sus
  editoriales, 3 libros y a Ximena Ruvalcaba (correo y contraseña de la configuración; la contraseña, hasheada).
  Luego `ampliar_catalogo()` agrega los libros de `datos/catalogo_clasicos.json` que falten (mismo nombre y autor =
  mismo libro) y a los que ya estaban solo les llena ISBN, categoría y nivel si los tenían vacíos. Además cambia un
  ISBN-10 por su ISBN-13 (`portadas.isbn_a_13`) y, si el libro tiene la editorial de relleno `EDITORIAL_DE_RELLENO`
  ("Sin editorial registrada", de versiones anteriores), le pone la editorial y el ISBN del JSON; luego quita esa
  editorial si ya nadie la usa. Lo editado a mano no lo toca. Nunca borra ni
  duplica; devuelve cuántos libros agregó. Lo reusan las pruebas.

Migraciones en `backend/alembic/versions/`: `b86bfae2b544` (esquema inicial) → `0fb6727d3e3d`
(tabla `bibliotecarios`) → `eaa9e6a143b3` (`isbn`, `categoria` y `nivel_lectura` en `libros`). Solo cambian el esquema; los datos los siembra `semilla.py`. Alembic no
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

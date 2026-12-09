# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Comandos

`iniciar.py` (en la raíz) es el punto de entrada: crea `backend/.venv` e instala
`requirements.txt` si cambió (guarda un sha256 en `.venv/requisitos_instalados.sha256`), se vuelve a
ejecutar con el Python de `.venv`, crea `backend/.env` desde `.env.example` si falta, crea la base,
migra, siembra si está vacía y levanta uvicorn en 127.0.0.1:8000.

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
python semilla.py                            # sembrar (no repite si ya hay libros)
uvicorn app.api:app --reload                 # la API con recarga automática
alembic revision --autogenerate -m "..."     # nueva migración a partir de app/modelos.py
pytest                                       # todas las pruebas
pytest tests/test_api.py::test_crear_libro_sin_token_responde_401   # una sola prueba
```

**Configuración**: `app/config.py` define `Configuracion(BaseSettings)`, que lee `backend/.env` (ruta
absoluta, no depende del directorio actual). Las variables del sistema tienen prioridad sobre `.env`.
Una variable desconocida en `.env` es un error (para detectar erratas). Se obtiene con
`obtener_configuracion()`, que la lee una sola vez y la guarda (`lru_cache`). Los secretos son `SecretStr`: hay que
usar `.get_secret_value()`. Ningún otro módulo lee `.env` ni `os.environ`.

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
frontend/             el sitio: index.html, estilos.css, app.js (sin build; lo sirve api.py)
backend/
├── app/              el paquete de la API (se importa como app.<módulo>)
├── alembic/          migraciones; alembic.ini junto a esta carpeta
├── semilla.py        siembra de datos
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
  `Usuario`, `Prestamo` y `Bibliotecario`. `Prestamo` es la tabla intermedia entre `Usuario` y `Libro`, y
  `Libro.usuarios` y `Usuario.libros` son relaciones `viewonly` que pasan por ella. Hay que importar
  este módulo para que las tablas queden registradas en `Base.metadata`, y por eso `alembic/env.py` lo
  importa.
- **`app/esquemas.py`**: los modelos de Pydantic de entrada y salida de la API (`LibroCrear`, `LibroLeer`,
  `LibrosActualizar`, `Token`).
- **`app/catalogo.py`**: la clase `Catalogo` es la capa de lógica de negocio sobre una sesión. Lanza
  `LibroNoEncontradoError` (de `excepciones.py`), que `api.py` convierte en un HTTP 404.
- **`app/seguridad.py`**: hashea contraseñas con bcrypt y genera y valida el JWT (python-jose, HS256;
  clave y minutos de vigencia salen de la configuración).
  La dependencia `bibliotecario_actual` (el "gafete") saca el bibliotecario del token y responde 401
  en español si falta o no sirve.
- **`app/api.py`**: la app de FastAPI con el CRUD de `/libros` y `/login` (OAuth2 password flow: el
  `username` del formulario es el `correo` del bibliotecario). Las rutas que escriben (POST, PUT y
  DELETE) llevan `dependencies=gafete`; las que leen están abiertas. `GET /libros` filtra por
  `autor_id`, ordena por id y luego recorta con `skip` y `limit` (de 1 a 100, por omisión 10).
  `GET /autores` y `GET /editoriales` (abiertos, por id) existen para que el front muestre nombres.
  La comprobación de vida es `GET /salud`. Al final del archivo, `app.mount("/", StaticFiles(...))`
  sirve `frontend/`: tiene que quedar después de todas las rutas, porque atrapa todo lo que no coincidió.
  El contrato completo (cuerpos, respuestas y mensajes de error exactos) está en `docs/contrato-api.md`:
  si cambias una ruta, un esquema o un mensaje, actualízalo.
- **`frontend/app.js`**: una sola página con rutas por hash (`#catalogo`, `#libro-<id>`,
  `#iniciar-sesion`, `#panel`). Guarda el token en `sessionStorage`; un 401 en una escritura lo borra
  y manda a iniciar sesión. Traduce los 422 (vienen en inglés) a mensajes en español por campo. Todo
  dato de la API pasa por `escapar()` antes de ir a `innerHTML`.
- **`semilla.py`** (fuera de `app/`): `sembrar(sesion)` mete autores, editoriales, 3 libros y a Ximena
  Ruvalcaba (correo y contraseña de la configuración; la contraseña, hasheada). Si ya hay libros, no hace nada. Lo reusan las pruebas.

Migraciones en `backend/alembic/versions/`: `b86bfae2b544` (esquema inicial) → `0fb6727d3e3d`
(tabla `bibliotecarios`). Solo cambian el esquema; los datos los siembra `semilla.py`. Alembic no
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

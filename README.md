# Biblioteca Inadaptados

API de una biblioteca, hecha en el curso de Programación Orientada a Objetos de Instituto
Inadaptados. Lleva el catálogo de libros con sus autores y editoriales. Cualquiera puede consultar
el catálogo; para agregar, cambiar o borrar libros hay que iniciar sesión como bibliotecaria.

Está hecha con FastAPI, SQLAlchemy 2, Alembic, PostgreSQL y pytest. El sitio web (catálogo público
y panel de la bibliotecaria) es HTML, CSS y JavaScript sin build, y lo sirve la misma API en `/`.

| Método | Ruta | ¿Pide token? | Qué hace |
|---|---|---|---|
| `GET` | `/salud` | no | Comprueba que la API responde |
| `GET` | `/autores` | no | Todos los autores (`id` y `nombre`), ordenados por id |
| `GET` | `/editoriales` | no | Todas las editoriales (`id` y `nombre`), ordenadas por id |
| `POST` | `/login` | no | Recibe `username` (correo) y `password`; devuelve un `access_token` |
| `GET` | `/libros` | no | Lista libros por id. Acepta `autor_id`, `skip` (≥ 0) y `limit` (1 a 100, por omisión 10) |
| `GET` | `/libros/{id}` | no | Un libro, o 404 si no existe |
| `POST` | `/libros` | sí | Crea un libro |
| `PUT` | `/libros/{id}` | sí | Reemplaza un libro |
| `DELETE` | `/libros/{id}` | sí | Borra un libro, salvo que tenga préstamos (409) |

El token se manda en el encabezado `Authorization: Bearer <access_token>`. Lo que recibe y devuelve cada ruta,
con todos sus errores, está en [docs/contrato-api.md](docs/contrato-api.md).

## Requisitos

- **Python 3.14** o más nuevo.
- **PostgreSQL**, corriendo, y la contraseña de su usuario (normalmente `postgres`).

No hace falta nada más: `iniciar.py` crea el entorno virtual, instala las dependencias y prepara
la base.

## Instalación

1. Instala Python 3.14 y PostgreSQL.
2. Clona este repositorio y entra a su carpeta.
3. Corre `python iniciar.py` (en macOS y Linux puede llamarse `python3`). La primera vez crea
   `backend/.venv`, instala las dependencias y crea `backend/.env` con una clave secreta aleatoria.
   Luego se detiene.
4. Abre `backend/.env` y cambia `tu_contrasena` por la contraseña de tu PostgreSQL en las dos URL.
   Elige también la `CONTRASENA_BIBLIOTECARIA`.

## Cómo correrlo

```
python iniciar.py
```

Crea la base si no existe, aplica las migraciones, siembra datos de ejemplo si la base está vacía
y levanta la API:

- El sitio (catálogo y panel): http://127.0.0.1:8000/
- Comprobación de que responde: http://127.0.0.1:8000/salud
- Documentación interactiva: http://127.0.0.1:8000/docs

Para entrar al panel, usa **Iniciar sesión** en el sitio (o el botón **Authorize** de `/docs`) con el `CORREO_BIBLIOTECARIA` y la
`CONTRASENA_BIBLIOTECARIA` de tu `.env`. Para apagar la API, presiona **Ctrl+C**.

Para borrar la base de desarrollo y empezar de nuevo (pide confirmación):

```
python iniciar.py --desde-cero
```

## Cómo probarlo

Desde la carpeta `backend`, con el entorno activado:

```
cd backend
.venv\Scripts\activate        # Windows
source .venv/bin/activate     # macOS y Linux
pytest
```

Las pruebas usan su propia base (`URL_BASE_DE_PRUEBAS`): la crean si no existe, le aplican las
migraciones y la siembran. Cada prueba deshace sus cambios al terminar, así que no tocan tus datos
ni dependen de que hayas corrido `iniciar.py`. Se pueden correr con la API encendida.

## Variables del `.env`

`backend/.env` nunca se sube a git. `backend/.env.example` es la plantilla.

| Variable | Para qué sirve | Ejemplo |
|---|---|---|
| `URL_BASE_DE_DATOS` | Base de desarrollo, la que usa la API | `postgresql+psycopg2://postgres:tu_contrasena@localhost:5432/biblioteca` |
| `URL_BASE_DE_PRUEBAS` | Base de las pruebas; tiene que ser distinta de la anterior | `postgresql+psycopg2://postgres:tu_contrasena@localhost:5432/biblioteca_pruebas` |
| `CLAVE_SECRETA` | Firma de los tokens JWT. Mínimo 32 caracteres aleatorios; `iniciar.py` genera una | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `MINUTOS_VIGENCIA` | Minutos que dura un token | `30` |
| `CORREO_BIBLIOTECARIA` | Correo de la bibliotecaria que se siembra y con el que se inicia sesión | `ximena@inadaptados.mx` |
| `CONTRASENA_BIBLIOTECARIA` | Su contraseña; en la base se guarda hasheada con bcrypt | `una-contrasena-larga` |

Si cambias `CORREO_BIBLIOTECARIA` o `CONTRASENA_BIBLIOTECARIA` cuando la base ya tiene datos, la
siembra no se repite: corre `python iniciar.py --desde-cero` para que se apliquen. Con la base de
pruebas pasa lo mismo: bórrala (por ejemplo, desde pgAdmin) y `pytest` la vuelve a crear.

## Estructura

```
iniciar.py          prepara todo y levanta la API
backend/
├── app/            la API: rutas, modelos, esquemas, seguridad, configuración y base de datos
├── alembic/        migraciones del esquema
├── semilla.py      datos de ejemplo
├── tests/          pruebas con pytest
├── .env.example    plantilla de la configuración
└── requirements.txt
frontend/           el sitio: index.html, estilos.css y app.js, sin build
docs/               documentación
```

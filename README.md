# Biblioteca Inadaptados

API de una biblioteca, hecha en el curso de Programación Orientada a Objetos de Instituto
Inadaptados. Lleva el catálogo de libros con sus autores y editoriales: 200 clásicos de secundaria a
universidad, cada uno con ISBN de una edición en español, categoría, nivel de lectura y portada. Cualquiera
puede consultar el catálogo y ver si un libro está disponible; para agregar, cambiar o borrar libros, y para
llevar los lectores y sus préstamos, hay que iniciar sesión como bibliotecaria.

Está hecha con FastAPI, SQLAlchemy 2, Alembic, PostgreSQL y pytest. El sitio web (catálogo público
y panel de la bibliotecaria) es HTML, CSS y JavaScript sin build, y lo sirve la misma API en `/`.

| Método | Ruta | ¿Pide token? | Qué hace |
|---|---|---|---|
| `GET` | `/salud` | no | Comprueba que la API responde |
| `GET` | `/autores` | no | Todos los autores (`id` y `nombre`), en orden alfabético |
| `GET` | `/editoriales` | no | Todas las editoriales (`id` y `nombre`), en orden alfabético |
| `POST` | `/login` | no | Recibe `username` (correo) y `password`; devuelve un `access_token` |
| `GET` | `/libros` | no | Lista libros por id, con `isbn`, `categoria`, `nivel_lectura`, `saga`, `numero_en_saga` y si está `disponible` (sin decir quién lo tiene). Acepta `autor_id`, `titulo` (búsqueda parcial, sin distinguir mayúsculas ni acentos), `skip` (≥ 0) y `limit` (1 a 100, por omisión 10). El total va en el encabezado `X-Total-Libros` |
| `GET` | `/libros/{id}` | no | Un libro, o 404 si no existe |
| `POST` | `/libros` | sí | Crea un libro |
| `PUT` | `/libros/{id}` | sí | Reemplaza un libro |
| `DELETE` | `/libros/{id}` | sí | Borra un libro, salvo que tenga préstamos (409) |
| `GET` | `/portadas/{isbn}` | no | La portada (JPEG) de un libro del catálogo, desde Open Library y guardada en caché; 404 si no hay |
| `POST` | `/recomendaciones` | sí | Recibe `{"gusto": "..."}` y recomienda hasta 3 libros del catálogo con Gemini, cada uno con su motivo |
| `GET` | `/lectores` | sí | Busca lectores por `nombre` (parcial, sin distinguir mayúsculas ni acentos), con `skip` y `limit`; cada uno trae `prestamos_activos` y `lector_frecuente`. El total va en `X-Total-Lectores` |
| `POST` | `/lectores` | sí | Da de alta un lector: `nombre`, `edad`, `direccion` y `grado` opcional (Secundaria, Preparatoria o Universidad) |
| `GET` | `/lectores/{id}` | sí | Un lector con los libros que tiene, su historial, sus insignias y su avance en cada saga |
| `PUT` | `/lectores/{id}` | sí | Reemplaza los datos de un lector |
| `POST` | `/prestamos` | sí | Presta un libro por 14 días: `{"lector_id": …, "libro_id": …}`. 409 si ya está prestado o si el lector ya tiene 2 |
| `POST` | `/prestamos/{id}/devolucion` | sí | Registra la devolución; 409 si ya se había devuelto |
| `GET` | `/prestamos` | sí | Los préstamos sin devolver, el que vence primero arriba. Filtros `vencidos=true` y `por_vencer=true` (vence en 3 días o menos). El total va en `X-Total-Prestamos` |

El token se manda en el encabezado `Authorization: Bearer <access_token>`. Lo que recibe y devuelve cada ruta,
con todos sus errores, está en [docs/contrato-api.md](docs/contrato-api.md).

## Lectores y préstamos

- Cada lector puede tener **2 libros** sin devolver a la vez, y cada préstamo dura **14 días**. Los dos números son
  constantes de `backend/app/prestamos.py` (`MAXIMO_LIBROS_SIN_DEVOLVER` y `DIAS_DE_PRESTAMO`).
- Un libro sin devolver sigue prestado aunque haya pasado su fecha de entrega: entonces está **vencido**. Cada préstamo
  activo dice cuántos días le quedan (`dias_restantes`) y si está **por vencer** (faltan de 0 a 3 días).
- **Sagas**: un libro puede tener `saga` y `numero_en_saga`. Cada préstamo sugiere el siguiente libro de la saga que el
  lector no ha leído ni tiene, y si está disponible.
- **Insignias**, según los libros distintos que el lector ya devolvió: 1 «Primer paso», 5 «Viajero de la Comarca», 10
  «Montaraz» y 20 «Poseedor del conocimiento», más «Guardián de la saga: …» por cada saga que haya leído completa. Desde 5
  libros es **lector frecuente**.
- Dos peticiones al mismo tiempo no pueden prestar el mismo libro dos veces ni pasar a un lector de su máximo.
- Los datos de los lectores solo salen por estas rutas, con sesión. Gemini nunca los recibe.

**En el sitio**, con sesión, El Concilio tiene dos pestañas: *Libros* (`#panel`) y *Lectores y préstamos*
(`#lectores`). En `#lectores` están las entregas por atender (vencidas o que vencen en 3 días o menos, con el botón
«Ya lo devolvió»), la búsqueda de lectores y el alta. Cada lector tiene su tarjeta en `#lector-<id>`: sus datos, sus
dos lugares para libros con lo que le queda de plazo, un buscador para prestarle otro, sus insignias con su medalla, lo
que le falta para la siguiente, su avance en cada saga y los libros que ya devolvió. Al devolver un libro de una saga, la
tarjeta ofrece prestarle el siguiente, y si con esa devolución gana una insignia, la página lo anuncia. Desde el detalle
de un libro disponible también se puede empezar un préstamo («Prestar este libro»). En el catálogo, los libros
prestados llevan la etiqueta «Prestado», sin decir quién los tiene. Sin sesión, `#lectores` y `#lector-<id>` llevan a
iniciar sesión.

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

Crea la base si no existe, aplica las migraciones, siembra los datos (y agrega los clásicos que
falten, sin borrar ni duplicar los libros que ya tengas) y levanta la API:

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
| `CLAVE_SECRETA` | Firma de los tokens JWT. Mínimo 32 caracteres aleatorios; `iniciar.py` genera una. El servidor no arranca sin ella ni con una clave de ejemplo | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `MINUTOS_VIGENCIA` | Minutos que dura un token | `30` |
| `CORREO_BIBLIOTECARIA` | Correo de la bibliotecaria que se siembra y con el que se inicia sesión | `ximena@inadaptados.mx` |
| `CONTRASENA_BIBLIOTECARIA` | Su contraseña; en la base se guarda hasheada con bcrypt | `una-contrasena-larga` |
| `GEMINI_API_KEY` | Key de Gemini para el recomendador. Opcional: sin ella, `/recomendaciones` responde 503 | (vacía) |
| `MODELO_GEMINI` | Modelo de Gemini que usa el recomendador | `gemini-3.5-flash-lite` |

### Cómo conseguir la API key de Gemini

1. Entra a [Google AI Studio](https://aistudio.google.com/apikey) con tu cuenta de Google y acepta los términos.
2. Pulsa **Create API key** (o copia la que AI Studio crea por ti). Tiene una capa gratuita.
3. Pégala en `backend/.env`, en `GEMINI_API_KEY=`, sin comillas, y reinicia la API.

La key es un secreto, igual que las otras variables: solo vive en `.env`. Las pruebas nunca llaman a Gemini.

Si cambias `CORREO_BIBLIOTECARIA` o `CONTRASENA_BIBLIOTECARIA` cuando la base ya tiene datos, la
siembra no se repite: corre `python iniciar.py --desde-cero` para que se apliquen. Con la base de
pruebas pasa lo mismo: bórrala (por ejemplo, desde pgAdmin) y `pytest` la vuelve a crear.

## El catálogo de clásicos

`backend/datos/catalogo_clasicos.json` trae 200 libros: narrativa, fantasía, ciencia ficción, terror y
misterio, poesía, teatro y ensayo, de 154 autores, para tres niveles (secundaria, preparatoria y
universidad). Incluye *El Señor de los Anillos*, *Las crónicas de Narnia* y *Harry Potter* completos.
Son **solo metadatos**: el repositorio no tiene ni una página de ningún libro.

- **Fuente**: [Open Library](https://openlibrary.org). Cada ISBN es de una edición en español registrada
  ahí, y `edicion_open_library` guarda la clave de esa edición para que cualquiera la compruebe. Ningún
  ISBN se escribió a mano. Las categorías y los niveles de lectura los asignó el proyecto.
- **Verificación**: `docs/verificacion-catalogo.md` dice, libro por libro, si el ISBN existe, si es esa
  edición en español y si hay portada. Para repetirla (sale a internet y tarda unos 15 minutos):

  ```
  cd backend
  python verificar_catalogo.py
  ```

- **Lo que no se pudo verificar**: estos clásicos se buscaron pero **no entraron**, porque Open Library no
  tiene una edición en español con ISBN que se pudiera confirmar: *Crimen y castigo*, *La Odisea*, *La Eneida*,
  *El extranjero*, *Germinal*, *Tokio blues*, *La gaviota*, *Utopía*, *Historias de cronopios y de famas*,
  *Árbol de Diana*, *Mitología nórdica* y *El castillo ambulante*.
- **Portadas**: salen de la [Covers API de Open Library](https://openlibrary.org/dev/docs/api/covers)
  (`https://covers.openlibrary.org/b/isbn/{ISBN}-M.jpg?default=false`). La API descarga cada una la
  primera vez que alguien la ve y la guarda en `backend/cache_portadas/` (no se sube a git). Si un ISBN no
  tiene portada, o Open Library no responde, el sitio muestra un marcador de posición y sigue funcionando.

Todos los ISBN del catálogo son ISBN-13, y todos los libros tienen una editorial registrada en Open Library.

- **Sagas**: la sección `"sagas"` del JSON pone 17 libros en tres sagas, cada una como una lista en orden (el primero es
  el 1): *Las crónicas de Narnia* (7, en orden cronológico, de *El sobrino del mago* a *La última batalla*), *El Señor de
  los Anillos* (3: *La Comunidad del Anillo*, *Las dos torres* y *El retorno del rey*) y *Harry Potter* (7). *El hobbit* y
  *El Silmarillion* quedan fuera, igual que los libros que son los únicos de su saga en el catálogo (*Un mago de
  Terramar*, *Fundación*, *Dune*…): se agregan cuando entre otro de la misma saga.

Para sumar libros, agrégalos al JSON con los mismos campos y corre `python semilla.py`: solo agrega los
que falten (mismo nombre y autor = mismo libro). A los que ya estaban les llena los datos vacíos (también la saga), cambia un
ISBN-10 por su ISBN-13 y reemplaza la editorial de relleno "Sin editorial registrada" de versiones anteriores;
lo que se haya editado a mano no lo toca.

## Estructura

```
iniciar.py          prepara todo y levanta la API
backend/
├── app/            la API: rutas, modelos, esquemas, seguridad, configuración y base de datos
├── alembic/        migraciones del esquema
├── datos/          catalogo_clasicos.json: los 200 clásicos (solo metadatos)
├── semilla.py      siembra los datos y agrega los clásicos que falten
├── verificar_catalogo.py   vuelve a verificar el catálogo contra Open Library
├── tests/          pruebas con pytest
├── .env.example    plantilla de la configuración
└── requirements.txt
frontend/           el sitio: index.html, estilos.css, app.js, rivendell.js y lectores.js, sin build
docs/               documentación
```

## Créditos

- El diseño «Biblioteca en Rivendell» es un homenaje escolar, sin fines comerciales, a la obra de
  J. R. R. Tolkien. Los nombres y lugares de esa obra pertenecen a sus titulares; este proyecto no
  está afiliado con ellos.
- Las ilustraciones del sitio (el valle, los arcos, los estantes y las puertas) son propias.
- Las letras élficas se trazaron a partir de Tengwar Annatar, la tipografía de Johan Winge, que
  permite el uso no comercial.
- Las portadas de los libros vienen de [Open Library](https://openlibrary.org) (Covers API).

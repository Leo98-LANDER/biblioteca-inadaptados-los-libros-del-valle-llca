# Biblioteca Inadaptados: los libros del valle

Proyecto escolar del curso de Programación Orientada a Objetos de Instituto Inadaptados. Es la API y el sitio web
de una biblioteca: el catálogo de 200 clásicos, los lectores, los préstamos y las devoluciones, y un asistente,
Elrond, que conversa sobre el catálogo con Gemini.

## Qué hace

- **Catálogo público.** Cualquiera puede ver los 200 libros (de secundaria a universidad), buscarlos por título sin
  importar mayúsculas ni acentos, ver su portada y saber si están disponibles.
- **El Concilio**, el panel de la bibliotecaria, con sesión: agregar, editar y borrar libros, dar de alta lectores,
  prestar y recibir libros, y ver qué entregas están vencidas o por vencer.
- **La tarjeta de cada lector**: los libros que tiene y su plazo, los que ya devolvió, sus insignias y su avance en
  cada saga. Al devolver un libro de una saga, sugiere el siguiente.
- **Elrond**, el asistente del mostrador, responde a la bibliotecaria preguntas sobre el catálogo y su
  disponibilidad, y un recomendador propone hasta 3 libros según el gusto de un lector. Los dos piden sesión.
  Elrond también **lleva a los libros**: si le dicen «llévame a Marianela», la página abre la ficha, y cada título
  del catálogo que menciona se vuelve un enlace. Si hay varios posibles (como los de Harry Potter), los pone en una
  lista con su título exacto (hasta 10, y avisa si hay más) y pregunta cuál; si el libro no está en el catálogo, lo
  dice y ofrece uno que sí esté.
- **Leer gratis.** En el detalle de 18 obras clásicas de libre lectura escritas en español (como *Don Quijote*,
  *La Celestina* o *Versos sencillos*), un botón abre la obra en Project Gutenberg, Wikisource o la Biblioteca
  Virtual Miguel de Cervantes, en otra pestaña. **Solo se enlazan**: el proyecto no copia ni guarda el texto de
  ningún libro, y cada sitio indica sus propias condiciones de uso. Los enlaces están en `frontend/lecturas.js`.
- **Modo día y noche**, y un diseño que funciona en celular y en computadora.

## Capturas

El catálogo, de noche y de día (los libros prestados llevan la etiqueta «Prestado», sin decir quién los tiene):

![El catálogo de noche](docs/capturas/catalogo-noche.png)

![El catálogo de día](docs/capturas/catalogo-dia.png)

Un libro, con su edición, su ISBN y el botón «Leer gratis»:

![El detalle de un libro](docs/capturas/libro-noche.png)

El Concilio, el panel de la bibliotecaria:

![El Concilio](docs/capturas/panel-noche.png)

La tarjeta de un lector, con sus dos lugares para libros, sus insignias y su avance en cada saga. El lector es
inventado:

![La tarjeta de un lector, de noche](docs/capturas/lector-noche.png)

![La tarjeta de un lector, de día](docs/capturas/lector-dia.png)

Elrond, el asistente del mostrador:

![La ventana de Elrond](docs/capturas/elrond-noche.png)

## Tecnologías

| Parte | Qué se usa |
|---|---|
| Lenguaje | Python 3.14 |
| API | FastAPI y Uvicorn |
| Base de datos | PostgreSQL, con SQLAlchemy 2 (ORM) y Alembic (migraciones) |
| Validación y configuración | Pydantic y pydantic-settings |
| Seguridad | Contraseñas con bcrypt y sesiones con JWT (python-jose) |
| Asistente | Gemini, con el SDK oficial `google-genai` |
| Portadas | La Covers API de Open Library, con `requests` |
| Pruebas | pytest, sin internet y sin gastar Gemini |
| Sitio | HTML, CSS y JavaScript sin build (no hay Node ni npm); lo sirve la misma API |

## Estructura

```
iniciar.py            prepara todo y levanta la API
backend/
├── app/              la API: rutas, modelos, esquemas, reglas de préstamo, seguridad, Elrond y configuración
├── alembic/          migraciones del esquema de la base
├── datos/            catalogo_clasicos.json: los 200 clásicos (solo metadatos) y sus sagas
├── tests/            las pruebas (pytest)
├── semilla.py        siembra los datos y agrega los clásicos que falten
├── verificar_catalogo.py   vuelve a verificar el catálogo contra Open Library
├── .env.example      plantilla de la configuración (sin secretos)
└── requirements.txt  las dependencias, con versión exacta
frontend/             el sitio: index.html, estilos.css, app.js, rivendell.js, lectores.js y lecturas.js
docs/                 el contrato de la API, la verificación del catálogo y las capturas
```

## Requisitos

- **Windows con PowerShell** (los comandos de abajo son de PowerShell) y conexión a internet la primera vez, para
  instalar las dependencias.
- **Python 3.14**, de [python.org](https://www.python.org/downloads/windows/). Comprueba que responda con
  `py --version`. Usa `py` y no `python`: en Windows, `python` a veces abre la Microsoft Store en lugar de Python.
- **PostgreSQL**, de [postgresql.org](https://www.postgresql.org/download/windows/) (el instalador de EDB). Anota la
  contraseña que elijas para el usuario `postgres` y deja el puerto 5432. Al terminar, el servicio de PostgreSQL queda
  corriendo solo.
- **Git**, de [git-scm.com](https://git-scm.com/download/win).
- Opcional: una key de Gemini, para Elrond y el recomendador (abajo dice cómo conseguirla).

## Instalación paso a paso en Windows

1. **Descarga el proyecto:**

   ```powershell
   git clone <la dirección de este repositorio> biblioteca
   cd biblioteca
   ```

2. **Prepara el entorno y crea tu `.env`:**

   ```powershell
   py iniciar.py
   ```

   La primera vez crea `backend\.venv`, instala las dependencias (tarda unos minutos) y copia
   `backend\.env.example` como `backend\.env`, con una `CLAVE_SECRETA` aleatoria. Luego se detiene para que lo
   revises. También puedes copiarlo a mano (`Copy-Item backend\.env.example backend\.env`); en ese caso genera
   la clave con `py -c "import secrets; print(secrets.token_urlsafe(48))"` y pégala en `CLAVE_SECRETA`.
3. **Edita `backend\.env`** (por ejemplo con `notepad backend\.env`). Cada quien pone sus propios datos:
   - En `URL_BASE_DE_DATOS` y en `URL_BASE_DE_PRUEBAS`, cambia `tu_contrasena` por la contraseña de tu usuario
     `postgres`.
   - En `CORREO_BIBLIOTECARIA` y `CONTRASENA_BIBLIOTECARIA`, escribe el correo y la contraseña con los que vas a
     entrar como bibliotecario o bibliotecaria. **Cambia la contraseña de ejemplo antes de iniciar**: la de
     `.env.example` está en el repositorio, así que cualquiera la conoce, y con ella el servidor no arranca (dice qué
     variable cambiar). La contraseña se guarda en la base hasheada con bcrypt la primera vez que se siembra.
   - En `GEMINI_API_KEY`, pega tu propia key de Gemini. Es opcional: sin ella todo funciona, menos Elrond y el
     recomendador, que responden que no están configurados.
4. **Levanta la biblioteca y entra:**

   ```powershell
   py iniciar.py
   ```

   Crea las bases que falten, aplica las migraciones, siembra los 200 libros y levanta la API. Cuando diga
   `El sitio está en http://127.0.0.1:8000`, abre esa dirección en el navegador y entra a El Concilio con
   **Iniciar sesión** y el correo y la contraseña de tu `.env`. Para apagar la API, presiona **Ctrl+C** en PowerShell.

Otras direcciones: http://127.0.0.1:8000/docs es la documentación interactiva de la API (con el botón
**Authorize** para iniciar sesión ahí) y http://127.0.0.1:8000/salud comprueba que responde.

**Otro puerto.** La API usa el puerto 8000. Si está ocupado (por ejemplo, porque otra copia de la biblioteca sigue
encendida en otra ventana), `iniciar.py` lo dice y sale **sin tocar la base**. Apaga la otra con Ctrl+C o elige otro
puerto, de 1 a 65535; las direcciones que imprime usan el que elijas:

```powershell
py iniciar.py --puerto 8001
```

Si cambias `CORREO_BIBLIOTECARIA` o `CONTRASENA_BIBLIOTECARIA` cuando la base ya tiene datos, la siembra no se
repite. Corre `py iniciar.py --desde-cero` para borrar la base de desarrollo y empezar de nuevo: pide confirmación
y solo borra si escribes `si` o `sí`; cualquier otra respuesta cancela sin tocar nada. Antes de preguntar revisa que el
puerto esté libre, así que nunca borra la base si la API no va a poder arrancar. Se combina con `--puerto`.

### Cómo conseguir la API key de Gemini

1. Entra a [Google AI Studio](https://aistudio.google.com/apikey) con tu cuenta de Google y acepta los términos.
2. Pulsa **Create API key**. Tiene una capa gratuita.
3. Pégala en `backend\.env`, en `GEMINI_API_KEY=`, sin comillas, y vuelve a correr `py iniciar.py`.

La key es tuya y es un secreto: solo vive en tu `.env`, que nunca se sube a git.

## Cómo correr las pruebas

Desde la carpeta `backend`:

```powershell
cd backend
.venv\Scripts\python -m pytest
```

Las pruebas usan su propia base (`URL_BASE_DE_PRUEBAS`): la crean si no existe, le aplican las migraciones y la
siembran. Cada prueba deshace sus cambios al terminar, así que no tocan tus datos, y se pueden correr con la API
encendida. No salen a internet: **ninguna prueba llama a Gemini ni descarga portadas**, así que no gastan tu key.

## Reglas de préstamo

- Cada lector puede tener **2 libros** sin devolver a la vez. Si pide un tercero, la API responde: «Tranquilo, voraz
  lector: devuelve un tesoro al valle y podrás llevarte otro.»
- Cada préstamo dura **14 días**; el plazo no se elige. Un libro sin devolver sigue prestado aunque pase su fecha:
  entonces está **vencido**. Si faltan de 0 a 3 días, está **por vencer**, y aparece en «Entregas por atender».
- Un libro prestado no se puede volver a prestar hasta que se devuelva, y un libro que ya tuvo préstamos no se puede
  borrar del catálogo (para no perder el historial).
- **Sagas**: *Las crónicas de Narnia* (en orden cronológico), *El Señor de los Anillos* y *Harry Potter*. Cada
  préstamo sugiere el siguiente libro de la saga que el lector no ha leído.
- **Insignias**, por libros distintos devueltos: 1 «Primer paso», 5 «Viajero de la Comarca», 10 «Montaraz» y 20
  «Poseedor del conocimiento», más «Guardián de la saga: …» por cada saga completa. Desde 5 libros, el lector es
  **lector frecuente**.
- Dos peticiones al mismo tiempo no pueden prestar el mismo libro dos veces ni pasar a un lector de su máximo: la base
  bloquea al lector y al libro mientras registra el préstamo.

Las reglas son constantes de `backend/app/prestamos.py` (`MAXIMO_LIBROS_SIN_DEVOLVER`, `DIAS_DE_PRESTAMO`…).

## Privacidad

- Los datos de los lectores (nombre, edad, dirección y grado) solo salen por las rutas de lectores y préstamos, y esas
  rutas piden sesión.
- El catálogo público dice si un libro está prestado, nunca quién lo tiene.
- **A Gemini nunca se le manda un dato de los lectores.** Elrond solo recibe el catálogo y si cada libro está
  disponible o prestado hasta cuándo. Si le preguntan quién tiene un libro, responde que no puede compartir esa
  información. El recomendador recibe solo el título, el autor y la editorial de cada libro.
- Ningún secreto está en el código: la dirección de la base, la clave de los tokens, la contraseña del bibliotecario y
  la key de Gemini viven en `backend\.env`, que está en `.gitignore`.
- `/login` responde lo mismo y tarda lo mismo si el correo no existe que si la contraseña está mal (en los dos casos
  verifica una contraseña con bcrypt), para que no se pueda averiguar qué correos tienen cuenta.
- La sesión se guarda solo en la pestaña del navegador (`sessionStorage`) y vence a los 30 minutos
  (`MINUTOS_VIGENCIA`). Al cerrarla, la página olvida los datos de los lectores.

## Las rutas de la API

| Método | Ruta | ¿Pide token? | Qué hace |
|---|---|---|---|
| `GET` | `/salud` | no | Comprueba que la API responde |
| `GET` | `/autores` | no | Todos los autores (`id` y `nombre`), ordenados por `id` |
| `GET` | `/editoriales` | no | Todas las editoriales (`id` y `nombre`), ordenadas por `id` |
| `POST` | `/login` | no | Recibe `username` (correo) y `password`; devuelve un `access_token` |
| `GET` | `/libros` | no | Lista libros por id, con `isbn`, `categoria`, `nivel_lectura`, `saga`, `numero_en_saga` y si está `disponible` (sin decir quién lo tiene). Acepta `autor_id`, `titulo` (búsqueda parcial, sin distinguir mayúsculas ni acentos), `skip` (≥ 0) y `limit` (1 a 100, por omisión 10). El total va en el encabezado `X-Total-Libros` |
| `GET` | `/libros/{id}` | no | Un libro, o 404 si no existe |
| `POST` | `/libros` | sí | Crea un libro |
| `PUT` | `/libros/{id}` | sí | Reemplaza un libro |
| `DELETE` | `/libros/{id}` | sí | Borra un libro, salvo que tenga préstamos, aunque ya se hayan devuelto (409: «El libro 3 tiene 1 préstamo») |
| `GET` | `/portadas/{isbn}` | no | La portada (JPEG) de un libro del catálogo, desde Open Library y guardada en caché; 404 si no hay |
| `POST` | `/recomendaciones` | sí | Recibe `{"gusto": "..."}` y recomienda hasta 3 libros del catálogo con Gemini, cada uno con su motivo |
| `POST` | `/chat` | sí | Conversa con Elrond: recibe `{"mensaje": "...", "conversacion_id": ...}` y devuelve su respuesta |
| `GET` | `/lectores` | sí | Busca lectores por `nombre` (parcial, sin distinguir mayúsculas ni acentos), con `skip` y `limit`; cada uno trae `prestamos_activos` y `lector_frecuente`. El total va en `X-Total-Lectores` |
| `POST` | `/lectores` | sí | Da de alta un lector: `nombre`, `edad`, `direccion` y `grado` opcional (Secundaria, Preparatoria o Universidad) |
| `GET` | `/lectores/{id}` | sí | Un lector con los libros que tiene, su historial, sus insignias y su avance en cada saga |
| `PUT` | `/lectores/{id}` | sí | Reemplaza los datos de un lector |
| `POST` | `/prestamos` | sí | Presta un libro por 14 días: `{"lector_id": …, "libro_id": …}`. 409 si ya está prestado o si el lector ya tiene 2 |
| `POST` | `/prestamos/{id}/devolucion` | sí | Registra la devolución; 409 si ya se había devuelto |
| `GET` | `/prestamos` | sí | Los préstamos sin devolver, el que vence primero arriba. Filtros `vencidos=true` y `por_vencer=true` (vence en 3 días o menos). El total va en `X-Total-Prestamos` |

El token se manda en el encabezado `Authorization: Bearer <access_token>`. [docs/contrato-api.md](docs/contrato-api.md)
empieza con un resumen de una página (método, ruta, token, qué recibe, qué devuelve y sus errores) y después trae el
detalle de cada ruta, con sus mensajes exactos.

## Variables del `.env`

`backend\.env` nunca se sube a git. `backend\.env.example` es la plantilla.

| Variable | Para qué sirve | Ejemplo |
|---|---|---|
| `URL_BASE_DE_DATOS` | Base de desarrollo, la que usa la API. Lleva la contraseña de PostgreSQL: el código la trata como secreto | `postgresql+psycopg2://postgres:tu_contrasena@localhost:5432/biblioteca` |
| `URL_BASE_DE_PRUEBAS` | Base de las pruebas; tiene que ser distinta de la anterior | `postgresql+psycopg2://postgres:tu_contrasena@localhost:5432/biblioteca_pruebas` |
| `CLAVE_SECRETA` | Firma de los tokens. Mínimo 32 caracteres aleatorios; `iniciar.py` genera una. La API no arranca sin ella ni con una clave de ejemplo | `py -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `MINUTOS_VIGENCIA` | Minutos que dura una sesión | `30` |
| `CORREO_BIBLIOTECARIA` | Correo con el que se inicia sesión en El Concilio | `bibliotecario@ejemplo.mx` |
| `CONTRASENA_BIBLIOTECARIA` | Su contraseña, de hasta 72 bytes (el máximo de bcrypt; una letra con acento o una ñ cuenta 2). La API no arranca con la de `.env.example`: cámbiala antes de iniciar | `una-contrasena-larga` |
| `GEMINI_API_KEY` | Tu key de Gemini, para Elrond y el recomendador. Opcional: sin ella responden 503 | (vacía) |
| `MODELO_GEMINI` | Modelo de Gemini | `gemini-3.5-flash-lite` |

## El catálogo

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

## Mejoras futuras

- **Límite de intentos en `/login`.** Hoy se puede probar contraseñas sin límite. Lo siguiente sería frenar los
  intentos fallidos (por ejemplo, esperar unos minutos tras 5 seguidos con el mismo correo o desde la misma
  dirección) y avisar en el registro.

## Créditos

- Proyecto escolar del curso de Programación Orientada a Objetos de Instituto Inadaptados.
- El estilo «Biblioteca en Rivendell» es **diseño personal del autor del proyecto**: los colores, el valle, los arcos,
  los estantes, las puertas de Elrond y el título en letras élficas se diseñaron para este proyecto; no vienen de una
  plantilla ni de otro sitio. Es un homenaje escolar, sin fines comerciales, a la obra de J. R. R. Tolkien. Los nombres
  y lugares de esa obra pertenecen a sus titulares; este proyecto no está afiliado con ellos.
- Las letras élficas se trazaron a partir de **Tengwar Annatar**, la tipografía de Johan Winge, que permite el uso no
  comercial.
- Las ilustraciones del sitio (el valle, los arcos, los estantes y las puertas) son propias.
- Los datos y las portadas de los libros vienen de [Open Library](https://openlibrary.org) (su API y su Covers API).
- «Leer gratis» solo enlaza a otros sitios, que publican esas obras clásicas de libre lectura y donde cada uno indica
  sus condiciones de uso: [Project Gutenberg](https://www.gutenberg.org), [Wikisource en español](https://es.wikisource.org) y la
  [Biblioteca Virtual Miguel de Cervantes](https://www.cervantesvirtual.com). El texto vive allá, no en este proyecto.
- Elrond y el recomendador usan [Gemini](https://ai.google.dev/) de Google.

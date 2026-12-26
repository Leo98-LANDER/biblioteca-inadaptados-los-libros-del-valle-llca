# Repaso general · Biblioteca Inadaptados

*Estado del proyecto al 25 de diciembre de 2026: 200 libros en el catálogo y 73 pruebas que pasan.*

## 1. Qué es

Una **biblioteca en línea** con dos públicos:

- **Cualquier persona** consulta el catálogo sin cuenta: ve las portadas, la categoría y el nivel de lectura
  de cada libro.
- **La bibliotecaria (Ximena)** inicia sesión para dar de alta, editar y dar de baja libros, y para pedirle
  a la IA (Gemini) recomendaciones para un lector.

Todo es **un solo programa en Python**. FastAPI responde la API (los datos en JSON) y también entrega el
sitio web (HTML, CSS y JS). Los datos viven en **PostgreSQL**.

```
Navegador ──► FastAPI (api.py) ──► SQLAlchemy ──► PostgreSQL
   ▲              │
   └── sitio web ◄┘ (frontend/, servido en "/")
                  ├──► Gemini (ia.py), solo en /recomendaciones
                  └──► Open Library (portadas.py), solo en /portadas, con caché en disco
```

## 2. Las piezas, capa por capa

### Configuración: `backend/app/config.py` y `backend/.env`

- Todos los secretos y ajustes viven en `.env`, que **nunca se sube a git**. Son 8 variables:
  - las dos URL de base, la de desarrollo y la de pruebas;
  - la clave del JWT y los minutos que dura el token;
  - el correo y la contraseña de la bibliotecaria;
  - la key y el modelo de Gemini.
- La clase `Configuracion` (pydantic-settings) las lee y **las valida**. La clave tiene que tener 32
  caracteres o más, y una variable mal escrita da error. Los secretos son `SecretStr`, para que no se
  impriman por accidente.
- `.env.example` es la plantilla sin secretos. Esa sí se sube.

### Base de datos: `basedatos.py`, `modelos.py` y Alembic

- `basedatos.py` crea la conexión (`motor`) y entrega una sesión por cada petición (`obtener_sesion`).
- `modelos.py` define 6 tablas con SQLAlchemy 2:

| Tabla | Qué guarda | ¿La usa la API hoy? |
|---|---|---|
| `autores` | id, nombre (único) | Sí (`GET /autores`) |
| `editoriales` | id, nombre (único) | Sí (`GET /editoriales`) |
| `libros` | id, nombre, autor_id, editorial_id, **isbn** (único), **categoria**, **nivel_lectura** | Sí (CRUD completo) |
| `bibliotecarios` | correo, contraseña hasheada, turno | Sí (login) |
| `usuarios` | nombre, edad, dirección | **No**: existe, pero no tiene rutas |
| `prestamos` | une usuario con libro | **Solo para impedir el borrado** (409) |

- **Alembic** es el control de versiones del esquema. Hay 3 migraciones:
  1. `b86bfae2b544`: el esquema inicial;
  2. `0fb6727d3e3d`: la tabla `bibliotecarios`;
  3. `eaa9e6a143b3`: `isbn`, `categoria` y `nivel_lectura` en `libros`. Las tres columnas son opcionales y
     la restricción única se llama `libros_isbn_key`.

  Regla: el esquema **solo** cambia con migraciones, nunca con `create_all`. `alembic check` confirma que
  los modelos y las migraciones coinciden.

### El catálogo de clásicos: `datos/catalogo_clasicos.json`, `semilla.py` y `verificar_catalogo.py`

- `catalogo_clasicos.json` trae **200 libros**, solo metadatos (nunca el texto de los libros):
  - **Contenido:** clásicos en español y traducidos, desde secundaria hasta universidad. Incluye las sagas
    completas de El Señor de los Anillos, Narnia y Harry Potter.
  - **Autores:** 154 distintos, con un máximo de 10 libros por autor.
  - **Categorías:** Narrativa 82, Fantasía 32, Poesía 24, Teatro 22, Ciencia ficción 18, Terror y misterio
    15, Ensayo 7.
  - **Niveles de lectura:** Preparatoria 86, Secundaria 69, Universidad 45.
- **Todos los ISBN salen de Open Library**: son de una edición en español, y ninguno se escribió a mano. Todos
  tienen 13 dígitos, y todos los libros tienen una editorial registrada. La categoría y el nivel de lectura los
  asignó el proyecto.
- **No entraron 12 clásicos**, porque no tienen en Open Library una edición en español con ISBN confirmable.
  Entre ellos están Crimen y castigo, La Odisea y El extranjero; la lista completa está en el README.
- `semilla.py` hace dos cosas:
  - Con la base vacía, siembra los datos base: Rulfo, Garro, sus editoriales, 3 libros y a Ximena.
  - Con `ampliar_catalogo()`, agrega los clásicos que falten. Un libro con el mismo nombre y autor se
    considera el mismo libro. A los que ya estaban les llena los datos vacíos, cambia un ISBN-10 por su ISBN-13 y
    reemplaza la editorial de relleno de versiones anteriores, sin tocar lo editado a mano. Nunca borra ni duplica:
    correrlo dos veces agrega 0 libros.
- `verificar_catalogo.py` vuelve a comprobar los 200 ISBN contra Open Library y escribe el reporte
  [verificacion-catalogo.md](verificacion-catalogo.md).
  - **Resultado:** 200 de 200 verificados; 186 tienen portada.
  - **Cuánto tarda:** sale a internet y tarda unos 15 minutos.

### Lógica y validación: `esquemas.py`, `catalogo.py` y `excepciones.py`

- `esquemas.py` (Pydantic) es **la puerta de entrada y salida**: define qué forma debe tener cada JSON.
  - **Ejemplo:** el nombre de un libro tiene de 1 a 200 caracteres y no puede ser solo espacios. Si un JSON
    no cumple, FastAPI responde **422** sin que tengamos que escribir nada.
  - **Los campos nuevos:** `LibroLeer` incluye `isbn`, `categoria` y `nivel_lectura`. `LibroCrear` no los
    recibe, así que un POST o un PUT no los cambia.
- `catalogo.py` contiene la clase `Catalogo`, la parte más "POO". Agrupa las operaciones sobre la sesión:
  agregar, buscar y contar.
  - **Valores válidos:** también define las categorías (`CATEGORIAS`) y los niveles de lectura
    (`NIVELES_DE_LECTURA`).
  - **Errores:** lanza `LibroNoEncontradoError`, que la API convierte en 404.
- `excepciones.py` reúne los errores propios del proyecto: el del recomendador (`ErrorDelProveedorIA`) y el
  de las portadas (`ErrorAlDescargarPortada`).

### Seguridad: `seguridad.py`

- **Contraseñas**: se guardan con **bcrypt**, como un hash; nunca el texto original.
- **Login**: `POST /login` devuelve un **JWT** firmado con `CLAVE_SECRETA`, que vence a los 30 minutos.
- **La clave del JWT** no tiene valor por omisión: si falta, es corta o es una clave de ejemplo (como la del material de
  la clase), el servidor no arranca y explica en español qué falta y cómo generar una, sin mostrar valores.
- **Un token que no sirve** (vencido, alterado, firmado con otra clave o sin `sub`) responde 401, nunca 500.
- **El "gafete"**: la dependencia `bibliotecario_actual` revisa el token. Lo exigen las rutas que
  **escriben** (POST, PUT y DELETE) y `/recomendaciones`. Las que **leen** están abiertas.

### La API: `api.py`

El detalle de cada ruta está en [contrato-api.md](contrato-api.md).

| Ruta | Para qué |
|---|---|
| `GET /salud` | Comprobar que la API responde |
| `GET /autores`, `GET /editoriales` | Las listas que el sitio usa para mostrar nombres, en orden alfabético |
| `POST /login` | Obtener el token |
| `GET /libros` (filtro por autor y paginación), `GET /libros/{id}` | Consultar libros, con ISBN, categoría y nivel. El total va en el encabezado `X-Total-Libros` |
| `POST`, `PUT`, `DELETE /libros` 🔒 | Administrar libros |
| `POST /recomendaciones` 🔒 | El recomendador con IA |
| `GET /portadas/{isbn}` | La portada de un libro del catálogo, desde la caché o desde Open Library |
| `/` | El sitio web. Se monta al final para no tapar ninguna ruta de la API |

### La IA: `ia.py`

- `recomendar(gusto, libros)` arma un prompt con **todo el catálogo** y el gusto del lector. Le pide a
  Gemini **salida estructurada**: un JSON que cumple el esquema `RespuestaIA`.
- Nunca deja escapar un error de la librería:
  - sin key, responde **503**;
  - si Gemini tarda más de 20 segundos, **504**;
  - ante cualquier otro error, **502**.
- **Reintenta una vez** si la falla es pasajera (429 momentáneo, 500, 503 o una respuesta mal formada), tras 1 segundo
  y sin pasar de los 20 segundos. Con la clave inválida o la cuota del día agotada no reintenta. La causa de cada falla
  queda en el registro del servidor, sin la clave.
- **No confía en el modelo**: la API descarta los `libro_id` inventados o repetidos, se queda con 3 como
  máximo y toma el nombre del libro **de la base**, no de lo que dijo la IA.

### Las portadas: `portadas.py`

- `obtener_portada(isbn)` descarga la portada de la Covers API de Open Library **una sola vez**, con 10
  segundos de límite. La guarda en `backend/cache_portadas/`, que está en `.gitignore`. Después la sirve
  desde el disco.
- Si Open Library no tiene portada, deja un marcador `<isbn>.sin-portada` y no vuelve a preguntar en una
  semana. La ruta responde 404.
- Si la red falla, responde **502** y no anota nada, así que lo vuelve a intentar la siguiente vez.
- Solo acepta ISBN que estén en el catálogo, para que nadie use el servidor como proxy de descargas.
- La ruta es un `def` normal, así que FastAPI la corre en un hilo aparte y una descarga lenta no congela al
  resto de la API.

### El sitio: `frontend/`

Es HTML, CSS y JavaScript, sin build y sin Node.

- Es **una sola página** que cambia de pantalla según lo que va después del `#` en la dirección:
  `#catalogo`, `#libro-3`, `#iniciar-sesion` y `#panel`.
- El catálogo dice dónde vas ("Página 1 de 20 · 200 libros"). En la última página, "Siguiente" se cambia por
  **"Volver al inicio"**, que regresa a la página 1 con el mismo filtro de autor y sube la pantalla. Si solo hay una
  página, se queda "Siguiente", desactivado. Mientras carga, los botones no hacen nada, así que un doble clic no salta
  páginas.
- Si cambias rápido de autor, solo cuenta la última petición: una respuesta atrasada no reemplaza a la más reciente.
- El sitio se sirve con `Cache-Control: no-cache`, así que el navegador siempre usa el `app.js` más nuevo.
- El catálogo muestra cada libro con **miniatura, categoría y nivel**. La ficha de un libro agrega la portada
  grande y su ISBN.
- **Cómo cargan las portadas:**
  - la imagen se pide en diferido (`loading="lazy"`) y se dibuja encima de un marcador con la inicial del
    título;
  - si no carga, `activar_portadas()` la quita y se queda el marcador;
  - nada de esto bloquea la página.
- El token se guarda en `sessionStorage`, así que se borra al cerrar la pestaña. Si la API responde 401, el
  sitio regresa a la pantalla de iniciar sesión.
- Todo texto que viene de la API pasa por `escapar()` antes de mostrarse, para que nadie pueda inyectar
  código en la página.
- El panel tiene:
  - la tabla de libros;
  - el formulario para dar de alta y editar;
  - la confirmación antes de dar de baja;
  - la caja "Recomendar a un lector".

### Las pruebas: `backend/tests/`

**73 pruebas**, todas pasan.

| Archivo | Cuántas | Qué prueban |
|---|---|---|
| `test_api.py` | 24 | Rutas, login, gafete, validación, orden alfabético, el total de libros, la caché del sitio y el recomendador |
| `test_catalogo.py` | 12 | El JSON tiene unos 200 libros válidos (ISBN-13 y con editorial), sin duplicados, con las sagas completas y bien repartidos; la semilla no duplica nada, pone al día una base vieja y no pisa lo editado a mano |
| `test_portadas.py` | 11 | Libro sin portada, caché, falla de red, error de Open Library, ISBN fuera del catálogo e ISBN-10 |
| `test_seguridad.py` | 14 | La clave del JWT (falta, de ejemplo, corta), bcrypt, y tokens que no sirven → 401 |
| `test_ia.py` | 12 | El reintento de Gemini: falla y responde, falla dos veces, qué no se reintenta y el tiempo límite |

- Usan su **propia base** (`biblioteca_pruebas`), que se crea, se migra y se siembra sola.
- Cada prueba corre dentro de una transacción que **se deshace** al terminar, así que nada se acumula entre
  corridas.
- **Ninguna sale a internet ni gasta créditos**:
  - `genai.Client` y `requests.get` están bloqueados en todas;
  - el recomendador y Open Library se reemplazan por versiones falsas;
  - la caché de portadas se manda a una carpeta temporal.

### El arranque: `iniciar.py`

`python iniciar.py` hace todo en orden:

1. crea el `.venv`;
2. instala las dependencias, solo si cambiaron;
3. crea el `.env`;
4. crea la base;
5. aplica las migraciones;
6. siembra los datos base y agrega los clásicos que falten;
7. levanta el servidor en http://127.0.0.1:8000.

`python iniciar.py --desde-cero` además borra y vuelve a crear la base de desarrollo. Pide confirmación
antes de hacerlo.

> En esta computadora `python` abre la Microsoft Store. Usa `backend\.venv\Scripts\python.exe iniciar.py`
> desde la raíz del proyecto.

## 3. El viaje de una petición

Qué pasa cuando la bibliotecaria pulsa **"Guardar cambios"** en el panel:

1. **`app.js`** lee el formulario, lo valida y manda `PUT /libros/2` con el encabezado
   `Authorization: Bearer <token>`.
2. **FastAPI** revisa el **gafete**. Si no hay token o ya venció, responde 401 y el sitio la lleva a
   iniciar sesión.
3. **Pydantic** (`LibrosActualizar`) valida el JSON. Si algo está mal, responde 422 y el sitio marca el
   campo.
4. **`api.py`** busca el libro (si no existe, 404) y revisa que existan el autor y la editorial (si no,
   400).
5. **SQLAlchemy** guarda el cambio en PostgreSQL con `commit()`. El ISBN, la categoría y el nivel no se
   tocan.
6. Llega la respuesta y **`app.js`** recarga la tabla y muestra "Se guardó «…»".

Y cuando alguien abre el catálogo:

1. **`app.js`** pide `GET /libros?skip=0&limit=10` y dibuja 10 fichas con su marcador de portada.
2. Por cada ficha, el navegador pide `GET /portadas/<isbn>`.
3. **`portadas.py`** busca la imagen en la caché:
   - si está, la entrega al momento;
   - si no está, la descarga de Open Library, la guarda y la entrega;
   - si Open Library no tiene portada, responde 404 y la ficha conserva su marcador.

## 4. Estado actual

- **En esta computadora** todo funciona:
  - la base de desarrollo tiene las 3 migraciones aplicadas y los 200 libros;
  - `pytest` da 73 de 73;
  - `pip check` no encuentra conflictos;
  - `alembic check` no encuentra diferencias.
- **GitHub** (`Leo98-LANDER/biblioteca-inadaptados`, público) tiene **solo el primer commit**: la API, el
  sitio y las pruebas.
- **Sin commit**, pero listo para subir:
  - el recomendador con Gemini y su caja en el panel;
  - el catálogo de 200 clásicos y las portadas;
  - la verificación y la documentación.

  Ninguno de los 39 archivos que irían a git contiene un secreto, y `.env` queda fuera.
- **Cómo subirlo, cuando decidas hacerlo:**
  - hazlo desde la carpeta `Biblioteca\Biblioteca`, no desde `claude\`, que es otro repositorio;
  - las ramas `master` e `historial-privado` son locales y **no deben subirse**, porque guardan en un commit
    viejo la contraseña de PostgreSQL;
  - por eso nunca hay que usar `git push --all`.
- **El rediseño estilo Elbaf (One Piece)** existe solo como **prototipo** en un lienzo de diseño
  (https://claude.ai/artifact/1uGdQPxPzfhjerjAvqnnBH). Lo mismo pasa con las pantallas de crear cuenta,
  rentar un libro y la nota de devolución digital. **Nada de eso está programado todavía.**

## 5. Puntos débiles conocidos

1. `POST` y `PUT /libros` no devuelven el `id`, y por eso el sitio tiene que recargar la lista completa.
2. El mensaje del 409 está mal redactado: "El libro 3 tiene un 1 prestamos".
3. `Usuario` y `Prestamo` existen, pero no tienen rutas, así que hoy no se puede prestar un libro desde la
   API.
4. El recomendador **todavía no aprovecha la categoría ni el nivel**. A Gemini solo le llegan el nombre, el
   autor y la editorial, así que no puede atender bien pedidos como "algo de terror para secundaria".
5. El formulario del panel no permite capturar ni editar el ISBN, la categoría ni el nivel. Un libro dado
   de alta a mano queda sin portada.
6. Con 200 libros, el catálogo pide a gritos **búsqueda y filtros** (por título, categoría o nivel). Hoy solo
   se puede filtrar por autor y pasar de página en página.
7. Algunos nombres de editorial salen tal como los registra Open Library, como "Independently Published".
8. Hay código que no se usa: `Catalogo.listar_libros()`.
9. El login no limita los intentos: alguien podría probar contraseñas sin parar.
10. Hay un solo rol: cualquier bibliotecario puede hacer todo.

## 6. Qué podemos hacer después

| # | Idea | Qué implica |
|---|---|---|
| 1 | Subir todo a GitHub | Un commit y un push desde `Biblioteca\Biblioteca`, nunca `--all` |
| 2 | Que el recomendador use la categoría y el nivel | Agregar dos campos al catálogo que se manda a Gemini y ajustar el prompt; las pruebas siguen sin internet |
| 3 | Búsqueda y filtros en el catálogo | Parámetros `q`, `categoria` y `nivel` en `GET /libros`, y una caja de búsqueda en el sitio |
| 4 | Capturar ISBN, categoría y nivel en el panel | Agregar los campos a `LibroCrear` (con validación) y al formulario |
| 5 | Préstamos de verdad (registrar lectores, prestar, devolver, ver quién tiene qué) | Rutas para `usuarios` y `prestamos`. Es la función central de una biblioteca y la base de "rentar" en el prototipo |
| 6 | Aplicar el diseño Elbaf al sitio | Pasar el prototipo a `estilos.css`, `index.html` y `app.js`, sin build |
| 7 | Pulir la API: devolver el `id`, arreglar el mensaje del 409, borrar el código que no se usa | Cambios chicos, con sus pruebas y el contrato actualizado |
| 8 | Más seguridad: límite de intentos en `/login` y roles | Un contador de intentos y una columna de rol (migración) |
| 9 | Publicarlo en internet, no solo en `127.0.0.1` | Un hosting con PostgreSQL (Render, Railway…), variables de entorno y HTTPS |

Para el curso, las que más lucen son la **5** (préstamos) y la **3** (búsqueda). La 5 tiene migraciones,
relaciones, reglas de negocio y pruebas, que son justo los temas de la clase. La **2** es la más rápida y
hace que el recomendador mejore mucho con los datos que ya tenemos.

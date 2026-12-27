# Contrato de la API · Biblioteca Inadaptados

Base: `http://127.0.0.1:8000`. Todo es JSON en UTF-8, salvo el cuerpo de `/login`. Las rutas con 🔒 piden
`Authorization: Bearer <access_token>` (el token se obtiene en `/login` y vence a los `MINUTOS_VIGENCIA`, 30 por omisión).

## Resumen

🔒 = pide `Authorization: Bearer <access_token>`. Sin token, o con uno vencido o alterado, toda ruta 🔒 responde 401
antes de revisar lo demás. Un **libro** es `{id, nombre, autor_id, editorial_id, isbn, categoria, nivel_lectura, saga,
numero_en_saga, disponible}`; un **lector** y un **préstamo** se describen en [Lectores y préstamos](#lectores-y-préstamos-).

| Método | Ruta | 🔒 | Recibe | Devuelve | Errores |
|---|---|---|---|---|---|
| GET | `/salud` | no | — | 200 `{mensaje}` | — |
| GET | `/autores` | no | — | 200 `[{id, nombre}]`, todos, por id | — |
| GET | `/editoriales` | no | — | 200 `[{id, nombre}]`, todas, por id | — |
| POST | `/login` | no | formulario: `username` (el correo) y `password` | 200 `{access_token, token_type: "bearer"}` | 401, 422 |
| GET | `/libros` | no | consulta: `autor_id`, `titulo`, `skip` 0–1 000 000, `limit` 1–100 (10) | 200 `[libro]` por id; total en `X-Total-Libros` | 422 |
| GET | `/libros/{libro_id}` | no | — | 200 libro | 404, 422 |
| POST | `/libros` | sí | JSON `{nombre, autor_id, editorial_id}` | 201 `{nombre, autor_id, editorial_id, id}` | 401, 400, 422 |
| PUT | `/libros/{libro_id}` | sí | JSON, igual que POST | 200, igual que POST (con `id`) | 401, 404, 400, 422 |
| DELETE | `/libros/{libro_id}` | sí | — | 204 sin cuerpo | 401, 404, 409, 422 |
| GET | `/portadas/{isbn}` | no | — | 200 imagen JPEG | 404, 502 |
| POST | `/recomendaciones` | sí | JSON `{gusto}` (3–300) | 200 `[{libro_id, nombre, motivo}]`, hasta 3 | 401, 422, 404, 502, 503, 504 |
| POST | `/chat` | sí | JSON `{mensaje}` (1–500) y `conversacion_id` desde el 2.º | 200 `{conversacion_id, respuesta}` | 401, 422, 429, 502, 503, 504 |
| GET | `/lectores` | sí | consulta: `nombre`, `skip` 0–1 000 000, `limit` | 200 `[lector]` por nombre; total en `X-Total-Lectores` | 401, 422 |
| POST | `/lectores` | sí | JSON `{nombre, edad, direccion, grado}` | 201 lector, con `id` | 401, 422 |
| GET | `/lectores/{lector_id}` | sí | — | 200 la tarjeta: préstamos, insignias, sagas | 401, 404, 422 |
| PUT | `/lectores/{lector_id}` | sí | JSON, igual que POST | 200 lector | 401, 404, 422 |
| POST | `/prestamos` | sí | JSON `{lector_id, libro_id}` | 201 préstamo, por 14 días | 401, 404, 409, 422 |
| POST | `/prestamos/{prestamo_id}/devolucion` | sí | — | 200 préstamo devuelto | 401, 404, 409, 422 |
| GET | `/prestamos` | sí | consulta: `vencidos`, `por_vencer`, `skip` 0–1 000 000, `limit` | 200 `[préstamo]` sin devolver; total en `X-Total-Prestamos` | 401, 422 |

Qué quiere decir cada error: **400** el autor o la editorial no existen · **401** falta el token, no sirve o el correo
o la contraseña están mal · **404** no existe lo que se pide · **409** choca con una regla (el libro está prestado, el
lector ya tiene 2, el préstamo ya se devolvió, el libro tiene préstamos y no se puede borrar) · **422** un dato no
cumple el formato · **429** se acabó la cuota de Gemini · **502** Gemini u Open Library fallaron · **503** falta
`GEMINI_API_KEY` · **504** Gemini tardó más de 20 s. Cualquier otra ruta sirve el front (`frontend/`).

El resto del documento es el detalle de cada ruta, con sus mensajes exactos.

## Formato de los errores

- **400, 401, 404, 409**: `{"detail": "<mensaje en español>"}`.
- **401 en rutas 🔒**: se revisa **antes** que el cuerpo. Sin token responde `{"detail": "Falta el token: inicia sesión en /login"}`
  con el encabezado `WWW-Authenticate: Bearer`. Si el token está vencido, alterado, firmado con otra clave, no trae `sub`
  (o su `sub` no es texto) o es de un correo que ya no existe, responde `{"detail": "Token inválido o vencido"}`. Nunca 500.
- **422** (validación de FastAPI/Pydantic; el `msg` viene **en inglés**):
  `{"detail": [{"type": "...", "loc": ["body"|"query"|"path", "<campo>"], "msg": "...", "input": ..., "ctx": {...}}]}`.
  `ctx` solo aparece en algunos tipos. Hay un objeto por cada campo con error.

## Detalle de cada ruta

**GET /** (y cualquier ruta que no esté en la tabla): no es de la API; sirve el front, los archivos de `frontend/`
(`/` → `index.html`). Un archivo que no existe responde `404 {"detail": "Not Found"}`.

**GET /salud**: comprueba que la API responde. → `200 {"mensaje": "Biblioteca Inadaptados, en línea"}`

**GET /autores** y **GET /editoriales**: listas completas, ordenadas por `id`, sin paginar. El front las ordena por
nombre para sus listas desplegables.
→ `200 [{"id": 1, "nombre": "Juan Rulfo"}, {"id": 2, "nombre": "Elena Garro"}, {"id": 3, "nombre": "J. R. R. Tolkien"}, …]`
→ `200 [{"id": 1, "nombre": "Fondo de Cultura Económica"}, {"id": 2, "nombre": "Joaquín Mortiz"}, {"id": 3, "nombre": "Minotauro"}, …]`

**POST /login**: cuerpo `application/x-www-form-urlencoded` (no JSON). Requeridos: `username` (el correo) y `password`.
Opcionales del estándar OAuth2: `grant_type` (solo `password`), `scope`, `client_id` y `client_secret`.
→ `200 {"access_token": "eyJhbGciOiJIUzI1NiIs…", "token_type": "bearer"}`
- 401 `{"detail": "Correo o contraseña incorrectos"}` (sin encabezado `WWW-Authenticate`). Es el mismo mensaje si el
  correo no existe o si la contraseña está mal, y tarda lo mismo: con un correo que no existe se verifica igual la
  contraseña con bcrypt, contra un hash fijo. Todavía no hay límite de intentos.
  También es este 401 (nunca un 500) si la contraseña pasa de 72 bytes, el máximo de bcrypt, o si el correo tiene un
  carácter nulo, exista o no el correo.
- 422 si falta un campo: `{"type": "missing", "loc": ["body", "username"], "msg": "Field required", "input": null}`

**GET /libros**: parámetros de consulta: `autor_id` (entero, opcional), `titulo` (texto de hasta 200 caracteres,
opcional y sin caracteres nulos), `skip` (de 0 a 1 000 000, por omisión 0) y `limit` (de 1 a 100, por omisión 10). Ordena por `id`; los filtros se aplican
antes de `skip` y `limit`. Una página vacía es `200 []`.
`titulo` busca libros cuyo nombre **contiene** ese texto, sin distinguir mayúsculas ni acentos (también ñ/n, ü/u y ç/c):
`titulo=paramo` encuentra «Pedro Páramo», y `titulo=ÑANDU` encontraría «ñandú». `%` y `_` se buscan como letras, no como
comodines. Vacío o solo espacios es como no mandarlo. Se combina con `autor_id`: tienen que cumplirse los dos.
El encabezado `X-Total-Libros` dice cuántos libros hay en total con esos filtros, sin contar `skip` ni `limit`; con él, el
sitio calcula cuántas páginas hay (`X-Total-Libros: 200` → 20 páginas de 10). El cuerpo sigue siendo solo la lista de
libros: el total va en el encabezado para no cambiar la forma de la respuesta.
Cada libro trae también `isbn`, `categoria` y `nivel_lectura`, que pueden ser `null` (por ejemplo, en un libro dado de alta
desde el panel). `saga` y `numero_en_saga` dicen a qué saga pertenece y en qué lugar (`"Narnia"` y `3`); son `null` en los
libros que no son de una saga, y siempre van juntos. `disponible` es `false` si el libro tiene un préstamo sin devolver;
nunca dice quién lo tiene. `categoria` es una de: Narrativa, Fantasía, Ciencia ficción, Terror y misterio, Poesía, Teatro, Ensayo.
`nivel_lectura` es una de: Secundaria, Preparatoria, Universidad. POST y PUT no reciben estos campos ni los cambian.
→ `GET /libros?skip=0&limit=2` · `200 [{"id": 1, "nombre": "Pedro Páramo", "autor_id": 1, "editorial_id": 1, "isbn": "9788437502267", "categoria": "Narrativa", "nivel_lectura": "Preparatoria", "saga": null, "numero_en_saga": null, "disponible": true}, {"id": 2, "nombre": "El llano en llamas", "autor_id": 1, "editorial_id": 1, "isbn": "9789681602079", "categoria": "Narrativa", "nivel_lectura": "Preparatoria", "saga": null, "numero_en_saga": null, "disponible": false}]`
- 422 `limit=0`: `{"type": "greater_than_equal", "loc": ["query", "limit"], "msg": "Input should be greater than or equal to 1", "input": "0", "ctx": {"ge": 1}}`
- 422 `limit=101`: `{"type": "less_than_equal", "loc": ["query", "limit"], "msg": "Input should be less than or equal to 100", "input": "101", "ctx": {"le": 100}}`
- 422 `skip=-1`: `{"type": "greater_than_equal", "loc": ["query", "skip"], "msg": "Input should be greater than or equal to 0", "input": "-1", "ctx": {"ge": 0}}`
- 422 `skip=99999999999999999999` (más de 1 000 000): `{"type": "less_than_equal", "loc": ["query", "skip"], "msg": "Input should be less than or equal to 1000000", "input": "99999999999999999999", "ctx": {"le": 1000000}}`
- 422 `titulo` con un carácter nulo (`%00`): `{"type": "value_error", "loc": ["query", "titulo"], "msg": "Value error, La búsqueda no puede tener caracteres nulos", …}`
- 422 `autor_id=abc`: `{"type": "int_parsing", "loc": ["query", "autor_id"], "msg": "Input should be a valid integer, unable to parse string as an integer", "input": "abc"}`
- 422 `titulo` de 201 caracteres: `{"type": "string_too_long", "loc": ["query", "titulo"], "msg": "String should have at most 200 characters", "input": "xxx…", "ctx": {"max_length": 200}}`

**GET /libros/{libro_id}** → `200 {"id": 1, "nombre": "Pedro Páramo", "autor_id": 1, "editorial_id": 1, "isbn": "9788437502267", "categoria": "Narrativa", "nivel_lectura": "Preparatoria", "saga": null, "numero_en_saga": null, "disponible": true}`
- 404 `{"detail": "No existe un libro con id 999999"}`
- 422 si `libro_id` no es entero: `"type": "int_parsing", "loc": ["path", "libro_id"]` (el mismo `msg` que arriba)

**POST /libros** 🔒: cuerpo JSON `{"nombre": str, "autor_id": int, "editorial_id": int}`. `nombre` tiene de 1 a 200
caracteres, no puede ser solo espacios ni tener caracteres nulos; `autor_id` ≥ 1. → `201 {"nombre": "Balún Canán", "autor_id": 1, "editorial_id": 1, "id": 201}`.
La respuesta trae lo que se mandó y el `id` del libro nuevo. Para verlo completo (con `disponible`), `GET /libros/{id}`.
- 400 `{"detail": "No existe un autor con ese id: 999"}` (se revisa primero)
- 400 `{"detail": "No existe una editorial con ese id 999"}` (así, sin dos puntos)
- 422 vacío: `{"type": "string_too_short", "loc": ["body", "nombre"], "msg": "String should have at least 1 character", "input": "", "ctx": {"min_length": 1}}`
- 422 solo espacios: `{"type": "value_error", "loc": ["body", "nombre"], "msg": "Value error, El nombre no puede ser solo espacios", "input": "   ", "ctx": {"error": {}}}`
- 422 con un carácter nulo: `{"type": "value_error", "loc": ["body", "nombre"], "msg": "Value error, El nombre no puede tener caracteres nulos", …}`
- 422 más de 200: `{"type": "string_too_long", "loc": ["body", "nombre"], "msg": "String should have at most 200 characters", "input": "…", "ctx": {"max_length": 200}}`
- 422 `autor_id: 0`: `{"type": "greater_than_equal", "loc": ["body", "autor_id"], "msg": "Input should be greater than or equal to 1", "input": 0, "ctx": {"ge": 1}}`
- 422 falta un campo: `{"type": "missing", "loc": ["body", "editorial_id"], "msg": "Field required", "input": {"nombre": "X", "autor_id": 1}}`

**PUT /libros/{libro_id}** 🔒: reemplaza el libro completo; el cuerpo y las validaciones son iguales a las del POST.
→ `200 {"nombre": "El llano en llamas (edición revisada)", "autor_id": 1, "editorial_id": 1, "id": 2}` (el `id` es el de la ruta).
Orden de revisión: 401 → 422 → 404 (`"No existe un libro con id 999999"`) → 400 (los mismos dos mensajes del POST).

**DELETE /libros/{libro_id}** 🔒 → `204` sin cuerpo.
- 404 `{"detail": "No existe un libro con id 999999"}` (se revisa antes que el 409)
- 409 si el libro tiene préstamos, aunque ya se hayan devuelto: `{"detail": "El libro 3 tiene 1 préstamo"}`, o con más
  de uno, `{"detail": "El libro 3 tiene 2 préstamos"}`. El libro se queda para no perder el historial de los lectores.

**POST /recomendaciones** 🔒: el Recomendador del mostrador (Gemini). Cuerpo JSON `{"gusto": str}`, de 3 a 300
caracteres y no solo espacios. Recomienda hasta 3 libros **del catálogo**; los `libro_id` que el modelo invente o repita
se descartan, y el `nombre` sale de la base. Puede responder `200 []` si nada le queda al lector.
→ `200 [{"libro_id": 2, "nombre": "El llano en llamas", "motivo": "<una frase>"}]`
Orden de revisión: 401 → 422 → 404 → (llamada a Gemini) 503 / 504 / 502.

**Reintento**: si Gemini falla por algo pasajero (429 por exceso momentáneo, 500, 503 o una respuesta que no cumple el
esquema), la API espera 1 s y reintenta **una sola vez**, con lo que quede de los 20 s; si quedan menos de 5 s, no
reintenta. Una clave inválida (400, 401 o 403), la cuota diaria agotada (429 con una cuota "PerDay") o el tiempo agotado
no se reintentan. Cada falla queda en el registro del servidor (código, estado y mensaje de Gemini; la clave, tachada).
- 422: `string_too_short` (`"String should have at least 3 characters"`), `string_too_long` (`"String should have at most
  300 characters"`), `value_error` (`"Value error, El gusto no puede ser solo espacios"`), todos con `"loc": ["body", "gusto"]`
- 404 `{"detail": "El catálogo está vacío: no hay libros que recomendar"}` (no se llama a Gemini)
- 503 `{"detail": "El recomendador no está configurado: falta GEMINI_API_KEY en backend/.env"}`
- 504 `{"detail": "Gemini tardó demasiado en responder. Inténtalo otra vez."}` (límite: 20 s en total, contando el
  reintento)
- 502 `{"detail": "Gemini no pudo generar la recomendación. Inténtalo más tarde."}` (cualquier otro error del proveedor o
  una respuesta que no cumple el esquema)

**POST /chat** 🔒: Elrond, el asistente de la biblioteca (Gemini). Cuerpo JSON `{"mensaje": str, "conversacion_id": str | null}`:
`mensaje` de 1 a 500 caracteres y no solo espacios. En el primer mensaje no se manda `conversacion_id` (o va `null`); en
los siguientes, el que devolvió la respuesta anterior. Cada conversación es de la cuenta que la empezó, recuerda los
últimos 20 mensajes y se olvida tras 30 minutos sin actividad. Si el `conversacion_id` no existe o venció, empieza una
nueva sin error y devuelve otro id (el front avisa que la anterior venció). Gemini recibe el catálogo (título, autor,
editorial, categoría, nivel y si está prestado y hasta cuándo), nunca datos de los lectores.
→ `200 {"conversacion_id": "3f2c…", "respuesta": "<texto de Elrond>"}`. Si los filtros de Gemini bloquean la pregunta, la
respuesta es `"No puedo responder a eso. ¿Te ayudo a buscar un libro?"`, también con 200.
Elrond escribe los títulos del catálogo completos y entre asteriscos (`"Aquí tienes *Marianela*, y está disponible."`), y el
front los convierte en enlaces a `#libro-<id>`. Al pedirle que lleve a un libro, la API no hace nada distinto: es el front
el que reconoce «llévame a …» y abre la ficha si el título corresponde a un solo libro; el mensaje igual se manda a
`/chat`. Si hay varios posibles, Elrond los pone en una lista, cada uno con su título exacto entre asteriscos (hasta 10, y
avisa si hay más), y pregunta cuál; si no está en el catálogo, lo dice y ofrece otro.
Si Gemini responde 500 o 503, la API espera 1 s y reintenta **una sola vez**, con lo que quede de los 20 s; si quedan menos
de 5 s, no reintenta. Un 429, el tiempo agotado o un error de red no se reintentan.
- 422 `value_error` con `"Value error, El mensaje no puede ser solo espacios"`; `string_too_short` / `string_too_long` en `["body", "mensaje"]`
- 429 `{"detail": "Se alcanzó el límite de uso de Gemini. Inténtalo más tarde."}`
- 503 `{"detail": "El chat no está configurado: falta GEMINI_API_KEY en backend/.env"}`
- 504 `{"detail": "Gemini tardó demasiado en responder. Inténtalo otra vez."}` (límite: 20 s en total, contando el
  reintento y la pausa; la API deja de esperar a los 20 s aunque Gemini no haya cortado la conexión)
- 502 `{"detail": "Gemini no pudo responder. Inténtalo más tarde."}`
Un mensaje que falla no se guarda en la conversación.

**GET /portadas/{isbn}**: la portada de un libro del catálogo, en JPEG (`Content-Type: image/jpeg`,
`Cache-Control: public, max-age=604800`). La API la pide a la Covers API de Open Library
(`https://covers.openlibrary.org/b/isbn/{isbn}-M.jpg?default=false`) la primera vez y la guarda en
`backend/cache_portadas/`; después la sirve de ahí sin salir a internet. Acepta el ISBN con o sin guiones. El catálogo
guarda ISBN-13; un ISBN-10 se convierte a su ISBN-13 antes de buscar el libro (`/portadas/8423307328` es lo mismo que
`/portadas/9788423307326`).
- 404 `{"detail": "No hay ningún libro con el ISBN 9780000000002"}`: el ISBN no es de ningún libro del catálogo (no se
  consulta a Open Library)
- 404 `{"detail": "Open Library no tiene portada para este libro"}`: se recuerda una semana sin volver a preguntar
- 502 `{"detail": "No se pudo descargar la portada de Open Library. Inténtalo más tarde."}`: red caída, más de 10 s de
  espera o error de Open Library. No se recuerda: la siguiente petición lo vuelve a intentar.

El front pinta siempre un marcador de posición y pone la imagen encima; si la ruta responde 404 o 502, la imagen se quita y
queda el marcador.

**El sitio** (`/`, `/index.html`, `/app.js` y `/estilos.css`) se sirve con `Cache-Control: no-cache`: el navegador
puede guardar los archivos, pero antes de usarlos pregunta si cambiaron (con el `ETag`; si no cambiaron, recibe `304`).
Así nadie se queda con un `app.js` viejo después de un cambio. Las portadas conservan su `max-age` de una semana.

## Lectores y préstamos 🔒

Todas estas rutas piden sesión de bibliotecaria; sin token responden el 401 de siempre, antes de revisar el cuerpo. En la
API se llaman **lectores**; en la base, la tabla sigue siendo `usuarios` (y la columna, `usuario_id`).

Las reglas viven en constantes de `app/prestamos.py`:

| Constante | Valor | Qué es |
|---|---|---|
| `MAXIMO_LIBROS_SIN_DEVOLVER` | 2 | Libros que un lector puede tener a la vez. No necesita devolver el primero para llevarse el segundo |
| `DIAS_DE_PRESTAMO` | 14 | El plazo. Siempre es el mismo: `POST /prestamos` no recibe fecha de entrega |
| `DIAS_PARA_AVISAR` | 3 | Un préstamo está **por vencer** cuando le faltan de 0 a 3 días |
| `LIBROS_PARA_SER_FRECUENTE` | 5 | Libros distintos devueltos para ser lector frecuente |
| `INSIGNIAS_POR_LIBROS` | 1, 5, 10, 20 | "Primer paso", "Viajero de la Comarca", "Montaraz", "Poseedor del conocimiento" |

**Un lector** (`LectorLeer`): `{"id": 7, "nombre": "Ángela Núñez", "edad": 15, "direccion": "Calle del Río 4", "grado": "Secundaria"}`.
Al darlo de alta o editarlo: `nombre` de 1 a 100 caracteres y `direccion` de 1 a 200, ninguno solo espacios ni con
caracteres nulos (`"Value error, El nombre no puede tener caracteres nulos"`, `"Value error, La dirección no puede tener
caracteres nulos"`); `edad` de 1
a 120; `grado` opcional (`null` o se omite), una de Secundaria, Preparatoria, Universidad.

**Un préstamo** (`PrestamoLeer`):

```json
{"id": 12, "libro_id": 41, "libro_nombre": "El león, la bruja y el ropero", "lector_id": 7, "lector_nombre": "Ángela Núñez",
 "fecha_inicio": "2026-12-26", "fecha_entrega": "2027-01-09", "fecha_devolucion": null,
 "vencido": false, "dias_restantes": 14, "por_vencer": false,
 "siguiente_de_la_saga": {"id": 42, "nombre": "El príncipe Caspian", "disponible": true}}
```

- `fecha_devolucion`: `null` mientras no se devuelva. Un libro sin devolver sigue prestado aunque haya pasado su entrega.
- `vencido`: no se ha devuelto y ya pasó `fecha_entrega`. `dias_restantes`: días hasta la entrega (negativo si está
  vencido, 0 si vence hoy). `por_vencer`: `dias_restantes` de 0 a 3. En un préstamo devuelto son `false`, `null` y `false`.
- `siguiente_de_la_saga`: el primer libro de la misma saga, con `numero_en_saga` mayor, que el lector **no ha leído** (no
  lo ha devuelto nunca) **ni tiene** ahora. `disponible` dice si alguien más lo tiene, sin decir quién. `null` si el libro
  no es de una saga o si ya no queda ninguno. Lo calcula el código, no la IA.

**GET /lectores**: parámetros `nombre` (hasta 100 caracteres, opcional y sin caracteres nulos), `skip` (de 0 a 1 000 000) y
`limit` (1 a 100, por omisión 10).
`nombre` busca lectores cuyo nombre **contiene** ese texto, sin distinguir mayúsculas ni acentos (igual que `titulo` en
`GET /libros`); vacío o solo espacios es como no mandarlo. Ordena por nombre. El total con el filtro va en el encabezado
`X-Total-Lectores`. Cada lector trae además `prestamos_activos` (cuántos libros tiene sin devolver) y `lector_frecuente`
(5 o más libros distintos devueltos). Se calcula en la misma consulta: no hay una consulta por cada lector.
→ `GET /lectores?nombre=angela` · `200 [{"id": 7, "nombre": "Ángela Núñez", "edad": 15, "direccion": "Calle del Río 4", "grado": "Secundaria", "prestamos_activos": 1, "lector_frecuente": false}]`
- 422: `string_too_long` en `["query", "nombre"]`; `value_error` con `"Value error, La búsqueda no puede tener caracteres
  nulos"`; y los mismos de `skip` y `limit` que en `GET /libros`

**POST /lectores**: cuerpo JSON `{"nombre": str, "edad": int, "direccion": str, "grado": str | null}`. → `201` con el
lector, incluido su `id`.
- 422 `{"type": "literal_error", "loc": ["body", "grado"], "msg": "Input should be 'Secundaria', 'Preparatoria' or 'Universidad'", "input": "Kínder", "ctx": {"expected": "'Secundaria', 'Preparatoria' or 'Universidad'"}}`
- 422 `value_error` con `"Value error, El nombre no puede ser solo espacios"` o `"Value error, La dirección no puede ser solo espacios"`
- 422 `string_too_short` / `string_too_long` en `nombre` o `direccion`; `greater_than_equal` / `less_than_equal` en `edad`

**PUT /lectores/{lector_id}**: reemplaza al lector completo; el cuerpo y las validaciones son las del POST. → `200` con el
lector.
- 404 `{"detail": "No existe un lector con id 999999"}`

**GET /lectores/{lector_id}**: el lector con sus préstamos, sus insignias y su avance en las sagas.

```json
{"id": 7, "nombre": "Ángela Núñez", "edad": 15, "direccion": "Calle del Río 4", "grado": "Secundaria",
 "prestamos_activos": 1, "lector_frecuente": false, "libros_leidos": 3,
 "insignias": ["Primer paso", "Guardián de la saga: Ejemplo"],
 "siguiente_insignia": {"nombre": "Viajero de la Comarca", "faltan": 2},
 "sagas": [{"saga": "Ejemplo", "leidos": 2, "total": 2}, {"saga": "Narnia", "leidos": 1, "total": 7}],
 "libros_que_tiene": [<PrestamoLeer>], "historial": [<PrestamoLeer>]}
```

- `libros_que_tiene`: los préstamos sin devolver, el que vence primero arriba. `historial`: los devueltos, el más reciente
  primero.
- `libros_leidos`: libros **distintos** ya devueltos (devolver dos veces el mismo cuenta uno).
- `insignias`: primero las de libros leídos (1, 5, 10 y 20), después una por cada saga terminada, en orden alfabético:
  `"Guardián de la saga: <saga>"`. Una saga está terminada cuando el lector devolvió todos sus libros que hay en el
  catálogo; si se agrega otro libro a la saga, deja de estarlo hasta que lo lea. No hay tabla de insignias: se calculan.
- `siguiente_insignia`: la próxima por libros leídos y cuántos libros le faltan; `null` si ya tiene las cuatro.
- `sagas`: el avance en cada saga **empezada** (con al menos un libro devuelto), en orden alfabético. Tener un libro sin
  devolver no la empieza.
- 404 `{"detail": "No existe un lector con id 999999"}`

**POST /prestamos**: cuerpo JSON `{"lector_id": int, "libro_id": int}`, los dos ≥ 1. Registra un préstamo desde hoy y por
14 días. → `201` con el préstamo.
Orden de revisión: 401 → 422 → 404 del lector → 404 del libro → 409 del libro → 409 del máximo.
- 422 si se manda cualquier otro campo, por ejemplo la fecha de entrega: `{"type": "extra_forbidden", "loc": ["body", "fecha_entrega"], "msg": "Extra inputs are not permitted", "input": "2030-01-01"}`
- 404 `{"detail": "No existe un lector con id 999999"}` · 404 `{"detail": "No existe un libro con id 999999"}`
- 409 `{"detail": "El libro 41 ya está prestado"}` (no dice a quién)
- 409 `{"detail": "Tranquilo, voraz lector: devuelve un tesoro al valle y podrás llevarte otro."}` (ya tiene 2 sin devolver)

**POST /prestamos/{prestamo_id}/devolucion**: sin cuerpo. Anota la fecha de hoy como `fecha_devolucion` y el libro vuelve a
estar disponible. → `200` con el préstamo.
- 404 `{"detail": "No existe un préstamo con id 999999"}`
- 409 `{"detail": "El préstamo 12 ya se devolvió"}`

**GET /prestamos**: los préstamos **sin devolver**, el que vence primero arriba. Parámetros: `vencidos` y `por_vencer`
(booleanos, por omisión `false`), `skip` y `limit` (como en `GET /libros`). `vencidos=true` deja solo los vencidos;
`por_vencer=true`, solo los que vencen en 0 a 3 días; con los dos, salen ambos grupos. El total con el filtro va en el
encabezado `X-Total-Prestamos`.
- 422 `{"type": "bool_parsing", "loc": ["query", "vencidos"], "msg": "Input should be a valid boolean, unable to interpret input", "input": "quizas"}`

**Peticiones simultáneas.** Dos peticiones a la vez no pueden saltarse las reglas: un préstamo o una devolución bloquean
primero al lector y luego al libro (`SELECT … FOR UPDATE`, siempre en ese orden), y cuentan después de tener los dos
candados. Además, la base no permite dos préstamos sin devolver del mismo libro (índice único parcial
`uq_prestamos_libro_sin_devolver`). De dos devoluciones simultáneas del mismo préstamo, una responde 200 y la otra 409.

**Privacidad.** Los datos de los lectores solo salen por estas rutas, con sesión. `GET /libros` dice si un libro está
disponible, nunca quién lo tiene, y a Gemini (el chat y el recomendador) nunca se le manda ningún dato de los lectores.
Si en el chat preguntan quién tiene un libro, Elrond responde que no puede compartir esa información y que la
bibliotecaria la consulta en El Concilio. Las fechas que recibe y dice van con palabras: «9 de enero de 2027».

*Ejemplos tomados de respuestas reales de la API sobre la base de pruebas sembrada. /openapi.json solo declara 200/201/204
y 422; los errores 400, 401, 404 y 409 salen del código (`app/api.py` y `app/seguridad.py`).*

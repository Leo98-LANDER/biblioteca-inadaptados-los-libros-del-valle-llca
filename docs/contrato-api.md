# Contrato de la API · Biblioteca Inadaptados

Base: `http://127.0.0.1:8000`. Todo es JSON en UTF-8, salvo el cuerpo de `/login`. Las rutas con 🔒 piden
`Authorization: Bearer <access_token>` (el token se obtiene en `/login` y vence a los `MINUTOS_VIGENCIA`, 30 por omisión).

## Formato de los errores

- **400, 401, 404, 409**: `{"detail": "<mensaje en español>"}`.
- **401 en rutas 🔒**: se revisa **antes** que el cuerpo. Sin token responde `{"detail": "Falta el token: inicia sesión en /login"}`
  con el encabezado `WWW-Authenticate: Bearer`. Si el token está vencido, alterado, firmado con otra clave, no trae `sub`
  (o su `sub` no es texto) o es de un correo que ya no existe, responde `{"detail": "Token inválido o vencido"}`. Nunca 500.
- **422** (validación de FastAPI/Pydantic; el `msg` viene **en inglés**):
  `{"detail": [{"type": "...", "loc": ["body"|"query"|"path", "<campo>"], "msg": "...", "input": ..., "ctx": {...}}]}`.
  `ctx` solo aparece en algunos tipos. Hay un objeto por cada campo con error.

## Endpoints

| Método | Ruta | 🔒 | Éxito | Errores |
|---|---|---|---|---|
| GET | `/salud` | no | 200 | — |
| GET | `/autores` | no | 200 | — |
| GET | `/editoriales` | no | 200 | — |
| POST | `/login` | no | 200 | 401, 422 |
| GET | `/libros` | no | 200 | 422 |
| GET | `/libros/{libro_id}` | no | 200 | 404, 422 |
| POST | `/libros` | sí | 201 | 401, 400, 422 |
| PUT | `/libros/{libro_id}` | sí | 200 | 401, 404, 400, 422 |
| DELETE | `/libros/{libro_id}` | sí | 204 | 401, 404, 409, 422 |
| POST | `/recomendaciones` | sí | 200 | 401, 422, 404, 502, 503, 504 |
| GET | `/portadas/{isbn}` | no | 200 (imagen) | 404, 502 |

**GET /** (y cualquier ruta que no esté en la tabla): no es de la API; sirve el front, los archivos de `frontend/`
(`/` → `index.html`). Un archivo que no existe responde `404 {"detail": "Not Found"}`.

**GET /salud**: comprueba que la API responde. → `200 {"mensaje": "Biblioteca Inadaptados, en línea"}`

**GET /autores** y **GET /editoriales**: listas completas, en orden alfabético por `nombre`, sin paginar. El orden es
el de la intercalación de la base (`Spanish_Mexico`): no distingue acentos ni mayúsculas, así que "Ángeles Mastretta"
va entre las A.
→ `200 [{"id": 30, "nombre": "Adolfo Bioy Casares"}, {"id": 38, "nombre": "Agatha Christie"}, …]`
→ `200 [{"id": 103, "nombre": "A&C Black"}, {"id": 32, "nombre": "Agebe"}, …]`

**POST /login**: cuerpo `application/x-www-form-urlencoded` (no JSON). Requeridos: `username` (el correo) y `password`.
Opcionales del estándar OAuth2: `grant_type` (solo `password`), `scope`, `client_id` y `client_secret`.
→ `200 {"access_token": "eyJhbGciOiJIUzI1NiIs…", "token_type": "bearer"}`
- 401 `{"detail": "Correo o contraseña incorrectos"}` (sin encabezado `WWW-Authenticate`)
- 422 si falta un campo: `{"type": "missing", "loc": ["body", "username"], "msg": "Field required", "input": null}`

**GET /libros**: parámetros de consulta: `autor_id` (entero, opcional), `titulo` (texto de hasta 200 caracteres,
opcional), `skip` (≥ 0, por omisión 0) y `limit` (de 1 a 100, por omisión 10). Ordena por `id`; los filtros se aplican
antes de `skip` y `limit`. Una página vacía es `200 []`.
`titulo` busca libros cuyo nombre **contiene** ese texto, sin distinguir mayúsculas ni acentos (también ñ/n, ü/u y ç/c):
`titulo=paramo` encuentra «Pedro Páramo», y `titulo=ÑANDU` encontraría «ñandú». `%` y `_` se buscan como letras, no como
comodines. Vacío o solo espacios es como no mandarlo. Se combina con `autor_id`: tienen que cumplirse los dos.
El encabezado `X-Total-Libros` dice cuántos libros hay en total con esos filtros, sin contar `skip` ni `limit`; con él, el
sitio calcula cuántas páginas hay (`X-Total-Libros: 200` → 20 páginas de 10). El cuerpo sigue siendo solo la lista de
libros: el total va en el encabezado para no cambiar la forma de la respuesta.
Cada libro trae también `isbn`, `categoria` y `nivel_lectura`, que pueden ser `null` (por ejemplo, en un libro dado de alta
desde el panel). `categoria` es una de: Narrativa, Fantasía, Ciencia ficción, Terror y misterio, Poesía, Teatro, Ensayo.
`nivel_lectura` es una de: Secundaria, Preparatoria, Universidad. POST y PUT no reciben estos tres campos ni los cambian.
→ `GET /libros?skip=0&limit=2` · `200 [{"id": 1, "nombre": "Pedro Páramo", "autor_id": 1, "editorial_id": 1, "isbn": "9788437502267", "categoria": "Narrativa", "nivel_lectura": "Preparatoria"}, {"id": 2, "nombre": "El llano en llamas", "autor_id": 1, "editorial_id": 1, "isbn": "9789681602079", "categoria": "Narrativa", "nivel_lectura": "Preparatoria"}]`
- 422 `limit=0`: `{"type": "greater_than_equal", "loc": ["query", "limit"], "msg": "Input should be greater than or equal to 1", "input": "0", "ctx": {"ge": 1}}`
- 422 `limit=101`: `{"type": "less_than_equal", "loc": ["query", "limit"], "msg": "Input should be less than or equal to 100", "input": "101", "ctx": {"le": 100}}`
- 422 `skip=-1`: `{"type": "greater_than_equal", "loc": ["query", "skip"], "msg": "Input should be greater than or equal to 0", "input": "-1", "ctx": {"ge": 0}}`
- 422 `autor_id=abc`: `{"type": "int_parsing", "loc": ["query", "autor_id"], "msg": "Input should be a valid integer, unable to parse string as an integer", "input": "abc"}`
- 422 `titulo` de 201 caracteres: `{"type": "string_too_long", "loc": ["query", "titulo"], "msg": "String should have at most 200 characters", "input": "xxx…", "ctx": {"max_length": 200}}`

**GET /libros/{libro_id}** → `200 {"id": 1, "nombre": "Pedro Páramo", "autor_id": 1, "editorial_id": 1, "isbn": "9788437502267", "categoria": "Narrativa", "nivel_lectura": "Preparatoria"}`
- 404 `{"detail": "No existe un libro con id 999999"}`
- 422 si `libro_id` no es entero: `"type": "int_parsing", "loc": ["path", "libro_id"]` (el mismo `msg` que arriba)

**POST /libros** 🔒: cuerpo JSON `{"nombre": str, "autor_id": int, "editorial_id": int}`. `nombre` tiene de 1 a 200
caracteres y no puede ser solo espacios; `autor_id` ≥ 1. → `201 {"nombre": "Balún Canán", "autor_id": 1, "editorial_id": 1}`.
**La respuesta no incluye el `id`**: para obtenerlo hay que volver a consultar `GET /libros`.
- 400 `{"detail": "No existe un autor con ese id: 999"}` (se revisa primero)
- 400 `{"detail": "No existe una editorial con ese id 999"}` (así, sin dos puntos)
- 422 vacío: `{"type": "string_too_short", "loc": ["body", "nombre"], "msg": "String should have at least 1 character", "input": "", "ctx": {"min_length": 1}}`
- 422 solo espacios: `{"type": "value_error", "loc": ["body", "nombre"], "msg": "Value error, El nombre no puede ser solo espacios", "input": "   ", "ctx": {"error": {}}}`
- 422 más de 200: `{"type": "string_too_long", "loc": ["body", "nombre"], "msg": "String should have at most 200 characters", "input": "…", "ctx": {"max_length": 200}}`
- 422 `autor_id: 0`: `{"type": "greater_than_equal", "loc": ["body", "autor_id"], "msg": "Input should be greater than or equal to 1", "input": 0, "ctx": {"ge": 1}}`
- 422 falta un campo: `{"type": "missing", "loc": ["body", "editorial_id"], "msg": "Field required", "input": {"nombre": "X", "autor_id": 1}}`

**PUT /libros/{libro_id}** 🔒: reemplaza el libro completo; el cuerpo y las validaciones son iguales a las del POST.
→ `200 {"nombre": "El llano en llamas (edición revisada)", "autor_id": 1, "editorial_id": 1}` (tampoco devuelve `id`).
Orden de revisión: 401 → 422 → 404 (`"No existe un libro con id 999999"`) → 400 (los mismos dos mensajes del POST).

**DELETE /libros/{libro_id}** 🔒 → `204` sin cuerpo.
- 404 `{"detail": "No existe un libro con id 999999"}` (se revisa antes que el 409)
- 409 si el libro tiene préstamos: `{"detail": "El libro 3 tiene un 1 prestamos"}`. El texto es literal tal como lo arma
  la API, con su redacción y sin acento: `"El libro {id} tiene un {n} prestamos"`.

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

*Ejemplos tomados de respuestas reales de la API sobre la base de pruebas sembrada. /openapi.json solo declara 200/201/204
y 422; los errores 400, 401, 404 y 409 salen del código (`app/api.py` y `app/seguridad.py`).*

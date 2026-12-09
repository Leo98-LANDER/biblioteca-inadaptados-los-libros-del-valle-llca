# Contrato de la API · Biblioteca Inadaptados

Base: `http://127.0.0.1:8000`. Todo es JSON en UTF-8, salvo el cuerpo de `/login`. Las rutas con 🔒 piden
`Authorization: Bearer <access_token>` (el token se obtiene en `/login` y vence a los `MINUTOS_VIGENCIA`, 30 por omisión).

## Formato de los errores

- **400, 401, 404, 409**: `{"detail": "<mensaje en español>"}`.
- **401 en rutas 🔒**: se revisa **antes** que el cuerpo. Sin token responde `{"detail": "Falta el token: inicia sesión en /login"}`
  con el encabezado `WWW-Authenticate: Bearer`. Si el token es inválido, vencido o de un correo que ya no existe, responde
  `{"detail": "Token inválido o vencido"}`.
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

**GET /** (y cualquier ruta que no esté en la tabla): no es de la API; sirve el front, los archivos de `frontend/`
(`/` → `index.html`). Un archivo que no existe responde `404 {"detail": "Not Found"}`.

**GET /salud**: comprueba que la API responde. → `200 {"mensaje": "Biblioteca Inadaptados, en línea"}`

**GET /autores** y **GET /editoriales**: listas completas, ordenadas por `id`, sin paginar.
→ `200 [{"id": 1, "nombre": "Juan Rulfo"}, {"id": 2, "nombre": "Elena Garro"}]`
→ `200 [{"id": 1, "nombre": "Fondo de Cultura Económica"}, {"id": 2, "nombre": "Joaquín Mortiz"}]`

**POST /login**: cuerpo `application/x-www-form-urlencoded` (no JSON). Requeridos: `username` (el correo) y `password`.
Opcionales del estándar OAuth2: `grant_type` (solo `password`), `scope`, `client_id` y `client_secret`.
→ `200 {"access_token": "eyJhbGciOiJIUzI1NiIs…", "token_type": "bearer"}`
- 401 `{"detail": "Correo o contraseña incorrectos"}` (sin encabezado `WWW-Authenticate`)
- 422 si falta un campo: `{"type": "missing", "loc": ["body", "username"], "msg": "Field required", "input": null}`

**GET /libros**: parámetros de consulta: `autor_id` (entero, opcional), `skip` (≥ 0, por omisión 0) y `limit` (de 1 a 100,
por omisión 10). Ordena por `id`; el filtro `autor_id` se aplica antes de `skip` y `limit`. Una página vacía es `200 []`.
→ `GET /libros?skip=0&limit=2` · `200 [{"id": 1, "nombre": "Pedro Páramo", "autor_id": 1, "editorial_id": 1}, {"id": 2, "nombre": "El llano en llamas", "autor_id": 1, "editorial_id": 1}]`
- 422 `limit=0`: `{"type": "greater_than_equal", "loc": ["query", "limit"], "msg": "Input should be greater than or equal to 1", "input": "0", "ctx": {"ge": 1}}`
- 422 `limit=101`: `{"type": "less_than_equal", "loc": ["query", "limit"], "msg": "Input should be less than or equal to 100", "input": "101", "ctx": {"le": 100}}`
- 422 `skip=-1`: `{"type": "greater_than_equal", "loc": ["query", "skip"], "msg": "Input should be greater than or equal to 0", "input": "-1", "ctx": {"ge": 0}}`
- 422 `autor_id=abc`: `{"type": "int_parsing", "loc": ["query", "autor_id"], "msg": "Input should be a valid integer, unable to parse string as an integer", "input": "abc"}`

**GET /libros/{libro_id}** → `200 {"id": 1, "nombre": "Pedro Páramo", "autor_id": 1, "editorial_id": 1}`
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

*Ejemplos tomados de respuestas reales de la API sobre la base de pruebas sembrada. /openapi.json solo declara 200/201/204
y 422; los errores 400, 401, 404 y 409 salen del código (`app/api.py` y `app/seguridad.py`).*

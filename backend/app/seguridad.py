import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import JWTError, jwt

from app.basedatos import obtener_sesion
from app.config import MAXIMO_BYTES_CONTRASENA, obtener_configuracion
from app.modelos import Bibliotecario

# config.py ya exige que la clave tenga al menos 32 caracteres.
CLAVE_SECRETA = obtener_configuracion().clave_secreta.get_secret_value()
ALGORITMO = "HS256"
MINUTOS_VIGENCIA = obtener_configuracion().minutos_vigencia

# auto_error=False para que la falta de token se responda con nuestro mensaje en español.
esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="login", auto_error=False)

def hashear(contrasena:str) -> str:
    return bcrypt.hashpw(contrasena.encode(), bcrypt.gensalt()).decode()

# bcrypt 5 lanza ValueError con más de MAXIMO_BYTES_CONTRASENA (72) bytes. config.py no deja guardar una contraseña
# más larga, así que una más larga nunca es la correcta.

def verificar_contrasena(contrasena:str, hash_guardado:str) -> bool:
    datos = contrasena.encode()
    if len(datos) > MAXIMO_BYTES_CONTRASENA:
        # Se verifica igual algo de la longitud permitida, para que tarde lo mismo, y siempre es falso.
        bcrypt.checkpw(datos[:MAXIMO_BYTES_CONTRASENA], hash_guardado.encode())
        return False
    return bcrypt.checkpw(datos,hash_guardado.encode())

# Si el correo no existe, /login igual verifica la contraseña contra este hash: así tarda lo mismo que con un
# correo que sí existe, y por el tiempo no se puede averiguar qué correos tienen cuenta. Se hashea al arrancar
# una contraseña aleatoria que nadie conoce, con el mismo costo que los hashes guardados (hashear()).
HASH_PARA_CORREOS_QUE_NO_EXISTEN = hashear(secrets.token_urlsafe(32))

def crear_token(correo:str) -> str:
    vence = datetime.now(timezone.utc) + timedelta(minutes=MINUTOS_VIGENCIA)
    return jwt.encode({"sub": correo,"exp":vence}, CLAVE_SECRETA, algorithm=ALGORITMO)

def bibliotecario_actual(
        token: str | None = Depends(esquema_oauth2),
        sesion: Session = Depends(obtener_sesion)
) -> Bibliotecario:
    if token is None:
        raise HTTPException(
            status_code=401,
            detail="Falta el token: inicia sesión en /login",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        contenido = jwt.decode(token,CLAVE_SECRETA,algorithms=[ALGORITMO])
    except JWTError:
        raise HTTPException(status_code=401, detail="Token inválido o vencido")

    # Un token bien firmado pero sin "sub" (o con algo que no es un correo) también es inválido:
    # con contenido["sub"] a secas, eso sería un KeyError y la API respondería 500.
    correo = contenido.get("sub")
    if not isinstance(correo, str) or not correo:
        raise HTTPException(status_code=401, detail="Token inválido o vencido")

    bibliotecario = sesion.query(Bibliotecario).filter_by(correo=correo).first()

    if bibliotecario is None:
        raise HTTPException(status_code=401, detail="Token inválido o vencido")

    return bibliotecario
import base64
import binascii
import hashlib
import hmac
import secrets
from functools import lru_cache


_ALGORITHM = "pbkdf2_sha256"
_ITERATIONS = 600_000
_MIN_ITERATIONS = 100_000
_MAX_ITERATIONS = 1_000_000
_SALT_LENGTH = 16
_KEY_LENGTH = 32
MIN_PASSWORD_LENGTH = 8

# Protección de autenticación. Se mantiene PBKDF2-SHA256 para no invalidar
# los hashes existentes de clientes y empleados.
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
SESSION_HOURS = 8

def hash_password(password: str) -> str:
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"La contraseña debe tener al menos {MIN_PASSWORD_LENGTH} caracteres."
        )

    return _hash_value(password)


def _hash_value(value: str) -> str:
    salt = secrets.token_bytes(_SALT_LENGTH)
    digest = hashlib.pbkdf2_hmac(
        "sha256", value.encode("utf-8"), salt, _ITERATIONS, dklen=_KEY_LENGTH
    )
    encoded_salt = base64.urlsafe_b64encode(salt).decode("ascii")
    encoded_digest = base64.urlsafe_b64encode(digest).decode("ascii")
    return f"{_ALGORITHM}${_ITERATIONS}${encoded_salt}${encoded_digest}"


def hash_security_answer(answer: str) -> str:
    """Hash de respuesta; permite respuestas cortas, pero nunca vacías."""
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("La respuesta de seguridad no puede estar vacía.")
    return _hash_value(answer)


@lru_cache(maxsize=1)
def dummy_password_hash() -> str:
    """Hash ficticio para evitar diferencias de tiempo en usuarios inexistentes."""
    return hash_password("ViajesTurismo_Dummy#2026")


def verify_password(password: str, stored_hash: str) -> bool:
    if not isinstance(password, str) or not isinstance(stored_hash, str):
        return False

    try:
        algorithm, iteration_text, encoded_salt, encoded_digest = stored_hash.split("$")
        iterations = int(iteration_text)
        if (
            algorithm != _ALGORITHM
            or not _MIN_ITERATIONS <= iterations <= _MAX_ITERATIONS
        ):
            return False

        salt = base64.b64decode(encoded_salt, altchars=b"-_", validate=True)
        expected_digest = base64.b64decode(
            encoded_digest, altchars=b"-_", validate=True
        )
        if len(salt) != _SALT_LENGTH or len(expected_digest) != _KEY_LENGTH:
            return False

        actual_digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, iterations, dklen=_KEY_LENGTH
        )
    except (ValueError, TypeError, binascii.Error):
        return False

    return hmac.compare_digest(actual_digest, expected_digest)


def hash_session_token(token: str) -> str:
    """Devuelve el SHA-256 de un token de sesión; el token plano no se persiste."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session_token() -> str:
    """Genera un token suficientemente aleatorio para una sesión."""
    return secrets.token_urlsafe(32)


def normalize_security_answer(answer: str) -> str:
    """Normaliza respuestas para evitar diferencias por mayúsculas/espacios."""
    return " ".join(answer.strip().casefold().split())

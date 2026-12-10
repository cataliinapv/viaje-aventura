from collections.abc import Callable
from importlib import import_module
from typing import cast


_auth_bash = import_module("archivos de seguridad.auth_bash")
hash_password = cast(Callable[[str], str], getattr(_auth_bash, "hash_password"))
verify_password = cast(
    Callable[[str, str], bool], getattr(_auth_bash, "verify_password")
)

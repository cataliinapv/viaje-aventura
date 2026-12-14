## Cambios realizados:
## - archivos de seguridad/auth_bash.py
##   - Se mantiene PBKDF2-SHA256.
##   - Se agregaron constantes de seguridad:
##     - 5 intentos maximos.
##     - 15 minutos de bloqueo.
##     - sesiones de 8 horas.
##   - Generacion segura de tokens.
##   - Hash SHA-256 de tokens.
##   - Hash ficticio para evitar diferencias de tiempo cuando el usuario no existe.
## - schemasa/migracion_credenciales.sql
##   - Agrega intentos_fallidos y bloqueado_hasta a clientes y empleados.
##   - Crea sesiones_autenticacion.
##   - Agrega indices, claves foraneas y validacion del propietario de la sesion.
## - login.py
##   - Bloqueo temporal por intentos incorrectos.
##   - Reinicio del contador al iniciar sesion correctamente.
##   - Creacion de sesion al autenticarse.
##   - Revocacion de sesion al cerrar sesion.
##   - Verificacion de empleados y roles activos.
##   - Uso de UTC compatible con DATETIME.
##   - Preparacion automatica de las columnas y tabla si no existen.

# Bitácora de desarrollo — Viajes Turismo

Registro cronológico de las solicitudes realizadas y de las respuestas/cambios aplicados durante el desarrollo.

## Consulta 1

**Solicitud:** Se informó que ya no era posible iniciar sesión y que en reservas se habían agregado paquetes, pero no se veían los cupos ni estaba claro si se actualizaban automáticamente.

**Respuesta:** Se revisó la lógica de reservas para distinguir servicios individuales y paquetes. Se estableció que los paquetes no tienen cupos propios: su disponibilidad se calcula con los cupos de los servicios incluidos.

## Consulta 2

**Solicitud:** Se pidió recuperar los cupos en reservas, actualizar automáticamente la disponibilidad y volver a mostrar el botón Guardar usando Tkinter.

**Respuesta:** Se ajustó la ventana Tkinter de reservas para consultar cupos por fecha, recalcular disponibilidad y mostrar las acciones de guardado según los permisos del usuario.

## Consulta 3

**Solicitud:** Aparecía el mensaje `tarifa_congelada` y no aparecía el botón verde Guardar.

**Respuesta:** Se corrigió la lectura de la tarifa congelada y se restauró el botón Guardar en el formulario de reservas.

## Consulta 4

**Solicitud:** La tarifa del paquete debía aparecer también en el campo Tarifa. Además, al guardar aparecía el signo peso y texto aunque la tarifa debía ser un entero/valor numérico.

**Respuesta:** Se separó el valor numérico utilizado internamente del formato visual. La interfaz puede mostrar `$`, `CLP` y `/día`, pero el guardado convierte el valor a decimal antes de enviarlo a MySQL.

## Consulta 5

**Solicitud:** Si se seleccionaba un paquete no debía ser obligatorio elegir un servicio; debía exigirse exactamente uno de los dos.

**Respuesta:** Se modificó la validación para aceptar servicio individual o paquete, pero no ambos ni ninguno.

## Consulta 6

**Solicitud:** Al guardar un paquete aparecía `Column 'id_servicio' cannot be null`.

**Respuesta:** Se ajustó el INSERT para permitir `id_servicio = NULL` cuando la reserva corresponde a un paquete y se mantuvo la validación de que exista un paquete válido.

## Consulta 7

**Solicitud:** Al guardar aparecía `Unknown column 'id_paquete' in 'INSERT INTO'` y se sospechó que el problema estaba en la base de datos.

**Respuesta:** Se creó la migración `migracion_paquetes_reservas.sql`, que agrega `id_paquete` a `reservas`, la clave foránea y la tabla de relación entre reservas de paquetes y sus servicios.

## Consulta 8

**Solicitud:** Se pidió una ventana para ver detalles porque el doble clic estaba dejando editar.

**Respuesta:** Se agregó el botón **Ver detalle** y una ventana de consulta independiente. El doble clic solo puede editar cuando el rol tiene permiso de edición.

## Consulta 9

**Solicitud:** El botón de detalle no aparecía y se pidió agregarlo en todos los módulos, manteniendo búsqueda y filtros.

**Respuesta:** Se agregó **Ver detalle** de forma general en los módulos y se conservaron las barras de búsqueda, filtros de estado, destinos, fechas, cupos y tarifas existentes.

## Consulta 10

**Solicitud:** Al pulsar **+ Día** se debía abrir una ventana con la fecha inicial y final del servicio/paquete, casillas para elegir días y cupos por cada fecha.

**Respuesta:** Se implementó la ventana de selección diaria. Muestra el rango permitido, la disponibilidad de cada día y un campo para indicar los cupos a reservar.

## Consulta 11

**Solicitud:** El total se multiplicaba incorrectamente por 10, se podían ingresar más cupos que los disponibles y no se mostraban claramente las fechas ni el formato requerido.

**Respuesta:** Se corrigió la fórmula para calcular tarifa diaria por cupos reales de cada fecha, se agregó validación contra disponibilidad y se mostró el formato `DD-MM-AAAA` junto con las fechas de inicio y término.

## Consulta 12

**Solicitud:** El campo Cupos por día era obligatorio aunque ya se hubieran indicado cupos dentro de **+ Día**.

**Respuesta:** El cupo base pasó a ser opcional cuando existen cupos definidos por fecha. Si se completa, funciona como valor predeterminado para las fechas seleccionadas.

## Consulta 13

**Solicitud:** Los servicios sin tarifa, destino o fechas no debían poder seleccionarse, y los servicios desactivados tampoco debían reservarse ni agregarse a paquetes.

**Respuesta:** Se agregó la validación de servicio utilizable. Se filtran servicios inactivos o incompletos en reservas y paquetes, y se incorporó la desactivación automática de servicios incompletos.

## Consulta 14

**Solicitud:** Los clientes debían tener usuario y contraseña, poder registrarse e iniciar sesión, mientras que los empleados solo podían usar cuentas creadas por el administrador.

**Respuesta:** Se agregó la selección inicial Cliente/Empleado, el registro de clientes, el login de clientes y el login de empleados. Las contraseñas se guardan como hash y los usuarios deben ser únicos.

## Consulta 15

**Solicitud:** Se pidió una opción para volver atrás desde el login.

**Respuesta:** Se agregó el botón para volver desde el login a la ventana de selección de tipo de acceso.

## Consulta 16

**Solicitud:** El botón para volver seguía sin aparecer.

**Respuesta:** Se revisó la construcción de la ventana de login y se dejó el botón de regreso visible dentro de la pantalla correspondiente.

## Consulta 17

**Solicitud:** Al registrar un cliente aparecía `Unknown column 'usuario' in 'INSERT INTO'`.

**Respuesta:** Se creó `migracion_clientes_login.sql` y la función `asegurar_esquema_acceso`, que agrega `usuario`, `password_hash` y la restricción única de usuario en `clientes`.

## Consulta 18

**Solicitud:** El cliente autenticado no debía poder cambiar el RUT, editar su reserva ni elegir libremente el estado.

**Respuesta:** El RUT se carga automáticamente y queda bloqueado. Las reservas de clientes se crean como **POR CONFIRMAR**, sin edición posterior por parte del cliente. Los empleados pueden cambiar el estado según sus permisos.

## Consulta 19

**Solicitud:** En cupos se debía mostrar información y permitir datos opcionales para cada cupo reservado.

**Respuesta:** Se agregó el botón **Editar info de cupos**, con una fila por cupo y campos opcionales de nombre, apellido y RUT/documento.

## Consulta 20

**Solicitud:** Se debía indicar cuántos cupos correspondían a menores de edad.

**Respuesta:** Se agregó el campo obligatorio de cantidad de menores. Se valida que sea un número no negativo y que no supere los cupos reservados.

## Consulta 21

**Solicitud:** Se podían agregar más cupos de los disponibles. Además, la información de los pasajeros debía guardarse en una tabla.

**Respuesta:** Se reforzó la validación de disponibilidad para todas las reservas, incluso las que están **POR CONFIRMAR**. Se creó la tabla `reservas_cupos_personas` para almacenar los datos opcionales de cada cupo.

## Consulta 22

**Solicitud:** La información de los cupos guardada no aparecía en el detalle.

**Respuesta:** Se agregó la consulta de `reservas_cupos_personas` al detalle de reservas para mostrar el nombre, apellido y documento de cada cupo registrado.

## Consulta 23

**Solicitud:** Los clientes debían poder ver servicios turísticos y paquetes, pero solo consultar y ver detalles, manteniendo búsqueda y filtros.

**Respuesta:** Se agregaron permisos de solo lectura al rol `CLIENTE` para `servicios` y `paquetes`. El cliente puede buscar, filtrar y abrir **Ver detalle**, pero no crear, editar, desactivar ni eliminar.

## Consulta 24

**Solicitud:** Se pidió crear un README con todas las instrucciones, cambios, errores, relaciones y modificaciones de base de datos.

**Respuesta:** Se creó `README.md` con instalación, configuración, permisos, reglas de reservas, relaciones entre tablas, migraciones SQL, historial de errores y comandos de verificación.

## Consulta 25

**Solicitud:** Se pidió esta bitácora separada, con cada consulta y la respuesta aplicada.

**Respuesta:** Se creó este archivo `bitacora.md` con el historial cronológico de solicitudes y soluciones.

## Consulta 26

**Solicitud:** Se entregaron las estructuras de las 16 tablas y los triggers para crear un script completo que otra persona pudiera ejecutar en otro computador.

**Respuesta:** Se creó `schemasa/script_dll.sql` con las 16 tablas, campos, índices, claves foráneas, restricciones `CHECK`, charset `utf8mb4`, roles iniciales y los 8 triggers de protección contra borrado físico.

## Consulta 27

**Solicitud:** GitHub rechazó el `push` porque detectó una clave GCP dentro de `puente_gemini.py`.

**Respuesta:** Se explicó que borrar el archivo actual no elimina la clave del historial. Se indicó revocar/regenerar la clave, eliminar el archivo del historial con `git-filter-repo`, agregarlo al `.gitignore` y volver a subir la rama reescrita. También se explicó que el remoto `origin` podía desaparecer después de reescribir la historia y cómo agregarlo nuevamente.

## Consulta 28

**Solicitud:** Se propuso agregar bloqueo por fuerza bruta y sesiones autenticadas mediante columnas de intentos, bloqueo temporal y una tabla de sesiones.

**Respuesta:** Se revisó la propuesta y se recomendó mantener el hash PBKDF2 existente en lugar de migrar inmediatamente a Argon2id. Se identificaron las dependencias, diferencias de hash y necesidades de integración con Tkinter.

## Consulta 29

**Solicitud:** Se pidió implementar la protección sin migrar las contraseñas actuales.

**Respuesta:** Se agregaron constantes y utilidades de seguridad en `archivos de seguridad/auth_bash.py`, se creó `schemasa/migracion_credenciales.sql` y se conectó `login.py` para contar intentos, bloquear durante 15 minutos, crear sesiones de 8 horas y revocarlas al cerrar sesión.

## Consulta 30

**Solicitud:** La creación de `sesiones_autenticacion` falló con el error MySQL `1901` al usar el `CHECK` del propietario.

**Respuesta:** Se eliminó ese `CHECK` porque la versión de MySQL/MariaDB no aceptaba la expresión. Se mantuvieron las claves foráneas y la validación se dejó controlada por la aplicación.

## Consulta 31

**Solicitud:** El administrador podía ver que el usuario estaba activo, pero no tenía una opción visual para desbloquear una cuenta bloqueada.

**Respuesta:** Se agregaron las columnas `Intentos` y `Bloqueado hasta` a Clientes y Usuarios, junto con el botón ADMIN **Desbloquear cuenta**. Este botón reinicia intentos, elimina el bloqueo y activa la cuenta.

## Consulta 32

**Solicitud:** Se pidió recuperación de contraseña para clientes mediante una pregunta de seguridad configurada al registrar la cuenta.

**Respuesta:** Se agregaron `pregunta_seguridad` y `respuesta_seguridad_hash` a clientes. El registro ahora permite elegir una pregunta y escribir una respuesta. El login tiene **Recuperar contraseña**, muestra la pregunta, valida la respuesta y permite establecer una contraseña nueva, reiniciar el bloqueo y revocar sesiones anteriores.

**Nota de seguridad:** No se muestra la contraseña anterior porque se almacena como hash PBKDF2 y no puede recuperarse de forma segura.

## Consulta 33

**Solicitud:** Se pidió agregar visibilidad para las contraseñas en el login.

**Respuesta:** Se agregaron controles **Mostrar contraseña** en el inicio de sesión y **Mostrar contraseñas** en el registro de clientes. Las claves permanecen ocultas por defecto.

## Consulta 34

**Solicitud:** Se preguntó si el proyecto cumplía encapsulamiento, herencia, polimorfismo y abstracción.

**Respuesta:** Se determinó que ya existían encapsulamiento práctico, abstracción mediante repositorios/configuración y polimorfismo funcional mediante callbacks y funciones CRUD. Se señaló que faltaba una herencia explícita para demostrar completamente los cuatro pilares.

## Consulta 35

**Solicitud:** Se pidió incorporar formalmente abstracción y polimorfismo.

**Respuesta:** Se creó `cruds/abstracciones.py` con:

- `ModuloCRUD`, clase abstracta;
- `ModuloCRUDFunciones`, implementación general;
- `ModuloCRUDReservas`, implementación especializada que hereda de la anterior.

`TurismoApp` ahora usa esas implementaciones para listar, crear, actualizar y eliminar módulos mediante una interfaz común.

## Consulta 36

**Solicitud:** Se pidió crear en `auditoria.py` el código necesario para descargar las vistas de las tablas en CSV.

**Respuesta:** Se implementó `cruds/auditoria.py` con exportación de filas, exportación de `Treeview` y exportación segura de tablas autorizadas. Se agregó el botón **Exportar CSV** a los módulos.

## Consulta 37

**Solicitud:** Se indicó que CSV se veía mal y se pidió guardar como Excel.

**Respuesta:** Se agregó exportación `.xlsx` con `openpyxl`, encabezados con formato, filtros automáticos, primera fila congelada y anchos de columnas ajustados. También se agregó `openpyxl` a `requirements.txt`.

## Consulta 38

**Solicitud:** Para el cliente se pidió ocultar Código y Empleado en reservas, y Código y Activo en servicios y paquetes.

**Respuesta:** Se agregó filtrado de columnas por rol. El cliente ya no ve esas columnas en la tabla, en **Ver detalle** ni en la exportación Excel. Administradores y empleados mantienen la vista completa.

## Consulta 39

**Solicitud:** Se pidió continuar esta bitácora con todo lo conversado posteriormente.

**Respuesta:** Se agregaron estas consultas desde la creación del esquema SQL hasta los cambios de seguridad, recuperación de contraseña, POO, exportación Excel y vistas restringidas para clientes.

## Archivos modificados o agregados relacionados

- `login.py`: selección de acceso, login, registro de clientes y permisos de sesión.
- `interfaz_turismo.py`: interfaz Tkinter, reservas, cupos, pasajeros, detalles, filtros y permisos.
- `cruds/crud_clientes.py`: usuarios, contraseñas y migración automática de acceso.
- `cruds/crud_reservas.py`: paquetes, cupos, menores, pasajeros y validaciones de disponibilidad.
- `cruds/crud_servicios.py`: servicios utilizables y servicios incompletos/desactivados.
- `schemasa/reglas_de_bd.sql`: reglas ampliadas del esquema.
- `schemasa/migracion_clientes_login.sql`: acceso de clientes.
- `schemasa/migracion_paquetes_reservas.sql`: reservas por paquete.
- `schemasa/migracion_menores_reservas.sql`: menores y detalles de pasajeros.
- `schemasa/migracion_info_cupos.sql`: información por cupo reservado.
- `README.md`: documentación general del sistema.


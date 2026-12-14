# Registro de pruebas manuales de Viajes Turismo.
#
# Cada caso se ejecuta abriendo `python main.py` y siguiendo los pasos.
# CORREGIDO indica un problema que se reprodujo y se solucionó.
# VERIFICAR indica un caso que conviene repetir después de cambiar MySQL o la
# configuración del entorno.

# ---------------------------------------------------------------------------
# Acceso, login y cuentas
# ---------------------------------------------------------------------------

# PM-001 | Inicio de sesión con cliente y empleado | CORREGIDO
# Pasos: abrir el programa, revisar la ventana inicial y elegir cada tipo de
# acceso por separado.
# Esperado: aparecen "Ingresar como cliente" e "Ingresar como empleado" y
# cada opción abre su login correspondiente.

# PM-002 | Volver desde el login | CORREGIDO
# Pasos: entrar al login de cliente o empleado y buscar la acción Volver.
# Esperado: Volver regresa a la selección de tipo de acceso sin cerrar toda la
# aplicación.

# PM-003 | Login con credenciales válidas de empleado | VERIFICAR
# Pasos: ingresar usuario/documento y contraseña de un empleado activo.
# Esperado: se abre la ventana principal con los permisos del rol.

# PM-004 | Login con credenciales válidas de cliente | VERIFICAR
# Pasos: ingresar usuario y contraseña de un cliente activo.
# Esperado: se abre la ventana principal en modo cliente y se muestran sus
# reservas.

# PM-005 | Registro de cliente | CORREGIDO
# Pasos: abrir el registro, ingresar RUT, usuario, nombre, apellido, correo,
# teléfono y contraseña, y guardar.
# Esperado: el cliente se crea una sola vez y la contraseña se almacena como
# hash.

# PM-006 | Usuario de cliente repetido | CORREGIDO
# Pasos: registrar un segundo cliente usando un usuario existente.
# Esperado: el sistema rechaza el registro e informa que el usuario ya existe.

# PM-007 | Bloqueo por intentos fallidos | CORREGIDO
# Pasos: ingresar varias contraseñas incorrectas hasta superar el límite.
# Esperado: la cuenta queda bloqueada temporalmente y se muestra el momento de
# desbloqueo.

# PM-008 | Desbloqueo de cuenta por administrador | CORREGIDO
# Pasos: entrar como ADMIN, abrir Clientes o Usuarios, seleccionar una cuenta
# bloqueada y pulsar Desbloquear cuenta.
# Esperado: se reinician los intentos, se elimina el bloqueo y la cuenta queda
# activa.

# PM-009 | Recuperación de contraseña de cliente | CORREGIDO
# Pasos: elegir Recuperar contraseña, responder la pregunta de seguridad y
# guardar una contraseña nueva.
# Esperado: la nueva contraseña permite iniciar sesión y las sesiones
# anteriores quedan revocadas.

# PM-010 | Mostrar u ocultar contraseña | CORREGIDO
# Pasos: usar Mostrar contraseña en login y registro.
# Esperado: la contraseña cambia entre texto visible y caracteres ocultos sin
# alterar su valor.

# ---------------------------------------------------------------------------
# RUT y datos de clientes, empleados y pasajeros
# ---------------------------------------------------------------------------

# PM-011 | RUT con formato chileno válido | CORREGIDO
# Pasos: probar 12.345.678-5, 1.234.567-4 y 9.876.543-k en registro y edición.
# Esperado: se aceptan los dos tamaños y la letra k se normaliza a K.

# PM-012 | RUT sin puntos o sin guion | CORREGIDO
# Pasos: probar 123456785, 12345678-5 y 12.345.6785.
# Esperado: el sistema rechaza el valor antes de ejecutar el INSERT o UPDATE.

# PM-013 | RUT con caracteres inválidos | CORREGIDO
# Pasos: probar letras en el cuerpo, doble dígito verificador, comas y campos
# vacíos.
# Esperado: se informa el formato requerido y el registro no se guarda.

# PM-014 | RUT repetido en otra cuenta | CORREGIDO
# Pasos: registrar o editar un cliente usando un RUT ya asociado a otra cuenta.
# Esperado: la operación se rechaza y no crea una segunda cuenta.

# PM-015 | RUT del cliente autenticado bloqueado | CORREGIDO
# Pasos: iniciar sesión como cliente y abrir el formulario de reserva.
# Esperado: el RUT aparece cargado y no permite edición.

# PM-016 | RUT opcional de pasajero | CORREGIDO
# Pasos: abrir Editar info de cupos y dejar vacío el documento de un pasajero.
# Esperado: el cupo se guarda con documento NULL.

# PM-017 | RUT inválido de pasajero | CORREGIDO
# Pasos: ingresar un documento sin puntos, sin guion o con un dígito inválido
# en un cupo.
# Esperado: se identifica el número de cupo con error y no se guarda el dato.

# ---------------------------------------------------------------------------
# Servicios, destinos, tarifas y paquetes
# ---------------------------------------------------------------------------

# PM-018 | Tarifa visible en servicios | CORREGIDO
# Pasos: crear un servicio con tarifa y abrir su detalle.
# Esperado: la tarifa se muestra con formato visual y se conserva como Decimal
# al guardar.

# PM-019 | Servicio sin tarifa, destino o fechas | CORREGIDO
# Pasos: crear o desactivar un servicio dejando incompleta una de esas partes.
# Esperado: el servicio se marca como incompleto, no aparece para reservar y
# tampoco puede agregarse a un paquete.

# PM-020 | Desactivar servicio | CORREGIDO
# Pasos: desactivar un servicio utilizado en una reserva o paquete e intentar
# seleccionarlo nuevamente.
# Esperado: el servicio inactivo queda fuera de las opciones utilizables.

# PM-021 | Crear paquete con servicios activos | CORREGIDO
# Pasos: crear un paquete y agregar servicios completos y activos.
# Esperado: el paquete guarda sus servicios y sus descuentos individuales.

# PM-022 | Paquete con servicio desactivado | CORREGIDO
# Pasos: intentar agregar al paquete un servicio desactivado o incompleto.
# Esperado: el sistema rechaza la asociación.

# PM-023 | Descuento fuera de rango | VERIFICAR
# Pasos: ingresar descuentos menores que 0 o mayores que 100 en servicio,
# paquete y relación paquete-servicio.
# Esperado: se rechaza el valor y se mantiene el rango de 0 a 100.

# PM-024 | Consulta de servicios y paquetes como cliente | CORREGIDO
# Pasos: entrar como cliente, abrir Servicios y Paquetes, buscar y aplicar
# filtros.
# Esperado: se puede consultar y abrir Ver detalle, mientras las acciones de
# crear, editar, desactivar y eliminar permanecen ocultas.

# ---------------------------------------------------------------------------
# Reservas, paquetes, fechas y cupos
# ---------------------------------------------------------------------------

# PM-025 | Reserva de servicio individual | VERIFICAR
# Pasos: seleccionar un servicio, cliente, tarifa, rango de fechas y cupos, y
# guardar.
# Esperado: se crea una reserva con el servicio seleccionado y el total
# correcto.

# PM-026 | Reserva de paquete sin servicio individual | CORREGIDO
# Pasos: seleccionar un paquete, dejar vacío el servicio individual, elegir
# fechas y guardar.
# Esperado: la reserva se guarda con id_paquete y id_servicio NULL.

# PM-027 | Selección simultánea de servicio y paquete | CORREGIDO
# Pasos: seleccionar ambos en el formulario y guardar.
# Esperado: se rechaza la operación porque debe elegirse exactamente uno.

# PM-028 | Reserva sin servicio ni paquete | CORREGIDO
# Pasos: dejar ambas opciones vacías y guardar.
# Esperado: se informa que debe seleccionarse un servicio o un paquete.

# PM-029 | Error histórico de id_servicio NULL | CORREGIDO
# Pasos: crear una reserva de paquete en una base que ya tiene la migración de
# id_paquete.
# Esperado: no aparece el error "Column id_servicio cannot be null".

# PM-030 | Error histórico de id_paquete inexistente | CORREGIDO
# Pasos: preparar la base con las migraciones pendientes y crear una reserva de
# paquete.
# Esperado: la columna id_paquete existe y el INSERT termina correctamente.

# PM-031 | Ventana + Día | CORREGIDO
# Pasos: seleccionar un servicio o paquete y pulsar + Día.
# Esperado: se muestra el rango permitido, una casilla por fecha y los cupos
# disponibles de cada día.

# PM-032 | Formato de fechas | CORREGIDO
# Pasos: ingresar fechas en el formulario y abrir la ventana + Día.
# Esperado: se informa y acepta el formato DD-MM-AAAA.

# PM-033 | Cupo base opcional | CORREGIDO
# Pasos: definir cupos en + Día y dejar vacío Cupos por día (base).
# Esperado: la reserva se puede guardar usando los cupos diarios definidos.

# PM-034 | Cupo base como valor predeterminado | CORREGIDO
# Pasos: completar Cupos por día (base), seleccionar varios días y guardar.
# Esperado: el valor base se copia a las fechas seleccionadas que no tengan un
# valor específico.

# PM-035 | Más cupos que disponibilidad | CORREGIDO
# Pasos: seleccionar una fecha con 3 cupos disponibles e ingresar 4.
# Esperado: la reserva se rechaza y no descuenta cupos.

# PM-036 | Más cupos que la capacidad del paquete | CORREGIDO
# Pasos: seleccionar un paquete cuyos servicios tienen disponibilidades
# distintas y solicitar más que el menor valor.
# Esperado: se utiliza la disponibilidad mínima entre los servicios y se
# rechaza el exceso.

# PM-037 | Total multiplicado incorrectamente | CORREGIDO
# Pasos: reservar cantidades diferentes en dos fechas y comparar tarifa por
# cupo, total diario y total final.
# Esperado: el total usa la tarifa diaria multiplicada por los cupos de cada
# fecha, sin multiplicar nuevamente por una cantidad fija.

# PM-038 | Modificación de reserva y cupos | CORREGIDO
# Pasos: editar una reserva aumentando y luego reduciendo sus cupos.
# Esperado: el servicio ajusta solo la diferencia y la reserva actual se
# excluye de su propio cálculo de disponibilidad.

# PM-039 | Reserva de cliente en estado inicial | CORREGIDO
# Pasos: crear una reserva iniciando sesión como cliente.
# Esperado: se crea como POR CONFIRMAR y el cliente no puede editar su estado.

# ---------------------------------------------------------------------------
# Menores, pasajeros, detalles y pagos
# ---------------------------------------------------------------------------

# PM-040 | Cantidad de menores | CORREGIDO
# Pasos: crear una reserva con cantidad de menores negativa, mayor que los
# cupos y dentro del rango permitido.
# Esperado: se rechazan los dos primeros valores y se acepta el último.

# PM-041 | Información opcional por cupo | CORREGIDO
# Pasos: abrir Editar info de cupos, completar nombre y apellido de algunos
# pasajeros y dejar otros campos vacíos.
# Esperado: se guarda una fila por cupo y los campos vacíos quedan NULL.

# PM-042 | Información de pasajeros en Ver detalle | CORREGIDO
# Pasos: guardar datos de pasajeros, cerrar la reserva y pulsar Ver detalle.
# Esperado: aparecen nombre, apellido y documento de cada cupo registrado.

# PM-043 | Doble clic y permisos de edición | CORREGIDO
# Pasos: hacer doble clic en un registro como cliente y como empleado con
# permisos de edición.
# Esperado: el cliente consulta el detalle y el empleado autorizado puede
# editar.

# PM-044 | Pago simulado de cliente | VERIFICAR
# Pasos: abrir una reserva POR CONFIRMAR, elegir débito o crédito y pagar el
# total.
# Esperado: se crea un pago, se genera un folio simulado y la reserva pasa a
# CONFIRMADA.

# PM-045 | Pago simulado de empleado | VERIFICAR
# Pasos: pagar una reserva como empleado usando efectivo, débito o crédito.
# Esperado: se registra id_empleado y la reserva se confirma.

# PM-046 | Pago incompleto o duplicado | VERIFICAR
# Pasos: intentar pagar un monto distinto al total y luego pagar dos veces la
# misma reserva.
# Esperado: se rechazan el monto incorrecto y el segundo pago.

# PM-047 | Ver boleta simulada | VERIFICAR
# Pasos: abrir Ver boleta en una reserva pagada y guardar el comprobante.
# Esperado: el archivo contiene folio, fecha, cliente, medio y monto, e indica
# que es un comprobante de demostración sin validez tributaria.

# ---------------------------------------------------------------------------
# Seguridad, permisos, auditoría y exportación
# ---------------------------------------------------------------------------

# PM-048 | Reserva pendiente sin pago | VERIFICAR
# Pasos: crear una reserva POR CONFIRMAR, intentar crear otra reserva para el
# mismo cliente y luego pagar la primera.
# Esperado: la deuda bloquea una nueva reserva hasta cubrir el total. Después
# del pago, la nueva reserva se puede crear.

# PM-049 | Sesión autenticada y cierre de sesión | VERIFICAR
# Pasos: iniciar sesión, cerrar la aplicación y volver a abrirla.
# Esperado: la sesión anterior se revoca y se solicita autenticación nueva.

# PM-050 | Permisos por rol | CORREGIDO
# Pasos: revisar la barra de acciones como ADMIN, SUPERVISOR, AGENTE y CLIENTE.
# Esperado: cada rol solo ve las acciones autorizadas para cada módulo.

# PM-051 | Exportación de vista | CORREGIDO
# Pasos: filtrar un módulo y usar Exportar CSV o Excel.
# Esperado: el archivo contiene las filas visibles y las columnas permitidas
# para el rol actual.

# PM-052 | Auditoría de cambio de estado | VERIFICAR
# Pasos: cambiar el estado de una reserva como empleado y abrir su detalle.
# Esperado: se registra empleado, estado anterior, estado nuevo, detalle y
# fecha del evento.

# ---------------------------------------------------------------------------
# Instalación y base de datos
# ---------------------------------------------------------------------------

# PM-053 | Preparación automática de columnas y tablas | VERIFICAR
# Pasos: ejecutar la aplicación contra una base existente que no tenga las
# columnas de login, menores o pasajeros.
# Esperado: las funciones de preparación crean las estructuras requeridas sin
# eliminar los datos existentes.

# PM-054 | Instalación desde cero | VERIFICAR
# Pasos: ejecutar schemasa/script_dll.sql en una base vacía y luego iniciar la
# aplicación.
# Esperado: se crean las 18 tablas, claves foráneas, restricciones y triggers.

# PM-055 | Protección contra borrado físico | VERIFICAR
# Pasos: intentar eliminar físicamente clientes, empleados, servicios,
# tarifas, paquetes, roles y reservas.
# Esperado: el trigger rechaza el borrado y la aplicación ofrece desactivar o
# anular el registro según corresponda.

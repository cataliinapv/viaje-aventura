# Viajes Turismo

Aplicación de escritorio desarrollada en Python y Tkinter para administrar clientes, empleados, servicios turísticos, paquetes, tarifas, destinos y reservas conectadas a MySQL.

Este documento reúne los requisitos solicitados durante el desarrollo, los errores detectados, las soluciones implementadas, las relaciones de datos y los cambios de base de datos.

## Historial de solicitudes y respuestas

1. **Inicio de sesión:** se reportó que el programa ya no permitía iniciar sesión. Se separó el acceso de clientes y empleados y se incorporó navegación para volver atrás.
2. **Paquetes en reservas:** se pidió que un paquete usara los cupos de sus servicios. Se implementó el cálculo por disponibilidad mínima de los servicios incluidos y se corrigieron las consultas de tarifa congelada.
3. **Tarifa y guardado:** se solicitó mostrar la tarifa del paquete en el campo Tarifa, recuperar el botón verde Guardar y evitar que `$`, `CLP` o textos rompieran el guardado. Se separó el formato visual del valor decimal persistido.
4. **Servicio o paquete:** se reportó que la base exigía `id_servicio` aunque se eligiera un paquete. Se ajustó la validación para exigir exactamente uno de los dos y se agregó `id_paquete` a la base.
5. **Detalles de registros:** se pidió una ventana de consulta porque el doble clic editaba. Se agregó **Ver detalle** a todos los módulos y la edición quedó controlada por permisos.
6. **Selección de días:** se solicitó que **+ Día** mostrara el rango del servicio/paquete, casillas por fecha y cupos disponibles. Se agregó la ventana de selección diaria.
7. **Cálculo y límites:** se detectó multiplicación por 10 y exceso de cupos. Se corrigió el cálculo por fecha y se bloquean solicitudes superiores a la disponibilidad real.
8. **Fechas y formato:** se pidió mostrar inicio, término y formato de ingreso. La interfaz informa el rango y usa `DD-MM-AAAA`.
9. **Cupo base opcional:** se pidió no exigir cupo base cuando ya se definieron cupos por día. El campo ahora es opcional en ese caso y funciona como valor predeterminado cuando se completa.
10. **Servicios inválidos:** se pidió desactivar servicios sin tarifa, destino o fechas, y excluirlos de reservas y paquetes. Se incorporó la validación de servicio utilizable y el filtrado de activos.
11. **Cuentas de clientes:** se pidió registro e inicio de sesión de clientes con RUT, usuario, contraseña y los datos del módulo Clientes. Se agregaron columnas, hash de contraseña y validación de usuario único.
12. **RUT y estado del cliente:** se pidió bloquear el RUT del cliente, impedir edición de su reserva y crearla como **POR CONFIRMAR**. Se aplicaron esas restricciones según rol.
13. **Menores y pasajeros:** se pidió informar menores, permitir datos opcionales por cupo y guardar esa información. Se agregaron `cantidad_menores`, `detalles_pasajeros` y `reservas_cupos_personas`, además del botón **Editar info de cupos**.
14. **Detalle de pasajeros:** se reportó que la información guardada no aparecía. Se incorporó la lectura de la tabla de cupos/personas dentro de **Ver detalle**.
15. **Consulta para clientes:** finalmente se pidió que los clientes vieran servicios y paquetes sin modificarlos, conservando búsqueda y filtros. Se agregaron permisos de solo lectura para ambos módulos.

## Inicio rápido

### Requisitos

- Python 3.10 o superior.
- MySQL con la base de datos `viajes turismo`.
- Dependencia definida en `requirements.txt`:

```bash
pip install -r requirements.txt
```

### Configuración de conexión

La conexión se configura mediante variables de entorno:

```text
MYSQL_HOST=127.0.0.1
MYSQL_USER=root
MYSQL_PASSWORD=tu_clave
MYSQL_DATABASE=viajes turismo
MYSQL_SSL_CA=C:/mysql-certs/ca-app-trust.pem
```

Para una conexión local, el certificado puede configurarse según el entorno de MySQL. Para una conexión remota se requiere contraseña y certificado SSL válidos.

### Ejecución

```bash
python main.py
```

La aplicación abre primero la selección de tipo de acceso:

- **Cliente**: puede registrarse, iniciar sesión y crear solicitudes de reserva para su propio RUT.
- **Empleado**: inicia sesión con una cuenta creada por el administrador.

## Funcionalidades implementadas

### Autenticación y acceso

- Ventana inicial para elegir si se inicia sesión como cliente o empleado.
- Login de clientes mediante nombre de usuario y contraseña.
- Login de empleados mediante usuario/documento y contraseña.
- Registro de clientes con RUT/documento, usuario, nombre, apellido, correo, teléfono, contraseña y confirmación de contraseña.
- Botón para volver desde el login a la selección de tipo de acceso.
- Las cuentas de empleados no se registran desde el login: las crea el administrador.
- Las contraseñas se almacenan como hash (`password_hash`), no como texto plano.
- Se valida que el usuario sea único y que la cuenta esté activa.

### Permisos por rol

- **ADMIN**: acceso completo a los módulos.
- **SUPERVISOR**: acceso completo a los módulos operativos.
- **AGENTE**: puede consultar servicios, paquetes y tarifas; administrar clientes y reservas según sus permisos.
- **CLIENTE**:
  - puede ver sus reservas;
  - puede crear reservas para su propio RUT;
  - puede ver servicios turísticos y paquetes;
  - conserva búsqueda, filtros y botón **Ver detalle**;
  - no puede crear, editar, desactivar ni eliminar servicios o paquetes;
  - no puede editar sus reservas después de crearlas.

### Servicios turísticos

- Se muestran los filtros existentes de búsqueda, cupos, destino, disponibilidad y tarifa.
- Los servicios sin tarifa, destino o fechas válidas no se consideran utilizables para una reserva.
- Los servicios desactivados no aparecen como opción para reservar.
- Los servicios desactivados tampoco pueden agregarse a paquetes.
- La aplicación puede desactivar automáticamente servicios incompletos mediante `desactivar_servicios_incompletos`.

### Paquetes turísticos

- Un paquete utiliza la tarifa y los cupos de sus servicios asociados.
- El paquete no tiene cupos independientes: su disponibilidad diaria corresponde al menor cupo disponible entre sus servicios.
- Solo se pueden asociar servicios activos y utilizables.
- La tarifa del paquete se muestra también en el campo **Tarifa** de la reserva.
- Clientes y empleados pueden consultar paquetes con búsqueda, filtros y **Ver detalle**, respetando sus permisos.

### Reservas

- Se debe elegir exactamente uno: servicio individual o paquete turístico.
- Si se elige un paquete, no es obligatorio elegir un servicio individual.
- El RUT del cliente autenticado queda cargado automáticamente y bloqueado para edición.
- Las reservas creadas por clientes quedan automáticamente en estado **POR CONFIRMAR**.
- Un empleado puede cambiar posteriormente el estado según sus permisos.
- El botón verde **Guardar** está disponible en la ventana de creación/edición cuando el rol tiene permiso.
- El precio se conserva como valor numérico decimal internamente. Los símbolos `$`, `CLP` y separadores solo se usan para mostrarlo en pantalla.
- La validación acepta valores monetarios mostrados como `$ 28.750 CLP/día` sin intentar guardarlos como texto.
- El total se calcula como tarifa diaria multiplicada por los cupos solicitados en cada fecha seleccionada. No se multiplica nuevamente por una cantidad fija.
- No se permite solicitar más cupos que los realmente disponibles.
- La validación de cupos se aplica incluso cuando la reserva está **POR CONFIRMAR**, evitando sobreventa.

### Pago y boleta simulados

Al crear una reserva se puede registrar un pago simulado o elegir pagar después. Los clientes pueden elegir débito o crédito; los empleados también pueden seleccionar efectivo. No se solicita número de tarjeta, CVV ni otros datos bancarios, y no se realiza un cobro real.

Cada pago crea una boleta de demostración con folio, fecha, cliente, medio y monto. Se puede consultar con **Ver boleta** en una reserva confirmada y guardar como archivo de texto. La boleta indica expresamente que no tiene validez tributaria y que no se envía al SII.

Una reserva sin pago queda **POR CONFIRMAR**. Al registrar el pago simulado completo, solamente esa reserva pasa a **CONFIRMADA**. Una reserva no puede confirmarse ni finalizarse sin un pago registrado por el monto correspondiente. Si se paga después de crearla, se utiliza **Pagar**. Las reservas antiguas no reciben pagos retroactivos: se deben revisar individualmente.

Mientras un cliente tenga alguna reserva **POR CONFIRMAR** cuyo pago no cubra el total, no se puede crear otra reserva para ese cliente, ni desde su cuenta ni desde la de un empleado. El cliente aún puede iniciar sesión y usar **Pagar**. Una reserva pendiente ya pagada no bloquea una nueva reserva; se puede seleccionar y confirmar usando el pago existente, sin volver a pagarlo. Las canceladas tampoco se consideran deuda para esta regla.

La tabla `pagos_reserva` se prepara al iniciar la aplicación si el usuario de MySQL tiene permisos de creación. Para una instalación existente también se puede ejecutar una vez `schemasa/migracion_pagos_simulados.sql`. En una base nueva, `schemasa/script_dll.sql` ya incluye la tabla.

### Selección de fechas y cupos

- Las fechas se registran en formato `DD-MM-AAAA`.
- Al seleccionar un servicio o paquete se muestran sus fechas de inicio y término disponibles.
- El botón **+ Día** abre una ventana con el rango permitido.
- Esa ventana permite marcar los días específicos que se desean reservar.
- Cada día muestra los cupos disponibles y permite indicar cuántos cupos reservar.
- El campo **Cupos por día (base)** es opcional cuando ya se definieron cupos en la ventana **+ Día**.
- Si se completa el cupo base, se aplica automáticamente a las fechas seleccionadas.
- El sistema valida cada fecha contra la disponibilidad del servicio o, en caso de paquete, contra el menor cupo de sus servicios.

### Información de pasajeros y menores

- Se solicita obligatoriamente cuántos de los cupos corresponden a menores de edad.
- La cantidad de menores no puede ser negativa ni superar el número de cupos reservados.
- Los datos de pasajeros son opcionales.
- El botón **Editar info de cupos** permite registrar, para cada cupo:
  - nombre;
  - apellido;
  - RUT/documento.
- Los tres datos pueden quedar vacíos.
- La información se guarda por reserva y por cupo, y aparece en **Ver detalle**.

### Visualización y detalles

- Todos los módulos cuentan con botón **Ver detalle**.
- El doble clic conserva el comportamiento de edición solo cuando el rol tiene permiso de edición.
- Para clientes, servicios y paquetes son de solo lectura: se mantienen búsqueda, filtros y detalle sin botones de modificación.
- El detalle de una reserva incluye fechas, cupos, tarifa, estado, cantidad de menores y pasajeros registrados.

## Relaciones principales de datos

```text
clientes 1 ─── N reservas
empleados 1 ─── N reservas (empleado que registra o gestiona)
roles 1 ─── N empleados

tarifas 1 ─── N servicios_turisticos
servicios_turisticos N ─── N destinos
servicios_turisticos N ─── N paquetes_turisticos

servicios_turisticos 1 ─── N servicios_turisticos_cupos_fecha
reservas 1 ─── N reservas_cupos_fecha
reservas 1 ─── N reservas_cupos_personas
reservas N ─── N servicios_turisticos (cuando la reserva corresponde a un paquete)
```

Reglas importantes:

1. Una reserva referencia al cliente mediante `id_cliente`.
2. Una reserva puede referenciar un servicio individual o un paquete, pero no ambos al mismo tiempo.
3. Las reservas de paquetes se relacionan con los servicios incluidos mediante `reservas_paquetes_servicios`.
4. La disponibilidad de un paquete se calcula a partir de `servicios_turisticos_cupos_fecha` y se toma el mínimo disponible.
5. Los cupos reservados por fecha se guardan en `reservas_cupos_fecha`.
6. Los datos opcionales de cada pasajero/cupo se guardan en `reservas_cupos_personas`.

## Cambios de base de datos

Los scripts se encuentran en `schemasa/`.

### Esquema general y reglas

`schemasa/script_dll.sql` contiene el esquema completo. Para una instalación nueva ya consolida las reglas de `reglas_de_bd.sql`, las migraciones de clientes/paquetes/menores/cupos y los 8 triggers entregados en `trigers.csv`.

`schemasa/reglas_de_bd.sql` se conserva como histórico de cambios incrementales para bases antiguas.

Entre las reglas incluidas se encuentran:

- códigos UUID únicos para entidades principales;
- estados activo/inactivo;
- fechas de disponibilidad;
- tarifas y descuentos;
- cupos por fecha;
- relación muchos-a-muchos entre servicios y destinos;
- relación muchos-a-muchos entre paquetes y servicios;
- relación de reservas con servicios o paquetes.

### Migraciones agregadas

#### `migracion_clientes_login.sql`

Agrega a `clientes`:

- `usuario VARCHAR(80)`;
- `password_hash VARCHAR(255)`;
- restricción única `uq_clientes_usuario`.

#### `migracion_paquetes_reservas.sql`

Agrega la relación entre reservas, paquetes y servicios:

- `id_paquete` en `reservas`;
- tabla `reservas_paquetes_servicios`;
- claves foráneas e índices necesarios.

#### `migracion_menores_reservas.sql`

Agrega a `reservas`:

- `cantidad_menores INT UNSIGNED NOT NULL DEFAULT 0`;
- `detalles_pasajeros TEXT NULL`.

#### `migracion_info_cupos.sql`

Crea `reservas_cupos_personas`, con una fila por cupo reservado:

- `id_reserva`;
- `numero_cupo`;
- `nombre` opcional;
- `apellido` opcional;
- `documento` opcional.

La combinación de reserva y número de cupo es única.

### Preparación automática al iniciar

`login.py` llama a:

- `crud_clientes.asegurar_esquema_acceso(...)`;
- `crud_reservas.asegurar_esquema_datos_pasajeros(...)`.

Estas funciones verifican y crean las columnas/tablas de acceso de clientes y de información de pasajeros cuando corresponde. Para una instalación limpia se recomienda ejecutar igualmente los scripts SQL de migración y revisar las claves foráneas en MySQL.

## Errores reportados y correcciones

Durante la conversación se reportaron los siguientes problemas:

| Problema observado | Corrección aplicada |
|---|---|
| No aparecían cupos al reservar y mostraba `tarifa_congelada`. | Se ajustó la consulta de tarifa y disponibilidad para servicios y paquetes. |
| No aparecía el botón verde Guardar. | Se restauró la acción de guardado y se mostró según permisos del rol. |
| La tarifa aparecía con `$`, `CLP` o texto y fallaba como decimal. | Se separó el valor numérico interno del formato visual. |
| Se exigía servicio aunque se hubiera elegido paquete. | Se permite elegir servicio o paquete, exactamente uno. |
| Error `Column id_servicio cannot be null`. | Se corrigió el guardado para reservas de paquete sin servicio individual. |
| Error `Unknown column id_paquete in INSERT INTO`. | Se agregó `id_paquete` y la relación de paquetes en la base de datos. |
| El total se multiplicaba incorrectamente por 10. | Se corrigió el cálculo para usar los cupos reales por fecha. |
| Se podían ingresar más cupos que los disponibles. | Se agregó validación contra disponibilidad diaria y disponibilidad mínima del paquete. |
| Se exigía siempre el cupo base. | El cupo base ahora es opcional si se seleccionaron días y cupos en **+ Día**. |
| No se mostraban fechas del servicio/paquete. | Se muestran inicio, término y formato esperado `DD-MM-AAAA`. |
| Servicios incompletos podían reservarse o agregarse a paquetes. | Se filtran y desactivan servicios sin tarifa, destino o fechas válidas. |
| El login no tenía selección cliente/empleado ni volver atrás. | Se agregó selector inicial, login separado y botón de regreso. |
| No se podía guardar un cliente por `Unknown column 'usuario'`. | Se agregó la migración y la preparación automática de columnas de acceso. |
| El cliente podía editar su RUT o estado de reserva. | El RUT queda bloqueado y las reservas de cliente nacen como **POR CONFIRMAR**. |
| No se podía ver la información de pasajeros/cupos. | Se creó tabla por cupo y se incorporó al detalle de la reserva. |
| El doble clic editaba registros cuando solo se necesitaba consultar. | La edición queda protegida por permisos y se agregó **Ver detalle** en todos los módulos. |

## Archivos principales

- `main.py`: punto de entrada.
- `login.py`: selección de acceso, login, registro de clientes y arranque de la aplicación.
- `interfaz_turismo.py`: interfaz Tkinter, módulos, filtros, permisos, reservas y ventanas de detalle.
- `conexion.py`: conexión MySQL con SSL.
- `cruds/`: operaciones de clientes, usuarios, servicios, paquetes, reservas y demás entidades.
- `schemasa/`: esquema y migraciones SQL.

## Verificación

La sintaxis de los módulos principales se puede comprobar con:

```bash
python -m py_compile interfaz_turismo.py login.py cruds/crud_clientes.py cruds/crud_reservas.py cruds/crud_servicios.py
```

Las pruebas existentes pueden ejecutarse con:

```bash
pytest
```

Las pruebas que requieren MySQL deben ejecutarse con una base configurada y con credenciales válidas.

## Recomendaciones de instalación de base de datos

1. Para una base nueva, ejecutar únicamente `schemasa/script_dll.sql`.
2. Para una base antigua, aplicar `schemasa/reglas_de_bd.sql` y las migraciones pendientes, verificando antes qué columnas y restricciones ya existen.
3. `migracion_paquetes_reservas.sql` ya incluye las columnas de menores y detalles de pasajeros. Si se ejecuta ese archivo, no ejecutar después `migracion_menores_reservas.sql`; este último es una alternativa independiente para bases que solo necesitan esas columnas.
4. Revisar que las columnas, índices y restricciones no existan previamente antes de ejecutar scripts incrementales no idempotentes.
5. Configurar las variables `MYSQL_*`.
6. Ejecutar `python main.py`.


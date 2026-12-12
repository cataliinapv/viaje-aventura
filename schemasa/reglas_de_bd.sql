--Migraciones que se hicieron con la IA conectada a MYSQL.
--1. Comentado lo que se pidio
--2. El script que entrego la ia, alterando las tablas y creando las nuevas tablas, triggers y constraints.



ALTER TABLE servicios_turisticos
    ADD COLUMN cupos_disponibles INT NULL AFTER capacidad_maxima;

UPDATE servicios_turisticos
SET cupos_disponibles = capacidad_maxima
WHERE cupos_disponibles IS NULL;

ALTER TABLE servicios_turisticos
    MODIFY COLUMN cupos_disponibles INT NOT NULL;

ALTER TABLE servicios_turisticos
    ADD COLUMN descripcion TEXT NOT NULL AFTER nombre;

ALTER TABLE servicios_turisticos
    ADD COLUMN id_tarifa INT NULL AFTER activo;

UPDATE servicios_turisticos AS s
JOIN tarifas AS t ON t.id_servicio = s.id_servicio
SET s.id_tarifa = t.id_tarifa;

ALTER TABLE tarifas
    DROP FOREIGN KEY fk_tarifa_servicio;

ALTER TABLE tarifas
    DROP COLUMN id_servicio;

ALTER TABLE servicios_turisticos
    ADD CONSTRAINT fk_servicio_tarifa
    FOREIGN KEY (id_tarifa) REFERENCES tarifas(id_tarifa)
    ON UPDATE CASCADE;

-- Códigos públicos para mostrar en la interfaz sin exponer las claves internas de la base de datos.
ALTER TABLE clientes ADD COLUMN codigo CHAR(36) NULL AFTER id_cliente;
UPDATE clientes SET codigo = UUID() WHERE codigo IS NULL;
ALTER TABLE clientes MODIFY COLUMN codigo CHAR(36) NOT NULL;
ALTER TABLE clientes ADD CONSTRAINT uq_clientes_codigo UNIQUE (codigo);

ALTER TABLE servicios_turisticos ADD COLUMN codigo CHAR(36) NULL AFTER id_servicio;
UPDATE servicios_turisticos SET codigo = UUID() WHERE codigo IS NULL;
ALTER TABLE servicios_turisticos MODIFY COLUMN codigo CHAR(36) NOT NULL;
ALTER TABLE servicios_turisticos ADD CONSTRAINT uq_servicios_codigo UNIQUE (codigo);

ALTER TABLE tarifas ADD COLUMN codigo CHAR(36) NULL AFTER id_tarifa;
UPDATE tarifas SET codigo = UUID() WHERE codigo IS NULL;
ALTER TABLE tarifas MODIFY COLUMN codigo CHAR(36) NOT NULL;
ALTER TABLE tarifas ADD CONSTRAINT uq_tarifas_codigo UNIQUE (codigo);

ALTER TABLE roles ADD COLUMN codigo CHAR(36) NULL AFTER id_rol;
UPDATE roles SET codigo = UUID() WHERE codigo IS NULL;
ALTER TABLE roles MODIFY COLUMN codigo CHAR(36) NOT NULL;
ALTER TABLE roles ADD CONSTRAINT uq_roles_codigo UNIQUE (codigo);

ALTER TABLE empleados ADD COLUMN codigo CHAR(36) NULL AFTER id_empleado;
UPDATE empleados SET codigo = UUID() WHERE codigo IS NULL;
ALTER TABLE empleados MODIFY COLUMN codigo CHAR(36) NOT NULL;
ALTER TABLE empleados ADD CONSTRAINT uq_empleados_codigo UNIQUE (codigo);

-- Conserva clientes y roles desactivándolos en vez de eliminarlos.
ALTER TABLE clientes ADD COLUMN activo BOOLEAN NOT NULL DEFAULT TRUE;
ALTER TABLE clientes
    ADD COLUMN fecha_inscripcion DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP;
ALTER TABLE clientes
    ADD COLUMN fecha_baja DATETIME NULL DEFAULT NULL;
ALTER TABLE clientes
    ADD COLUMN usuario VARCHAR(80) NULL AFTER documento,
    ADD COLUMN password_hash VARCHAR(255) NULL AFTER usuario;
ALTER TABLE clientes
    ADD CONSTRAINT uq_clientes_usuario UNIQUE (usuario);
ALTER TABLE roles ADD COLUMN activo BOOLEAN NOT NULL DEFAULT TRUE;

-- Bloquea borrados físicos: la aplicación debe conservar el historial.
CREATE TRIGGER impedir_borrado_clientes BEFORE DELETE ON clientes
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive el registro; no se permite borrar datos';
CREATE TRIGGER impedir_borrado_servicios BEFORE DELETE ON servicios_turisticos
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive el registro; no se permite borrar datos';
CREATE TRIGGER impedir_borrado_reservas BEFORE DELETE ON reservas
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Anule la reserva; no se permite borrar datos';
CREATE TRIGGER impedir_borrado_tarifas BEFORE DELETE ON tarifas
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive la tarifa; no se permite borrar datos';
CREATE TRIGGER impedir_borrado_roles BEFORE DELETE ON roles
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive el rol; no se permite borrar datos';
CREATE TRIGGER impedir_borrado_empleados BEFORE DELETE ON empleados
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive al empleado; no se permite borrar datos';

-- MODIFICADA era una reserva confirmada que tuvo cambios; se unifica con CONFIRMADA.
UPDATE reservas SET estado = 'CONFIRMADA' WHERE estado = 'MODIFICADA';

ALTER TABLE reservas
    MODIFY COLUMN estado ENUM(
        'CONFIRMADA',
        'POR CONFIRMAR',
        'CANCELADA',
        'FINALIZADA'
    ) NOT NULL DEFAULT 'CONFIRMADA';

-- Normaliza estados vacíos que se generaron antes de permitir POR CONFIRMAR.
UPDATE servicios_turisticos AS s
JOIN (
    SELECT id_servicio, SUM(cantidad_cupos) AS cupos_a_liberar
    FROM reservas
    WHERE estado = ''
    GROUP BY id_servicio
) AS pendientes ON pendientes.id_servicio = s.id_servicio
SET s.cupos_disponibles = LEAST(
    s.capacidad_maxima,
    s.cupos_disponibles + pendientes.cupos_a_liberar
);
UPDATE reservas SET estado = 'POR CONFIRMAR' WHERE estado = '';

-- El horario pertenece al servicio; elimina las fechas de vigencia de tarifas.
ALTER TABLE servicios_turisticos ADD COLUMN horario VARCHAR(255) NULL AFTER descripcion;
UPDATE servicios_turisticos SET horario = 'Sin horario' WHERE horario IS NULL;
ALTER TABLE servicios_turisticos
    MODIFY COLUMN horario VARCHAR(255) NOT NULL DEFAULT 'Sin horario';
ALTER TABLE tarifas
    DROP COLUMN horario,
    DROP CONSTRAINT chk_vigencia_valida,
    DROP COLUMN fecha_inicio_vigencia,
    DROP COLUMN fecha_fin_vigencia;

-- Rango de operación y capacidades configurables por día para cada servicio.
ALTER TABLE servicios_turisticos
    ADD COLUMN descuento_porcentaje DECIMAL(5, 2) NOT NULL DEFAULT 0
    AFTER id_tarifa;
ALTER TABLE servicios_turisticos
    ADD CONSTRAINT chk_servicio_descuento_porcentaje
    CHECK (descuento_porcentaje >= 0 AND descuento_porcentaje <= 100);

ALTER TABLE servicios_turisticos
    ADD COLUMN fecha_inicio_disponibilidad DATE NULL AFTER horario,
    ADD COLUMN fecha_fin_disponibilidad DATE NULL AFTER fecha_inicio_disponibilidad;
UPDATE servicios_turisticos
SET fecha_inicio_disponibilidad = CURDATE(),
    fecha_fin_disponibilidad = DATE_ADD(CURDATE(), INTERVAL 365 DAY)
WHERE fecha_inicio_disponibilidad IS NULL
   OR fecha_fin_disponibilidad IS NULL;
UPDATE servicios_turisticos AS s
JOIN (
    SELECT id_servicio, MAX(fecha_fin) AS ultima_reserva
    FROM reservas
    WHERE fecha_fin >= CURDATE()
    GROUP BY id_servicio
) AS r ON r.id_servicio = s.id_servicio
SET s.fecha_fin_disponibilidad = GREATEST(
    s.fecha_fin_disponibilidad,
    r.ultima_reserva
);
ALTER TABLE servicios_turisticos
    MODIFY COLUMN fecha_inicio_disponibilidad DATE NOT NULL,
    MODIFY COLUMN fecha_fin_disponibilidad DATE NOT NULL;

CREATE TABLE servicios_turisticos_cupos_fecha (
    id_servicio INT NOT NULL,
    fecha DATE NOT NULL,
    cupos_maximos INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_servicio, fecha),
    CONSTRAINT fk_servicio_cupos_fecha
        FOREIGN KEY (id_servicio)
        REFERENCES servicios_turisticos(id_servicio)
        ON UPDATE CASCADE,
    CONSTRAINT chk_cupos_fecha_no_negativos CHECK (cupos_maximos >= 0)
);

-- Guarda los cupos solicitados para cada fecha de una reserva. Los registros
-- anteriores se marcan inactivos para conservar el historial sin borrarlos.
CREATE TABLE reservas_cupos_fecha (
    id_reserva INT NOT NULL,
    fecha DATE NOT NULL,
    cantidad_cupos INT UNSIGNED NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_reserva, fecha),
    CONSTRAINT fk_reserva_cupos_fecha
        FOREIGN KEY (id_reserva)
        REFERENCES reservas(id_reserva)
        ON UPDATE CASCADE,
    CONSTRAINT chk_reserva_cupos_fecha_positivos CHECK (cantidad_cupos > 0)
);

CREATE TABLE reservas_cupos_personas (
    id_reserva INT NOT NULL,
    numero_cupo INT UNSIGNED NOT NULL,
    nombre VARCHAR(100) NULL,
    apellido VARCHAR(100) NULL,
    documento VARCHAR(40) NULL,
    PRIMARY KEY (id_reserva, numero_cupo),
    CONSTRAINT fk_reserva_cupo_persona
        FOREIGN KEY (id_reserva) REFERENCES reservas(id_reserva)
        ON UPDATE CASCADE ON DELETE CASCADE
);

-- Catálogo de destinos y destinos que forman cada paquete turístico.
CREATE TABLE destinos (
    id_destino INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    nombre VARCHAR(150) NOT NULL,
    descripcion TEXT NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_destino),
    CONSTRAINT uq_destinos_codigo UNIQUE (codigo)
);

CREATE TABLE servicios_destinos (
    id_servicio INT NOT NULL,
    id_destino INT NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    cupos_maximos INT UNSIGNED NOT NULL,
    costo_diario_por_persona DECIMAL(12, 2) NOT NULL DEFAULT 0,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_servicio, id_destino),
    CONSTRAINT fk_servicios_destinos_servicio
        FOREIGN KEY (id_servicio)
        REFERENCES servicios_turisticos(id_servicio)
        ON UPDATE CASCADE,
    CONSTRAINT fk_servicios_destinos_destino
        FOREIGN KEY (id_destino)
        REFERENCES destinos(id_destino)
        ON UPDATE CASCADE,
    CONSTRAINT chk_servicios_destinos_fechas CHECK (fecha_fin >= fecha_inicio),
    CONSTRAINT chk_servicios_destinos_cupos CHECK (cupos_maximos > 0),
    CONSTRAINT chk_servicios_destinos_costo CHECK (costo_diario_por_persona >= 0)
);

-- La tarifa por persona/día del paquete es la tarifa asignada al servicio.
UPDATE servicios_destinos AS sd
JOIN servicios_turisticos AS s ON s.id_servicio = sd.id_servicio
JOIN tarifas AS t ON t.id_tarifa = s.id_tarifa
SET sd.costo_diario_por_persona = t.precio_por_dia
WHERE sd.activo = TRUE;

CREATE TRIGGER impedir_borrado_destinos BEFORE DELETE ON destinos
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Inhabilite el destino; no se permite borrar datos';

-- Catálogo de paquetes: cada paquete agrupa servicios con descuentos propios
-- y un descuento adicional aplicable al total.
CREATE TABLE paquetes_turisticos (
    id_paquete INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    nombre VARCHAR(180) NOT NULL,
    descripcion TEXT NOT NULL,
    descuento_porcentaje DECIMAL(5, 2) NOT NULL DEFAULT 0,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_paquete),
    CONSTRAINT uq_paquetes_turisticos_codigo UNIQUE (codigo),
    CONSTRAINT chk_paquete_descuento CHECK (
        descuento_porcentaje >= 0 AND descuento_porcentaje <= 100
    )
);

CREATE TABLE paquetes_turisticos_servicios (
    id_paquete INT NOT NULL,
    id_servicio INT NOT NULL,
    descuento_porcentaje DECIMAL(5, 2) NOT NULL DEFAULT 0,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_paquete, id_servicio),
    CONSTRAINT fk_paquete_servicios_paquete
        FOREIGN KEY (id_paquete) REFERENCES paquetes_turisticos(id_paquete)
        ON UPDATE CASCADE,
    CONSTRAINT fk_paquete_servicios_servicio
        FOREIGN KEY (id_servicio) REFERENCES servicios_turisticos(id_servicio)
        ON UPDATE CASCADE,
    CONSTRAINT chk_paquete_servicio_descuento CHECK (
        descuento_porcentaje >= 0 AND descuento_porcentaje <= 100
    )
);

ALTER TABLE reservas
    DROP FOREIGN KEY fk_reserva_servicio,
    DROP FOREIGN KEY fk_reserva_tarifa,
    MODIFY COLUMN id_servicio INT NULL,
    MODIFY COLUMN id_tarifa INT NULL,
    ADD COLUMN id_paquete INT NULL AFTER id_tarifa,
    ADD COLUMN cantidad_menores INT UNSIGNED NOT NULL DEFAULT 0,
    ADD COLUMN detalles_pasajeros TEXT NULL,
    ADD CONSTRAINT fk_reserva_servicio
        FOREIGN KEY (id_servicio) REFERENCES servicios_turisticos(id_servicio)
        ON UPDATE CASCADE,
    ADD CONSTRAINT fk_reserva_tarifa
        FOREIGN KEY (id_tarifa) REFERENCES tarifas(id_tarifa)
        ON UPDATE CASCADE,
    ADD CONSTRAINT fk_reserva_paquete
        FOREIGN KEY (id_paquete) REFERENCES paquetes_turisticos(id_paquete)
        ON UPDATE CASCADE;

CREATE TABLE reservas_paquetes_servicios (
    id_reserva INT NOT NULL,
    id_servicio INT NOT NULL,
    tarifa_diaria_congelada DECIMAL(12, 2) NOT NULL,
    descuento_porcentaje DECIMAL(5, 2) NOT NULL DEFAULT 0,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_reserva, id_servicio),
    CONSTRAINT fk_reserva_paquete_servicios_reserva
        FOREIGN KEY (id_reserva) REFERENCES reservas(id_reserva)
        ON UPDATE CASCADE,
    CONSTRAINT fk_reserva_paquete_servicios_servicio
        FOREIGN KEY (id_servicio) REFERENCES servicios_turisticos(id_servicio)
        ON UPDATE CASCADE,
    CONSTRAINT chk_reserva_paquete_servicio_descuento CHECK (
        descuento_porcentaje >= 0 AND descuento_porcentaje <= 100
    )
);

CREATE TRIGGER impedir_borrado_paquetes BEFORE DELETE ON paquetes_turisticos
FOR EACH ROW SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Inhabilite el paquete; no se permite borrar datos';

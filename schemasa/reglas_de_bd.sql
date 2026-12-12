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

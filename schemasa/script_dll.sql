-- ================================================================
-- Viajes Turismo - esquema completo de base de datos
-- ================================================================
-- Crea una instalación nueva y vacía, con tablas, índices,
-- claves foráneas, restricciones y triggers de protección.
-- No contiene datos de producción ni contraseñas.
-- Compatible con MySQL 8.0 Workbench, ESTO ESTA HECHO PARA QUE PUEDA
-- INSTALAR EN MYSQL TAMBIEN EL ESQUEMA Y VER QUE FUNCIONA CON EL CODIGO
-- DE PYTHON.
-- ================================================================

CREATE DATABASE IF NOT EXISTS `viajes turismo`
    CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `viajes turismo`;

CREATE TABLE IF NOT EXISTS roles (
    id_rol INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    nombre_rol VARCHAR(30) NOT NULL,
    descripcion VARCHAR(150) NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_rol),
    UNIQUE KEY nombre_rol (nombre_rol),
    UNIQUE KEY uq_roles_codigo (codigo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS clientes (
    id_cliente INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    documento VARCHAR(30) NOT NULL,
    usuario VARCHAR(80) NULL,
    password_hash VARCHAR(255) NULL,
    nombre VARCHAR(60) NOT NULL,
    apellido VARCHAR(60) NOT NULL,
    correo VARCHAR(120) NOT NULL,
    telefono VARCHAR(30) NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    fecha_inscripcion DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    fecha_baja DATETIME NULL DEFAULT NULL,
    intentos_fallidos INT NOT NULL DEFAULT 0,
    bloqueado_hasta DATETIME NULL DEFAULT NULL,
    pregunta_seguridad VARCHAR(255) NULL,
    respuesta_seguridad_hash VARCHAR(255) NULL,
    PRIMARY KEY (id_cliente),
    UNIQUE KEY documento (documento),
    UNIQUE KEY uq_clientes_codigo (codigo),
    UNIQUE KEY uq_clientes_usuario (usuario)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS empleados (
    id_empleado INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    documento VARCHAR(30) NOT NULL,
    nombre VARCHAR(60) NOT NULL,
    apellido VARCHAR(60) NOT NULL,
    usuario VARCHAR(50) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    id_rol INT NOT NULL DEFAULT 2,
    rol ENUM('ADMIN', 'AGENTE', 'SUPERVISOR') NOT NULL DEFAULT 'AGENTE',
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    intentos_fallidos INT NOT NULL DEFAULT 0,
    bloqueado_hasta DATETIME NULL DEFAULT NULL,
    PRIMARY KEY (id_empleado),
    UNIQUE KEY documento (documento),
    UNIQUE KEY usuario (usuario),
    UNIQUE KEY uq_empleados_codigo (codigo),
    KEY fk_empleado_rol (id_rol),
    CONSTRAINT fk_empleado_rol FOREIGN KEY (id_rol)
        REFERENCES roles (id_rol) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS sesiones_autenticacion (
    id_sesion INT NOT NULL AUTO_INCREMENT,
    tipo_usuario ENUM('EMPLEADO', 'CLIENTE') NOT NULL,
    id_empleado INT NULL,
    id_cliente INT NULL,
    token_hash CHAR(64) NOT NULL,
    expira_en DATETIME NOT NULL,
    revocada BOOLEAN NOT NULL DEFAULT FALSE,
    creado_en DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_sesion),
    UNIQUE KEY uq_sesion_token_hash (token_hash),
    KEY fk_sesion_empleado (id_empleado),
    KEY fk_sesion_cliente (id_cliente),
    KEY idx_sesiones_expiracion (expira_en, revocada),
    CONSTRAINT fk_sesion_empleado FOREIGN KEY (id_empleado)
        REFERENCES empleados (id_empleado) ON UPDATE CASCADE,
    CONSTRAINT fk_sesion_cliente FOREIGN KEY (id_cliente)
        REFERENCES clientes (id_cliente) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS destinos (
    id_destino INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    nombre VARCHAR(150) NOT NULL,
    descripcion TEXT NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_destino),
    UNIQUE KEY uq_destinos_codigo (codigo)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS tarifas (
    id_tarifa INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    temporada VARCHAR(50) NOT NULL,
    precio_por_dia DECIMAL(10,2) NOT NULL,
    activa BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_tarifa),
    UNIQUE KEY uq_tarifas_codigo (codigo),
    CONSTRAINT chk_precio_positivo CHECK (precio_por_dia > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS servicios_turisticos (
    id_servicio INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    nombre VARCHAR(150) NOT NULL,
    descripcion TEXT NOT NULL,
    horario VARCHAR(255) NOT NULL DEFAULT 'Sin horario',
    fecha_inicio_disponibilidad DATE NOT NULL,
    fecha_fin_disponibilidad DATE NOT NULL,
    capacidad_maxima INT NOT NULL,
    cupos_disponibles INT NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    id_tarifa INT NULL,
    descuento_porcentaje DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    PRIMARY KEY (id_servicio),
    UNIQUE KEY uq_servicios_turisticos_codigo (codigo),
    UNIQUE KEY uq_servicios_codigo (codigo),
    KEY fk_servicio_tarifa (id_tarifa),
    CONSTRAINT fk_servicio_tarifa FOREIGN KEY (id_tarifa)
        REFERENCES tarifas (id_tarifa) ON UPDATE CASCADE,
    CONSTRAINT chk_capacidad_positiva CHECK (capacidad_maxima > 0),
    CONSTRAINT chk_servicio_descuento_porcentaje CHECK (
        descuento_porcentaje >= 0 AND descuento_porcentaje <= 100
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS servicios_turisticos_cupos_fecha (
    id_servicio INT NOT NULL,
    fecha DATE NOT NULL,
    cupos_maximos INT UNSIGNED NOT NULL,
    PRIMARY KEY (id_servicio, fecha),
    CONSTRAINT fk_servicio_cupos_fecha FOREIGN KEY (id_servicio)
        REFERENCES servicios_turisticos (id_servicio) ON UPDATE CASCADE,
    CONSTRAINT chk_cupos_fecha_no_negativos CHECK (cupos_maximos >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS servicios_destinos (
    id_servicio INT NOT NULL,
    id_destino INT NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    cupos_maximos INT UNSIGNED NOT NULL DEFAULT 0,
    costo_diario_por_persona DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_servicio, id_destino),
    KEY fk_servicios_destinos_destino (id_destino),
    CONSTRAINT fk_servicios_destinos_destino FOREIGN KEY (id_destino)
        REFERENCES destinos (id_destino) ON UPDATE CASCADE,
    CONSTRAINT fk_servicios_destinos_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios_turisticos (id_servicio) ON UPDATE CASCADE,
    CONSTRAINT chk_servicios_destinos_fechas CHECK (fecha_fin >= fecha_inicio),
    CONSTRAINT chk_servicios_destinos_costo CHECK (costo_diario_por_persona >= 0),
    CONSTRAINT chk_servicios_destinos_cupos CHECK (cupos_maximos > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS paquetes_turisticos (
    id_paquete INT NOT NULL AUTO_INCREMENT,
    codigo CHAR(36) NOT NULL,
    nombre VARCHAR(180) NOT NULL,
    descripcion TEXT NOT NULL,
    descuento_porcentaje DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_paquete),
    UNIQUE KEY uq_paquetes_turisticos_codigo (codigo),
    CONSTRAINT chk_paquete_descuento CHECK (
        descuento_porcentaje >= 0 AND descuento_porcentaje <= 100
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS paquetes_turisticos_servicios (
    id_paquete INT NOT NULL,
    id_servicio INT NOT NULL,
    descuento_porcentaje DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_paquete, id_servicio),
    KEY fk_paquete_servicios_servicio (id_servicio),
    CONSTRAINT fk_paquete_servicios_paquete FOREIGN KEY (id_paquete)
        REFERENCES paquetes_turisticos (id_paquete) ON UPDATE CASCADE,
    CONSTRAINT fk_paquete_servicios_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios_turisticos (id_servicio) ON UPDATE CASCADE,
    CONSTRAINT chk_paquete_servicio_descuento CHECK (
        descuento_porcentaje >= 0 AND descuento_porcentaje <= 100
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS reservas (
    id_reserva INT NOT NULL AUTO_INCREMENT,
    codigo_trazabilidad CHAR(36) NOT NULL,
    id_cliente INT NOT NULL,
    id_servicio INT NULL,
    id_tarifa INT NULL,
    id_paquete INT NULL,
    id_empleado INT NOT NULL,
    fecha_inicio DATE NOT NULL,
    fecha_fin DATE NOT NULL,
    cantidad_cupos INT NOT NULL,
    tarifa_congelada DECIMAL(10,2) NOT NULL,
    total_calculado DECIMAL(12,2) NOT NULL,
    estado ENUM('CONFIRMADA', 'POR CONFIRMAR', 'CANCELADA', 'FINALIZADA')
        NOT NULL DEFAULT 'CONFIRMADA',
    fecha_creacion TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cantidad_menores INT UNSIGNED NOT NULL DEFAULT 0,
    detalles_pasajeros TEXT NULL,
    PRIMARY KEY (id_reserva),
    UNIQUE KEY codigo_trazabilidad (codigo_trazabilidad),
    KEY fk_reserva_cliente (id_cliente),
    KEY fk_reserva_tarifa (id_tarifa),
    KEY fk_reserva_empleado (id_empleado),
    KEY idx_solapamiento_estadia (id_servicio, estado, fecha_inicio, fecha_fin),
    KEY fk_reserva_paquete (id_paquete),
    CONSTRAINT fk_reserva_cliente FOREIGN KEY (id_cliente)
        REFERENCES clientes (id_cliente) ON UPDATE CASCADE,
    CONSTRAINT fk_reserva_empleado FOREIGN KEY (id_empleado)
        REFERENCES empleados (id_empleado) ON UPDATE CASCADE,
    CONSTRAINT fk_reserva_paquete FOREIGN KEY (id_paquete)
        REFERENCES paquetes_turisticos (id_paquete) ON UPDATE CASCADE,
    CONSTRAINT fk_reserva_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios_turisticos (id_servicio) ON UPDATE CASCADE,
    CONSTRAINT fk_reserva_tarifa FOREIGN KEY (id_tarifa)
        REFERENCES tarifas (id_tarifa) ON UPDATE CASCADE,
    CONSTRAINT chk_cupos_positivos CHECK (cantidad_cupos > 0),
    CONSTRAINT chk_tarifa_congelada_positiva CHECK (tarifa_congelada > 0),
    CONSTRAINT chk_total_positivo CHECK (total_calculado > 0),
    CONSTRAINT chk_fechas_estadia CHECK (fecha_fin >= fecha_inicio)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Comprobante de demostración; no es una boleta tributaria ni se envía al SII.
CREATE TABLE IF NOT EXISTS pagos_reserva (
    id_pago INT NOT NULL AUTO_INCREMENT,
    id_reserva INT NOT NULL,
    medio_pago VARCHAR(10) NOT NULL,
    monto DECIMAL(12,2) NOT NULL,
    folio_simulado CHAR(36) NOT NULL,
    fecha_pago DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    tipo_registro VARCHAR(10) NOT NULL,
    id_empleado INT NULL,
    PRIMARY KEY (id_pago),
    UNIQUE KEY uq_pago_reserva (id_reserva),
    UNIQUE KEY uq_pago_folio (folio_simulado),
    CONSTRAINT fk_pago_reserva FOREIGN KEY (id_reserva)
        REFERENCES reservas (id_reserva) ON UPDATE CASCADE,
    CONSTRAINT fk_pago_empleado FOREIGN KEY (id_empleado)
        REFERENCES empleados (id_empleado) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS reservas_cupos_fecha (
    id_reserva INT NOT NULL,
    fecha DATE NOT NULL,
    cantidad_cupos INT UNSIGNED NOT NULL,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_reserva, fecha),
    CONSTRAINT fk_reserva_cupos_fecha FOREIGN KEY (id_reserva)
        REFERENCES reservas (id_reserva) ON UPDATE CASCADE,
    CONSTRAINT chk_reserva_cupos_fecha_positivos CHECK (cantidad_cupos > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS reservas_cupos_personas (
    id_reserva INT NOT NULL,
    numero_cupo INT UNSIGNED NOT NULL,
    nombre VARCHAR(100) NULL,
    apellido VARCHAR(100) NULL,
    documento VARCHAR(40) NULL,
    PRIMARY KEY (id_reserva, numero_cupo),
    CONSTRAINT fk_reserva_cupo_persona FOREIGN KEY (id_reserva)
        REFERENCES reservas (id_reserva) ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS cupos_asignados (
    id_cupo INT NOT NULL AUTO_INCREMENT,
    id_reserva INT NOT NULL,
    documento_pasajero VARCHAR(30) NOT NULL,
    nombre_pasajero VARCHAR(60) NOT NULL,
    apellido_pasajero VARCHAR(60) NOT NULL,
    observacion VARCHAR(255) NULL,
    PRIMARY KEY (id_cupo),
    KEY fk_cupo_reserva (id_reserva),
    CONSTRAINT fk_cupo_reserva FOREIGN KEY (id_reserva)
        REFERENCES reservas (id_reserva) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS reservas_paquetes_servicios (
    id_reserva INT NOT NULL,
    id_servicio INT NOT NULL,
    tarifa_diaria_congelada DECIMAL(12,2) NOT NULL,
    descuento_porcentaje DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (id_reserva, id_servicio),
    KEY fk_reserva_paquete_servicios_servicio (id_servicio),
    CONSTRAINT fk_reserva_paquete_servicios_reserva FOREIGN KEY (id_reserva)
        REFERENCES reservas (id_reserva) ON UPDATE CASCADE,
    CONSTRAINT fk_reserva_paquete_servicios_servicio FOREIGN KEY (id_servicio)
        REFERENCES servicios_turisticos (id_servicio) ON UPDATE CASCADE,
    CONSTRAINT chk_reserva_paquete_servicio_descuento CHECK (
        descuento_porcentaje >= 0 AND descuento_porcentaje <= 100
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS auditoria_reservas (
    id_auditoria INT NOT NULL AUTO_INCREMENT,
    id_reserva INT NOT NULL,
    id_empleado INT NOT NULL,
    estado_anterior VARCHAR(20) NULL,
    estado_nuevo VARCHAR(20) NOT NULL,
    detalle_cambio VARCHAR(255) NOT NULL,
    fecha_evento TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_auditoria),
    KEY fk_auditoria_reserva (id_reserva),
    KEY fk_auditoria_empleado (id_empleado),
    CONSTRAINT fk_auditoria_empleado FOREIGN KEY (id_empleado)
        REFERENCES empleados (id_empleado) ON UPDATE CASCADE,
    CONSTRAINT fk_auditoria_reserva FOREIGN KEY (id_reserva)
        REFERENCES reservas (id_reserva) ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Triggers incluidos en trigers.csv: bloquean borrados físicos.
DROP TRIGGER IF EXISTS impedir_borrado_clientes;
DROP TRIGGER IF EXISTS impedir_borrado_destinos;
DROP TRIGGER IF EXISTS impedir_borrado_empleados;
DROP TRIGGER IF EXISTS impedir_borrado_paquetes;
DROP TRIGGER IF EXISTS impedir_borrado_reservas;
DROP TRIGGER IF EXISTS impedir_borrado_roles;
DROP TRIGGER IF EXISTS impedir_borrado_servicios_turisticos;
DROP TRIGGER IF EXISTS impedir_borrado_tarifas;

DELIMITER //
CREATE TRIGGER impedir_borrado_clientes BEFORE DELETE ON clientes
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive el registro; no se permite borrar datos';
END//
CREATE TRIGGER impedir_borrado_destinos BEFORE DELETE ON destinos
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Inhabilite el destino; no se permite borrar datos';
END//
CREATE TRIGGER impedir_borrado_empleados BEFORE DELETE ON empleados
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive el registro; no se permite borrar datos';
END//
CREATE TRIGGER impedir_borrado_paquetes BEFORE DELETE ON paquetes_turisticos
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Inhabilite el paquete; no se permite borrar datos';
END//
CREATE TRIGGER impedir_borrado_reservas BEFORE DELETE ON reservas
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Anule la reserva; no se permite borrar datos';
END//
CREATE TRIGGER impedir_borrado_roles BEFORE DELETE ON roles
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive el registro; no se permite borrar datos';
END//
CREATE TRIGGER impedir_borrado_servicios_turisticos BEFORE DELETE ON servicios_turisticos
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive el registro; no se permite borrar datos';
END//
CREATE TRIGGER impedir_borrado_tarifas BEFORE DELETE ON tarifas
FOR EACH ROW BEGIN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Desactive la tarifa; no se permite borrar datos';
END//
DELIMITER ;

-- Roles iniciales opcionales; no se crean cuentas ni contraseñas.
INSERT IGNORE INTO roles (codigo, nombre_rol, descripcion, activo) VALUES
    (UUID(), 'ADMIN', 'Administrador del sistema', TRUE),
    (UUID(), 'AGENTE', 'Agente de reservas', TRUE),
    (UUID(), 'SUPERVISOR', 'Supervisor de operaciones', TRUE);

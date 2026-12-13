-- Protección de credenciales para "viajes turismo".
-- Ejecutar una sola vez sobre una base existente.
-- Mantiene los hashes PBKDF2 actuales; no migra contraseñas.

USE `viajes turismo`;

ALTER TABLE empleados
    ADD COLUMN IF NOT EXISTS intentos_fallidos INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS bloqueado_hasta DATETIME NULL DEFAULT NULL;

ALTER TABLE clientes
    ADD COLUMN IF NOT EXISTS intentos_fallidos INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS bloqueado_hasta DATETIME NULL DEFAULT NULL,
    ADD COLUMN IF NOT EXISTS pregunta_seguridad VARCHAR(255) NULL,
    ADD COLUMN IF NOT EXISTS respuesta_seguridad_hash VARCHAR(255) NULL;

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

-- La aplicación inserta siempre un único propietario según tipo_usuario.
-- Se omite CHECK porque algunas versiones de MySQL/MariaDB rechazan esta
-- expresión sobre columnas nullable (error 1901).

-- Limpieza opcional de sesiones expiradas/revocadas:
-- DELETE FROM sesiones_autenticacion
-- WHERE revocada = TRUE OR expira_en < UTC_TIMESTAMP();

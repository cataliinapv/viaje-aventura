
USE `viajes turismo`;

ALTER TABLE empleados
    ADD COLUMN intentos_fallidos INT NOT NULL DEFAULT 0,
    ADD COLUMN bloqueado_hasta DATETIME NULL DEFAULT NULL;

ALTER TABLE clientes
    ADD COLUMN intentos_fallidos INT NOT NULL DEFAULT 0,
    ADD COLUMN bloqueado_hasta DATETIME NULL DEFAULT NULL;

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
        REFERENCES clientes (id_cliente) ON UPDATE CASCADE,
    CONSTRAINT chk_sesion_propietario CHECK (
        (tipo_usuario = 'EMPLEADO' AND id_empleado IS NOT NULL AND id_cliente IS NULL)
        OR
        (tipo_usuario = 'CLIENTE' AND id_cliente IS NOT NULL AND id_empleado IS NULL)
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

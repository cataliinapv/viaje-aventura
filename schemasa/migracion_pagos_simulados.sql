-- Pagos y boletas de demostración: no conectan con el SII ni tienen validez tributaria.
USE `viajes turismo`;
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

-- Migracion pedida a la IA y pegada en MySQL.
-- Esta migración conserva las reservas existentes y habilita reservas por paquete.

ALTER TABLE reservas
    MODIFY COLUMN id_servicio INT NULL,
    MODIFY COLUMN id_tarifa INT NULL,
    ADD COLUMN id_paquete INT NULL AFTER id_tarifa,
    ADD COLUMN cantidad_menores INT UNSIGNED NOT NULL DEFAULT 0,
    ADD COLUMN detalles_pasajeros TEXT NULL;

ALTER TABLE reservas
    ADD CONSTRAINT fk_reserva_paquete
        FOREIGN KEY (id_paquete)
        REFERENCES paquetes_turisticos(id_paquete)
        ON UPDATE CASCADE;

CREATE TABLE IF NOT EXISTS reservas_paquetes_servicios (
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
    CONSTRAINT chk_reserva_paquete_servicio_descuento
        CHECK (descuento_porcentaje >= 0 AND descuento_porcentaje <= 100)
);

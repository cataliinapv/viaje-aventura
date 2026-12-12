-- Tabla para guardar la información de los cupos reservados por cada persona en una reserva.
-- Migracion pedida a la IA y pegada en MySQL.

CREATE TABLE IF NOT EXISTS reservas_cupos_personas (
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

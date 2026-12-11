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
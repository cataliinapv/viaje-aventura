-- Guarda la cantidad de menores y los datos opcionales de pasajeros.
-- Migracion pedida a la IA y pegada en MySQL.

ALTER TABLE reservas
    ADD COLUMN cantidad_menores INT UNSIGNED NOT NULL DEFAULT 0,
    ADD COLUMN detalles_pasajeros TEXT NULL;

-- Agrega credenciales para que los clientes puedan registrarse e iniciar sesión.
-- Migracion pedida a la IA y pegada en MySQL.


ALTER TABLE clientes
    ADD COLUMN usuario VARCHAR(80) NULL AFTER documento,
    ADD COLUMN password_hash VARCHAR(255) NULL AFTER usuario;

ALTER TABLE clientes
    ADD CONSTRAINT uq_clientes_usuario UNIQUE (usuario);

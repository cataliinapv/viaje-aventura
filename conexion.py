import os

import mysql.connector
from mysql.connector import MySQLConnection


class ReservaRepositorio:
    def __init__(
        self,
        host: str | None = None,
        user: str | None = None,
        password: str | None = None,
        database: str | None = None,
        ssl_ca: str | None = None,
    ) -> None:
        self.host = host or os.getenv("MYSQL_HOST", "localhost")
        self.user = user or os.getenv("MYSQL_USER")
        self.password = password or os.getenv("MYSQL_PASSWORD")
        self.database = database or os.getenv("MYSQL_DATABASE", "Viajes Turismo")
        self.ssl_ca = ssl_ca or os.getenv("MYSQL_SSL_CA", "C:/mysql-certs/ca.pem")

        if not self.user or not self.password:
            raise ValueError(
                "Configura MYSQL_USER y MYSQL_PASSWORD antes de conectarte."
            )
        if not self.ssl_ca:
            raise ValueError(
                "Configura MYSQL_SSL_CA con la ruta del certificado de confianza."
            )

        self.conexion: MySQLConnection = mysql.connector.connect(
            host=self.host,
            user=self.user,
            password=self.password,
            database=self.database,
            ssl_ca=self.ssl_ca,
            ssl_verify_cert=True,
            ssl_verify_identity=True,
            ssl_disabled=False,
        )

    def cerrar(self) -> None:
        if self.conexion.is_connected():
            self.conexion.close()

    def __enter__(self) -> "ReservaRepositorio":
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        self.cerrar()

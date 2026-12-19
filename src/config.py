"""Capa de configuración centralizada."""

from dataclasses import dataclass
import os
import socket


@dataclass(frozen=True)
class AppConfig:
    """Configuración inmutable de la aplicación cargada desde variables de entorno.

    Principio SOLID aplicado:
    - SRP (Single Responsibility Principle): centraliza exclusivamente la carga
      y exposición de parámetros de entorno de la aplicación y PostgreSQL.
    """

    db_host: str = "postgresql-stateful"
    db_port: int = 5432
    db_name: str = "openshift_demo"
    db_user: str = "datco_user"
    db_password: str = "RedHatDemo2026!"
    port: int = 8080
    secret_key: str = "openshift-stateful-demo-2026"
    connect_timeout: int = 3

    @classmethod
    def from_env(cls) -> "AppConfig":
        """Construye AppConfig preservando las variables y valores por defecto originales."""
        return cls(
            db_host=os.environ.get("DB_HOST", "postgresql-stateful"),
            db_port=int(os.environ.get("DB_PORT", "5432")),
            db_name=os.environ.get("DB_NAME", "openshift_demo"),
            db_user=os.environ.get("DB_USER", "datco_user"),
            db_password=os.environ.get("DB_PASSWORD", "RedHatDemo2026!"),
            port=int(os.environ.get("PORT", "8080")),
            secret_key=os.environ.get("FLASK_SECRET_KEY", "openshift-stateful-demo-2026"),
            connect_timeout=int(os.environ.get("DB_CONNECT_TIMEOUT", "3")),
        )

    @property
    def db_host_display(self) -> str:
        """Devuelve el formato host:puerto mostrado en el panel de telemetría."""
        return f"{self.db_host}:{self.db_port}"

    @staticmethod
    def get_pod_name() -> str:
        """Devuelve el nombre del Pod actual leyendo HOSTNAME con fallback al sistema."""
        return os.environ.get("HOSTNAME") or socket.gethostname()

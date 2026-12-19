"""Servicio de aplicación que coordina validaciones, lectura, escritura y salud."""

from datetime import datetime, timezone
import logging
from typing import Any, Optional

from src.config import AppConfig
from src.domain.models import PersistenceRecord
from src.interfaces.contracts import (
    IDbHealthChecker,
    IRecordReader,
    IRecordValidator,
    IRecordWriter,
)

logger = logging.getLogger(__name__)


class RecordService:
    """Orquesta las operaciones de negocio sobre los registros de persistencia.

    Principios SOLID aplicados:
    - SRP (Single Responsibility Principle): coordina casos de uso de negocio
      (dashboard, listado, alta validada y reporte de salud) sin conocer detalles
      de Flask ni de SQL.
    - OCP (Open/Closed Principle): abierto a nuevas reglas de validación mediante
      la lista inyectada `validators` sin modificar el código del servicio.
    - DIP (Dependency Inversion Principle): depende únicamente de las abstracciones
      `IRecordReader`, `IRecordWriter`, `IDbHealthChecker` e `IRecordValidator`
      inyectadas por constructor.
    """

    def __init__(
        self,
        reader: IRecordReader,
        writer: IRecordWriter,
        health_checker: IDbHealthChecker,
        validators: list[IRecordValidator],
        config: Optional[AppConfig] = None,
    ) -> None:
        self._reader = reader
        self._writer = writer
        self._health_checker = health_checker
        self._validators = list(validators)
        self._config = config or AppConfig.from_env()

    def initialize_storage(self) -> bool:
        """Inicializa la tabla de persistencia de forma tolerante a fallos en el arranque."""
        try:
            self._health_checker.ensure_schema()
            return True
        except Exception as exc:
            logger.warning("No se pudo inicializar la tabla en PostgreSQL: %s", exc)
            return False

    def list_records(self) -> list[PersistenceRecord]:
        """Devuelve la lista de registros persistidos ordenados del más reciente al más antiguo."""
        return self._reader.list_records()

    def create_record(
        self,
        client_name: str,
        technical_note: str,
        source_pod: Optional[str] = None,
    ) -> PersistenceRecord:
        """Valida los campos con todas las reglas inyectadas y persiste el nuevo registro."""
        cleaned_client = (client_name or "").strip()
        cleaned_note = (technical_note or "").strip()

        for validator in self._validators:
            validator.validate(cleaned_client, cleaned_note)

        pod = source_pod or self._config.get_pod_name()
        return self._writer.save_record(cleaned_client, cleaned_note, pod)

    def get_dashboard_state(self) -> dict[str, Any]:
        """Construye el estado completo de telemetría y registros esperado por `templates/index.html`."""
        pod_name = self._config.get_pod_name()
        db_host_display = self._config.db_host_display
        checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        try:
            records = self._reader.list_records()
            total_records = self._reader.count_records()
            return {
                "db_status": "CONNECTED",
                "db_error": None,
                "pod_name": pod_name,
                "db_host_display": db_host_display,
                "db_name": self._config.db_name,
                "total_registros": total_records,
                "registros": [record.to_template_dict() for record in records],
                "checked_at": checked_at,
            }
        except Exception as exc:
            return {
                "db_status": "ERROR",
                "db_error": str(exc).strip(),
                "pod_name": pod_name,
                "db_host_display": db_host_display,
                "db_name": self._config.db_name,
                "total_registros": 0,
                "registros": [],
                "checked_at": checked_at,
            }

    def get_health_status(self) -> dict[str, Any]:
        """Reporta el estado de salud estructurado para probes de OpenShift."""
        db_ok = self._health_checker.check_health()
        return {
            "status": "UP" if db_ok else "DEGRADED",
            "database": db_ok,
            "pod": self._config.get_pod_name(),
        }

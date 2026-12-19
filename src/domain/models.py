"""Modelos y excepciones de dominio."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any


class ValidationError(Exception):
    """Excepción de dominio lanzada cuando un registro incumple reglas de validación.

    Principio SOLID aplicado:
    - SRP (Single Responsibility Principle): representa únicamente errores de
      validación de negocio, desacoplados de la capa HTTP y de persistencia.
    """


@dataclass(frozen=True)
class PersistenceRecord:
    """Entidad de dominio que modela un registro de la tabla `registros_persistencia`.

    Principio SOLID aplicado:
    - SRP (Single Responsibility Principle): encapsula la estructura del registro
      y su transformación al formato esperado por las vistas.
    """

    id: int
    client_name: str
    technical_note: str
    source_pod: str
    created_at: datetime

    def to_template_dict(self) -> dict[str, Any]:
        """Serializa el registro conservando exactamente los campos de `templates/index.html`."""
        fecha_str = (
            self.created_at.strftime("%Y-%m-%d %H:%M:%S")
            if hasattr(self.created_at, "strftime")
            else str(self.created_at or "")
        )
        return {
            "id": self.id,
            "cliente": self.client_name or "",
            "descripcion": self.technical_note or "",
            "pod_origen": self.source_pod or "",
            "fecha": fecha_str,
        }

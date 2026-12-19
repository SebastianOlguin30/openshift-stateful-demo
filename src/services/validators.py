"""Reglas de validación extensibles para registros de persistencia."""

from typing import Optional
from src.domain.models import ValidationError
from src.interfaces.contracts import IRecordValidator


class RequiredClientValidator(IRecordValidator):
    """Valida que el nombre de cliente / escenario no esté vacío.

    Principios SOLID aplicados:
    - SRP (Single Responsibility Principle): valida una única regla de obligatoriedad.
    - OCP (Open/Closed Principle): nueva regla desacoplada que puede combinarse o
      reemplazarse sin modificar `RecordService`.
    """

    def validate(self, client_name: str, technical_note: str) -> None:
        if not (client_name or "").strip():
            raise ValidationError(
                "El campo 'Nombre de Cliente / Escenario' es obligatorio."
            )


class MaxLengthValidator(IRecordValidator):
    """Valida los límites máximos de longitud del cliente y opcionalmente de la nota técnica.

    Principios SOLID aplicados:
    - SRP (Single Responsibility Principle): se ocupa exclusivamente de controlar
      restricciones de longitud acordes al esquema SQL (`VARCHAR(100)`).
    - OCP (Open/Closed Principle): configurable por parámetros y combinable con
      otros validadores sin alterar el servicio de negocio.
    """

    def __init__(
        self,
        max_client_length: int = 100,
        max_note_length: Optional[int] = None,
    ) -> None:
        self._max_client_length = max_client_length
        self._max_note_length = max_note_length

    def validate(self, client_name: str, technical_note: str) -> None:
        cleaned_client = (client_name or "").strip()
        if len(cleaned_client) > self._max_client_length:
            raise ValidationError(
                f"El campo 'Nombre de Cliente / Escenario' no puede superar "
                f"{self._max_client_length} caracteres."
            )

        if self._max_note_length is not None:
            cleaned_note = (technical_note or "").strip()
            if len(cleaned_note) > self._max_note_length:
                raise ValidationError(
                    f"El campo 'Nota Técnica' no puede superar "
                    f"{self._max_note_length} caracteres."
                )

"""Interfaces abstractas segregadas para persistencia, salud y validación."""

from abc import ABC, abstractmethod
from src.domain.models import PersistenceRecord


class IRecordReader(ABC):
    """Contrato segregado para operaciones de lectura de registros.

    Principios SOLID aplicados:
    - ISP (Interface Segregation Principle): separa las operaciones de lectura
      de las de escritura y verificación de salud.
    - DIP (Dependency Inversion Principle): permite que los servicios dependan
      de esta abstracción y no de un motor de base de datos concreto.
    """

    @abstractmethod
    def list_records(self) -> list[PersistenceRecord]:
        """Devuelve los registros ordenados del más reciente al más antiguo."""

    @abstractmethod
    def count_records(self) -> int:
        """Devuelve la cantidad total de registros persistidos."""


class IRecordWriter(ABC):
    """Contrato segregado para operaciones de escritura de registros.

    Principios SOLID aplicados:
    - ISP (Interface Segregation Principle): expone únicamente la capacidad de
      persistir nuevos registros.
    - DIP (Dependency Inversion Principle): desacopla la lógica de negocio del
      mecanismo concreto de escritura.
    """

    @abstractmethod
    def save_record(
        self, client_name: str, technical_note: str, source_pod: str
    ) -> PersistenceRecord:
        """Persiste un nuevo registro y devuelve la entidad creada."""


class IDbHealthChecker(ABC):
    """Contrato segregado para verificación de salud e inicialización del esquema.

    Principios SOLID aplicados:
    - ISP (Interface Segregation Principle): aísla el ciclo de vida del almacenamiento
      y los probes de salud de las operaciones CRUD.
    """

    @abstractmethod
    def check_health(self) -> bool:
        """Retorna True si el almacenamiento responde correctamente, False en caso contrario."""

    @abstractmethod
    def ensure_schema(self) -> None:
        """Garantiza que la estructura de almacenamiento (tabla) exista."""


class IRecordValidator(ABC):
    """Contrato para reglas de validación extensibles de registros.

    Principios SOLID aplicados:
    - OCP (Open/Closed Principle): permite agregar nuevas reglas de validación
      creando nuevas implementaciones sin modificar los servicios existentes.
    - ISP (Interface Segregation Principle): define una única operación cohesiva.
    """

    @abstractmethod
    def validate(self, client_name: str, technical_note: str) -> None:
        """Valida los datos de entrada y lanza ValidationError si no cumplen la regla."""

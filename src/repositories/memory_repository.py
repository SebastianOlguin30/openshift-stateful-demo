"""Implementación de repositorio en memoria para pruebas y demostración de LSP."""

from datetime import datetime, timezone
from src.domain.models import PersistenceRecord
from src.interfaces.contracts import IDbHealthChecker, IRecordReader, IRecordWriter


class InMemoryRecordRepository(IRecordReader, IRecordWriter, IDbHealthChecker):
    """Repositorio en memoria totalmente sustituible por PostgresRecordRepository.

    Principios SOLID aplicados:
    - LSP (Liskov Substitution Principle): respeta exactamente las precondiciones,
      postcondiciones y tipos de retorno de IRecordReader, IRecordWriter e
      IDbHealthChecker, permitiendo sustituir PostgreSQL sin alterar el servicio
      ni los controladores.
    - SRP (Single Responsibility Principle): administra almacenamiento temporal en
      memoria y simulación controlada de indisponibilidad de base de datos.
    """

    def __init__(self, simulate_down: bool = False) -> None:
        self.simulate_down = simulate_down
        self._records: list[PersistenceRecord] = []
        self._next_id = 1
        self._schema_ready = False

    def _assert_available(self) -> None:
        if self.simulate_down:
            raise ConnectionError(
                "Simulated database outage: could not connect to PostgreSQL."
            )

    def ensure_schema(self) -> None:
        self._assert_available()
        self._schema_ready = True

    def check_health(self) -> bool:
        return not self.simulate_down

    def list_records(self) -> list[PersistenceRecord]:
        self._assert_available()
        if not self._schema_ready:
            self._schema_ready = True
        return sorted(
            self._records,
            key=lambda record: (record.created_at, record.id),
            reverse=True,
        )

    def count_records(self) -> int:
        self._assert_available()
        if not self._schema_ready:
            self._schema_ready = True
        return len(self._records)

    def save_record(
        self, client_name: str, technical_note: str, source_pod: str
    ) -> PersistenceRecord:
        self._assert_available()
        if not self._schema_ready:
            self._schema_ready = True

        record = PersistenceRecord(
            id=self._next_id,
            client_name=client_name,
            technical_note=technical_note,
            source_pod=source_pod,
            created_at=datetime.now(timezone.utc).replace(tzinfo=None),
        )
        self._next_id += 1
        self._records.append(record)
        return record

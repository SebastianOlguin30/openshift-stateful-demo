"""Implementación de repositorio sobre PostgreSQL con psycopg2."""

from contextlib import contextmanager
from typing import Iterator

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
except ImportError:  # pragma: no cover
    psycopg2 = None  # type: ignore[assignment]
    RealDictCursor = None  # type: ignore[assignment]

from src.config import AppConfig
from src.domain.models import PersistenceRecord
from src.interfaces.contracts import IDbHealthChecker, IRecordReader, IRecordWriter


CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS registros_persistencia (
    id SERIAL PRIMARY KEY,
    cliente VARCHAR(100),
    descripcion TEXT,
    pod_origen VARCHAR(100),
    fecha TIMESTAMP DEFAULT NOW()
);
"""

SELECT_RECORDS_SQL = """
SELECT id, cliente, descripcion, pod_origen, fecha
FROM registros_persistencia
ORDER BY fecha DESC, id DESC;
"""

COUNT_RECORDS_SQL = """
SELECT COUNT(*) AS total
FROM registros_persistencia;
"""

INSERT_RECORD_SQL = """
INSERT INTO registros_persistencia (cliente, descripcion, pod_origen)
VALUES (%s, %s, %s)
RETURNING id, cliente, descripcion, pod_origen, fecha;
"""


class PostgresRecordRepository(IRecordReader, IRecordWriter, IDbHealthChecker):
    """Repositorio PostgreSQL para la tabla `registros_persistencia`.

    Principios SOLID aplicados:
    - SRP (Single Responsibility Principle): encapsula exclusivamente el acceso
      SQL y la gestión segura de conexiones/cursores hacia PostgreSQL.
    - LSP (Liskov Substitution Principle): cumple exactamente los contratos
      IRecordReader, IRecordWriter e IDbHealthChecker, siendo intercambiable
      por cualquier otra implementación (por ejemplo InMemoryRecordRepository).
    - DIP (Dependency Inversion Principle): implementa las abstracciones de la
      capa `interfaces` en lugar de acoplarse directamente a los servicios.
    """

    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._schema_initialized = False

    @contextmanager
    def _connection(self) -> Iterator[object]:
        """Gestiona la apertura, rollback seguro y cierre de conexiones PostgreSQL."""
        if psycopg2 is None:
            raise RuntimeError("La dependencia 'psycopg2-binary' no está instalada.")

        conn = psycopg2.connect(
            host=self._config.db_host,
            port=self._config.db_port,
            dbname=self._config.db_name,
            user=self._config.db_user,
            password=self._config.db_password,
            connect_timeout=self._config.connect_timeout,
        )
        try:
            yield conn
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def ensure_schema(self) -> None:
        """Crea la tabla `registros_persistencia` automáticamente si no existe."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                cur.execute(CREATE_TABLE_SQL)
            conn.commit()
        self._schema_initialized = True

    def check_health(self) -> bool:
        """Verifica la conectividad activa ejecutando una consulta ligera en PostgreSQL."""
        try:
            with self._connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1;")
                    cur.fetchone()
            return True
        except Exception:
            return False

    def list_records(self) -> list[PersistenceRecord]:
        """Consulta los registros almacenados ordenados del más reciente al más antiguo."""
        with self._connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if not self._schema_initialized:
                    cur.execute(CREATE_TABLE_SQL)
                    conn.commit()
                    self._schema_initialized = True

                cur.execute(SELECT_RECORDS_SQL)
                rows = cur.fetchall()

        return [
            PersistenceRecord(
                id=row["id"],
                client_name=row["cliente"] or "",
                technical_note=row["descripcion"] or "",
                source_pod=row["pod_origen"] or "",
                created_at=row["fecha"],
            )
            for row in rows
        ]

    def count_records(self) -> int:
        """Cuenta el total de registros almacenados en `registros_persistencia`."""
        with self._connection() as conn:
            with conn.cursor() as cur:
                if not self._schema_initialized:
                    cur.execute(CREATE_TABLE_SQL)
                    conn.commit()
                    self._schema_initialized = True

                cur.execute(COUNT_RECORDS_SQL)
                row = cur.fetchone()
        return int(row[0]) if row else 0

    def save_record(
        self, client_name: str, technical_note: str, source_pod: str
    ) -> PersistenceRecord:
        """Inserta un nuevo registro en PostgreSQL y devuelve la entidad persistida."""
        with self._connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                if not self._schema_initialized:
                    cur.execute(CREATE_TABLE_SQL)
                    conn.commit()
                    self._schema_initialized = True

                cur.execute(INSERT_RECORD_SQL, (client_name, technical_note, source_pod))
                row = cur.fetchone()
            conn.commit()

        return PersistenceRecord(
            id=row["id"],
            client_name=row["cliente"] or "",
            technical_note=row["descripcion"] or "",
            source_pod=row["pod_origen"] or "",
            created_at=row["fecha"],
        )

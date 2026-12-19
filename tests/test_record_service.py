"""Pruebas unitarias e integración ligera usando InMemoryRecordRepository (sin PostgreSQL)."""

from typing import Optional
import pytest

from src.config import AppConfig
from src.domain.models import ValidationError
from src.factory import create_app
from src.interfaces.contracts import IRecordValidator
from src.repositories.memory_repository import InMemoryRecordRepository
from src.services.record_service import RecordService
from src.services.validators import MaxLengthValidator, RequiredClientValidator


def _build_service(
    repo: Optional[InMemoryRecordRepository] = None,
    validators: Optional[list[IRecordValidator]] = None,
    config: Optional[AppConfig] = None,
) -> tuple[RecordService, InMemoryRecordRepository]:
    repository = repo if repo is not None else InMemoryRecordRepository()
    active_validators = (
        validators
        if validators is not None
        else [RequiredClientValidator(), MaxLengthValidator(max_client_length=100)]
    )
    service = RecordService(
        reader=repository,
        writer=repository,
        health_checker=repository,
        validators=active_validators,
        config=config or AppConfig(),
    )
    return service, repository


def test_create_and_list_records_successfully():
    """Valida la creación y listado exitoso de registros ordenados del más reciente al más antiguo."""
    service, _ = _build_service()

    first = service.create_record(
        client_name="  Banco Demo  ",
        technical_note="  Primera escritura en PVC  ",
        source_pod="web-pod-1",
    )
    second = service.create_record(
        client_name="Cliente Telecom",
        technical_note="Segunda escritura tras reinicio",
        source_pod="web-pod-2",
    )

    records = service.list_records()
    assert len(records) == 2
    assert records[0].id == second.id
    assert records[1].id == first.id
    assert first.client_name == "Banco Demo"
    assert first.technical_note == "Primera escritura en PVC"
    assert first.source_pod == "web-pod-1"

    dashboard = service.get_dashboard_state()
    assert dashboard["db_status"] == "CONNECTED"
    assert dashboard["db_error"] is None
    assert dashboard["total_registros"] == 2
    assert len(dashboard["registros"]) == 2
    assert dashboard["registros"][0]["cliente"] == "Cliente Telecom"
    assert dashboard["registros"][0]["pod_origen"] == "web-pod-2"


@pytest.mark.parametrize("empty_client", ["", "   ", "\t\n"])
def test_rejects_empty_client_name_with_validation_error(empty_client: str):
    """Valida que un nombre de cliente vacío o en blanco lanza ValidationError."""
    service, repo = _build_service()

    with pytest.raises(ValidationError, match="obligatorio"):
        service.create_record(
            client_name=empty_client,
            technical_note="Nota cualquiera",
            source_pod="web-pod-1",
        )

    assert repo.count_records() == 0


def test_rejects_client_name_exceeding_max_length():
    """Valida que un nombre de cliente que supera los 100 caracteres lanza ValidationError."""
    service, repo = _build_service()
    oversized_client = "A" * 101

    with pytest.raises(ValidationError, match="100 caracteres"):
        service.create_record(
            client_name=oversized_client,
            technical_note="Prueba de límite VARCHAR(100)",
            source_pod="web-pod-1",
        )

    assert repo.count_records() == 0


def test_controlled_behavior_when_database_is_down():
    """Valida manejo controlado ante caída simulada de PostgreSQL (simulate_down=True)."""
    repo = InMemoryRecordRepository(simulate_down=True)
    service, _ = _build_service(repo=repo)

    assert service.initialize_storage() is False

    dashboard = service.get_dashboard_state()
    assert dashboard["db_status"] == "ERROR"
    assert dashboard["db_error"] is not None
    assert "Simulated database outage" in dashboard["db_error"]
    assert dashboard["total_registros"] == 0
    assert dashboard["registros"] == []

    health = service.get_health_status()
    assert health["status"] == "DEGRADED"
    assert health["database"] is False
    assert isinstance(health["pod"], str) and len(health["pod"]) > 0

    with pytest.raises(ConnectionError):
        service.create_record(
            client_name="Escenario Caída DB",
            technical_note="Debe fallar mientras la BD está caída",
            source_pod="web-pod-1",
        )


def test_ocp_extensibility_with_custom_validator():
    """Demuestra OCP inyectando un validador personalizado sin modificar RecordService."""

    class ForbiddenWordValidator(IRecordValidator):
        def __init__(self, forbidden_word: str) -> None:
            self._forbidden_word = forbidden_word.lower()

        def validate(self, client_name: str, technical_note: str) -> None:
            if self._forbidden_word in technical_note.lower():
                raise ValidationError(
                    f"La nota técnica contiene un término prohibido: '{self._forbidden_word}'."
                )

    service, repo = _build_service(
        validators=[
            RequiredClientValidator(),
            MaxLengthValidator(max_client_length=100),
            ForbiddenWordValidator("DROP TABLE"),
        ]
    )

    with pytest.raises(ValidationError, match="término prohibido"):
        service.create_record(
            client_name="Auditoría Seguridad",
            technical_note="Intentar DROP TABLE registros_persistencia",
            source_pod="web-pod-sec",
        )

    assert repo.count_records() == 0

    valid_record = service.create_record(
        client_name="Auditoría Seguridad",
        technical_note="Operación segura verificada",
        source_pod="web-pod-sec",
    )
    assert valid_record.id == 1
    assert repo.count_records() == 1


def test_flask_integration_get_index_and_health_endpoint():
    """Prueba de integración ligera con app.test_client() inyectando InMemoryRecordRepository."""
    config = AppConfig(
        db_host="postgresql-stateful",
        db_port=5432,
        db_name="openshift_demo",
    )
    repo = InMemoryRecordRepository(simulate_down=False)
    service, _ = _build_service(repo=repo, config=config)
    service.create_record(
        client_name="OpenShift Live Demo",
        technical_note="Verificación de arquitectura SOLID",
        source_pod="demo-web-abc12",
    )

    app = create_app(record_service=service, config=config)
    app.config["TESTING"] = True
    client = app.test_client()

    # GET / debe renderizar templates/index.html con datos y estética preservada
    index_response = client.get("/")
    assert index_response.status_code == 200
    html = index_response.get_data(as_text=True)
    assert "STATEFUL v1.0" in html
    assert "CONNECTED" in html
    assert "postgresql-stateful:5432" in html
    assert "OpenShift Live Demo" in html
    assert "demo-web-abc12" in html

    # GET /api/v1/health con BD activa -> 200 + UP + database=True
    health_up = client.get("/api/v1/health")
    assert health_up.status_code == 200
    health_up_json = health_up.get_json()
    assert health_up_json["status"] == "UP"
    assert health_up_json["database"] is True
    assert isinstance(health_up_json["pod"], str) and len(health_up_json["pod"]) > 0

    # POST /registros debe crear un registro y redirigir a /
    post_response = client.post(
        "/registros",
        data={
            "cliente": "Prueba Formulario",
            "descripcion": "Envío desde test_client",
        },
        follow_redirects=True,
    )
    assert post_response.status_code == 200
    assert "Prueba Formulario" in post_response.get_data(as_text=True)
    assert repo.count_records() == 2

    # GET /api/v1/health con BD caída simulada -> 200 + DEGRADED + database=False
    repo.simulate_down = True
    health_degraded = client.get("/api/v1/health")
    assert health_degraded.status_code == 200
    health_degraded_json = health_degraded.get_json()
    assert health_degraded_json["status"] == "DEGRADED"
    assert health_degraded_json["database"] is False

"""Composition Root (Application Factory) de la aplicación Flask."""

from pathlib import Path
from typing import Optional
from flask import Flask

from src.config import AppConfig
from src.controllers.web_controller import create_web_blueprint
from src.repositories.postgres_repository import PostgresRecordRepository
from src.services.record_service import RecordService
from src.services.validators import MaxLengthValidator, RequiredClientValidator


def create_app(
    record_service: Optional[RecordService] = None,
    config: Optional[AppConfig] = None,
) -> Flask:
    """Construye y ensambla todas las capas de la aplicación Flask.

    Principios SOLID aplicados:
    - DIP (Dependency Inversion Principle): actúa como Composition Root,
      conectando las implementaciones concretas por defecto (PostgreSQL y
      validadores estándar) o aceptando sustitutos inyectados para pruebas.
    - SRP (Single Responsibility Principle): se limita al ensamblaje e
      inicialización de la aplicación Flask y sus Blueprints.
    """
    app_config = config or AppConfig.from_env()
    project_root = Path(__file__).resolve().parent.parent
    template_dir = project_root / "templates"

    flask_app = Flask(__name__, template_folder=str(template_dir))
    flask_app.secret_key = app_config.secret_key

    service = record_service
    if service is None:
        repository = PostgresRecordRepository(app_config)
        validators = [
            RequiredClientValidator(),
            MaxLengthValidator(max_client_length=100),
        ]
        service = RecordService(
            reader=repository,
            writer=repository,
            health_checker=repository,
            validators=validators,
            config=app_config,
        )
        service.initialize_storage()

    web_bp = create_web_blueprint(record_service=service, config=app_config)
    flask_app.register_blueprint(web_bp)

    return flask_app

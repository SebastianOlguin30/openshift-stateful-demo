"""Controlador web Flask para las vistas HTML y endpoints JSON."""

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from src.config import AppConfig
from src.domain.models import ValidationError
from src.services.record_service import RecordService


def create_web_blueprint(record_service: RecordService, config: AppConfig) -> Blueprint:
    """Construye el Blueprint de rutas HTTP inyectando el servicio de negocio y la configuración.

    Principios SOLID aplicados:
    - SRP (Single Responsibility Principle): traduce peticiones HTTP/formularios
      a invocaciones de `RecordService` y devuelve respuestas HTML o JSON.
    - DIP (Dependency Inversion Principle): recibe `record_service` y `config`
      inyectados desde el Composition Root (`src/factory.py`).
    """
    bp = Blueprint("web", __name__)

    @bp.route("/", methods=["GET"])
    def index():
        state = record_service.get_dashboard_state()
        return render_template("index.html", **state)

    @bp.route("/registros", methods=["POST"])
    def crear_registro():
        cliente = request.form.get("cliente") or ""
        descripcion = request.form.get("descripcion") or ""
        pod_origen = config.get_pod_name()

        try:
            record = record_service.create_record(
                client_name=cliente,
                technical_note=descripcion,
                source_pod=pod_origen,
            )
            flash(
                f"Registro persistido correctamente en PostgreSQL desde el pod '{record.source_pod}'.",
                "success",
            )
        except ValidationError as exc:
            flash(str(exc), "error")
        except Exception as exc:
            flash(f"Error al escribir en PostgreSQL: {str(exc).strip()}", "error")

        return redirect(url_for("web.index"))

    @bp.route("/api/datos", methods=["GET"])
    def api_datos():
        state = record_service.get_dashboard_state()
        status_code = 200 if state["db_status"] == "CONNECTED" else 503
        return jsonify(state), status_code

    @bp.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "ok", "pod": config.get_pod_name()}), 200

    @bp.route("/api/v1/health", methods=["GET"])
    def api_v1_health():
        health_payload = record_service.get_health_status()
        return jsonify(health_payload), 200

    @bp.record_once
    def _register_legacy_endpoints(state) -> None:
        """Preserva compatibilidad con `url_for('crear_registro')` en `templates/index.html`."""
        app = state.app
        if "crear_registro" not in app.view_functions:
            app.add_url_rule(
                "/registros",
                endpoint="crear_registro",
                view_func=crear_registro,
                methods=["POST"],
            )
        if "index" not in app.view_functions:
            app.add_url_rule(
                "/",
                endpoint="index",
                view_func=index,
                methods=["GET"],
            )

    return bp

"""Punto de entrada WSGI / S2I para Red Hat OpenShift (Gunicorn) y ejecución local."""

from src.config import AppConfig
from src.factory import create_app

app = create_app()
application = app


if __name__ == "__main__":
    config = AppConfig.from_env()
    app.run(host="0.0.0.0", port=config.port, debug=False)

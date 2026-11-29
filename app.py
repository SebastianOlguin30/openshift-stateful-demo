import os
import socket
from datetime import datetime, timezone
from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "openshift-stateful-demo-2026")

# Configuración de PostgreSQL mediante variables de entorno
DB_HOST = os.environ.get("DB_HOST", "postgresql-stateful")
DB_PORT = os.environ.get("DB_PORT", "5432")
DB_NAME = os.environ.get("DB_NAME", "openshift_demo")
DB_USER = os.environ.get("DB_USER", "datco_user")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "RedHatDemo2026!")

_schema_initialized = False

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS registros_persistencia (
    id SERIAL PRIMARY KEY,
    cliente VARCHAR(100),
    descripcion TEXT,
    pod_origen VARCHAR(100),
    fecha TIMESTAMP DEFAULT NOW()
);
"""


def get_pod_name() -> str:
    """Devuelve el nombre del Pod actual leyendo HOSTNAME con fallback al hostname del sistema."""
    return os.environ.get("HOSTNAME") or socket.gethostname()


def get_db_connection():
    """Abre una nueva conexión a PostgreSQL con timeout corto para telemetría responsiva."""
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
        connect_timeout=3,
    )


def init_db() -> bool:
    """Crea la tabla registros_persistencia automáticamente si no existe."""
    global _schema_initialized
    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLE_SQL)
        conn.commit()
        _schema_initialized = True
        return True
    except Exception as exc:
        app.logger.warning("No se pudo inicializar la tabla en PostgreSQL: %s", exc)
        return False
    finally:
        if conn is not None:
            conn.close()


def fetch_dashboard_state() -> dict:
    """Consulta el estado de conexión y los registros almacenados ordenados del más reciente al más antiguo."""
    global _schema_initialized
    pod_name = get_pod_name()
    db_host_display = f"{DB_HOST}:{DB_PORT}"
    checked_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if not _schema_initialized:
                cur.execute(CREATE_TABLE_SQL)
                conn.commit()
                _schema_initialized = True

            cur.execute(
                """
                SELECT id, cliente, descripcion, pod_origen, fecha
                FROM registros_persistencia
                ORDER BY fecha DESC, id DESC;
                """
            )
            rows = cur.fetchall()

        registros = []
        for row in rows:
            fecha_val = row["fecha"]
            fecha_str = (
                fecha_val.strftime("%Y-%m-%d %H:%M:%S")
                if hasattr(fecha_val, "strftime")
                else str(fecha_val or "")
            )
            registros.append(
                {
                    "id": row["id"],
                    "cliente": row["cliente"] or "",
                    "descripcion": row["descripcion"] or "",
                    "pod_origen": row["pod_origen"] or "",
                    "fecha": fecha_str,
                }
            )

        return {
            "db_status": "CONNECTED",
            "db_error": None,
            "pod_name": pod_name,
            "db_host_display": db_host_display,
            "db_name": DB_NAME,
            "total_registros": len(registros),
            "registros": registros,
            "checked_at": checked_at,
        }
    except Exception as exc:
        return {
            "db_status": "ERROR",
            "db_error": str(exc).strip(),
            "pod_name": pod_name,
            "db_host_display": db_host_display,
            "db_name": DB_NAME,
            "total_registros": 0,
            "registros": [],
            "checked_at": checked_at,
        }
    finally:
        if conn is not None:
            conn.close()


# Inicialización automática de la tabla al arrancar la aplicación (WSGI / S2I / local)
init_db()


@app.route("/", methods=["GET"])
def index():
    state = fetch_dashboard_state()
    return render_template("index.html", **state)


@app.route("/registros", methods=["POST"])
def crear_registro():
    global _schema_initialized
    cliente = (request.form.get("cliente") or "").strip()
    descripcion = (request.form.get("descripcion") or "").strip()
    pod_origen = get_pod_name()

    if not cliente:
        flash("El campo 'Nombre de Cliente / Escenario' es obligatorio.", "error")
        return redirect(url_for("index"))

    if len(cliente) > 100:
        cliente = cliente[:100]

    conn = None
    try:
        conn = get_db_connection()
        with conn.cursor() as cur:
            if not _schema_initialized:
                cur.execute(CREATE_TABLE_SQL)
                _schema_initialized = True

            cur.execute(
                """
                INSERT INTO registros_persistencia (cliente, descripcion, pod_origen)
                VALUES (%s, %s, %s);
                """,
                (cliente, descripcion, pod_origen),
            )
        conn.commit()
        flash(
            f"Registro persistido correctamente en PostgreSQL desde el pod '{pod_origen}'.",
            "success",
        )
    except Exception as exc:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        flash(f"Error al escribir en PostgreSQL: {str(exc).strip()}", "error")
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    return redirect(url_for("index"))


@app.route("/api/datos", methods=["GET"])
def api_datos():
    state = fetch_dashboard_state()
    status_code = 200 if state["db_status"] == "CONNECTED" else 503
    return jsonify(state), status_code


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "pod": get_pod_name()}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, debug=False)

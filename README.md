# OpenShift Stateful Demo (Demo 2 — Python Flask + PostgreSQL + PVC)

Prototipo web modular **Stateful (`v2.0.0`)** desarrollado en **Python 3.12 (Flask + Gunicorn)** conectado a **PostgreSQL** con almacenamiento persistente local (`PersistentVolumeClaim`), diseñado para el *Laboratorio Portable Red Hat OpenShift Local* de la Unidad Focus (**Grupo Datco Chile**).

Demuestra en vivo la persistencia de datos fuera del ciclo de vida efímero de los contenedores (**RF-04**) y la auto-recuperación automática (*Self-Healing*) ante fallos inducidos en el Pod de base de datos (**RF-06**).

---

## Arquitectura Modular y Principios SOLID

```text
openshift-stateful-demo/
├── src/
│   ├── config.py                        # Carga de variables de entorno (DB y puerto 8080)
│   ├── domain/models.py                 # Dataclass PersistenceRecord y ValidationError
│   ├── interfaces/contracts.py          # Interfaces segregadas (ISP): IRecordReader, IRecordWriter, IDbHealthChecker, IRecordValidator
│   ├── repositories/
│   │   ├── postgres_repository.py       # Adaptador concreto psycopg2 para PostgreSQL (LSP)
│   │   └── memory_repository.py         # Adaptador en memoria para pruebas unitarias (LSP)
│   ├── services/
│   │   ├── validators.py                # Reglas de validación extensibles (OCP)
│   │   └── record_service.py            # Lógica de negocio desacoplada (SRP + OCP + DIP)
│   ├── controllers/web_controller.py    # Blueprint Flask: vistas HTML y /api/v1/health (SRP)
│   └── factory.py                       # Composition Root (create_app con Inyección de Dependencias)
├── templates/                           # Plantillas HTML de telemetría y persistencia
├── tests/test_record_service.py         # Pruebas unitarias con pytest (sin requerir PostgreSQL)
├── app.py                               # Punto de entrada WSGI delgado (Gunicorn / S2I)
├── requirements.txt                     # Dependencias de producción
├── requirements-dev.txt                 # Dependencias de testing (pytest)
└── .github/workflows/ci.yml             # Pipeline CI en GitHub Actions
```

---

## Modelo de Datos (PostgreSQL)

* **Base de datos:** `openshift_demo` (puerto `5432`, servicio `postgresql-stateful`).
* **Almacenamiento persistente:** PVC `postgresql-pvc` (`30 GiB`, modo `ReadWriteOnce`, StorageClass `crc-csi-hostpath-provisioner`).
* **Tabla principal (`registros_persistencia`):**

| Columna | Tipo | Descripción |
| :--- | :--- | :--- |
| `id` | `SERIAL PRIMARY KEY` | Identificador autoincremental del registro de prueba. |
| `cliente_escenario` | `VARCHAR` / `TEXT` | Nombre del cliente o escenario comercial ingresado. |
| `nota_tecnica` | `TEXT` | Observación técnica asociada a la validación. |
| `pod_origen` | `VARCHAR` | Hostname del Pod web que atendió la escritura. |
| `fecha_creacion` | `TIMESTAMP` | Marca temporal UTC generada al persistir la fila. |

---

## Endpoints Principales

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/` | Renderiza el panel de telemetría de conexión PostgreSQL y lista los registros persistidos. |
| `POST` | `/` | Valida e inserta un nuevo registro en `registros_persistencia` a través de `RecordService`. |
| `GET` | `/api/v1/health` | Retorna estado JSON (`UP` / `DEGRADED`), estado de base de datos y hostname del Pod (usado por OpenShift Probes). |

---

## Requisitos, Ejecución Local y Pruebas

* **Requisitos:** Python `3.12+` y `pip`.

```bash
# 1. Clonar e instalar dependencias en entorno virtual
git clone [https://github.com/SebastianOlguin30/openshift-stateful-demo.git](https://github.com/SebastianOlguin30/openshift-stateful-demo.git)
cd openshift-stateful-demo
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt

# 2. Ejecutar pruebas unitarias con cobertura (usa InMemoryRecordRepository)
pytest --cov=src --cov-report=term-missing -v

# 3. Ejecutar aplicación localmente (puerto 8080)
python app.py
```

---

## Despliegue y Prueba de Resiliencia en OpenShift Local

```bash
oc project demo-stateful

# Estrategia Recreate obligatoria en PostgreSQL para volúmenes ReadWriteOnce (RWO)
oc patch deployment/postgresql-stateful -p '{"spec":{"replicas":1,"strategy":{"type":"Recreate"}}}'

# Recompilar frontend Python S2I y configurar sondas de salud
oc start-build web-stateful --follow
oc set probe deployment/web-stateful --readiness --get-url=http://:8080/api/v1/health --initial-delay-seconds=5
oc set probe deployment/web-stateful --liveness --get-url=http://:8080/api/v1/health --initial-delay-seconds=15

# Prueba de Self-Healing (destrucción intencional del Pod DB manteniendo 100% de los datos)
oc delete pod -l app=postgresql-stateful
```

* **URL Local Offline:** `http://web-stateful-demo-stateful.apps-crc.testing`

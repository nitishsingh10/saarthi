# SAARTHI

**Sovereign Agentic AI Routing & Tool-enabled Hybrid Intelligence**

A self-hosted, air-gapped, agentic AI workbench for organizations handling sensitive information. SAARTHI brings AI capabilities inside your organization's network boundary — no data leaves your infrastructure.

---

## Quick Start

### Prerequisites

- **Python 3.11+** — [Download](https://www.python.org/downloads/)
- **pip** — Comes with Python
- A modern web browser (Chrome, Firefox, Safari, Edge)

### 1. Clone & Setup

```bash
cd SAARTHI

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure

```bash
# Copy the example environment file
cp .env.example .env

# IMPORTANT: Generate a real secret key for production
python3 -c "import secrets; print(secrets.token_hex(32))"
# Paste the output into .env as SAARTHI_SECRET_KEY=<generated-key>
```

### 3. Create Admin User

```bash
python3 scripts/create_admin.py --username admin --password your-secure-password
```

### 4. Start the Server

```bash
python3 scripts/run_server.py
```

The server will display:
```
============================================================
  SAARTHI — Sovereign Agentic AI Workbench
============================================================

  Server binding to:  0.0.0.0:8000
  LAN IP detected:    192.168.1.X

  ┌─────────────────────────────────────────┐
  │  Local:   http://localhost:8000         │
  │  LAN:     http://192.168.1.X:8000      │
  │  API Docs: /api/docs                    │
  └─────────────────────────────────────────┘
```

### 5. Open in Browser

- **On the server laptop**: http://localhost:8000
- **From another laptop on the LAN**: http://\<server-ip\>:8000

Log in with the admin credentials you created in step 3.

---

## LAN Access — Connecting from Another Laptop

### Step 1: Find the Server's IP

The server prints its LAN IP at startup. You can also find it manually:

```bash
# macOS
ifconfig | grep "inet " | grep -v 127.0.0.1

# Linux
hostname -I

# Windows
ipconfig | findstr "IPv4"
```

### Step 2: Check Firewall

The server must allow incoming connections on port 8000:

```bash
# macOS — allow Python through the firewall
# System Preferences → Security & Privacy → Firewall → Allow Python

# Linux (ufw)
sudo ufw allow 8000/tcp

# Windows
netsh advfirewall firewall add rule name="SAARTHI" dir=in action=allow protocol=tcp localport=8000
```

### Step 3: Connect

On the client laptop, open a browser and navigate to:
```
http://<SERVER-IP>:8000
```

No installation is needed on the client — only a web browser.

---

## Running Tests

```bash
# Activate the virtual environment
source venv/bin/activate

# Run all tests
pytest tests/ -v

# Run only unit tests
pytest tests/unit/ -v

# Run only integration tests
pytest tests/integration/ -v
```

---

## API Documentation

Once the server is running, interactive API documentation is available at:

- **Swagger UI**: http://localhost:8000/api/docs
- **ReDoc**: http://localhost:8000/api/redoc
- **OpenAPI JSON**: http://localhost:8000/api/openapi.json

### Key Endpoints

| Endpoint | Method | Auth Required | Description |
|---|---|---|---|
| `/api/health` | GET | No | System health check |
| `/api/status` | GET | Admin | Detailed system status |
| `/api/auth/login` | POST | No | Login, receive JWT |
| `/api/auth/logout` | POST | Yes | Logout |
| `/api/auth/me` | GET | Yes | Current user info |
| `/api/auth/users` | POST | Admin | Create user |
| `/api/tasks` | GET | Yes | List tasks |
| `/api/tasks` | POST | Yes | Create task |
| `/api/tasks/{id}` | GET | Yes | Get task |
| `/api/audit` | GET | Admin | View audit logs |

### Authentication

All protected endpoints require a JWT token in the `Authorization` header:

```
Authorization: Bearer <your-jwt-token>
```

Obtain a token by calling `POST /api/auth/login`:

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your-password"}'
```

---

## Project Structure

```
SAARTHI/
├── frontend/                # Browser UI (vanilla HTML/CSS/JS)
│   ├── static/css/          # Stylesheets
│   ├── static/js/           # JavaScript modules
│   └── templates/           # HTML pages
├── backend/                 # FastAPI backend
│   ├── main.py              # Application entry point
│   ├── config.py            # Configuration management
│   ├── database.py          # SQLAlchemy setup
│   ├── api/                 # HTTP endpoints
│   ├── auth/                # Authentication & authorization
│   ├── audit/               # Audit logging
│   ├── orchestrator/        # [Future] Task orchestration
│   ├── planner/             # [Future] AI planning
│   ├── router/              # [Future] Model routing
│   ├── agent/               # [Future] Agent execution
│   ├── tools/               # [Future] Tool registry
│   └── security/            # [Future] Sandbox
├── models/                  # [Future] AI model management
├── knowledge/               # [Future] RAG pipeline
├── sandbox/                 # [Future] Secure executor
├── storage/                 # Runtime data (DB, files)
├── configs/                 # Environment configurations
├── scripts/                 # CLI utilities
├── tests/                   # Test suite
├── docs/                    # Architecture documentation
├── .env.example             # Environment template
├── requirements.txt         # Python dependencies
└── README.md                # This file
```

---

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python 3.11+, FastAPI |
| Authentication | JWT (PyJWT), bcrypt (passlib) |
| Database | SQLite + SQLAlchemy 2.0 |
| Frontend | Vanilla HTML/CSS/JavaScript |
| Logging | structlog (structured JSON) |
| Configuration | Pydantic Settings |
| Testing | pytest + httpx |

---

## Configuration

All settings use the `SAARTHI_` prefix and can be set via:
1. Environment variables (highest priority)
2. `.env` file
3. Default values

| Variable | Default | Description |
|---|---|---|
| `SAARTHI_SERVER_HOST` | `0.0.0.0` | Server bind address |
| `SAARTHI_SERVER_PORT` | `8000` | Server port |
| `SAARTHI_DATABASE_URL` | `sqlite:///./storage/saarthi.db` | Database connection |
| `SAARTHI_SECRET_KEY` | — | JWT signing key (**must change**) |
| `SAARTHI_ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | Token lifetime |
| `SAARTHI_LOG_LEVEL` | `INFO` | Logging level |
| `SAARTHI_LOG_FORMAT` | `json` | `json` or `console` |
| `SAARTHI_EXTERNAL_API_ENABLED` | `false` | Sovereignty flag |

---

## Current Status — Milestone 1 ✅

- [x] Repository structure
- [x] FastAPI backend with structured logging
- [x] Authentication (JWT + bcrypt)
- [x] Role-based access control (ADMIN / USER)
- [x] Health/status endpoints
- [x] Task CRUD (stub)
- [x] Audit logging
- [x] Frontend shell (login + dashboard)
- [x] LAN connectivity (0.0.0.0 binding)
- [x] Configuration management
- [x] Database schema (Users, Tasks, AuditLogs)
- [x] Automated tests
- [x] Documentation

### Known Limitations

- SQLite does not support concurrent writes well (acceptable for single-server MVP)
- JWT tokens are stateless — no server-side invalidation (logout is client-side)
- No HTTPS yet (acceptable for trusted LAN; add TLS for production)
- Frontend is functional but not polished

### Recommended Next Milestone

**Milestone 2**: Local Model Abstraction
- Model manager abstraction (`model_manager.generate()`, `model_manager.embed()`)
- Integrate one local text LLM (e.g., via Ollama or llama.cpp)
- Basic inference endpoint
- Model health monitoring

---

## License

Internal project — Smart India Hackathon 2026.

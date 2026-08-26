# SAARTHI — Architecture Documentation

## Overview

**SAARTHI** (Sovereign Agentic AI Routing & Tool-enabled Hybrid Intelligence) is a self-hosted, air-gapped, agentic AI workbench designed for organizations handling sensitive information. It brings AI capabilities inside the organization's network boundary, ensuring that sensitive data never leaves the controlled infrastructure.

## Deployment Model

```
┌─────────────────────────┐         ┌─────────────────────────────────────────┐
│      CLIENT LAPTOP      │         │          SAARTHI SERVER                 │
│                         │         │                                         │
│  Browser (any modern)   │◄──LAN──►│  FastAPI Backend (port 8000)            │
│  No installation needed │         │    ├── API Gateway                      │
│                         │         │    ├── Authentication (JWT + bcrypt)     │
│                         │         │    ├── Task Management                  │
│                         │         │    ├── Audit Logging                    │
│                         │         │    └── Static Frontend Serving          │
│                         │         │                                         │
│                         │         │  SQLite Database                        │
│                         │         │  Local File Storage                     │
└─────────────────────────┘         └─────────────────────────────────────────┘
```

- **Server**: One laptop runs the SAARTHI server, binding to `0.0.0.0` for LAN accessibility.
- **Client**: Other laptops access SAARTHI via `http://<server-ip>:8000` in a browser.
- **No external dependencies**: The protected workflow operates without external AI APIs.

## Architecture Layers

### 1. API Gateway (`backend/api/`)

All HTTP endpoints are served through FastAPI with automatic OpenAPI documentation.

| Endpoint | Method | Auth | Description |
|---|---|---|---|
| `/api/health` | GET | No | Public health check |
| `/api/status` | GET | Admin | Detailed system status |
| `/api/auth/login` | POST | No | Authenticate, receive JWT |
| `/api/auth/logout` | POST | Yes | Record logout event |
| `/api/auth/me` | GET | Yes | Current user info |
| `/api/auth/users` | POST | Admin | Create new user |
| `/api/tasks` | GET | Yes | List user's tasks |
| `/api/tasks` | POST | Yes | Create new task |
| `/api/tasks/{id}` | GET | Yes | Get task details |
| `/api/audit` | GET | Admin | View audit logs |

### 2. Authentication (`backend/auth/`)

```
Login Request
    │
    ▼
┌─────────────────┐
│ Validate Input   │ (Pydantic)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Lookup User      │ (SQLAlchemy → SQLite)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Verify Password  │ (bcrypt via passlib)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Create JWT Token │ (PyJWT, HS256)
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Audit Log Event  │
└────────┬────────┘
         │
         ▼
    Token Response
```

**Key decisions:**
- **Stateless JWT**: No server-side session store needed. Tokens are self-contained and verified by signature.
- **bcrypt hashing**: Industry-standard password hashing with automatic salt generation.
- **Role-based access**: `ADMIN` and `USER` roles enforced via `require_role()` dependency factory.
- **Dependency injection**: `get_current_user()` is a reusable FastAPI dependency that extracts and validates the JWT from the `Authorization: Bearer <token>` header.

### 3. Audit Service (`backend/audit/`)

Every significant action produces an audit record:

| Action | Resource Type | Trigger |
|---|---|---|
| `USER_LOGIN` | auth | Successful login |
| `USER_LOGIN_FAILED` | auth | Failed login attempt |
| `USER_LOGOUT` | auth | Explicit logout |
| `USER_CREATED` | auth | Admin creates user |
| `TASK_CREATED` | task | User creates task |

Each record stores:
- Timestamp (UTC)
- User ID
- Action type
- Resource type and ID
- Structured details (JSON)
- Client IP address
- Success/failure flag

Audit events are also emitted as structured log messages for terminal observability.

### 4. Task Management (`backend/api/tasks.py`)

Tasks represent user requests to SAARTHI. In Milestone 1, this is a CRUD stub:

```
Status Lifecycle:
PENDING → PLANNING → EXECUTING → COMPLETED
                                → FAILED
```

Actual orchestration, planning, and agent execution will be integrated in Milestones 4-6.

### 5. Configuration (`backend/config.py`)

All settings are managed through Pydantic Settings with the `SAARTHI_` prefix:

```python
SAARTHI_SERVER_HOST=0.0.0.0
SAARTHI_SERVER_PORT=8000
SAARTHI_DATABASE_URL=sqlite:///./storage/saarthi.db
SAARTHI_SECRET_KEY=<your-secret-key>
SAARTHI_EXTERNAL_API_ENABLED=false
```

Configuration sources (in priority order):
1. Environment variables
2. `.env` file
3. Default values

### 6. Frontend (`frontend/`)

Vanilla HTML/CSS/JavaScript served directly by FastAPI's `StaticFiles` mount. No build step or Node.js dependency.

Architecture:
- `api.js` — Centralized HTTP client with JWT token management
- `auth.js` — Login form handling, auth guards, logout
- `app.js` — Dashboard, task management, audit log views

All data displayed is fetched from real API endpoints. No hardcoded values.

### 7. Database (`backend/database.py`)

SQLAlchemy 2.0 with SQLite:

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│    users     │     │    tasks     │     │  audit_logs  │
├──────────────┤     ├──────────────┤     ├──────────────┤
│ id (PK)      │     │ id (PK)      │     │ id (PK)      │
│ username     │◄────│ user_id (FK) │     │ user_id (FK) │
│ password_hash│     │ title        │     │ action       │
│ role         │     │ description  │     │ resource_type│
│ is_active    │     │ status       │     │ details      │
│ created_at   │     │ plan         │     │ ip_address   │
│ updated_at   │     │ result       │     │ success      │
└──────────────┘     │ created_at   │     │ timestamp    │
                     │ updated_at   │     └──────────────┘
                     └──────────────┘
```

The SQLAlchemy abstraction allows switching to PostgreSQL by changing `DATABASE_URL` alone.

## Security Principles (Milestone 1)

1. **Password hashing**: bcrypt with automatic salt
2. **JWT tokens**: Signed, time-limited, stateless
3. **Role-based access**: Admin vs User enforcement
4. **Input validation**: Pydantic schemas on all endpoints
5. **Audit trail**: Every auth event logged
6. **No external dependencies**: `EXTERNAL_API_ENABLED=false` by default
7. **CORS configured**: For controlled LAN access

## Future Architecture (Milestones 2-6)

```
                         SAARTHI SERVER
┌──────────────────────────────────────────────────────────┐
│                                                          │
│  API Gateway ──► Auth ──► Orchestrator                   │
│                              │                           │
│                    ┌─────────┼─────────┐                 │
│                    │         │         │                  │
│                    ▼         ▼         ▼                  │
│               Planner    Model     Knowledge             │
│                  │       Router      Layer                │
│                  │         │         │                    │
│                  ▼         ▼         ▼                    │
│              Tool      Local      Vector DB              │
│             Registry   Models     + Retrieval            │
│                  │         │         │                    │
│                  └─────────┼─────────┘                    │
│                            ▼                              │
│                    Secure Executor                        │
│                    (Sandbox)                              │
│                            │                              │
│                            ▼                              │
│                    Output + Audit                         │
└──────────────────────────────────────────────────────────┘
```

Each component is a separate Python module that can evolve independently.

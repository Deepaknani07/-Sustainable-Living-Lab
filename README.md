# SkillBridge Attendance API (Prototype)

FastAPI backend for a fictional state-level skilling programme attendance system with:
- Role-based access control across 5 roles
- JWT authentication for all protected routes
- Extra short-lived scoped token flow for Monitoring Officer
- Seed script for meaningful demo data
- Pytest suite with real database-backed integration tests

## 1) Live API Base URL

`<ADD_DEPLOYED_BASE_URL_HERE>`

### Deployment notes
- Recommended target: Railway / Render / Fly.io
- Recommended DB: Neon PostgreSQL
- Current repo defaults to local SQLite for easy local run; set `DATABASE_URL` to PostgreSQL in deployment

## 2) Local Setup

```bash
cd submission
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `.env` from `.env.example`:

Windows PowerShell:
```powershell
Copy-Item .env.example .env
```

Linux/macOS:
```bash
cp .env.example .env
```

Then run:
```bash
python -m src.seed
uvicorn src.main:app --reload
```

API docs: `http://127.0.0.1:8000/docs`

## 3) Test Accounts (after seed)

All seeded users use password: `Password123!`

- Institution: `institution1@skillbridge.local`
- Institution: `institution2@skillbridge.local`
- Programme Manager: `pm@skillbridge.local`
- Monitoring Officer: `monitor@skillbridge.local`
- Trainer: `trainer1@skillbridge.local`
- Trainer: `trainer2@skillbridge.local`
- Trainer: `trainer3@skillbridge.local`
- Trainer: `trainer4@skillbridge.local`
- Student examples: `student1@skillbridge.local`, `student2@skillbridge.local`, ..., `student15@skillbridge.local`

## 4) Sample cURL Commands

Set base URL:
```bash
BASE_URL=http://127.0.0.1:8000
```

### Auth

Signup:
```bash
curl -X POST "$BASE_URL/auth/signup" \
  -H "Content-Type: application/json" \
  -d '{"name":"Alice Student","email":"alice@student.com","password":"Password123!","role":"student","institution_id":1}'
```

Login:
```bash
curl -X POST "$BASE_URL/auth/login" \
  -H "Content-Type: application/json" \
  -d '{"email":"trainer1@skillbridge.local","password":"Password123!"}'
```

Create monitoring read token (requires Monitoring Officer login token):
```bash
curl -X POST "$BASE_URL/auth/monitoring-token" \
  -H "Authorization: Bearer <MONITORING_OFFICER_LOGIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"key":"super-secret-monitoring-key"}'
```

### Batches and Sessions

Create batch (Trainer/Institution):
```bash
curl -X POST "$BASE_URL/batches" \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"name":"Batch Z","institution_id":1}'
```

Generate invite (Trainer):
```bash
curl -X POST "$BASE_URL/batches/1/invite" \
  -H "Authorization: Bearer <TRAINER_TOKEN>"
```

Join batch with invite token (Student):
```bash
curl -X POST "$BASE_URL/batches/join" \
  -H "Authorization: Bearer <STUDENT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"token":"<INVITE_TOKEN>"}'
```

Create session (Trainer):
```bash
curl -X POST "$BASE_URL/sessions" \
  -H "Authorization: Bearer <TRAINER_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"batch_id":1,"title":"Session 1","date":"2030-01-10","start_time":"09:00:00","end_time":"10:00:00"}'
```

Mark attendance (Student):
```bash
curl -X POST "$BASE_URL/attendance/mark" \
  -H "Authorization: Bearer <STUDENT_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"session_id":1,"status":"present"}'
```

### Summaries and Monitoring

Session attendance (Trainer):
```bash
curl -X GET "$BASE_URL/sessions/1/attendance" \
  -H "Authorization: Bearer <TRAINER_TOKEN>"
```

Batch summary (Institution):
```bash
curl -X GET "$BASE_URL/batches/1/summary" \
  -H "Authorization: Bearer <INSTITUTION_TOKEN>"
```

Institution summary (Programme Manager):
```bash
curl -X GET "$BASE_URL/institutions/1/summary" \
  -H "Authorization: Bearer <PROGRAMME_MANAGER_TOKEN>"
```

Programme summary (Programme Manager):
```bash
curl -X GET "$BASE_URL/programme/summary" \
  -H "Authorization: Bearer <PROGRAMME_MANAGER_TOKEN>"
```

Monitoring attendance (Monitoring token only):
```bash
curl -X GET "$BASE_URL/monitoring/attendance" \
  -H "Authorization: Bearer <MONITORING_READ_TOKEN>"
```

## 5) Schema Design Decisions

- `batch_trainers`: explicit many-to-many so multiple trainers can be assigned to the same batch and trainer permissions can be validated route-by-route.
- `batch_invites`: invite token is persisted with creator, expiry, and `used` flag for one-time onboarding into batches.
- Dual-token monitoring approach:
  - Standard login token authenticates user role
  - Monitoring Officer exchanges login token + API key for short-lived read-scoped token
  - `/monitoring/attendance` validates the scoped token only

## 6) JWT Payload Structures

Standard login token (`/auth/login`, `/auth/signup`):
```json
{
  "sub": "<user_id>",
  "role": "student|trainer|institution|programme_manager|monitoring_officer",
  "iat": 1710000000,
  "exp": 1710086400,
  "token_use": "access"
}
```

Monitoring token (`/auth/monitoring-token`):
```json
{
  "sub": "<user_id>",
  "role": "monitoring_officer",
  "scope": "monitoring:read",
  "iat": 1710000000,
  "exp": 1710003600,
  "token_use": "monitoring_access"
}
```

### Rotation / revocation approach (real deployment)
- Use asymmetric keys (RS256) and key IDs (`kid`) for rotation
- Store active refresh/session records in DB and support server-side revocation lists
- Keep monitoring tokens very short-lived and rotate monitoring API keys via secret manager

## 7) Validation, Errors, and Testing

- Pydantic request models enforce required fields and return `422` for invalid payloads
- Foreign references are validated in app logic and return `404` (e.g. missing `batch_id`, `session_id`)
- Enrollment and role checks return `403` where required
- `/monitoring/attendance` only supports `GET`; other methods return `405`

Run tests:
```bash
cd submission
pytest -q
```

Implemented tests:
1. Student signup + login JWT flow
2. Trainer creates session with required fields
3. Student marks own attendance
4. `POST /monitoring/attendance` returns `405`
5. Protected endpoint without token returns `401`

At least two tests use real database interactions (SQLite test database, not mocks).

## 8) Status: Complete vs Partial

### Fully working locally
- Task 1 core entities and endpoints
- Task 2 JWT + RBAC + monitoring scoped token flow
- Task 3 validations and required pytest coverage
- Seed script with required data volume

### Partial / pending
- Live deployment URL not included yet (needs platform deploy)
- README placeholders: deployed URL and live curl command must be updated after deployment
- `CONTACT.txt` requires personal details from candidate

## 11) Deployment Quickstart (Railway / Render)

### Railway
1. Push `submission` folder to GitHub.
2. Create new Railway project from that repo.
3. Set Start Command:
   - `uvicorn src.main:app --host 0.0.0.0 --port $PORT`
4. Add environment variables:
   - `DATABASE_URL` (Neon PostgreSQL URL)
   - `JWT_SECRET_KEY`
   - `JWT_ALGORITHM=HS256`
   - `ACCESS_TOKEN_EXPIRE_MINUTES=1440`
   - `MONITORING_TOKEN_EXPIRE_MINUTES=60`
   - `MONITORING_API_KEY`
5. Deploy, then run seed once using Railway Shell:
   - `python -m src.seed`

### Render
1. Connect repo and create a Web Service.
2. Render auto-detects `render.yaml` in this project.
3. Add secret env vars:
   - `DATABASE_URL`
   - `MONITORING_API_KEY`
4. Deploy and run one-time seed from Render Shell:
   - `python -m src.seed`

### Post-deploy checklist
- `/health` returns 200
- `/docs` opens
- Login works for seeded roles
- Monitoring token exchange + `/monitoring/attendance` works with read token only
- Update this README with the live base URL and a real live curl example

## 9) One Security Limitation (current)

Current implementation uses stateless bearer tokens without token revocation tracking. If a token leaks, it remains valid until expiry.

With more time, I would add refresh tokens + server-side session store (revocation list), plus device/session invalidation endpoints.

## 10) What I’d Do Differently With More Time

I would split auth and attendance services into separate modules with cleaner domain/service layers and add richer audit logging (who changed what and when) for compliance-style monitoring.

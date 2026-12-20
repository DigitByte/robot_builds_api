# BE106 verification and demo guide

Verified on December 20, 2026 UTC. The public [source](https://github.com/DigitByte/robot_builds_api) and [live board](https://robot-builds-api.onrender.com/) use the Flask package `robot_builds_api`. The local checkout is `~/Desktop/robot_builds_api`. The tested and deployed main revision is [29c9d163fb6d1373931dca474891d479e31fb418](https://github.com/DigitByte/robot_builds_api/commit/29c9d163fb6d1373931dca474891d479e31fb418). The evidence commit adds documentation only. Both main and the public test clone showed a clean working tree at the tested revision.

## Demonstrate the project

1. Open [health](https://robot-builds-api.onrender.com/health), then the board. Register with a fictional address and unique password. Create a rover, move it to Testing and refresh. The stage comes from the database.
2. Show the owner query in [routes.py](../robot_builds_api/robot_builds/routes.py). The server takes the owner from a verified JWT. Every item lookup includes that owner. Another user sees the same 404 as a missing ID.
3. Show [the identity checks](../robot_builds_api/auth_utils.py). Authentication determines who the caller is. Authorization checks what they may do now. The current account row controls admin access, even when the JWT predates a promotion or demotion.
4. Run the [README](../README.md) smoke check locally. Explain the difference between PATCH and PUT by watching the description and stage after replacement. DELETE returns no body.
5. Show the migration history and restart the local containers. The volume stores PostgreSQL data separately from the app image. Render stores the live records in Neon independently of its web container.

## Milestones and checks

| Milestones | Evidence |
|---|---|
| 1–3 | Robotics project tracking, scope, resource contract and response codes in README. Existing stage tracking remains available. |
| 4–6 | Python 3.12.13, pinned runtime and test requirements, dotenv, unbound extensions and environment checks. Local factory reported development, debug true, testing false, SQLite, 15 minutes. Compose reported production, debug false, testing false, postgresql+psycopg, 15 minutes. |
| 7–11 | Fast-forwarded the clean checkout to 962bf2f to retain the dark board. Used feature/be106-backend and a real non-fast-forward merge. No manufactured lesson commits. Flask routes showed both blueprints. Local Gunicorn health returned HTTP 200 before the factory commit. |
| 12–14 | Preserved 0001 and 0002. Generated and reviewed 316424030cb9. A private copy of the existing database kept its user and owned build through upgrade. Exercised downgrade and upgrade on disposable data. Tested collision rejection, salted scrypt, normalized uniqueness and rejection of role overrides. |
| 15–17 | Tested HS256, subject, expiry, missing claims, invalid signatures, wrong algorithm and unknown accounts. On isolated Gunicorn with a one-minute lifetime the same token returned GET /me 200 immediately, then 401 TOKEN_EXPIRED after 70 seconds. Normal lifetime remained 15 minutes. |
| 18–20 | Tested two-account profile updates, forbidden fields and duplicates. On local PostgreSQL the same token returned admin ping 403, then 200 after CLI promotion. Admin list returned 200. Tests also check demotion and ordinary owner restrictions. |
| 21–22 | Inspected PostgreSQL foreign key, role constraint and email uniqueness. Tests verify SQLite foreign keys and one developer with two builds linked in both directions. |
| 23–26 | Create, list, read, PATCH, PUT and delete verified over HTTP. Both aliases and both directions of cross-owner access tested locally. Live proof below. |
| 27–30 | Generic 500, JSON errors, 405 Allow header and invalid page cases tested. Local PostgreSQL returned 10, 10, 3 and 0 rows for 23 builds at page size 10, with total 23 and pages 3. Board loaded a test project in Testing after browser registration, save and reload. |
| 31–32 | Non-root Docker image, Gunicorn on 0.0.0.0:8000, PostgreSQL 16.16, both services healthy. Alembic head 316424030cb9. Database check detected no new upgrade operations. |
| 33 | Free Render Docker service in Ohio with TLS to free Neon PostgreSQL 16.16. Neon query confirmed the same migration head. A first 12-second request timed out during rollout. Once live, HTTPS returned 200. |
| 34–35 | Anonymous fresh clone and isolated persistence checks below. Deployed and rechecked the exact merged revision. No paid plan selected. |

## Fresh clone and test evidence

Cloned into an empty temporary directory with Git credential helpers disabled. The original project had 27 passing tests. The fresh clone used a separate virtual environment, fresh ignored secrets, a separate PostgreSQL volume and host port 18325. The host had the standalone Compose executable. Equivalent Docker plugin commands are in the README.

```sh
GIT_TERMINAL_PROMPT=0 git -c credential.helper= clone https://github.com/DigitByte/robot_builds_api.git
cd robot_builds_api
git rev-parse HEAD
python3 scripts/setup_env.py
export COMPOSE_PROJECT_NAME=rbfresh20 HOST_PORT=18325
docker-compose up --build --wait
docker-compose ps
docker-compose exec -T app flask --app robot_builds_api db current
curl -i http://127.0.0.1:18325/health
python3 scripts/smoke.py http://127.0.0.1:18325
python -m venv .venv
source .venv/bin/activate
python -m pip install -q -r requirements-dev.txt
python -m pip check
python -m pytest -q
flask --app robot_builds_api db upgrade
flask --app robot_builds_api db check
git status -sb
```

Selected output from the fresh clone, with unrelated log lines omitted.

```text
29c9d163fb6d1373931dca474891d479e31fb418
316424030cb9 (head)
HTTP/1.1 200 OK
{"status":"ok"}
Owner isolation and CRUD passed.
No broken requirements found.
35 passed in 3.88s
No new upgrade operations detected.
## main...origin/main
```

No skips or unresolved failures. An intermediate migration test expected RuntimeError. Flask-Migrate wraps it in SystemExit, so the test now checks the wrapped cause and that both records survived. Ruff and Git whitespace checks passed. Gitleaks found no leaks in the scanned history.

For persistence, a separate synthetic user created build 2 named Persistent test. After `docker-compose down` and `docker-compose up --wait`, GET returned 200 with the same ID and all fields unchanged. DELETE returned 204. This passed in both local Compose projects. No volumes were removed.

## Live HTTP evidence

Render reported the first release live at 17:20:00 UTC. A separate synthetic account created build 2 before a second deployment of the same revision. After Render reported it live at 17:21:16 UTC the same token retrieved the identical record with 200. Deleting that test build returned 204. HTTPS health still returned 200 and the deployed board JavaScript matched the checkout byte for byte.

The transcript below records curl requests from [smoke.py](../scripts/smoke.py) against https://robot-builds-api.onrender.com. The capture added compact JSON response bodies and redacted emails and tokens. The first two users are A and B. B made the four consecutive item requests returning 404. A then read back its unchanged build. The empty list belongs to B. A made the remaining requests.

```text
GET /health 200
{"status":"ok"}
GET /me 401 UNAUTHENTICATED
{"error":{"code":"UNAUTHENTICATED","message":"A bearer token is required."}}
POST /registration 201
{"user":{"created_at":"2026-12-20T17:20:08.036350Z","email":"[redacted]","id":1}}
POST /registration 409 EMAIL_TAKEN
{"error":{"code":"EMAIL_TAKEN","message":"Email is already registered."}}
POST /login 200
{"access_token":"[redacted]"}
GET /me 200
{"created_at":"2026-12-20T17:20:08.036350Z","email":"[redacted]","id":1}
POST /registration 201
{"user":{"created_at":"2026-12-20T17:20:10.628455Z","email":"[redacted]","id":3}}
POST /registration 409 EMAIL_TAKEN
{"error":{"code":"EMAIL_TAKEN","message":"Email is already registered."}}
POST /login 200
{"access_token":"[redacted]"}
GET /me 200
{"created_at":"2026-12-20T17:20:10.628455Z","email":"[redacted]","id":3}
GET /admin/ping 403 FORBIDDEN
{"error":{"code":"FORBIDDEN","message":"Admin access required."}}
POST /robot-builds 400 VALIDATION_ERROR
{"error":{"code":"VALIDATION_ERROR","fields":{"user_id":"Field cannot be set."},"message":"Invalid build data."}}
POST /robot-builds 201
{"data":{"created_at":"2026-12-20T17:20:12.744639Z","description":"test","id":1,"name":"Scout","stage":"Planned","user_id":1}}
GET /robot-builds/1 404 NOT_FOUND
{"error":{"code":"NOT_FOUND","message":"Robot build not found."}}
PATCH /robot-builds/1 404 NOT_FOUND
{"error":{"code":"NOT_FOUND","message":"Robot build not found."}}
PUT /robot-builds/1 404 NOT_FOUND
{"error":{"code":"NOT_FOUND","message":"Robot build not found."}}
DELETE /robot-builds/1 404 NOT_FOUND
{"error":{"code":"NOT_FOUND","message":"Robot build not found."}}
GET /robot-builds/1 200
{"data":{"created_at":"2026-12-20T17:20:12.744639Z","description":"test","id":1,"name":"Scout","stage":"Planned","user_id":1}}
GET /robot-builds 200
{"data":{"items":[],"pagination":{"page":1,"pages":0,"per_page":20,"total":0}}}
GET /robot-builds?per_page=1 200
{"data":{"items":[{"created_at":"2026-12-20T17:20:12.744639Z","description":"test","id":1,"name":"Scout","stage":"Planned","user_id":1}],"pagination":{"page":1,"pages":1,"per_page":1,"total":1}}}
PATCH /robot-builds/1 200
{"data":{"created_at":"2026-12-20T17:20:12.744639Z","description":"test","id":1,"name":"Scout","stage":"Testing","user_id":1}}
PUT /robot-builds/1 200
{"data":{"created_at":"2026-12-20T17:20:12.744639Z","description":null,"id":1,"name":"Scout II","stage":"Planned","user_id":1}}
GET /robot-builds/1 200
{"data":{"created_at":"2026-12-20T17:20:12.744639Z","description":null,"id":1,"name":"Scout II","stage":"Planned","user_id":1}}
DELETE /robot-builds/1 204
GET /robot-builds/1 404 NOT_FOUND
{"error":{"code":"NOT_FOUND","message":"Robot build not found."}}
Owner isolation and CRUD passed.
```

## Separate deployment exercise

In a separate clone of [broken-deploy](https://github.com/Maestro-College-AI-Software-Engineering/broken-deploy/tree/6b10fb0) the web logs reported a missing JWT_SECRET and the worker failed to boot. A temporary Compose override supplied the missing secret and bound Gunicorn to 0.0.0.0. Health then returned 503 database_unavailable. Changing localhost to the Compose service name db returned HTTP 200 with {"status":"ok"}. The exercise source was left unchanged.

## Operational limits

Render auto-deploy is off. Deploy a reviewed main revision manually and check health and an authenticated operation. The public instance is a portfolio demo. Use fictional data. The three synthetic accounts remain, and the live test builds were deleted. The service has no public account deletion, verified email, rate limiting or individual token revocation. Before relying on it for private projects, add abuse controls, backup and restore drills, monitoring and a retention policy. Review [Render free instance limits](https://render.com/docs/free) and [Neon quotas](https://neon.com/pricing).

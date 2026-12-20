# How I tested Robot Builds API

For my BE106 project, I wanted to check two things beyond getting a 200 from the server. Could someone else change my build if they knew its ID? Would my project still be there after a redeploy?

The second account got a 404 on all four attempts. The original account could still read the build, and a separate test build survived a Render redeploy. **All 35 automated tests passed** in a fresh clone.

## What I tested on December 20, 2026 (UTC)

- [Public GitHub repo](https://github.com/DigitByte/robot_builds_api) · [Live board](https://robot-builds-api.onrender.com/) · [Health check](https://robot-builds-api.onrender.com/health)
- Local folder `~/Desktop/robot_builds_api`, Flask package `robot_builds_api`, branch `main`.
- Tested and deployed commit [29c9d163fb6d1373931dca474891d479e31fb418](https://github.com/DigitByte/robot_builds_api/commit/29c9d163fb6d1373931dca474891d479e31fb418). The local checkout and fresh clone were clean at this revision. Later documentation changes have no effect on the running app.

## How to demo it

1. Open the health check, then register on the board with a made-up email and unique password. Add a rover, move it to **Testing** and refresh. The stage should stay the same.
2. Open [the build routes](../robot_builds_api/robot_builds/routes.py). Look at how the query checks both the build ID and the owner. That’s why guessing a build ID doesn’t give you access.
3. Run the [local account example](../README.md#try-it-from-the-terminal). Compare the admin response before and after promotion. The [auth code](../robot_builds_api/auth_utils.py) checks the user’s current role each time.
4. Try changing just the name with PATCH and then PUT. PATCH keeps the notes. PUT clears them when you leave them out. DELETE returns 204 with an empty body.
5. Restart Compose with a saved build. The local data stays in a PostgreSQL volume. The live app stores its data in Neon.

## Course milestones

### 1–11 · Setup

I kept the existing project board and brought my local copy up to commit `962bf2f` before working on `feature/be106-backend`. The branch merged into `main` with `--no-ff`. The [README](../README.md) covers the project scope, routes and setup.

The project uses Python 3.12.13, pinned packages and dotenv. The Flask factory sets up the extensions for each environment. The routes command showed both blueprints, and the local Gunicorn health check returned 200 before the factory commit.

| Setup | Debug | Testing | Database | Token lifetime |
|---|---|---|---|---|
| Development | On | Off | SQLite | 15 minutes |
| Compose with production settings | Off | Off | PostgreSQL with Psycopg 3 | 15 minutes |

### 12–20 · Accounts and permissions

I kept migrations `0001` and `0002` and added `316424030cb9`. On a copy of the original SQLite database, the existing user and build stayed linked after the upgrade. Downgrade and upgrade checks used disposable data. The tests also cover email cleanup, duplicate addresses, separate scrypt salts and attempts to set your own role.

For the expiration test, a separate Gunicorn process used a one-minute token. The first `GET /me` returned **200**. After 70 seconds, the same token returned **401 TOKEN_EXPIRED** with the message “Access token has expired.” The normal settings stayed at 15 minutes. Tests also checked HS256, the subject, missing claims, bad signatures, the wrong algorithm and unknown accounts.

Both accounts could update their own profiles. The API rejected protected fields and duplicate emails. On local PostgreSQL, `/admin/ping` returned 403 before CLI promotion and 200 afterward with the same token. The admin list returned 200. Tests also covered demotion and confirmed admins still have to own a build to edit it.

### 21–30 · Builds and ownership

PostgreSQL had the owner foreign key, role constraint and unique email constraint. SQLite tests checked foreign keys and followed the relationship from one developer to two builds and back.

The live test used two accounts. A created build 1 before B tried any of these requests.

| Request | Account A (owner) | Account B |
|---|---|---|
| List builds | 200, one build | 200, empty list |
| GET build 1 | 200, unchanged after B’s attempts | 404 |
| PATCH build 1 | 200, moved to Testing | 404 |
| PUT build 1 | 200, renamed to Scout II | 404 |
| DELETE build 1 | 204, then GET returned 404 | 404 |

Both `/robot-builds` and `/robot_builds` use the same handlers. Local tests switched the owners around and checked both spellings. Build responses use `data`, registration uses `user` and `/me` returns the profile directly.

With 23 local builds and 10 per page, the four requests returned **10, 10, 3 and 0** builds. The total stayed at 23 and the page count stayed at 3. Other checks covered invalid page values, JSON errors, the 405 Allow header and a generic 500. On the fresh local board, Rover demo stayed in Testing after a reload.

### 31–35 · Docker and deployment

Both Compose services were healthy. Gunicorn ran as a non-root user on `0.0.0.0:8000`. PostgreSQL 16.16 reported migration `316424030cb9` at head, and the database check found no pending schema changes.

The live setup uses a free Render Docker service in Ohio and a free Neon PostgreSQL 16.16 database over TLS. Neon showed the same migration version. The first health request timed out after 12 seconds while Render was still deploying. Once the service went live, HTTPS returned 200.

## Starting from a fresh clone

The original project had 27 passing tests. To check whether someone else could run the updated repo, the fresh-clone test started in an empty temporary folder with Git credential helpers disabled. It used a new virtual environment, fresh local secrets, a separate PostgreSQL volume and port 18325. My Mac used `docker-compose` for this run. The README uses `docker compose`.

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

Here’s the relevant output from that run. I left out the install logs. To repeat it at the same revision today, run `git checkout 29c9d16` after cloning.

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

No tests were skipped. One migration test failed along the way because it expected a RuntimeError. Flask-Migrate wrapped that error in SystemExit. The updated test checks the underlying cause and verifies that both accounts survived. Ruff and Git whitespace checks passed. Gitleaks found no leaks in the history it scanned.

For the local restart check, a test account saved build 2 as **Persistent test**. After `docker-compose down` and `docker-compose up --wait`, GET returned 200 with the same ID and every field unchanged. DELETE returned 204. This worked in both local Compose projects. The volumes stayed in place.

## Live requests and redeployment

Render marked the first deployment live at 17:20:00 UTC. A separate test account created build 2 before a second deployment of the same commit. Once that deployment went live at 17:21:16 UTC, the same token retrieved the identical build with 200. Deleting it returned 204. Health still returned 200, and the board’s JavaScript matched the local file byte for byte.

These are the curl results from [smoke.py](../scripts/smoke.py) against [the live service](https://robot-builds-api.onrender.com/). The capture includes the JSON bodies with emails and tokens removed. The four 404s in a row are B’s attempts. The 200 right after them is A reading the original build back.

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

## What went wrong in the separate deployment exercise

The [broken-deploy exercise](https://github.com/Maestro-College-AI-Software-Engineering/broken-deploy/tree/6b10fb0) ran in its own clone. The web logs showed the worker couldn’t start because `JWT_SECRET` was missing. A temporary Compose override supplied the secret and bound Gunicorn to `0.0.0.0`.

That got the server running, but health still returned `503 database_unavailable`. Inside the web container, `localhost` pointed back to the web container. Switching the database host to `db` fixed it. Health returned 200 with `{"status":"ok"}`. The exercise source stayed unchanged.

## What I’d work on next

I left automatic deployment off so I can review each release before deploying it. After a release, I check health and try a request that needs a login. The three synthetic accounts from these checks remained in Neon. The test builds were deleted.

For now, use fictional data. I’d add account deletion, email verification, rate limits and a way to revoke individual tokens before using this for private projects. I’d also set up monitoring, practice restoring backups and decide how long to keep data. The [Render free plan](https://render.com/docs/free) and [Neon quotas](https://neon.com/pricing) are worth checking before a larger rollout.

# Robot Builds API

[Live project board](https://robot-builds-api.onrender.com/) · [API health](https://robot-builds-api.onrender.com/health) · [Verification and demo guide](docs/verification.md)

Use fictional data and a unique demo password. Demo accounts persist in PostgreSQL. Render may take a moment to wake up.

A personal workbench for robotics projects. Add a build, record parts and test notes, and move it through **Planned**, **Building**, **Testing**, and **Complete**. The browser board and REST API share the same owner-scoped records.

After starting Flask, open [the project board](http://127.0.0.1:5050/). Create an account or sign in, then select **Add project**. Drag a card to another column to change its stage, or select it to edit its notes or delete it. Use the search box to filter by name or notes, and press **N** to add a project. Changes persist when you sign out.

## Start with Docker

Install Git, Python 3 and Docker with Compose v2 or newer. Run the engine first. On machines with standalone Compose, replace `docker compose` with `docker-compose`. Use synthetic data for this demo.

```sh
git clone https://github.com/DigitByte/robot_builds_api.git
cd robot_builds_api
python3 scripts/setup_env.py
docker compose up --build --wait
docker compose ps
docker compose exec -T app flask --app robot_builds_api db current
curl -i http://127.0.0.1:8000/health
python3 scripts/smoke.py
```

Open [the board on port 8000](http://127.0.0.1:8000/). The smoke check uses curl and two random accounts. It verifies authentication, duplicate handling, owner isolation, pagination and a full edit and delete cycle. It removes its test build and leaves two synthetic users. Run without Python's `-O` flag so assertions are enabled.

Gunicorn starts after Alembic upgrades the database. The app waits for PostgreSQL 16 on the Compose hostname `db`. Only the app port is exposed on loopback. The named volume `robot_builds_db_data` survives `docker compose down`. Restart with `docker compose up --wait`. Avoid removing volumes unless the data is disposable.

## Local Python and SQLite

From the repository root, use Python 3.12. Run the setup script only if you have no .env. It creates private random values and refuses to overwrite an existing file. Back up an existing database before upgrading.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pip check
test -f .env || python scripts/setup_env.py
python -m pytest -q
flask --app robot_builds_api db upgrade
flask --app robot_builds_api routes
flask --app robot_builds_api run --port 5050
```

In another terminal, run `python3 scripts/smoke.py http://127.0.0.1:5050`. Tests use isolated SQLite files. The development database is under instance/. The test requirements include the pinned runtime dependencies and pytest. A venv isolates Python packages, while the Docker image also fixes the runtime and OS family.

| Setting | Purpose |
|---|---|
| APP_ENV | development enables debug, testing isolates SQLite, production requires PostgreSQL |
| DATABASE_URL | Defaults to sqlite:///robot_builds.db in development. Compose injects its own URL. Managed PostgreSQL uses TLS and Psycopg 3. |
| JWT_SECRET_KEY | Private random signing key of at least 32 bytes. Generate with Python secrets.token_hex(32). Keep stable between restarts. |
| JWT_ACCESS_LIFETIME_MINUTES | Positive whole minutes, default 15, maximum 525600 |
| POSTGRES_PASSWORD | Local Compose only. Use random hex for URL safety. Changing it does not reinitialize an existing volume. |
| HOST_PORT / PORT | Optional Compose host port / platform server port. Both default to 8000. |

## API

Use JSON objects and send `Authorization: Bearer <access_token>` on protected routes. For a working two-user example see [the curl walkthrough](scripts/smoke.py). The browser keeps the JWT in session storage.

| Method | Path | Result |
|---|---|---|
| GET | /health | Public 200 {"status":"ok"} |
| POST | /registration, /register, /auth/register | Public 201 with user object |
| POST | /login, /auth/login | Public 200 with access_token |
| GET, PATCH, PUT | /me | Caller only, 200 direct id, email and created_at. Only email can change. |
| POST | /robot-builds | 201 with data containing the saved record |
| GET | /robot-builds | 200 with data.items and data.pagination |
| GET, PATCH, PUT | /robot-builds/{id} | Owner only, 200 with data |
| DELETE | /robot-builds/{id} | Owner only, 204 empty |
| GET | /admin/ping | Current admins only, 200 |
| GET | /admin/robot-builds | Admin read-only list with data.role, items and pagination |

Registration and login take email (trimmed, lowercased, 1–255 characters) and password (8–128 characters, never trimmed, cannot be all whitespace). Registration cannot set a role. Profiles exclude hashes. The API checks email length and uniqueness but does not verify mailbox ownership.

The /robot_builds alias supports the same collection and item operations. Builds include id, name, description, stage, user_id and created_at. Only name (trimmed, 1–255), description (text or null) and stage are writable. POST and PUT require name. PUT resets omitted description to null and stage to Planned. PATCH updates only supplied fields. Stage retains the board's four values. Times use UTC.

Lists use increasing IDs. Try `?page=1&per_page=20`. Page starts at one and is capped at 2147483647. Page size is 1–50. Repeated or malformed pagination values fail. Metadata contains page, per_page, total and pages. The database filters by owner before counting. Empty lists have zero pages and past-end reads return 200 with empty items.

Errors use `{"error":{"code":"NOT_FOUND","message":"Robot build not found."}}` with optional validation fields. Expect 400 for invalid input, 401 for failed credentials, invalid or expired tokens, 403 for insufficient admin rights, 404 for absent or inaccessible records, 405 for wrong method, 409 for duplicate email, 413 for requests over 1 MiB and a generic 500 for unexpected failures.

## Try a local account

Run this Bash example against Compose with a new synthetic address. Use a unique demo password. The trusted CLI promotion below is only for an isolated local database.

```bash
base=http://127.0.0.1:8000
email="pilot-$(date +%s)@example.invalid"
credentials=$(python3 -c 'import json,secrets,sys; print(json.dumps(dict(email=sys.argv[1],password=secrets.token_hex(20))))' "$email")
post() { curl -fsS -H 'Content-Type: application/json' --data-binary @- "$base/$1"; }
echo "$credentials" | post registration
token=$(echo "$credentials" | post login | python3 -c 'import json,sys;print(json.load(sys.stdin)["access_token"])')
api() { printf 'Authorization: Bearer %s\n' "$token" | curl -sS -H @- -H 'Content-Type: application/json' "$@"; }
api "$base/me"
api -X PATCH -d "{\"email\":\"new-$email\"}" "$base/me"
id=$(api -d '{"name":"Scout"}' "$base/robot-builds" | python3 -c 'import json,sys;print(json.load(sys.stdin)["data"]["id"])')
api -X PATCH -d '{"stage":"Testing"}' "$base/robot-builds/$id"
api "$base/robot-builds/$id"
api -i -X DELETE "$base/robot-builds/$id"
api -i "$base/admin/ping"
docker compose exec -T app flask --app robot_builds_api promote-admin "new-$email"
api "$base/admin/ping"
api "$base/admin/robot-builds"
unset credentials token
```

## Design and deployment

The Flask factory loads runtime configuration, binds SQLAlchemy and Migrate, and registers the API and build blueprints. One developer owns many builds. The required indexed foreign key enforces ownership in storage. ORM relationships provide navigation in Python. Alembic manages schema changes. The email migration stops on collisions so an operator can resolve them before retrying.

Werkzeug scrypt salts and hashes passwords. Verification checks a candidate against the stored hash. HS256 signs readable JWT claims. Only the verified subject determines identity. Admin permissions come from the current database row. Ordinary routes always enforce ownership, even for admins. Signing out clears the browser token. A copied token remains valid until expiry unless the signing key changes.

For the hosted demo, create a Neon PostgreSQL database and a single Render Docker web service from main. Set APP_ENV to production, DATABASE_URL to the provider's direct PostgreSQL connection with sslmode=require, a new JWT_SECRET_KEY and a 15-minute lifetime in the service environment. Render supplies PORT. Set /health as the health path. Keep one instance and serialize migrations before scaling out. Verify with `python3 scripts/smoke.py https://YOUR-SERVICE` only on a service you control. Free instances may sleep. Health tests process availability, while the smoke check also exercises storage.

If startup fails, check `docker compose logs --tail=40 app` for missing variables, a wrong database host or migration failure. Check `docker compose ps` for DB readiness. Use HOST_PORT if 8000 is busy. For a 401, sign in again and check Bearer syntax. Keep credentials out of logs and screenshots.

This portfolio demo tracks projects and notes. It does not drive physical robots. Future work includes component inventories, rate limiting, verified account recovery and per-session revocation.

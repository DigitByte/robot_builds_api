# Robot Builds API

[Live project board](https://robot-builds-api.onrender.com/) · [API health](https://robot-builds-api.onrender.com/health) · [How I tested it](docs/verification.md)

I built this for my BE106 backend project. I wanted one place to keep track of my robot builds, what I’ve tested and what I still need to work on.

For example, I can add CatBot, write down which servos I’m using and move it from **Building** to **Testing**. When I sign back in, my notes and the build stage are still there. The board uses the same API you can try below.

## Try the board

Open the live board and use a made-up email and a unique demo password. The free Render service can take a little while to wake up. Accounts and projects stay in PostgreSQL, so keep personal info out of the demo.

Select **Add project** or press **N**. Drag a card between **Planned**, **Building**, **Testing** and **Complete**. Click a card to edit or delete it. Search checks both the project name and the notes.

## Run it with Docker

This is the setup I’d use to try the whole project locally. You’ll need Git, Python 3, curl and Docker with Compose v2 or newer. Start Docker first. If you have standalone Compose, use `docker-compose` in place of `docker compose`.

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

Open [the local board](http://127.0.0.1:8000/). The health check should return `200` and `{"status":"ok"}`. The last command runs [a two-user test](scripts/smoke.py). It creates a build under one account and checks what happens when the other account tries to change it. It also checks login, duplicate emails, pagination and deleting a build. It leaves the two test accounts and removes the test build. Leave Python’s assertions on when you run it.

Compose waits for PostgreSQL 16 to be ready at `db`. Alembic runs the migrations before Gunicorn starts. Only the app port is available on localhost. You can stop everything with `docker compose down` and bring it back with `docker compose up --wait`. Keep the `robot_builds_db_data` volume if you want to keep your builds.

## Run it with Python and SQLite

I use this setup for local development. Start in the cloned repo with Python 3.12. If you already have a database, back it up before running the migrations.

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

Open [the Flask board](http://127.0.0.1:5050/). In another terminal, run `python3 scripts/smoke.py http://127.0.0.1:5050` from the repo. The development database lives in `instance/`. Pytest uses separate temporary SQLite files.

The virtual environment keeps Python packages separate. Docker also packages the Python runtime and base OS. I pinned both the libraries the app uses directly and the packages they depend on. `requirements-dev.txt` includes those pins and pytest.

## Settings

[.env.example](.env.example) lists the local settings. `python3 scripts/setup_env.py` generates random secrets in an ignored `.env` file and won’t overwrite one you already have. Keep that file private.

| Variable | How I use it |
|---|---|
| `APP_ENV` | `development` turns on debug mode. `testing` isolates the database. `production` requires PostgreSQL and turns debug off. |
| `DATABASE_URL` | Defaults to `sqlite:///robot_builds.db` in development. Compose provides its own URL. The live app uses Psycopg 3 and TLS. |
| `JWT_SECRET_KEY` | Random signing key of at least 32 bytes. The setup script uses `secrets.token_hex(32)`. Keep it stable between restarts. |
| `JWT_ACCESS_LIFETIME_MINUTES` | Defaults to 15 minutes. Accepts whole numbers from 1 to 525600. |
| `POSTGRES_PASSWORD` | Local Compose only. Use random hex so it works in a URL. Editing this value won’t change the password in an existing volume. |
| `HOST_PORT` / `PORT` | Compose host port and server port, respectively. Both default to 8000. |

## API reference

Send JSON objects. Health, registration and login are public. For the other API routes, send `Authorization: Bearer <access_token>`. The board keeps the token in session storage.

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

### Accounts and builds

- **Accounts** use an email and password. The API trims and lowercases the email (1–255 characters). Passwords are 8–128 characters, keep their spaces and can’t be all whitespace. The API checks for duplicate addresses but doesn’t verify mailbox ownership. You can’t set a role when registering or updating a profile.
- **Builds** include `id`, `name`, `description`, `stage`, `user_id` and `created_at`. Times are UTC. You can change the name (1–255 characters after trimming), description (text or null) and stage. The older `/robot_builds` spelling works for both the list and individual builds.
- **POST and PUT** require a name. If I send just a name with PUT, the description goes back to `null` and the stage goes back to `Planned`. If I only want to change the name and keep my notes, I use PATCH.

### Lists and errors

Try `GET /robot-builds?page=1&per_page=20`. Those are the defaults. Results come back in increasing ID order. Page numbers run from 1 to 2147483647 and page size runs from 1 to 50. Repeated or invalid pagination values return 400.

The response includes `page`, `per_page`, `total` and `pages`. The API filters by owner before counting, so someone else’s projects won’t affect your total. An empty collection has zero pages. Going past the last page returns 200 with an empty list.

If I request a build that’s missing or belongs to someone else, I get the same 404 response in both cases.

```json
{"error":{"code":"NOT_FOUND","message":"Robot build not found."}}
```

Validation errors can also include `fields`. Other responses include 400 for invalid input, 401 for bad credentials or an invalid or expired token, 403 for missing admin permissions, 405 for the wrong method, 409 for duplicate email, 413 for a request over 1 MiB and a generic 500 for unexpected errors.

## Try it from the terminal

Run this Bash example against your own local Compose database. It creates a demo account with a random password, updates the email and takes Scout through a create, edit, read and delete cycle.

Watch what happens to `/admin/ping`. The first call should return 403. After the local CLI promotes the account, the same token should get 200. Only run that promotion in an isolated local setup.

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

## How it works

The [Flask factory](robot_builds_api/__init__.py) loads the settings, connects SQLAlchemy and Flask-Migrate, then registers the API and build blueprints. That lets the tests use a separate database.

One user can own several builds. The indexed `user_id` foreign key links each build to an existing user. The ORM relationships let me follow that link in Python. The [build routes](robot_builds_api/robot_builds/routes.py) check the owner on every request, even for admins. Admins have a separate read-only list.

Werkzeug uses scrypt with a different salt for each password. Login checks the password against the stored hash. A JWT’s contents are readable, so I keep sensitive data out of it. The API verifies the HS256 signature and expiration, uses the subject to look up the user and checks their current role in the database. Signing out clears the browser token. A copy can still work until it expires or the signing key changes.

## Deploying on Render and Neon

1. Create a PostgreSQL database on Neon and a single Docker web service on Render from `main`.
2. In Render, set `APP_ENV=production`, `DATABASE_URL` to the direct Neon URL with `sslmode=require`, a fresh `JWT_SECRET_KEY` and `JWT_ACCESS_LIFETIME_MINUTES=15`. Render supplies `PORT`.
3. Set the health check to `/health`. I deploy manually and run migrations at startup on one instance. Before adding instances, move migrations to a single coordinated step.
4. Check health, then run `python3 scripts/smoke.py https://YOUR-SERVICE` against your own deployment. Health tells you the server responds. The second check actually saves and reads data.

## What I check when something goes wrong

- If the app won’t start, run `docker compose logs --tail=40 app`. Check the environment, signing key and migration output. The email migration stops if two addresses become identical after cleanup. Resolve those accounts separately before retrying.
- If the database won’t connect, check `docker compose ps` and make sure the app uses `db` as the Compose hostname.
- If port 8000 is busy, change `HOST_PORT` and use the new port in your local URLs.
- If you get 401, check the Bearer header and sign in again. Keep passwords, tokens and database URLs out of screenshots.

This project tracks builds and notes. It doesn’t control hardware. I’d like to add a parts list for each build. Before using it for private work, I’d also add rate limits, verified account recovery and a way to revoke individual sessions.

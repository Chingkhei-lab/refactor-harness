# Quickstart

This is a clean-clone path that starts in one command. The compose file runs
PostgreSQL and a read-only static HTTP server for the recorded 20-run demo. It does
**not** start a model, an agent worker, or any code-execution service.

```sh
git clone https://github.com/Chingkhei-lab/refactor-harness.git
cd refactor-harness
docker compose up
```

Open <http://localhost:8080/>. The demo is a static snapshot of
`docs/results/agent-eval-20261129.jsonl`; the demo container publishes only port
8080 and serves `demo/` read-only. PostgreSQL is bound to `127.0.0.1:5433`; the
static demo is the only service intended to be reachable from another machine. Stop
it with `docker compose down` (add `-v` to remove the Postgres volume).

The demo reports **8/20 accepted patches**, 4 safe-but-forced trap runs and 8 failed
runs. Four of twelve tasks produced an accepted patch. It is not a live review screen
and it has no patch-apply endpoint.

## Run the tests

Python 3.12 is required. Docker is needed for the Postgres test database. On
Windows, use Git Bash or an activated PowerShell environment; the environment
variable examples below are POSIX style.

```sh
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[dev]"
docker compose up -d postgres
python -m alembic -c alembic.ini upgrade head
python -m pytest -q
```

The suite includes 21 approval tests and 3 static-demo tests. The approval tests
use the test database at `postgresql://app:app@localhost:5433/app_test` unless
`TEST_DATABASE_URL` is set.
No approval test calls a model.

## Start the local review screen

The review app enforces loopback only. Do not publish it through a reverse proxy or
a Docker port mapping: the WSGI app rejects a non-loopback `REMOTE_ADDR`, and that is
part of the security boundary.

```sh
export DATABASE_URL=postgresql://app:app@localhost:5433/app
python scripts/review_server.py
```

PowerShell: `$env:DATABASE_URL = "postgresql://app:app@localhost:5433/app"`.

Open <http://127.0.0.1:8765/>. A waiting candidate appears only after a runner calls
`Handover.publish` or `ReviewService.publish`; the evaluation runner does not do that
automatically. With no candidates the list is empty; that is expected. Approval only
records a decision and appends to the patch log; it does not touch a checkout. After
approval, use **Download approved patch (.diff)** and apply the file with `git apply`.
To inspect the screen without a model run, seed one clearly-labelled synthetic
candidate:

```sh
export DATABASE_URL=postgresql://app:app@localhost:5433/app
python scripts/seed_review_demo.py
```

## What `docker compose up` does not prove

- It does not run the agent or make a model call.
- It does not apply a patch or execute candidate code.
- It does not make the 20-run records a capability estimate. See
  [`docs/results/agent-eval-20261129.md`](results/agent-eval-20261129.md).

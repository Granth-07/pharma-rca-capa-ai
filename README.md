# Pharma RCA & CAPA

An evidence-linked, AI-assisted workbench for pharmaceutical deviation investigations. Built for the Razorpay Buildathon **Open Track**.

**Scope:** single user, local machine, synthetic records. This is not a validated GMP system or electronic-signature platform. AI drafts proposals; a reviewer owns conclusions and approvals.

![Evidence-linked intake from the synthetic mixer investigation](docs/verification/02-intake.png)

## Start locally

Requires Docker Desktop with Compose:

```sh
docker compose up --build -d
```

The API applies Alembic migrations and seeds one synthetic case before starting. UI: http://127.0.0.1:5173. API: http://127.0.0.1:8000/docs. PostgreSQL is internal to Compose; web/API ports bind to loopback.

Without a provider key, the app uses **deterministic-mock-v1**, a conservative offline helper that extracts explicit text and leaves causal investigation to the reviewer. It does not substitute for live model evaluation.

For live AI, set `GROQ_API_KEY` before starting Compose. In PowerShell 7:

```powershell
$env:GROQ_API_KEY = Read-Host 'Groq API key' -MaskInput
docker compose up --build -d
```

Never commit a key. Existing local `.env` configuration may also be used; the submission archive intentionally contains no environment files. Default model: `openai/gpt-oss-20b`. Live calls send supplied excerpts to Groq: use synthetic records only.

Stop with `docker compose down`. Adding `-v` deletes database volumes. This preparation tested native PostgreSQL 18; a fresh Docker/PostgreSQL 16 deployment was not verified.

## Demonstrate the product

1. Create a case. Paste a synthetic record or attach searchable PDF/text/email in the copilot and press **Send Message**.
2. Review draft fields and source citations. Unknown values remain empty. Natural-language corrections produce **Apply Changes**; reviewer overrides survive re-extraction.
3. Confirm intake and qualify evidence.
4. Generate and review 5 Whys and fishbone hypotheses. Confirm a supported cause with a human rationale.
5. Generate CAPA, assign owners/dates and measurable checks, then approve. Provide implementation evidence before completion.
6. Record FAIL effectiveness and show the closure block. Document follow-up and a passing review before closing.
7. Review audit history and reload. Closed cases reject changes until explicitly reopened with a rationale.

The current full UI script is `backend/tests/verify_submission.py`.

## Verified evidence

- **55 backend tests passed.**
- **3 frontend tests passed** without the previous request errors; TypeScript/Vite build passed.
- Full current-UI lifecycle and PostgreSQL/API restart persistence passed on a disposable database.
- Fresh live tests on the final code yielded **5/10 complete intake cases, 14/15 successful stage calls and 98/109 checks passed**. The earlier confirmation set passed 100/100 checks on rerun. Both sets use synthetic inputs.

See [evaluation](docs/evaluation/README.md), [architecture](docs/architecture.md), [submission brief](docs/SUBMISSION.md), and [pitch script](docs/pitch-script.txt). No time savings, real manufacturer outcomes, regulatory validation or customer adoption are claimed.

## Developer verification

Python 3.12 and Node.js 20+:

```sh
python -m pip install -r backend/requirements-dev.txt
python -m playwright install chromium
python -m pytest -q
npm --prefix frontend ci
npm --prefix frontend test -- --run
npm --prefix frontend run build
```

For native development, set `DATABASE_URL` (asyncpg) and `SYNC_DATABASE_URL` (psycopg2) to a local test PostgreSQL database:

```sh
python -m alembic -c backend/alembic.ini upgrade head
python -m backend.app.seed
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# Separate terminal:
npm --prefix frontend run dev
```

On a disposable running stack:

```sh
python backend/tests/verify_submission.py
```

Options: `REVIEW_API_URL`, `REVIEW_UI_URL`, `REVIEW_EXPECT_LIVE=1`, `REVIEW_RECORD=1`, `REVIEW_ARTIFACT_DIR`. The script creates synthetic cases.

Reproduce the live regression with a configured provider key:

```sh
python -m backend.evaluation.run_live --dataset backend/evaluation/confirmation.json --output docs/evaluation/new-run.json
```

Live outputs can vary. Failed live calls remain explicit; they are never silently replaced by demo answers. API clients may use `If-Match` for stale-write rejection and `Idempotency-Key` on AI requests. The browser is intended for one investigator, not collaborative editing.

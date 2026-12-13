# Security

FundLens runs on one computer, for one person, with public data. The controls are built so that a real
donor database would have the right starting point.

## Controls

| Area | Control |
|---|---|
| Database | Three roles. The owner migrates and loads. `fundlens_reader` can read only `analytics`, `fundlens_bi` only `bi`. Neither can write, and the reader has an 8-second limit |
| Private columns | Donor codes and message texts are not stored. Views leave out the rest |
| SQL injection | Filter values are always bound parameters. Columns come from a fixed list |
| Assistant | Typed plan, no model-written SQL, SQL guard, number check. See [AI_EVALUATION.md](AI_EVALUATION.md) |
| API | Optional bearer token compared in constant time, 20 assistant questions a minute per address, strict input schemas, CORS list |
| Errors | Database messages and stack traces never reach the client |
| Logs | Path, status and time only. Assistant questions are logged with emails, phone numbers and keys removed |
| Secrets | Only in `.env`, which Git ignores. `python scripts/check_secrets.py` searches the whole history |
| Network | PostgreSQL and the Docker ports listen on 127.0.0.1 |
| Containers | Ordinary user, no privilege escalation, and the API never receives the owner password |

## Checks run on December 13, 2026

- `check_secrets.py`: every stored file version, no secrets found.
- `pip-audit` on `requirements.lock.txt`: no known vulnerabilities.
- `npm audit`: 0 vulnerabilities.
- Ruff security rules: pass.

CI repeats these and adds gitleaks. CI has not run yet, because the repository is not published.

## Before real donor data goes in

1. Replace the shared token with user accounts and roles. `VITE_API_TOKEN` is compiled into the JavaScript, so anyone
   who can open the site can read it. It suits a private network only.
2. Use HTTPS and a secret manager.
3. Move the rate limit to a shared store if more than one API process runs.
4. Agree on retention of the assistant log, and review what is sent to the model provider.
5. Encrypt backups and record who reads what.

## Report a problem

Open an issue without the details, and ask for a private channel.

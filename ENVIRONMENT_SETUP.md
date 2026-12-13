# Environment Setup

State of the development machine on December 13, 2026. Windows 11 Enterprise, no administrator rights used.

## Tools

| Tool | Version | Installed | Connected | Functional check | Limits |
|---|---|---|---|---|---|
| Python | 3.13.7 | Already there | n/a | 194 tests pass | |
| Node, npm | 22.15.0, 11.7.0 | Already there | n/a | Build and 11 tests pass | |
| PostgreSQL | 17.12 | Portable copy in `~/.fundlens`, not a Windows service | 127.0.0.1:5544 | Full load and reconciliation | Must be started by hand after a restart |
| Power BI Desktop | 2.160 | With winget, approved by the owner | Local | Both reports opened, refreshed and compared with SQL | Windows only |
| Microsoft Edge | Already there | Already there | Local | 25 browser tests | CI uses Chromium |
| Docker | none | **No** | No | Files pass a syntax check only | Compose has never been run |
| Claude API | `claude-opus-5-5` by default | SDK installed | **No key** | Tested with a stand-in client | Live accuracy unknown |

## Skills, in `.claude/skills/`

| Skill | Origin | Check |
|---|---|---|
| frontend-design, webapp-testing, xlsx, pdf, claude-api, skill-creator | Anthropic's official repository | Files present and listed by Claude Code |
| data-engineering, sql-analytics, powerbi-expert, fundraising-analytics, data-quality, ai-validation, ui-ux-design, software-testing | Written for this project | Valid name and description, rules match the code |

## MCP server

| Server | Version | Scope | Status |
|---|---|---|---|
| Microsoft Power BI Modeling MCP | `@microsoft/powerbi-modeling-mcp@1.0.1` | Project, in `.mcp.json`. License accepted by the owner | Working. `powerbi/mcp_client.py` starts the same server to load the model and run DAX |

Claude Code asks for approval the first time it opens this folder. Until then the server is not available to the
assistant in the editor. The validation scripts do not need that approval.

## Set up a Windows computer without Docker

1. Install Python 3.13 and Node 22.
2. Download the PostgreSQL 17 **binaries** zip from [EDB](https://www.enterprisedb.com/download-postgresql-binaries)
   and unpack it so that `%USERPROFILE%\.fundlens\pgsql\bin` exists.
3. Run these in the project folder, one at a time:

```powershell
Copy-Item .env.example .env
```
```powershell
python -m venv .venv; .venv\Scripts\Activate.ps1; pip install -r requirements.lock.txt
```
```powershell
npm ci --prefix frontend
```

4. Put three different passwords in `.env`, then:

```powershell
python scripts/local_postgres.py start
```
```powershell
python -X utf8 scripts/download_data.py; python -X utf8 -m etl.pipeline
```
```powershell
python -X utf8 -m uvicorn backend.app.main:app
```
```powershell
npm run dev --prefix frontend
```

The database files live outside the project because PostgreSQL's setup fails in paths with Hebrew letters.

## Steps only you can do

| Step | Why | How |
|---|---|---|
| Approve the project MCP server | Claude Code asks the owner | Run `claude` in this folder and approve `powerbi-modeling-mcp` |
| Connect Power BI to PostgreSQL | It needs a password typed in Desktop | [POWER_BI_SETUP.md](docs/POWER_BI_SETUP.md) |
| Turn on live Claude answers | A key and the cost are yours | Put `ANTHROPIC_API_KEY` in `.env` and restart the API |
| Run the live benchmark | It costs money | [AI_EVALUATION.md](docs/AI_EVALUATION.md) |
| Publish to GitHub | Needs your decision. CI starts with the first push | Create the repository and push `main` |
| Test Docker | Docker Desktop needs administrator rights | `docker compose up --build` |

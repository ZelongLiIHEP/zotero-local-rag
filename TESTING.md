# Testing Guide

Run these checks before publishing or after changing core logic.

## Backend Tests

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\test_backend.ps1
```

This compiles backend Python files and runs unit tests.

## Frontend Build

```powershell
cd frontend
npm install
npm run build
cd ..
```

## Service Startup

```powershell
Copy-Item .env.example .env
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1
```

Check health:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

## Zotero Check

Start Zotero Desktop, enable the Local API, then run:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/zotero/collections
```

Expected result: a JSON tree of Zotero collections.

## Demo Ingest

1. Create a Zotero collection named `Zotero Local RAG Demo`.
2. Drag the PDFs from `samples/` into it.
3. Configure model API profiles in the web UI.
4. Select the demo collection and click `Build Index`.
5. Ask: `What is the demo workflow for local Zotero RAG?`

Expected result: the answer contains citation numbers, and the collapsed References section expands to Zotero PDF links.

## Repository Hygiene Before Push

```powershell
git status --short --ignored
rg -n "data/uploads|\.db" -g "!frontend/node_modules/**" -g "!data/**" -g "!.venv/**"
```

Only source, docs, scripts, config examples, lockfiles, and `samples/` should be tracked.

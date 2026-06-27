# Zotero Local RAG

A local-first Windows web app for asking questions over a Zotero Desktop collection. It reads Zotero collections through the Zotero Local API, copies PDF attachments into a local workspace, extracts page-level text, builds a persistent local Chroma vector index, and answers with clickable Zotero PDF page links.

The app is single-user and local by default. Model calls use OpenAI-compatible embedding and chat APIs configured from the web UI. API keys stay on the backend in your local `.env` file.

## Features

- Select a Zotero collection from the browser.
- Ingest PDF attachments and Zotero metadata.
- Build a local SQLite + Chroma RAG index.
- Ask full-text questions with page-level Zotero citations.
- Ask metadata questions such as author/year/journal queries using exact SQLite search.
- Save multiple model API profiles, for example Aliyun/Qwen embeddings plus DeepSeek chat.
- Detect when a collection is already built for the current embedding model.

## Windows Requirements

Install these first:

- Windows 10 or 11
- Git for Windows
- Python 3.11 or newer
- Node.js 20 or newer, including npm
- Zotero Desktop 7 or newer

In Zotero Desktop, enable the Local API and keep Zotero running while using this app.

## Install From GitHub

```powershell
git clone https://github.com/<your-user>/zotero-local-rag.git
cd zotero-local-rag
```

Create and install the Python backend environment:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Install and build the frontend:

```powershell
cd frontend
npm install
npm run build
cd ..
```

Create local configuration:

```powershell
Copy-Item .env.example .env
```

Usually you can leave `ZOTERO_STORAGE_DIR` blank. If PDF ingest says attachments are missing, set it to your Zotero storage directory. Common locations are:

```text
C:\Users\<you>\Zotero\storage
C:\Users\<you>\AppData\Roaming\Zotero\Zotero\Profiles\<profile>\storage
```

## Run

Start the local web service:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev.ps1
```

Open:

```text
http://127.0.0.1:8000
```

Stop the service:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\stop_dev.ps1
```

## Configure Model APIs

Open the web app and use the `Model API` panel. You can create multiple profiles and switch between them.

Each profile has separate settings for embeddings and chat:

- Embedding provider name, base URL, API key, and model name.
- Chat provider name, base URL, API key, and model name.

The base URL should be an OpenAI-compatible endpoint, usually ending in `/v1` or the provider equivalent. The model field must contain a model name, not a URL.

For providers that limit embedding batch size, set this in `.env`:

```text
EMBEDDING_BATCH_SIZE=20
```

## First Test With Demo Files

This repository includes synthetic demo PDFs in `samples/`. They are not real papers and are safe to publish.

1. Open Zotero.
2. Create a collection named `Zotero Local RAG Demo`.
3. Drag the two PDFs from `samples/` into that collection.
4. In the web app, select the demo collection.
5. Click `Build Index`.
6. Ask: `What is the demo workflow for local Zotero RAG?`

You should receive an answer with clickable citation numbers. Expanding `References` shows the full source list.

## Use With Your Zotero Library

1. Put the target papers in one Zotero collection.
2. Make sure each item has a PDF attachment.
3. Select the collection in the web app.
4. Click `Build Index`.
5. Ask questions in the Literature Q&A box.

If the selected collection has already been indexed with the current embedding profile, `Build Index` becomes `Built`. Use `Rebuild` to force a fresh index.

## Useful Checks

Backend tests:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\test_backend.ps1
```

Health endpoint:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Zotero collection endpoint:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/zotero/collections
```

## Troubleshooting

- Browser keeps loading: confirm `frontend/dist` exists by running `npm run build`, then restart `scripts/dev.ps1`.
- Zotero collections fail: start Zotero Desktop and enable the Local API.
- PDF file not found: set `ZOTERO_STORAGE_DIR` in `.env` to your Zotero `storage` folder.
- API key error: save the correct provider key in the web UI profile. Embedding and chat can use different keys.
- Embedding batch error: lower `EMBEDDING_BATCH_SIZE` in `.env`.
- Zotero citation opens the PDF but not the page: page jumping depends on Zotero version and PDF attachment state.

## Privacy and Security

Do not commit local data. The repository ignores `.env`, `data/`, copied PDFs, Chroma indexes, SQLite databases, logs, virtual environments, and build outputs.

OpenAI-compatible providers receive the text chunks required for embeddings and answering. Zotero metadata, copied PDFs, extracted text, and vectors are stored only under your local `data/` directory.

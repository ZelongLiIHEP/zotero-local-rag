# Security Policy

This project is designed for local, single-user use on Windows.

## Do Not Commit Local Data

Never commit these files or folders:

- `.env`
- `data/`
- copied Zotero PDFs
- SQLite databases
- Chroma vector indexes
- logs
- virtual environments
- frontend build output

The included `.gitignore` excludes them by default.

## API Keys

API keys are saved only in your local `.env` file by the backend. The frontend receives only `hasApiKey` status flags, not key values.

If a key is accidentally committed, revoke it at the provider immediately and rewrite the Git history before publishing.

## Data Sent to Model Providers

Embedding providers receive extracted text chunks. Chat providers receive retrieved text snippets and your question. Use providers and documents appropriate for your privacy requirements.

## Network Exposure

The app binds to `127.0.0.1` by default. Do not expose it to a public network without adding authentication and reviewing data handling.

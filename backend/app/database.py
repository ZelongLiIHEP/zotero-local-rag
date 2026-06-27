import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS collections (
  key TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  parent_key TEXT
);

CREATE TABLE IF NOT EXISTS items (
  item_key TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  date TEXT,
  year INTEGER,
  publication_title TEXT,
  doi TEXT,
  abstract TEXT,
  item_type TEXT,
  zotero_url TEXT,
  raw_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS item_collections (
  collection_key TEXT NOT NULL,
  item_key TEXT NOT NULL,
  PRIMARY KEY (collection_key, item_key)
);

CREATE TABLE IF NOT EXISTS creators (
  item_key TEXT NOT NULL,
  creator_type TEXT,
  first_name TEXT,
  last_name TEXT,
  full_name TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_creators_name ON creators(full_name);

CREATE TABLE IF NOT EXISTS attachments (
  attachment_key TEXT PRIMARY KEY,
  item_key TEXT NOT NULL,
  title TEXT,
  source_path TEXT,
  stored_path TEXT,
  content_type TEXT,
  md5 TEXT,
  zotero_link TEXT
);

CREATE TABLE IF NOT EXISTS chunks (
  id TEXT PRIMARY KEY,
  collection_key TEXT NOT NULL,
  item_key TEXT NOT NULL,
  attachment_key TEXT NOT NULL,
  page INTEGER NOT NULL,
  chunk_index INTEGER NOT NULL,
  text TEXT NOT NULL,
  char_count INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chunks_collection ON chunks(collection_key);
CREATE INDEX IF NOT EXISTS idx_chunks_item ON chunks(item_key);

CREATE TABLE IF NOT EXISTS jobs (
  job_id TEXT PRIMARY KEY,
  collection_key TEXT NOT NULL,
  stage TEXT NOT NULL,
  status TEXT NOT NULL,
  percent REAL NOT NULL,
  done INTEGER NOT NULL,
  total INTEGER NOT NULL,
  current_title TEXT,
  warnings TEXT NOT NULL,
  error TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);


CREATE TABLE IF NOT EXISTS api_profiles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  is_default INTEGER NOT NULL DEFAULT 0,
  embedding_provider_name TEXT NOT NULL,
  embedding_base_url TEXT NOT NULL,
  embedding_api_key TEXT NOT NULL,
  embedding_model TEXT NOT NULL,
  chat_provider_name TEXT NOT NULL,
  chat_base_url TEXT NOT NULL,
  chat_api_key TEXT NOT NULL,
  chat_model TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS index_states (
  collection_key TEXT NOT NULL,
  embedding_signature TEXT NOT NULL,
  embedding_provider_name TEXT NOT NULL,
  embedding_base_url TEXT NOT NULL,
  embedding_model TEXT NOT NULL,
  item_count INTEGER NOT NULL,
  chunk_count INTEGER NOT NULL,
  built_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (collection_key, embedding_signature)
);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.init()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.executescript(SCHEMA)

    def upsert_collection(self, key: str, name: str, parent_key: str | None) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO collections(key, name, parent_key) VALUES (?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET name=excluded.name, parent_key=excluded.parent_key",
                (key, name, parent_key),
            )

    def upsert_item(self, collection_key: str, item: dict) -> None:
        data = item.get("data", item)
        item_key = data["key"]
        year = parse_year(data.get("date"))
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO items(item_key, title, date, year, publication_title, doi, abstract, item_type, zotero_url, raw_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(item_key) DO UPDATE SET
                  title=excluded.title,
                  date=excluded.date,
                  year=excluded.year,
                  publication_title=excluded.publication_title,
                  doi=excluded.doi,
                  abstract=excluded.abstract,
                  item_type=excluded.item_type,
                  zotero_url=excluded.zotero_url,
                  raw_json=excluded.raw_json
                """,
                (
                    item_key,
                    data.get("title") or "Untitled",
                    data.get("date"),
                    year,
                    data.get("publicationTitle") or data.get("proceedingsTitle"),
                    data.get("DOI"),
                    data.get("abstractNote"),
                    data.get("itemType"),
                    data.get("url"),
                    json.dumps(data, ensure_ascii=False),
                ),
            )
            conn.execute(
                "INSERT OR IGNORE INTO item_collections(collection_key, item_key) VALUES (?, ?)",
                (collection_key, item_key),
            )
            conn.execute("DELETE FROM creators WHERE item_key = ?", (item_key,))
            for creator in data.get("creators", []):
                full_name = creator_full_name(creator)
                if not full_name:
                    continue
                conn.execute(
                    "INSERT INTO creators(item_key, creator_type, first_name, last_name, full_name) VALUES (?, ?, ?, ?, ?)",
                    (
                        item_key,
                        creator.get("creatorType"),
                        creator.get("firstName"),
                        creator.get("lastName"),
                        full_name,
                    ),
                )

    def upsert_attachment(self, attachment: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO attachments(attachment_key, item_key, title, source_path, stored_path, content_type, md5, zotero_link)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(attachment_key) DO UPDATE SET
                  item_key=excluded.item_key,
                  title=excluded.title,
                  source_path=excluded.source_path,
                  stored_path=excluded.stored_path,
                  content_type=excluded.content_type,
                  md5=excluded.md5,
                  zotero_link=excluded.zotero_link
                """,
                (
                    attachment["attachment_key"],
                    attachment["item_key"],
                    attachment.get("title"),
                    attachment.get("source_path"),
                    attachment.get("stored_path"),
                    attachment.get("content_type"),
                    attachment.get("md5"),
                    attachment.get("zotero_link"),
                ),
            )

    def replace_chunks(self, collection_key: str, attachment_key: str, rows: list[dict]) -> None:
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM chunks WHERE collection_key = ? AND attachment_key = ?",
                (collection_key, attachment_key),
            )
            conn.executemany(
                """
                INSERT INTO chunks(id, collection_key, item_key, attachment_key, page, chunk_index, text, char_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        row["id"],
                        row["collection_key"],
                        row["item_key"],
                        row["attachment_key"],
                        row["page"],
                        row["chunk_index"],
                        row["text"],
                        len(row["text"]),
                    )
                    for row in rows
                ],
            )



    def list_api_profiles(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM api_profiles ORDER BY is_default DESC, id ASC").fetchall()
            return [profile_public_dict(row) for row in rows]

    def list_api_profiles_with_keys(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM api_profiles ORDER BY is_default DESC, id ASC").fetchall()
            return [dict(row) for row in rows]

    def get_api_profile(self, profile_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM api_profiles WHERE id = ?", (profile_id,)).fetchone()
            return dict(row) if row else None

    def save_api_profile(self, profile: dict, profile_id: int | None = None, make_default: bool = True) -> int:
        with self.connect() as conn:
            if profile_id is None:
                cursor = conn.execute(
                    """
                    INSERT INTO api_profiles(name, is_default, embedding_provider_name, embedding_base_url, embedding_api_key, embedding_model,
                                             chat_provider_name, chat_base_url, chat_api_key, chat_model)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        profile["name"],
                        1 if make_default else 0,
                        profile["embedding_provider_name"],
                        profile["embedding_base_url"],
                        profile["embedding_api_key"],
                        profile["embedding_model"],
                        profile["chat_provider_name"],
                        profile["chat_base_url"],
                        profile["chat_api_key"],
                        profile["chat_model"],
                    ),
                )
                profile_id = int(cursor.lastrowid)
            else:
                conn.execute(
                    """
                    UPDATE api_profiles SET
                      name = ?,
                      embedding_provider_name = ?,
                      embedding_base_url = ?,
                      embedding_api_key = ?,
                      embedding_model = ?,
                      chat_provider_name = ?,
                      chat_base_url = ?,
                      chat_api_key = ?,
                      chat_model = ?,
                      updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                    """,
                    (
                        profile["name"],
                        profile["embedding_provider_name"],
                        profile["embedding_base_url"],
                        profile["embedding_api_key"],
                        profile["embedding_model"],
                        profile["chat_provider_name"],
                        profile["chat_base_url"],
                        profile["chat_api_key"],
                        profile["chat_model"],
                        profile_id,
                    ),
                )
            if make_default:
                conn.execute("UPDATE api_profiles SET is_default = 0 WHERE id <> ?", (profile_id,))
                conn.execute("UPDATE api_profiles SET is_default = 1 WHERE id = ?", (profile_id,))
            return profile_id

    def delete_api_profile(self, profile_id: int) -> None:
        with self.connect() as conn:
            row = conn.execute("SELECT is_default FROM api_profiles WHERE id = ?", (profile_id,)).fetchone()
            if row is None:
                return
            was_default = bool(row["is_default"])
            conn.execute("DELETE FROM api_profiles WHERE id = ?", (profile_id,))
            if was_default:
                next_row = conn.execute("SELECT id FROM api_profiles ORDER BY id ASC LIMIT 1").fetchone()
                if next_row:
                    conn.execute("UPDATE api_profiles SET is_default = 1 WHERE id = ?", (next_row["id"],))

    def ensure_api_profile(self, profile: dict) -> int | None:
        if not profile.get("embedding_api_key") or not profile.get("chat_api_key"):
            return None
        with self.connect() as conn:
            count = conn.execute("SELECT COUNT(*) AS count FROM api_profiles").fetchone()["count"]
        if count:
            return None
        return self.save_api_profile(profile, make_default=True)

    def mark_index_built(self, collection_key: str, embedding_signature: str, embedding_provider_name: str, embedding_base_url: str, embedding_model: str, item_count: int, chunk_count: int) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO index_states(collection_key, embedding_signature, embedding_provider_name, embedding_base_url, embedding_model, item_count, chunk_count, built_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(collection_key, embedding_signature) DO UPDATE SET
                  embedding_provider_name = excluded.embedding_provider_name,
                  embedding_base_url = excluded.embedding_base_url,
                  embedding_model = excluded.embedding_model,
                  item_count = excluded.item_count,
                  chunk_count = excluded.chunk_count,
                  built_at = CURRENT_TIMESTAMP
                """,
                (collection_key, embedding_signature, embedding_provider_name, embedding_base_url, embedding_model, item_count, chunk_count),
            )

    def index_status(self, collection_key: str, embedding_signature: str) -> dict:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM index_states WHERE collection_key = ? AND embedding_signature = ?",
                (collection_key, embedding_signature),
            ).fetchone()
            chunk_count = conn.execute("SELECT COUNT(*) AS count FROM chunks WHERE collection_key = ?", (collection_key,)).fetchone()["count"]
            item_count = conn.execute("SELECT COUNT(DISTINCT item_key) AS count FROM chunks WHERE collection_key = ?", (collection_key,)).fetchone()["count"]
            if row is None and chunk_count:
                return {"built": True, "inferred": True, "chunkCount": chunk_count, "itemCount": item_count, "builtAt": None}
            if row is None:
                return {"built": False, "inferred": False, "chunkCount": chunk_count, "itemCount": item_count, "builtAt": None}
            return {
                "built": True,
                "inferred": False,
                "chunkCount": row["chunk_count"],
                "itemCount": row["item_count"],
                "builtAt": row["built_at"],
                "embeddingModel": row["embedding_model"],
                "embeddingProviderName": row["embedding_provider_name"],
            }

    def item_details(self, item_key: str) -> dict | None:
        with self.connect() as conn:
            item = conn.execute("SELECT * FROM items WHERE item_key = ?", (item_key,)).fetchone()
            if item is None:
                return None
            creators = conn.execute("SELECT * FROM creators WHERE item_key = ?", (item_key,)).fetchall()
            attachments = conn.execute("SELECT * FROM attachments WHERE item_key = ?", (item_key,)).fetchall()
            return {
                "item": dict(item),
                "creators": [dict(row) for row in creators],
                "attachments": [dict(row) for row in attachments],
            }


def profile_public_dict(row: sqlite3.Row | dict) -> dict:
    data = dict(row)
    return {
        "id": data["id"],
        "name": data["name"],
        "isDefault": bool(data["is_default"]),
        "embedding": {
            "providerName": data["embedding_provider_name"],
            "baseUrl": data["embedding_base_url"],
            "model": data["embedding_model"],
            "hasApiKey": bool(data["embedding_api_key"]),
        },
        "chat": {
            "providerName": data["chat_provider_name"],
            "baseUrl": data["chat_base_url"],
            "model": data["chat_model"],
            "hasApiKey": bool(data["chat_api_key"]),
        },
    }


def parse_year(value: str | None) -> int | None:
    if not value:
        return None
    import re

    match = re.search(r"(19|20)\d{2}", value)
    return int(match.group(0)) if match else None


def creator_full_name(creator: dict) -> str:
    if creator.get("name"):
        return creator["name"].strip()
    return " ".join(part for part in [creator.get("firstName"), creator.get("lastName")] if part).strip()


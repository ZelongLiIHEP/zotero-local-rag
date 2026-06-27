import hashlib
import shutil
from pathlib import Path
from typing import Any

import httpx

from .config import Settings


class ZoteroClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base = settings.zotero_api_base.rstrip("/")
        self.user_path = settings.zotero_user_path.strip("/")

    async def check(self) -> None:
        async with httpx.AsyncClient(timeout=8, trust_env=False) as client:
            response = await client.get(f"{self.base}/{self.user_path}/collections", headers=self.settings.zotero_headers)
        if response.status_code in {403, 404}:
            raise RuntimeError(
                "Zotero Local API is not reachable. Start Zotero Desktop and enable the Local API, "
                "then check ZOTERO_USER_PATH in .env."
            )
        response.raise_for_status()

    async def collections(self) -> list[dict[str, Any]]:
        rows = await self._paged(f"{self.base}/{self.user_path}/collections")
        return rows

    async def collection_items_recursive(self, collection_key: str) -> list[dict[str, Any]]:
        rows = await self._paged(
            f"{self.base}/{self.user_path}/collections/{collection_key}/items",
            params={"itemType": "-attachment", "include": "data"},
        )
        child_collections = [
            row["data"]["key"]
            for row in await self.collections()
            if row.get("data", {}).get("parentCollection") == collection_key
        ]
        for child_key in child_collections:
            rows.extend(await self.collection_items_recursive(child_key))
        return rows

    async def pdf_attachments(self, item_key: str) -> list[dict[str, Any]]:
        children = await self._paged(
            f"{self.base}/{self.user_path}/items/{item_key}/children",
            params={"itemType": "attachment", "include": "data"},
        )
        pdfs = []
        for child in children:
            data = child.get("data", {})
            if data.get("contentType") == "application/pdf" or str(data.get("filename", "")).lower().endswith(".pdf"):
                pdfs.append(child)
        return pdfs

    def resolve_attachment_path(self, attachment: dict[str, Any]) -> Path | None:
        data = attachment.get("data", {})
        key = data.get("key")
        path_value = data.get("path") or data.get("filename")
        if not key or not path_value:
            return None
        if str(path_value).startswith("storage:"):
            if self.settings.zotero_storage_dir is None:
                return None
            return self.settings.zotero_storage_dir / key / str(path_value).replace("storage:", "", 1)
        path = Path(path_value)
        if path.is_absolute():
            return path
        if self.settings.zotero_storage_dir is not None:
            return self.settings.zotero_storage_dir / key / path.name
        return path

    def copy_attachment(self, attachment: dict[str, Any], target_dir: Path) -> dict[str, Any]:
        data = attachment.get("data", {})
        source = self.resolve_attachment_path(attachment)
        if source is None or not source.exists():
            raise FileNotFoundError(f"PDF attachment {data.get('key')} was not found. Check ZOTERO_STORAGE_DIR.")
        attachment_key = data["key"]
        target_dir.mkdir(parents=True, exist_ok=True)
        digest = file_md5(source)
        target = target_dir / f"{attachment_key}-{digest[:10]}.pdf"
        if not target.exists():
            shutil.copy2(source, target)
        return {
            "attachment_key": attachment_key,
            "item_key": data.get("parentItem"),
            "title": data.get("title") or source.name,
            "source_path": str(source),
            "stored_path": str(target),
            "content_type": data.get("contentType"),
            "md5": digest,
            "zotero_link": zotero_pdf_url(attachment_key, None),
        }

    async def _paged(self, url: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        start = 0
        limit = 100
        async with httpx.AsyncClient(timeout=30, trust_env=False) as client:
            while True:
                page_params = dict(params or {})
                page_params.update({"start": start, "limit": limit, "format": "json"})
                response = await client.get(url, params=page_params, headers=self.settings.zotero_headers)
                response.raise_for_status()
                batch = response.json()
                rows.extend(batch)
                if len(batch) < limit:
                    break
                start += limit
        return rows


def file_md5(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def zotero_pdf_url(attachment_key: str, page: int | None) -> str:
    suffix = f"?page={page}" if page else ""
    return f"zotero://open-pdf/library/items/{attachment_key}{suffix}"


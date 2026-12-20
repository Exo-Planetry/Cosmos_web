"""Safe, bounded HTTP extractor with domain allowlisting, retries, ETag support, and atomic writes."""

from __future__ import annotations

import hashlib
import logging
import os
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import yaml

logger = logging.getLogger(__name__)
ROOT = Path(__file__).resolve().parents[2]
REGISTRY_PATH = Path(__file__).resolve().parents[1] / "config" / "source_registry.yaml"


def load_source_registry(path: Path = REGISTRY_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict) or "sources" not in data:
        raise ValueError(f"Invalid source registry format: {path}")
    return data


def validate_url_allowed(url: str, allowed_domains: list[str]) -> None:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"Only HTTPS endpoints are allowed in extractor, got: {parsed.scheme}")
    host = (parsed.hostname or "").lower()
    if host not in {d.lower() for d in allowed_domains}:
        raise ValueError(f"Domain '{host}' is not in the trusted source allowlist")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_html_or_error_payload(sample: bytes, content_type: str) -> str | None:
    """Detect HTML error pages, maintenance responses, or TAP XML error payloads."""
    ct = (content_type or "").lower()
    low = sample[:512].lstrip().lower()
    if "text/html" in ct or low.startswith(b"<!doctype html") or low.startswith(b"<html"):
        return "Response appears to be an HTML page rather than a dataset"
    if b"<votable" in low and b"error" in sample[:2048].lower():
        return "Response appears to be a TAP/VOTable error payload"
    if b"usageerror" in low or b"server error" in low:
        return "Provider returned an error message payload"
    return None


@dataclass
class ExtractResult:
    source_id: str
    status: str  # fresh | cached | stale | unavailable | skipped | invalid
    path: str | None = None
    bytes_downloaded: int = 0
    sha256: str | None = None
    retries: int = 0
    etag: str | None = None
    last_modified: str | None = None
    message: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


class SafeExtractor:
    """Bounded, retry-aware, atomic dataset downloader for allowlisted official endpoints."""

    def __init__(
        self,
        registry: dict[str, Any] | None = None,
        timeout: float = 30.0,
        max_retries: int = 3,
        max_download_bytes: int = 100 * 1024 * 1024,
        offline: bool = False,
    ) -> None:
        self.registry = registry or load_source_registry()
        self.allowed_domains = list(self.registry.get("allowed_domains", []))
        self.timeout = timeout
        self.max_retries = max_retries
        self.max_download_bytes = max_download_bytes
        self.offline = offline

    def resolve_local_snapshot(self, source_id: str) -> Path | None:
        cfg = self.registry.get("sources", {}).get(source_id)
        if not cfg:
            return None
        snap = cfg.get("local_snapshot")
        if not snap:
            return None
        p = (ROOT / snap).resolve()
        if not str(p).startswith(str(ROOT.resolve())):
            raise ValueError(f"Path traversal blocked for source {source_id}: {snap}")
        return p if p.exists() else None

    def fetch_to_file(
        self,
        source_id: str,
        url: str,
        dest: Path,
        params: dict[str, Any] | None = None,
        expected_types: tuple[str, ...] = ("csv", "json", "text", "octet-stream", "fits"),
        etag: str | None = None,
        last_modified: str | None = None,
        dry_run: bool = False,
    ) -> ExtractResult:
        validate_url_allowed(url, self.allowed_domains)
        dest = dest.resolve()
        if not str(dest).startswith(str(ROOT.resolve())):
            raise ValueError(f"Destination path escapes workspace: {dest}")

        if dry_run:
            return ExtractResult(
                source_id=source_id,
                status="skipped",
                path=str(dest.relative_to(ROOT)),
                message=f"[dry-run] Would fetch {url}",
            )

        if self.offline:
            if dest.exists():
                return ExtractResult(
                    source_id=source_id,
                    status="cached",
                    path=str(dest.relative_to(ROOT)),
                    sha256=sha256_file(dest),
                    message="Offline mode: using existing local file",
                )
            return ExtractResult(
                source_id=source_id,
                status="unavailable",
                message="Offline mode and no local file present",
            )

        headers = {"User-Agent": "COSMOS-ETL/1.0 (scientific-research-pipeline)"}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified

        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = dest.with_suffix(dest.suffix + ".part")
        retries = 0
        last_err = ""

        with httpx.Client(timeout=self.timeout, follow_redirects=True, headers=headers) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    with client.stream("GET", url, params=params) as resp:
                        if resp.status_code == 304 and dest.exists():
                            return ExtractResult(
                                source_id=source_id,
                                status="cached",
                                path=str(dest.relative_to(ROOT)),
                                sha256=sha256_file(dest),
                                retries=retries,
                                etag=resp.headers.get("ETag", etag),
                                last_modified=resp.headers.get("Last-Modified", last_modified),
                                message="Not Modified (HTTP 304)",
                            )
                        if resp.status_code in (429, 500, 502, 503, 504):
                            raise httpx.HTTPStatusError(
                                f"Transient HTTP {resp.status_code}",
                                request=resp.request,
                                response=resp,
                            )
                        resp.raise_for_status()

                        ct = resp.headers.get("Content-Type", "")
                        if expected_types and not any(t in ct.lower() for t in expected_types):
                            # Still allow text/plain or empty content-type from TAP endpoints
                            if ct and "html" in ct.lower():
                                return ExtractResult(
                                    source_id=source_id,
                                    status="invalid",
                                    retries=retries,
                                    message=f"Unexpected Content-Type: {ct}",
                                )

                        total = 0
                        first_chunk = b""
                        with tmp_path.open("wb") as out:
                            for chunk in resp.iter_bytes(chunk_size=65536):
                                if not first_chunk:
                                    first_chunk = chunk
                                    bad = is_html_or_error_payload(first_chunk, ct)
                                    if bad:
                                        raise ValueError(bad)
                                total += len(chunk)
                                if total > self.max_download_bytes:
                                    raise ValueError(
                                        f"Download exceeded max limit ({self.max_download_bytes} bytes)"
                                    )
                                out.write(chunk)

                        if total == 0:
                            raise ValueError("Downloaded file is empty")

                        os.replace(tmp_path, dest)
                        return ExtractResult(
                            source_id=source_id,
                            status="fresh",
                            path=str(dest.relative_to(ROOT)),
                            bytes_downloaded=total,
                            sha256=sha256_file(dest),
                            retries=retries,
                            etag=resp.headers.get("ETag"),
                            last_modified=resp.headers.get("Last-Modified"),
                            message="Downloaded and validated successfully",
                        )
                except ValueError as exc:
                    if tmp_path.exists():
                        tmp_path.unlink(missing_ok=True)
                    return ExtractResult(
                        source_id=source_id,
                        status="invalid",
                        retries=retries,
                        message=str(exc),
                    )
                except Exception as exc:
                    if tmp_path.exists():
                        tmp_path.unlink(missing_ok=True)
                    last_err = str(exc)
                    if attempt < self.max_retries:
                        retries += 1
                        backoff = (2 ** attempt) + random.uniform(0.05, 0.4)
                        logger.warning("Retry %s/%s for %s after error: %s", retries, self.max_retries, source_id, last_err)
                        time.sleep(min(backoff, 10.0))

        if dest.exists():
            return ExtractResult(
                source_id=source_id,
                status="stale",
                path=str(dest.relative_to(ROOT)),
                sha256=sha256_file(dest),
                retries=retries,
                message=f"Fallback to last valid snapshot after error: {last_err}",
            )
        return ExtractResult(
            source_id=source_id,
            status="unavailable",
            retries=retries,
            message=last_err,
        )

"""Refresh a compact, attributed index of official framework and catalog pages."""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
logger = logging.getLogger(__name__)
SOURCES = {
    "aws-framework": "https://docs.aws.amazon.com/wellarchitected/latest/framework/framework.html",
    "azure-framework": "https://learn.microsoft.com/en-us/azure/well-architected/",
    "gcp-framework": "https://docs.cloud.google.com/architecture/framework",
    "aws-services": "https://aws.amazon.com/products/",
    "azure-services": "https://azure.microsoft.com/en-us/products/",
    "gcp-services": "https://cloud.google.com/products",
}


def fetch_source(name: str, url: str) -> httpx.Response:
    attempts = 3
    for attempt in range(1, attempts + 1):
        try:
            with httpx.Client(follow_redirects=True, timeout=40,
                              headers={"User-Agent": "agentic-cloud-architect/0.1"}) as client:
                response = client.get(url)
                response.raise_for_status()
                return response
        except httpx.TransportError as exc:
            if attempt == attempts:
                raise RuntimeError(
                    f"Could not fetch official reference {name} ({url}) after {attempts} attempts: "
                    f"{type(exc).__name__}: {exc}. Check network, proxy and firewall access, then retry."
                ) from exc
            delay = 2 ** (attempt - 1)
            logger.warning("Fetching official reference %s failed (%s, attempt %d/%d); retrying in %ds",
                           name, type(exc).__name__, attempt, attempts, delay)
            time.sleep(delay)
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(
                f"Could not fetch official reference {name} ({url}): HTTP {exc.response.status_code}."
            ) from exc
    raise AssertionError("Reference fetch retry loop exhausted unexpectedly")


def refresh(destination: Path | None = None) -> list[Path]:
    destination = destination or ROOT / "references" / "generated"
    destination.mkdir(parents=True, exist_ok=True)
    written = []
    for name, url in SOURCES.items():
        response = fetch_source(name, url)
        soup = BeautifulSoup(response.text, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else name
        timestamp = datetime.now(timezone.utc).isoformat()
        headings = [h.get_text(" ", strip=True) for h in soup.select("h1, h2")][:30]
        links = []
        seen = set()
        for anchor in soup.select("a[href]"):
            label = anchor.get_text(" ", strip=True)
            target = urljoin(str(response.url), anchor["href"])
            if 3 <= len(label) <= 100 and urlparse(target).netloc == urlparse(str(response.url)).netloc and target not in seen:
                links.append((label.replace("[", "").replace("]", ""), target))
                seen.add(target)
            if len(links) >= 60:
                break
        text = (
            "---\n"
            f"source: {json.dumps(str(response.url))}\n"
            f"title: {json.dumps(title, ensure_ascii=False)}\n"
            f"retrieved_at: {json.dumps(timestamp)}\n"
            "kind: official-source-index\n"
            "---\n\n"
            f"# {title}\n\n"
            "Official source index. Consult the linked source for the complete, current documentation.\n\n"
            + "\n".join(f"- {heading}" for heading in headings if heading) + "\n\n## Source links\n\n"
            + "\n".join(f"- [{label}]({target})" for label, target in links) + "\n"
        )
        path = destination / f"{name}.md"
        path.write_text(text, encoding="utf-8")
        written.append(path)
    return written


def context() -> dict[str, str]:
    folder = ROOT / "references" / "generated"
    missing = [name for name in SOURCES if not (folder / f"{name}.md").is_file()]
    if missing:
        raise RuntimeError("Official source indexes are missing; run cloud-architect update-references first.")
    return {name: (folder / f"{name}.md").read_text(encoding="utf-8") for name in SOURCES}

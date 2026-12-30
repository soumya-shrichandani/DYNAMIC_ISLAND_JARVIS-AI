"""
JARVIS - SSRF-Safe HTTP & URL Helpers
Validates HTTP(S) schemes, blocks loopback/private/link-local/metadata IPs across redirects,
and enforces strict download size and wall-clock time limits.

# =========================================================================================
# >> WATERMARK: Made by - Soumya shrichandani | JARVIS Dynamic Island Edition <<
# =========================================================================================
"""

from __future__ import annotations

import ipaddress
import socket
import time
from typing import Optional, Tuple
from urllib.parse import urljoin, urlparse

import requests

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


def is_http_url(url: str) -> bool:
    """True only for http:// or https:// URLs with a non-empty host."""
    try:
        parsed = urlparse((url or "").strip())
        return parsed.scheme.lower() in ("http", "https") and bool(parsed.hostname)
    except Exception:
        return False


def is_public_url(url: str) -> Tuple[bool, str]:
    """Checks that `url` uses http(s) and resolves exclusively to global public IPs."""
    if not is_http_url(url):
        return False, "Only http:// and https:// URLs are allowed."
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").strip().lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        return False, "Blocked local hostname."
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        return False, f"DNS lookup failed for '{host}': {exc}"
    if not infos:
        return False, f"Could not resolve '{host}'."
    for info in infos:
        ip_str = info[4][0]
        try:
            addr = ipaddress.ip_address(ip_str)
            if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
                addr = addr.ipv4_mapped
            if not addr.is_global:
                return False, f"Blocked non-public address ({addr})."
        except ValueError:
            return False, f"Invalid IP address resolved for '{host}'."
    return True, ""


def safe_fetch(
    url: str,
    *,
    max_bytes: int = 4 * 1024 * 1024,
    timeout_s: float = 12.0,
    max_redirects: int = 5,
    headers: Optional[dict] = None,
) -> Tuple[bytes, str, str]:
    """
    Fetches a public http(s) URL safely.
    Returns (content_bytes, content_type, final_url). Raises ValueError on policy/network violations.
    """
    current = (url or "").strip()
    deadline = time.monotonic() + max(1.0, float(timeout_s))
    req_headers = {"User-Agent": DEFAULT_UA}
    if headers:
        req_headers.update(headers)

    with requests.Session() as session:
        for _ in range(max_redirects + 1):
            ok, reason = is_public_url(current)
            if not ok:
                raise ValueError(reason)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ValueError("Download timed out.")
            with session.get(
                current,
                headers=req_headers,
                timeout=(min(5.0, remaining), min(8.0, remaining)),
                stream=True,
                allow_redirects=False,
            ) as resp:
                if resp.status_code in (301, 302, 303, 307, 308):
                    loc = resp.headers.get("Location", "").strip()
                    if not loc:
                        raise ValueError("Redirect missing Location header.")
                    current = urljoin(current, loc)
                    continue
                resp.raise_for_status()
                cl = resp.headers.get("Content-Length")
                if cl:
                    try:
                        if int(cl) > max_bytes:
                            raise ValueError(f"Response exceeds {max_bytes} byte limit.")
                    except ValueError as exc:
                        if "exceeds" in str(exc):
                            raise
                chunks = []
                total = 0
                for chunk in resp.iter_content(chunk_size=65536):
                    if time.monotonic() > deadline:
                        raise ValueError("Download timed out.")
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(f"Response exceeds {max_bytes} byte limit.")
                    chunks.append(chunk)
                ctype = (resp.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
                return b"".join(chunks), ctype, current
    raise ValueError("Too many redirects.")


def safe_fetch_text(
    url: str,
    *,
    max_bytes: int = 2 * 1024 * 1024,
    timeout_s: float = 10.0,
) -> Tuple[str, str]:
    """Fetches a public URL and decodes it as UTF-8 text (errors replaced). Returns (text, content_type)."""
    data, ctype, _final = safe_fetch(url, max_bytes=max_bytes, timeout_s=timeout_s)
    return data.decode("utf-8", errors="replace"), ctype

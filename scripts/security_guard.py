"""SSRF & Target Authorization Guard for BugArcade.

Blocks non-HTTP(S) schemes, embedded credentials, cloud metadata endpoints,
loopback, private, link-local, multicast, and reserved IP ranges by default.
Local/private targets are permitted only when explicitly opted in via
`allow_local=True` or `BUGARCADE_ALLOW_LOCAL=1`.
"""
import ipaddress
import os
import socket
from urllib.parse import urlsplit

BLOCKED_HOSTS = {
    "localhost",
    "metadata.google.internal",
    "metadata",
    "169.254.169.254",
    "100.100.100.200",
}
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".test", ".invalid")


def _is_non_public_ip(ip_str):
    try:
        ip = ipaddress.ip_address(ip_str.split("%", 1)[0])
    except ValueError:
        return True
    return (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_target_url(url, allow_local=None):
    """Validates a target URL against SSRF rules. Raises ValueError if blocked."""
    raw = (url or "").strip()
    parsed = urlsplit(raw)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("URL must start with http:// or https://")
    if parsed.username or parsed.password:
        raise ValueError("URLs with embedded credentials (user:pass@host) are blocked")

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("URL is missing a valid hostname")

    if allow_local is None:
        allow_local = os.environ.get("BUGARCADE_ALLOW_LOCAL", "") == "1"

    if allow_local:
        return raw

    if host in BLOCKED_HOSTS or any(host.endswith(suf) for suf in BLOCKED_SUFFIXES):
        raise ValueError(f"Blocked local/internal target host: {host}")

    # Direct IP literal check
    try:
        ipaddress.ip_address(host)
        if _is_non_public_ip(host):
            raise ValueError(f"Blocked non-public IP address: {host}")
        return raw
    except ValueError as e:
        if "Blocked non-public IP" in str(e):
            raise

    # DNS A/AAAA resolution check (fail open only if DNS unavailable offline, block any non-public resolved IP)
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
        for info in infos:
            addr = info[4][0]
            if _is_non_public_ip(addr):
                raise ValueError(f"Blocked target {host}: resolves to non-public IP {addr}")
    except socket.gaierror:
        pass

    return raw

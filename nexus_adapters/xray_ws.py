"""Generate a VLESS-over-WebSocket Xray config for a TLS-terminating HTTP front door.

This is a configuration generator only. It does not install Xray or publish a port.
The front-door provider must explicitly support WebSocket upgrade and route the
selected path to the Xray listener. InstaBox WebSocket proxy behavior is UNKNOWN
until verified against its current documentation and a real client handshake.
"""
from __future__ import annotations
import json
import secrets
import uuid
from urllib.parse import quote


def generate_config(user_uuid: str, port: int, ws_path: str) -> dict:
    parsed = uuid.UUID(user_uuid)
    if not 1024 <= port <= 65535:
        raise ValueError("Port must be between 1024 and 65535.")
    if not ws_path.startswith("/") or len(ws_path) < 8 or len(ws_path) > 120:
        raise ValueError("WebSocket path must start with / and be 8–120 characters.")
    return {
        "log": {"loglevel": "warning"},
        "inbounds": [{
            "tag": "vless-ws-in",
            "listen": "0.0.0.0",
            "port": port,
            "protocol": "vless",
            "settings": {"clients": [{"id": str(parsed), "email": "personal-device"}],
                         "decryption": "none"},
            "streamSettings": {"network": "ws", "security": "none",
                               "wsSettings": {"path": ws_path}},
        }],
        "outbounds": [{"tag": "direct", "protocol": "freedom"},
                      {"tag": "block", "protocol": "blackhole"}],
        "routing": {"rules": [{"type": "field", "ip": ["geoip:private"],
                               "outboundTag": "block"}]},
    }


def generate_client_uri(user_uuid: str, host: str, port: int, ws_path: str,
                        name: str = "NEXUS-Personal") -> str:
    parsed = uuid.UUID(user_uuid)
    if not host or any(ch in host for ch in "/?#@ "):
        raise ValueError("Host must be a hostname or IP address, without URL delimiters.")
    query = (
        "encryption=none&security=tls&type=ws"
        f"&host={quote(host, safe='')}&path={quote(ws_path, safe='')}"
    )
    return f"vless://{parsed}@{host}:{port}?{query}#{quote(name, safe='')}"


def new_credentials() -> tuple[str, str]:
    return str(uuid.uuid4()), "/" + secrets.token_urlsafe(24)

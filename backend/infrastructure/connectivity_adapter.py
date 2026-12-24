"""Capa Infrastructure: Adaptador de conectividad (RF-059)."""
from __future__ import annotations

import socket
import time

from backend.application.ports import IConnectivityPort


class ConnectivityAdapter(IConnectivityPort):
    def __init__(self, ttl_seconds: float = 5.0) -> None:
        self._ttl = ttl_seconds
        self._last_check = 0.0
        self._last_result = True

    def is_online(self) -> bool:
        now = time.monotonic()
        if now - self._last_check < self._ttl:
            return self._last_result
        self._last_check = now
        for host, port in (("www.youtube.com", 443), ("1.1.1.1", 53)):
            try:
                with socket.create_connection((host, port), timeout=1.5):
                    self._last_result = True
                    return True
            except OSError:
                continue
        self._last_result = False
        return False

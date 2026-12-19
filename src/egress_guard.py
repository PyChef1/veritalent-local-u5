"""Guardia de salida de red (Egress Guard) y validación de enlace loopback 127.0.0.1."""
from __future__ import annotations

import socket
from typing import Callable, Iterable, List, Set

LOOPBACK_HOSTS: Set[str] = {"127.0.0.1", "localhost", "::1"}


class EgressBlockedError(PermissionError):
    """Se lanza cuando el agente intenta abrir una conexión externa bloqueada por política."""


class EgressGuard:
    """Control determinista que bloquea sockets salientes fuera de localhost/lista blanca."""

    def __init__(self, mode: str = "deny_all", allowed_domains: Iterable[str] = ()) -> None:
        self.mode = mode
        self.allowed_domains = {d.strip().lower() for d in allowed_domains if d.strip()}
        self.blocked_attempts: List[str] = []
        self._orig_create_connection: Callable[..., socket.socket] | None = None

    def is_host_allowed(self, host: str) -> bool:
        h = (host or "").strip().lower()
        if h in LOOPBACK_HOSTS:
            return True
        if self.mode == "allowlist" and h in self.allowed_domains:
            return True
        return False

    def enforce_bind_host(self, host: str) -> str:
        """Impide exponer el servidor local en 0.0.0.0 o interfaces LAN externas."""
        if host.strip().lower() not in LOOPBACK_HOSTS:
            raise ValueError(
                f"Política bloqueada infringida: host '{host}' no permitido. Usa exclusivamente '127.0.0.1'."
            )
        return "127.0.0.1"

    def install(self) -> None:
        if self._orig_create_connection is not None:
            return
        self._orig_create_connection = socket.create_connection

        def guarded_create_connection(address, *args, **kwargs):  # type: ignore[no-untyped-def]
            host = str(address[0])
            if not self.is_host_allowed(host):
                self.blocked_attempts.append(host)
                raise EgressBlockedError(
                    f"EgressGuard bloqueó conexión saliente no autorizada hacia '{host}' (modo={self.mode})."
                )
            assert self._orig_create_connection is not None
            return self._orig_create_connection(address, *args, **kwargs)

        socket.create_connection = guarded_create_connection  # type: ignore[assignment]

    def uninstall(self) -> None:
        if self._orig_create_connection is not None:
            socket.create_connection = self._orig_create_connection  # type: ignore[assignment]
            self._orig_create_connection = None

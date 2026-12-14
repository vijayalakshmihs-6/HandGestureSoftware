"""Runs the local account service inside the desktop app."""

from __future__ import annotations

import logging
import socket
import threading
import time

import uvicorn
from fastapi import FastAPI

log = logging.getLogger(__name__)
_STARTUP_TIMEOUT_S = 15
_SHUTDOWN_TIMEOUT_S = 10


class EmbeddedBackendError(RuntimeError):
    """The desktop app could not start or stop its local account service."""


class EmbeddedBackend:
    def __init__(self, application: FastAPI | None = None) -> None:
        self._application = application
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        self._error: Exception | None = None

    def start(self) -> str:
        if self._thread is not None:
            raise EmbeddedBackendError("The local sign-in service has already been started.")

        listener: socket.socket | None = None
        listener_handed_off = False
        try:
            if self._application is None:
                from backend.app import app

                self._application = app

            listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            listener.bind(("127.0.0.1", 0))
            listener.listen(2048)
            port = listener.getsockname()[1]
            config = uvicorn.Config(
                self._application,
                host="127.0.0.1",
                port=port,
                log_config=None,
                log_level="warning",
                access_log=False,
            )
            self._server = uvicorn.Server(config)
            self._thread = threading.Thread(
                target=self._serve,
                args=(listener,),
                name="Owlnyx local service",
                daemon=True,
            )
            self._thread.start()
            listener_handed_off = True

            deadline = time.monotonic() + _STARTUP_TIMEOUT_S
            while self._thread.is_alive() and not self._server.started and time.monotonic() < deadline:
                time.sleep(0.02)

            if not self._server.started:
                detail = str(self._error) if self._error else "Startup timed out."
                raise EmbeddedBackendError(f"The local sign-in service did not start. {detail}")
            return f"http://127.0.0.1:{port}"
        except EmbeddedBackendError:
            if listener is not None and not listener_handed_off:
                listener.close()
            self.stop()
            raise
        except Exception as exc:
            if listener is not None and not listener_handed_off:
                listener.close()
            self.stop()
            raise EmbeddedBackendError(f"Could not start the local sign-in service: {exc}") from exc

    def stop(self) -> None:
        if self._server is None or self._thread is None:
            return
        if self._thread.ident is None:
            self._server = None
            self._thread = None
            return
        self._server.should_exit = True
        self._thread.join(_SHUTDOWN_TIMEOUT_S)
        if self._thread.is_alive():
            raise EmbeddedBackendError("The local sign-in service did not shut down cleanly.")
        self._server = None
        self._thread = None

    def _serve(self, listener: socket.socket) -> None:
        try:
            if self._server is None:
                raise RuntimeError("The local sign-in service was not configured.")
            self._server.run(sockets=[listener])
        except Exception as exc:
            self._error = exc
            log.exception("The embedded Owlnyx service stopped unexpectedly")
        finally:
            listener.close()

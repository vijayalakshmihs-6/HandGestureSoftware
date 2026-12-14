from urllib.error import URLError
from urllib.request import urlopen

import pytest
from fastapi import FastAPI

from gesture_control.embedded_backend import EmbeddedBackend


def test_embedded_backend_serves_on_loopback_and_stops_cleanly():
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    backend = EmbeddedBackend(app)
    try:
        base_url = backend.start()
        with urlopen(f"{base_url}/health", timeout=2) as response:
            assert response.status == 200
            assert response.read() == b'{"status":"ok"}'
        assert base_url.startswith("http://127.0.0.1:")
    finally:
        backend.stop()

    with pytest.raises(URLError):
        urlopen(f"{base_url}/health", timeout=1)

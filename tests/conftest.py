import io
import threading

import pytest
from PIL import Image
from werkzeug.serving import make_server

from app import HOST, PORT, create_app


class FakeCaptioner:
    """Names the main colour, so tests can tell which image was described."""

    NAMES = {(255, 0, 0): "Red", (0, 0, 255): "Blue", (255, 255, 255): "White"}

    def __init__(self):
        self.calls = 0

    def describe(self, image):
        self.calls += 1
        return self.NAMES.get(image.getpixel((5, 5)), "Other")


def png(color, size=(100, 100), mode="RGB"):
    buffer = io.BytesIO()
    Image.new(mode, size, color).save(buffer, "PNG")
    return buffer.getvalue()


@pytest.fixture
def captioner():
    return FakeCaptioner()


@pytest.fixture
def client(captioner):
    return create_app(captioner).test_client()


@pytest.fixture
def server(captioner):
    """The real server on its real port, with a fake model."""
    http = make_server(HOST, PORT, create_app(captioner), threaded=True)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    yield captioner
    http.shutdown()
    http.server_close()

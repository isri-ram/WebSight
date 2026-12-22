import pytest
from conftest import png


def test_health_check(client):
    assert client.get("/health_check").json == {"status": "ok"}


def test_describes_an_image(client):
    reply = client.post("/process_image", data=png("red"), content_type="image/png")
    assert (reply.status_code, reply.json) == (200, {"text": "Red"})


def test_transparent_areas_become_white(client):
    data = png((0, 0, 0, 0), mode="RGBA")
    assert client.post("/process_image", data=data, content_type="image/png").json == {"text": "White"}


def test_rejects_files_that_are_not_images(client):
    assert client.post("/process_image", data=b"<svg/>", content_type="image/svg+xml").status_code == 422


@pytest.mark.parametrize("content_type", ["text/plain", "application/json", "multipart/form-data"])
def test_rejects_content_types_that_any_web_page_could_send(client, captioner, content_type):
    assert client.post("/process_image", data=png("red"), content_type=content_type).status_code == 415
    assert captioner.calls == 0


def test_gives_web_pages_no_cross_origin_access(client):
    reply = client.options("/process_image", headers={"Origin": "https://example.com"})
    assert "Access-Control-Allow-Origin" not in reply.headers


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("a photo of a dog on a porch", "A dog on a porch"),
        ("A picture of the sea", "The sea"),
        ("two cats asleep on a couch", "Two cats asleep on a couch"),
        ("a photographer at work", "A photographer at work"),
        ("", ""),
    ],
)
def test_tidy(raw, expected):
    tidy = pytest.importorskip("captioner").tidy
    assert tidy(raw) == expected

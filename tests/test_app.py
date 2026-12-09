import io
import json
from unittest.mock import MagicMock, patch
from PIL import Image
import pytest
from app import app, optimize_image


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def create_test_image(fmt="JPEG", size=(2000, 1500)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=(120, 180, 220))
    img.save(buf, format=fmt)
    return buf.getvalue()


def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "healthy"}


def test_optimize_image_resizes_large_photo():
    raw = create_test_image(size=(3000, 2000))
    optimized, mime = optimize_image(raw, max_dim=1280)
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(optimized)) as img:
        assert max(img.size) == 1280


def test_rejects_corrupt_file(client):
    data = {"photo": (io.BytesIO(b"not-an-image"), "fake.jpg")}
    res = client.post("/api/critique", data=data, content_type="multipart/form-data")
    assert res.status_code == 400
    assert "not a valid image" in res.get_json()["error"]


@patch("app.get_gemini_client")
def test_critique_success(mock_client_fn, client):
    mock_response = MagicMock()
    mock_response.text = json.dumps({
        "overall_score": 88,
        "summary": "Strong natural framing with warm highlights.",
        "strengths": ["Balanced rule-of-thirds placement"],
        "improvements": [{
            "category": "Lighting",
            "issue": "Slight shadow clipping on the left.",
            "actionable_tip": "Expose +0.3 EV or use a reflector."
        }],
        "recommended_settings": "f/2.8, 1/250s, ISO 100"
    })
    mock_client_fn.return_value.models.generate_content.return_value = mock_response

    data = {
        "photo": (io.BytesIO(create_test_image()), "test.jpg"),
        "goal": "Street portrait"
    }
    res = client.post("/api/critique", data=data, content_type="multipart/form-data")
    assert res.status_code == 200
    body = res.get_json()
    assert body["overall_score"] == 88
    assert len(body["improvements"]) == 1

from fastapi.testclient import TestClient

from rangerdanger.api.app import create_app
from rangerdanger.store import Store


def test_api_smoke_and_origin_guard(tmp_path):
    with TestClient(create_app(Store(tmp_path / "t.db")), base_url="http://127.0.0.1:8420") as c:
        assert c.get("/api/status").json()["read_only"] is True
        assert c.get("/api/status", headers={"host": "evil.example"}).status_code == 403
        assert c.get("/api/status", headers={"origin": "http://evil.example"}).status_code == 403
        assert c.post("/api/simulator/start", json={"scenario": "healthy_idle", "speed": 0}).status_code == 200
        c.app.state.runner._thread.join(30)
        assert c.get("/api/vehicles/sim-ranger/overview").json()["latest"]["session"] == "S-000001"
        assert c.get("/api/vehicles/ranger-2004/codes").json()["read"] is False
        assert c.get("/api/rules").status_code == 200
        assert c.post("/api/ai/ask", json={"question": "What is wrong?", "vehicle_id": "sim-ranger"}).json()[
            "source"] == "rules"

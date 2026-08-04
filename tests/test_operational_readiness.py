def test_liveness_and_readiness_are_public(client):
    live = client.get("/health/")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    ready = client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {
        "status": "ready",
        "database": "ok",
    }


def test_every_response_has_request_id(client):
    generated = client.get("/health/")
    assert generated.headers["X-Request-ID"]

    supplied = client.get(
        "/health/",
        headers={"X-Request-ID": "pilot-cycle-001"},
    )
    assert supplied.headers["X-Request-ID"] == "pilot-cycle-001"

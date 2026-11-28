BASE = "/api/v1"


def image_file(jpeg_bytes):
    return {"file": ("frame.jpg", jpeg_bytes, "image/jpeg")}


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_list_end_and_delete_sessions(client):
    created = client.post(f"{BASE}/sessions")
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "ACTIVE"
    assert set(body) == {"id", "status", "started_at", "ended_at"}
    listed = client.get(f"{BASE}/sessions").json()
    assert listed[0]["id"] == body["id"]
    assert set(listed[0]) == {"id", "started_at", "ended_at"}
    ended = client.post(f"{BASE}/sessions/{body['id']}/end")
    assert ended.status_code == 200
    assert ended.json()["status"] == "ENDED"
    assert ended.json()["ended_at"] is not None
    assert client.post(f"{BASE}/sessions/{body['id']}/end").status_code == 409
    assert client.delete(f"{BASE}/sessions/{body['id']}").status_code == 204


def test_missing_session(client):
    assert client.post(f"{BASE}/sessions/999/end").status_code == 404
    assert client.delete(f"{BASE}/sessions/999").status_code == 404


def test_analyze_phone_boxes_and_in_memory_counters(client, session_id, jpeg_bytes, pipeline):
    pipeline.result.phones = [(10, 15, 90, 120, 0.88)]
    response = client.post(f"{BASE}/sessions/{session_id}/analyze", files=image_file(jpeg_bytes))
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["frame_width"] == 320 and result["frame_height"] == 240
    assert result["phones"] == [{"x1": 10, "y1": 15, "x2": 90, "y2": 120, "confidence": 0.88}]
    assert result["phone_detected"] is True
    assert result["phone_count"] == 1
    assert result["phone_events"] == 1
    assert result["frames_processed"] == 1
    assert result["average_fps"] >= 0
    assert result["processing_ms"] >= 0


def test_tracker_holds_detection_for_1_5_seconds(client, session_id, jpeg_bytes, pipeline, clock):
    pipeline.result.phones = [(1, 2, 3, 4, 0.9)]
    url = f"{BASE}/sessions/{session_id}/analyze"
    assert client.post(url, files=image_file(jpeg_bytes)).json()["phone_detected"] is True
    pipeline.result.phones = []
    clock.advance(1.0)
    held = client.post(url, files=image_file(jpeg_bytes)).json()
    assert held["phone_detected"] is True
    assert held["phone_events"] == 1
    clock.advance(0.6)
    gone = client.post(url, files=image_file(jpeg_bytes)).json()
    assert gone["phone_detected"] is False
    pipeline.result.phones = [(1, 2, 3, 4, 0.9)]
    again = client.post(url, files=image_file(jpeg_bytes)).json()
    assert again["phone_events"] == 2


def test_phone_events_count_only_rising_edges(client, session_id, jpeg_bytes, pipeline, clock):
    url = f"{BASE}/sessions/{session_id}/analyze"
    pipeline.result.phones = [(1, 2, 3, 4, 0.9)]
    assert client.post(url, files=image_file(jpeg_bytes)).json()["phone_events"] == 1
    clock.advance(0.5)
    assert client.post(url, files=image_file(jpeg_bytes)).json()["phone_events"] == 1
    pipeline.result.phones = []
    clock.advance(2.0)
    assert client.post(url, files=image_file(jpeg_bytes)).json()["phone_detected"] is False
    pipeline.result.phones = [(1, 2, 3, 4, 0.9)]
    assert client.post(url, files=image_file(jpeg_bytes)).json()["phone_events"] == 2


def test_bad_image_is_400(client, session_id):
    response = client.post(f"{BASE}/sessions/{session_id}/analyze", files={"file": ("x.jpg", b"bad", "image/jpeg")})
    assert response.status_code == 400


def test_unavailable_ai_is_503(client, session_id, jpeg_bytes, pipeline):
    pipeline.unavailable = True
    response = client.post(f"{BASE}/sessions/{session_id}/analyze", files=image_file(jpeg_bytes))
    assert response.status_code == 503


def test_ended_session_cannot_be_analyzed(client, session_id, jpeg_bytes):
    assert client.post(f"{BASE}/sessions/{session_id}/end").status_code == 200
    assert client.post(f"{BASE}/sessions/{session_id}/analyze", files=image_file(jpeg_bytes)).status_code == 409


def test_openapi_contains_only_current_api(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert set(paths) == {
        "/health", f"{BASE}/sessions", f"{BASE}/sessions/{{session_id}}/end",
        f"{BASE}/sessions/{{session_id}}", f"{BASE}/sessions/{{session_id}}/analyze",
    }
    create_operation = paths[f"{BASE}/sessions"]["post"]
    assert "requestBody" not in create_operation

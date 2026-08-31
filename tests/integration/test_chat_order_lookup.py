from __future__ import annotations


def test_chat_requires_auth(client):
    response = client.post("/chat", json={"message": "Hello"})
    assert response.status_code == 401


def test_order_lookup_uses_real_tool_calling(client, alice_headers):
    response = client.post(
        "/chat",
        json={"message": "What is the status of order 1?"},
        headers=alice_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert "get_order" in body["tools_used"]
    reply = body["reply"].lower()
    assert "order 1" in reply or "order" in reply
    assert "pending" in reply
    assert "79.99" in body["reply"]


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["db"] == "ok"
    assert body["llm"] == "fake"
    assert body["redis"] == "memory"

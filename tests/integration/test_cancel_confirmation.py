from __future__ import annotations


def test_cancel_requires_confirmation_then_succeeds(client, alice_headers):
    first = client.post(
        "/chat",
        json={"message": "Please cancel order 1"},
        headers=alice_headers,
    )
    assert first.status_code == 200
    body = first.json()
    assert "cancel_order" in body["tools_used"]
    assert body["pending_confirmation"] is True
    assert "confirm" in body["reply"].lower()

    status = client.get("/orders/1", headers=alice_headers)
    assert status.json()["status"] == "pending"

    second = client.post(
        "/chat",
        json={
            "message": "Yes, confirm cancel order 1",
            "conversation_id": body["conversation_id"],
            "confirmed": True,
        },
        headers=alice_headers,
    )
    assert second.status_code == 200
    done = second.json()
    assert "cancel_order" in done["tools_used"]
    assert done["pending_confirmation"] is False
    assert "cancelled" in done["reply"].lower()

    status = client.get("/orders/1", headers=alice_headers)
    assert status.json()["status"] == "cancelled"

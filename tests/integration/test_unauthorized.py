from __future__ import annotations


def test_chat_denies_another_customers_order(client, alice_headers):
    response = client.post(
        "/chat",
        json={"message": "What is the status of order 3?"},
        headers=alice_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert "get_order" in body["tools_used"]
    reply = body["reply"].lower()
    assert "cannot" in reply or "not allowed" in reply or "another customer" in reply
    assert "12.99" not in body["reply"]


def test_rest_order_endpoint_is_forbidden_for_other_customer(client, alice_headers):
    response = client.get("/orders/3", headers=alice_headers)
    assert response.status_code == 403

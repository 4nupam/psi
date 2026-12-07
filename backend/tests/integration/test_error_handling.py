"""Integration tests for mandatory error handling and public endpoint validation."""

import pytest
from httpx import AsyncClient

from app.core.rate_limit import public_ask_rate_limiter


@pytest.mark.asyncio
async def test_public_endpoint_error_scenarios(client: AsyncClient, clean_db) -> None:
    await public_ask_rate_limiter.reset()

    # 1. Invalid assistant token -> 404 INVALID_ASSISTANT_TOKEN
    bad_meta = await client.get("/api/v1/public/assistants/ast_nonexistent_token_123")
    assert bad_meta.status_code == 404
    assert bad_meta.json()["error"]["code"] == "INVALID_ASSISTANT_TOKEN"

    bad_ask = await client.post(
        "/api/v1/public/assistants/ast_nonexistent_token_123/ask",
        json={"question": "Hello?"},
    )
    assert bad_ask.status_code == 404

    # Register org + create assistant
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Err Test Org",
            "full_name": "Admin",
            "email": "err@org.com",
            "password": "StrongPassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    ast = (
        await client.post(
            "/api/v1/assistants",
            headers=headers,
            json={"name": "Err Bot"},
        )
    ).json()
    token = ast["assistant_url"].split("/assistant/")[-1]

    # 2. Empty / whitespace visitor question -> 422 VALIDATION_ERROR
    empty_q = await client.post(
        f"/api/v1/public/assistants/{token}/ask",
        json={"question": "   "},
    )
    assert empty_q.status_code == 422
    assert empty_q.json()["error"]["code"] == "VALIDATION_ERROR"

    # 3. Convenience POST /api/ask rejects invalid token
    conv_bad = await client.post(
        "/api/ask",
        json={"token": "ast_wrong_token_value", "question": "Test question"},
    )
    assert conv_bad.status_code == 404

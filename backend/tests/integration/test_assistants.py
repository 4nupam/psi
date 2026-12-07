"""Integration tests for assistant CRUD, secure token rotation, and embed snippets."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_assistant_creation_embed_and_token_regeneration(
    client: AsyncClient, clean_db
) -> None:
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Apex University",
            "full_name": "Admin",
            "email": "admin@apex.edu",
            "password": "StrongPassword123!",
        },
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    create_resp = await client.post(
        "/api/v1/assistants",
        headers=headers,
        json={
            "name": "Apex Scholarship Guide",
            "description": "Answers scholarship and admission rules",
            "welcome_message": "Welcome to Apex!",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assistant_id = created["id"]
    first_token = created["assistant_url"].split("/assistant/")[-1]
    assert first_token.startswith("ast_")

    # Public metadata works with first token without auth
    pub_resp = await client.get(f"/api/v1/public/assistants/{first_token}")
    assert pub_resp.status_code == 200
    assert pub_resp.json()["organization_name"] == "Apex University"

    # Embed code returns iframe + JS snippet
    embed_resp = await client.get(f"/api/v1/assistants/{assistant_id}/embed", headers=headers)
    assert embed_resp.status_code == 200
    assert "<iframe" in embed_resp.json()["iframe_code"]
    assert first_token in embed_resp.json()["iframe_code"]

    # Regenerate token -> invalidates old token immediately
    regen_resp = await client.post(
        f"/api/v1/assistants/{assistant_id}/regenerate-token", headers=headers
    )
    assert regen_resp.status_code == 200
    second_token = regen_resp.json()["assistant_url"].split("/assistant/")[-1]
    assert second_token != first_token

    assert (await client.get(f"/api/v1/public/assistants/{first_token}")).status_code == 404
    assert (await client.get(f"/api/v1/public/assistants/{second_token}")).status_code == 200

"""Integration tests for organization registration, JWT auth, and RLS isolation."""

from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.db import bind_tenant_rls, get_session_factory
from app.core.security import generate_assistant_token
from app.db.models import Assistant


@pytest.mark.asyncio
async def test_register_login_me_and_logout_flow(client: AsyncClient, clean_db) -> None:
    reg_payload = {
        "organization_name": "Apex University",
        "full_name": "Alice Admin",
        "email": "Alice@Apex.edu",
        "password": "StrongPassword123!",
    }
    reg_resp = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_resp.status_code == 201
    data = reg_resp.json()
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "alice@apex.edu"
    assert data["organization"]["name"] == "Apex University"
    assert data["organization"]["max_documents"] == 10
    token = data["access_token"]

    # Duplicate email rejected cleanly
    dup_resp = await client.post("/api/v1/auth/register", json=reg_payload)
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"

    # /me works via Bearer token
    me_resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["organization"]["slug"] == "apex-university"

    # /me works via HTTP-only cookie set by register/login
    me_cookie_resp = await client.get("/api/v1/auth/me")
    assert me_cookie_resp.status_code == 200

    # Logout clears cookie; subsequent unauthenticated /me fails
    logout_resp = await client.post("/api/v1/auth/logout")
    assert logout_resp.status_code == 200
    unauth_resp = await client.get("/api/v1/auth/me")
    assert unauth_resp.status_code == 401

    # Login with valid credentials succeeds
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@apex.edu", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["id"] == data["user"]["id"]

    # Login with wrong password fails
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "alice@apex.edu", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["error"]["code"] == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_assistant_token_cannot_access_admin_routes(
    client: AsyncClient, clean_db
) -> None:
    raw_assistant_token, _, _, _ = generate_assistant_token()
    resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {raw_assistant_token}"},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "ASSISTANT_TOKEN_FORBIDDEN"


@pytest.mark.asyncio
async def test_rls_isolates_tenant_rows_at_database_level(
    client: AsyncClient, clean_db
) -> None:
    # Register Org A and Org B
    r_a = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Org Alpha",
            "full_name": "Admin A",
            "email": "a@alpha.org",
            "password": "Password123!",
        },
    )
    r_b = await client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Org Beta",
            "full_name": "Admin B",
            "email": "b@beta.org",
            "password": "Password123!",
        },
    )
    org_a_id = UUID(r_a.json()["organization"]["id"])
    org_b_id = UUID(r_b.json()["organization"]["id"])

    factory = get_session_factory()
    async with factory() as session:
        _, h_a, enc_a, pref_a = generate_assistant_token()
        _, h_b, enc_b, pref_b = generate_assistant_token()
        session.add_all(
            [
                Assistant(
                    organization_id=org_a_id,
                    name="Alpha Assistant",
                    token_hash=h_a,
                    token_encrypted=enc_a,
                    token_prefix=pref_a,
                ),
                Assistant(
                    organization_id=org_b_id,
                    name="Beta Assistant",
                    token_hash=h_b,
                    token_encrypted=enc_b,
                    token_prefix=pref_b,
                ),
            ]
        )
        await session.commit()

    # Verify PostgreSQL RLS policy actually filters out Org B when queried as non-superuser
    async with factory() as session:
        from sqlalchemy import text

        await session.execute(
            text(
                "DO $$ BEGIN "
                "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'psi_rls_test') THEN "
                "CREATE ROLE psi_rls_test NOLOGIN; "
                "END IF; "
                "END $$;"
            )
        )
        await session.execute(text("GRANT SELECT ON assistants TO psi_rls_test"))
        await bind_tenant_rls(session, org_a_id)
        await session.execute(text("SET LOCAL ROLE psi_rls_test"))
        rows = (await session.execute(select(Assistant))).scalars().all()
        assert len(rows) == 1
        assert rows[0].organization_id == org_a_id
        assert rows[0].name == "Alpha Assistant"
        await session.rollback()

"""Tests for global user profile persistence, validation, initials, and user isolation."""


def test_default_profile_state(api_client):
    r = api_client.get("/api/profile")
    assert r.status_code == 200
    body = r.json()
    assert body["display_name"] == "Admin"
    assert body["initials"] == "A"
    assert body["user_key"] == "default"


def test_profile_update_trimming_initials_and_persistence(api_client):
    r_put = api_client.put(
        "/api/profile",
        json={"display_name": "  Varshith Julakanti  "},
    )
    assert r_put.status_code == 200
    updated = r_put.json()
    assert updated["display_name"] == "Varshith Julakanti"
    assert updated["initials"] == "VJ"

    # Subsequent GET reads persisted record from DB
    r_get = api_client.get("/api/profile")
    assert r_get.status_code == 200
    assert r_get.json()["display_name"] == "Varshith Julakanti"
    assert r_get.json()["initials"] == "VJ"


def test_profile_validation_rejects_empty_and_whitespace(api_client):
    r_empty = api_client.put("/api/profile", json={"display_name": ""})
    assert r_empty.status_code == 422

    r_ws = api_client.put("/api/profile", json={"display_name": "   "})
    assert r_ws.status_code == 422

    # Ensure original default name remains intact
    assert api_client.get("/api/profile").json()["display_name"] == "Admin"


def test_profile_user_isolation(api_client):
    r1 = api_client.put(
        "/api/profile",
        headers={"X-User-Key": "user-alpha"},
        json={"display_name": "Varshith Julakanti"},
    )
    assert r1.status_code == 200

    r_beta = api_client.get("/api/profile", headers={"X-User-Key": "user-beta"})
    assert r_beta.status_code == 200
    assert r_beta.json()["display_name"] == "Admin"
    assert r_beta.json()["initials"] == "A"

    r_default = api_client.get("/api/profile")
    assert r_default.status_code == 200
    assert r_default.json()["display_name"] == "Admin"

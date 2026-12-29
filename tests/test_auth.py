from sqlalchemy import select

from app.models import Category, User
from tests.conftest import ASHA, bearer

API = "/api/v1"
COOKIE = "loopin_refresh"


def test_register_hashes_password_and_seeds_categories(client, asha, db):
    user = db.scalar(select(User))
    assert user.password_hash.startswith("$argon2id$")
    assert len(db.scalars(select(Category)).all()) == 5
    assert "password" not in str(asha["user"])


def test_cookie_is_httponly(client):
    header = client.post(f"{API}/auth/register", json=ASHA).headers["set-cookie"].lower()
    assert "httponly" in header and "samesite=lax" in header


def test_duplicate_email_ignores_case(client, asha):
    r = client.post(f"{API}/auth/register", json={**ASHA, "email": "ASHA@example.com"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "email_taken"


def test_validation_names_fields_and_hides_values(client):
    r = client.post(f"{API}/auth/register", json={**ASHA, "password": "short", "name": "  "})
    assert r.status_code == 422
    assert set(r.json()["error"]["fields"]) == {"name", "password"}
    assert "short\"" not in r.text


def test_wrong_password_and_unknown_email_look_identical(client, asha):
    a = client.post(f"{API}/auth/login", json={"email": ASHA["email"], "password": "nope nope"})
    b = client.post(f"{API}/auth/login", json={"email": "who@example.com", "password": "nope nope"})
    assert a.status_code == b.status_code == 401 and a.json() == b.json()


def test_login_is_rate_limited(client, asha):
    body = {"email": ASHA["email"], "password": "wrong password"}
    codes = [client.post(f"{API}/auth/login", json=body).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]


def test_protected_routes_need_a_valid_token(client, asha):
    assert client.get(f"{API}/users/me").status_code == 401
    assert client.get(f"{API}/users/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.get(f"{API}/users/me", headers=bearer(asha)).json()["email"] == ASHA["email"]


def test_refresh_rotates_and_reuse_ends_the_session(client, asha):
    first = client.cookies[COOKIE]
    assert client.post(f"{API}/auth/refresh").status_code == 200
    second = client.cookies[COOKIE]
    assert first != second
    client.cookies.clear()
    stolen = client.post(f"{API}/auth/refresh", headers={"Cookie": f"{COOKIE}={first}"})
    assert stolen.status_code == 401
    after = client.post(f"{API}/auth/refresh", headers={"Cookie": f"{COOKIE}={second}"})
    assert after.status_code == 401


def test_logout_stops_the_access_token_immediately(client, asha):
    assert client.post(f"{API}/auth/logout").status_code == 204
    assert client.get(f"{API}/users/me", headers=bearer(asha)).status_code == 401
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_logout_all_ends_other_devices(client, asha):
    phone = client.post(f"{API}/auth/login",
                        json={"email": ASHA["email"], "password": ASHA["password"]}).json()
    assert client.post(f"{API}/auth/logout-all", headers=bearer(asha)).status_code == 204
    assert client.get(f"{API}/users/me", headers=bearer(phone)).status_code == 401


def test_change_password(client, asha):
    url = f"{API}/auth/change-password"
    bad = client.post(url, headers=bearer(asha),
                      json={"current_password": "wrong", "new_password": "a new password"})
    assert bad.status_code == 400
    ok = client.post(url, headers=bearer(asha),
                     json={"current_password": ASHA["password"], "new_password": "a new password"})
    assert ok.status_code == 204
    assert client.get(f"{API}/users/me", headers=bearer(asha)).status_code == 401
    login = client.post(f"{API}/auth/login",
                        json={"email": ASHA["email"], "password": "a new password"})
    assert login.status_code == 200


def test_profile_update_only_changes_the_signed_in_user(client, asha):
    other = client.post(f"{API}/auth/register", json={**ASHA, "email": "bo@example.com"}).json()
    r = client.patch(f"{API}/users/me", headers=bearer(other),
                     json={"name": "Bo", "timezone": "UTC", "currency": "USD"})
    assert r.status_code == 200
    assert client.get(f"{API}/users/me", headers=bearer(asha)).json()["name"] == "Asha"


def test_health(client):
    assert client.get(f"{API}/health").json() == {"status": "ok"}

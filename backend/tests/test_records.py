from datetime import date, datetime, timedelta

from tests.conftest import ASHA, bearer

API = "/api/v1"
TODAY = date.today()


def call(client, session, method, path, expect=None, **kwargs):
    r = client.request(method, API + path, headers=bearer(session), **kwargs)
    if expect:
        assert r.status_code == expect, r.text
    else:
        assert r.status_code < 300, r.text
    return r.json() if r.content else None


def other_user(client):
    return client.post(f"{API}/auth/register", json={**ASHA, "email": "bo@example.com"}).json()


def test_item_life_cycle_filters_and_privacy(client, asha):
    late = str(TODAY - timedelta(days=3))
    item = call(client, asha, "POST", "/items", json={
        "title": "Send report", "person": "Maya", "due_date": late, "priority": "high"})
    assert item["overdue"] and item["person"] == "Maya"
    call(client, asha, "POST", "/items", json={"title": "Buy milk", "person": "maya"})
    assert len(call(client, asha, "GET", "/contacts")) == 1
    assert call(client, asha, "GET", "/items?overdue=true")["total"] == 1
    assert call(client, asha, "GET", "/items?q=maya")["total"] == 2
    assert call(client, asha, "GET", "/items?q=%25")["total"] == 0
    assert call(client, asha, "GET", "/items?priority=high&page_size=1")["total"] == 1
    done = call(client, asha, "POST", f"/items/{item['id']}/complete")
    assert done["status"] == "completed" and not done["overdue"]
    bo = other_user(client)
    assert call(client, bo, "GET", "/items")["total"] == 0
    for method, path in (("DELETE", ""), ("POST", "/complete")):
        call(client, bo, method, f"/items/{item['id']}{path}", expect=404)
    call(client, bo, "PUT", f"/items/{item['id']}", expect=404, json={"title": "mine now"})
    call(client, asha, "DELETE", f"/items/{item['id']}")
    assert call(client, asha, "GET", "/items")["total"] == 1


def test_follow_up_log_contact(client, asha):
    item = call(client, asha, "POST", "/items", json={"title": "Interview", "kind": "follow_up"})
    nxt = str(TODAY + timedelta(days=5))
    logged = call(client, asha, "POST", f"/items/{item['id']}/log-contact", json={"next_date": nxt})
    assert logged["status"] == "waiting" and logged["due_date"] == nxt and logged["last_contacted_on"]


def test_loans_and_partial_repayments(client, asha):
    loan = call(client, asha, "POST", "/transactions", json={
        "direction": "lent", "asset_type": "money", "person": "Ravi", "amount": "1000",
        "transaction_date": str(TODAY)})
    assert loan["currency"] == "NPR"
    url = f"/transactions/{loan['id']}/repayments"
    part = call(client, asha, "POST", url, json={"amount": "400", "paid_on": str(TODAY)})
    assert part["status"] == "partial" and float(part["outstanding"]) == 600
    assert float(call(client, asha, "GET", "/dashboard")["lent"]["NPR"]) == 600
    call(client, asha, "POST", url, expect=422, json={"amount": "601", "paid_on": str(TODAY)})
    full = call(client, asha, "POST", url, json={"amount": "600", "paid_on": str(TODAY)})
    assert full["status"] == "settled"
    undone = call(client, asha, "DELETE", f"/repayments/{full['repayments'][-1]['id']}")
    assert undone["status"] == "partial"
    assert call(client, asha, "POST", f"/transactions/{loan['id']}/settle")["status"] == "settled"
    contact = call(client, asha, "GET", "/contacts")[0]
    call(client, asha, "DELETE", f"/contacts/{contact['id']}", expect=409)
    call(client, other_user(client), "DELETE", f"/transactions/{loan['id']}", expect=404)
    thing = call(client, asha, "POST", "/transactions", json={
        "direction": "borrowed", "asset_type": "item", "person": "Ravi",
        "item_description": "Camera", "transaction_date": str(TODAY)})
    assert call(client, asha, "POST", f"/transactions/{thing['id']}/settle")["status"] == "settled"


def test_reminders_recur_and_notify(client, asha):
    past = (datetime.now() - timedelta(days=40)).strftime("%Y-%m-%dT09:00")
    once = call(client, asha, "POST", "/reminders", json={"title": "Once", "remind_at": past})
    again = call(client, asha, "POST", "/reminders",
                 json={"title": "Daily", "remind_at": past, "recurrence": "daily"})
    assert len(call(client, asha, "GET", "/notifications")) == 2
    assert len(call(client, asha, "GET", "/notifications")) == 2  # no duplicates
    assert call(client, asha, "POST", f"/reminders/{once['id']}/complete")["completed_at"]
    moved = call(client, asha, "POST", f"/reminders/{again['id']}/complete")
    assert not moved["completed_at"] and not moved["overdue"]
    assert moved["remind_at_local"].endswith("T09:00")
    assert call(client, asha, "GET", "/notifications") == []


def test_monthly_reminder_keeps_end_of_month():
    from app.services.reminders import next_time
    feb = next_time(datetime(2027, 1, 31, 9), "monthly", 31)
    assert feb.date() == date(2027, 2, 28)
    assert next_time(feb, "monthly", 31).date() == date(2027, 3, 31)


def test_calendar_and_activity(client, asha):
    call(client, asha, "POST", "/items", json={"title": "Pay rent", "due_date": str(TODAY)})
    call(client, asha, "POST", "/reminders", json={
        "title": "Stretch", "remind_at": f"{TODAY}T08:00", "recurrence": "daily"})
    events = call(client, asha, "GET", f"/calendar?start={TODAY}&end={TODAY + timedelta(days=2)}")
    assert [e["title"] for e in events].count("Stretch") == 3
    assert any(e["title"] == "Pay rent" for e in events)
    assert call(client, asha, "GET", "/activity")["total"] >= 3
    assert call(client, asha, "GET", "/dashboard")["open_loops"] == 1


def test_categories_are_unique_and_private(client, asha):
    call(client, asha, "POST", "/categories", expect=409, json={"name": "work"})
    row = call(client, asha, "POST", "/categories", json={"name": "Health"})
    bo = other_user(client)
    call(client, bo, "POST", "/items", expect=404, json={"title": "x", "category_id": row["id"]})

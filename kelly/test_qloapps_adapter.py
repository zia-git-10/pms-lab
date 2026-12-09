"""Integration tests for the Kelly QloApps adapter, run against the lab.

    lab/up.sh && python3 lab/seed.py      # once
    python3 -m pytest kelly -q

Each test creates its own probe booking (remark `probe:adapter-test`) on dates in
mid-2027, so it never touches the seeded bookings A-G. Skips if the lab is down.
"""
import datetime as dt
import email
import json
import pathlib
import socket
import sys
import time
import uuid
from email import policy

import pytest
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab"))
sys.path.insert(0, str(ROOT / "kelly"))

from qloapps_adapter import (ROOM_CANCELLED, ROOM_CHECKED_IN, BookingNotFound,  # noqa: E402
                             CannotCancel, CannotRefund, PmsError, QloAppsAdapter)

try:
    from qlo import Api, load_env  # noqa: E402
    ENV = load_env()
    RAW = Api()
    RAW.get("languages", display="[id]")
    SEED = json.loads((ROOT / "lab" / "results" / "seed.json").read_text())
except Exception as e:  # lab not running / not seeded
    pytest.skip(f"lab not available: {e}", allow_module_level=True)

HOTEL = SEED["hotel_id"]
RT = SEED["room_types"]
CUST = SEED["customers"]["two"]


@pytest.fixture
def adapter():
    s = requests.Session()
    s.trust_env = False   # local lab: no proxy
    return QloAppsAdapter(ENV["QLO_URL"], ENV["QLO_KEY"], session=s)


def ari_available(id_rt, cin, cout):
    x = ('<?xml version="1.0" encoding="UTF-8"?><prestashop><hotel_ari>'
         f"<id_hotel>{HOTEL}</id_hotel><date_from>{cin}</date_from><date_to>{cout}</date_to>"
         f"<id_room_type>{id_rt}</id_room_type><get_available_rooms>1</get_available_rooms>"
         "</hotel_ari></prestashop>")
    rts = RAW.request("POST", "hotel_ari", data=x)["hotel_ari"].get("room_types", [])
    return len(rts[0]["rooms"].get("available") or []) if rts else 0


def free_night(id_rt, need, start=dt.date(2027, 6, 1)):
    for i in range(0, 200):
        d = start + dt.timedelta(days=i)
        if ari_available(id_rt, d.isoformat(), (d + dt.timedelta(days=1)).isoformat()) >= need:
            return d.isoformat(), (d + dt.timedelta(days=1)).isoformat()
    raise RuntimeError("no free night")


def book(id_rt, rooms=1, adults=2, child=0, paid=False):
    cin, cout = free_night(id_rt, rooms)
    room = {"adults": adults, "child": child}
    if child:
        room["child_ages"] = [7] * child
    body = {"booking": {
        "id_property": HOTEL, "currency": "INR", "booking_status": 1, "payment_status": 1 if paid else 3,
        "source": "kelly-adapter-test", "remark": "probe:adapter-test",
        "associations": {
            "customer_detail": {"id_customer": CUST["id"], "firstname": CUST["firstname"], "lastname": CUST["lastname"],
                                "email": CUST["email"], "phone": CUST["phone"], "address": "Lab address",
                                "city": "Bengaluru", "zip": "560025", "state_code": "KA", "country_code": "IN"},
            "room_types": [{"id_room_type": id_rt, "checkin_date": cin, "checkout_date": cout,
                            "number_of_rooms": rooms, "rooms": [dict(room) for _ in range(rooms)]}]}}}
    b = RAW.post_json("bookings", body)["booking"]
    return int(b["id"]), cin, cout, body


def room_lines(oid):
    return RAW.get("room_bookings", display="full", **{"filter[id_order]": f"[{oid}]"}).get("bookings", [])


def test_cancel_releases_inventory(adapter):
    rt = RT["Junior Suite"]
    oid, cin, cout, _ = book(rt)
    held = ari_available(rt, cin, cout)
    r = adapter.cancel_booking(oid)
    assert r.order_cancelled_now and not r.already_cancelled
    assert len(r.released_room_lines) == 1
    assert r.order_state == 4                       # PS_OS_CANCELED
    assert ari_available(rt, cin, cout) == held + 1  # room is sellable again
    assert adapter.is_cancelled(oid)


def test_cancel_is_idempotent(adapter):
    oid, *_ = book(RT["Junior Suite"])
    adapter.cancel_booking(oid)
    n = len(RAW.calls)
    r = adapter.cancel_booking(oid)
    assert r.already_cancelled and not r.order_cancelled_now and r.released_room_lines == []
    assert len(RAW.calls) == n  # sanity: the raw client did nothing in between


def test_finishes_a_half_done_cancel(adapter):
    """Order cancelled with the plain API call (room still held): the adapter completes it."""
    rt = RT["Junior Suite"]
    oid, cin, cout, body = book(rt)
    body["booking"]["id"] = oid
    body["booking"]["booking_status"] = 3
    body["booking"].pop("remark")
    RAW.put_json(f"bookings/{oid}", body)
    assert adapter.get_order_state(oid) == 4
    assert not adapter.is_cancelled(oid)            # room line still allotted
    held = ari_available(rt, cin, cout)
    r = adapter.cancel_booking(oid)
    assert not r.order_cancelled_now and len(r.released_room_lines) == 1
    assert ari_available(rt, cin, cout) == held + 1


def test_multi_room_booking_with_child(adapter):
    rt = RT["Premier Room"]
    oid, cin, cout, _ = book(rt, rooms=2, adults=2, child=1)
    held = ari_available(rt, cin, cout)
    r = adapter.cancel_booking(oid)
    assert len(r.released_room_lines) == 2 and len(r.room_numbers) == 2
    lines = room_lines(oid)
    assert all(int(l["id_status"]) == ROOM_CANCELLED for l in lines)
    assert all(int(l["children"]) == 1 and json.loads(l["child_ages"]) == [7] for l in lines)  # occupancy kept
    assert ari_available(rt, cin, cout) == held + 2


def test_refuses_when_guest_checked_in(adapter):
    oid, *_ = book(RT["Junior Suite"])
    line = room_lines(oid)[0]
    fields = {k: v for k, v in line.items() if k not in ("date_add", "date_upd")}
    RAW.put_xml(f"room_bookings/{line['id']}", "booking", {**fields, "id_status": ROOM_CHECKED_IN})
    try:
        with pytest.raises(CannotCancel, match="checked in"):
            adapter.cancel_booking(oid)
        assert adapter.get_order_state(oid) != 4    # nothing was changed
    finally:
        RAW.put_xml(f"room_bookings/{line['id']}", "booking", {**fields, "id_status": 1})
        adapter.cancel_booking(oid)


def test_unknown_booking(adapter):
    with pytest.raises(BookingNotFound):
        adapter.cancel_booking(999999)


# ---------------------------------------------------------------- invoice email
MAIL = ROOT / "lab" / "mail"


def catcher_running():
    try:
        socket.create_connection(("127.0.0.1", 1025), timeout=1).close()
        return True
    except OSError:
        return False


def new_mail_since(seen, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        new = sorted(set(MAIL.glob("*.eml")) - seen) if MAIL.exists() else []
        if new:
            return [email.message_from_bytes(f.read_bytes(), policy=policy.default) for f in new]
        time.sleep(0.5)
    return []


def test_mark_paid_emails_invoice(adapter):
    oid, *_ = book(RT["Deluxe Room"])
    seen = set(MAIL.glob("*.eml")) if MAIL.exists() else set()
    r = adapter.mark_paid(oid)
    assert r.order_state == 2 and r.invoice_number > 0
    try:
        if catcher_running():
            mails = new_mail_since(seen)
            assert mails, "no mail reached lab/mailcatcher.py"
            m = mails[-1]
            assert m["To"].addresses[0].addr_spec == CUST["email"]
            pdfs = [p for p in m.walk() if p.get_content_type() == "application/pdf"]
            assert pdfs and pdfs[0].get_filename().startswith("#IN")
            with pytest.raises(PmsError, match="already paid"):
                adapter.mark_paid(oid)
            seen = set(MAIL.glob("*.eml"))
            again = adapter.resend_invoice(oid)
            assert again.invoice_number == r.invoice_number
            assert new_mail_since(seen), "resend produced no mail"
    finally:
        adapter.cancel_booking(oid)


def test_resend_invoice_needs_paid_booking(adapter):
    oid, *_ = book(RT["Deluxe Room"])
    try:
        with pytest.raises(PmsError, match="not in the paid state"):
            adapter.resend_invoice(oid)
    finally:
        adapter.cancel_booking(oid)


# ---------------------------------------------------------------- refund record
def payments(oid):
    ref = RAW.get(f"orders/{oid}")["order"]["reference"]
    return RAW.get("order_payments", display="full", **{"filter[order_reference]": f"[{ref}]"}).get("order_payments", [])


def test_refund_needs_cancelled_booking(adapter):
    oid, *_ = book(RT["Deluxe Room"], paid=True)
    try:
        with pytest.raises(CannotRefund, match="not cancelled"):
            adapter.record_refund(oid, 100, gateway_ref="rfnd_x", reason="test")
    finally:
        adapter.cancel_booking(oid)


def test_record_refund(adapter):
    oid, *_ = book(RT["Deluxe Room"], paid=True)
    adapter.cancel_booking(oid)
    paid = sum(float(p["amount"]) for p in payments(oid))
    with pytest.raises(CannotRefund, match="outside"):
        adapter.record_refund(oid, paid + 1, gateway_ref="rfnd_too_much", reason="test")
    ref = "rfnd_" + uuid.uuid4().hex[:10]
    r = adapter.record_refund(oid, paid, gateway_ref=ref, reason="cancelled within 25 h of booking")
    assert r.order_state == 5 and not r.already_recorded and r.note_added
    refunds = [p for p in payments(oid) if p["transaction_id"] == ref]
    assert len(refunds) == 1 and float(refunds[0]["amount"]) == -paid
    again = adapter.record_refund(oid, paid, gateway_ref=ref, reason="retry")
    assert again.already_recorded
    assert len([p for p in payments(oid) if p["transaction_id"] == ref]) == 1
    with pytest.raises(CannotRefund, match="outside"):      # nothing left to refund
        adapter.record_refund(oid, 1, gateway_ref="rfnd_second", reason="test")

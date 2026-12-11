#!/usr/bin/env python3
"""Fit checks for Kelly (hotel voice agent) against the QloApps webservice.

Each check records PASS / FAIL / PARTIAL with evidence. Every API call is
timed. Results: lab/results/checks.json and lab/results/checks.md.

Mutations (all on the lab instance only): probe bookings on the Presidential
Suite in 2027 (date-changed / tax-override, then cancelled and released), an
extra refund rule, and PS_SHOP_DETAILS (fake GSTIN text). From Sept 2027, Deluxe
probe bookings for the invoice email (8d) and refund records (7b, 7c), all
cancelled afterwards. Guest emails go to lab/mailcatcher.py (lab/mail/).
2c adds and then deletes a price rule on a Deluxe night in March 2027; 4b books a
probe guest (probe.phone@example.com) on Club rooms from Oct 2027; 6d books a
Junior Suite from Nov 2027 with a unique `source` key. All are cancelled.
"""
import datetime as dt
import io
import json
import re
import statistics
import subprocess
import time
from collections import defaultdict
from zoneinfo import ZoneInfo

from qlo import LAB, Api, ApiError, kelly_adapter, lang_value, to_xml

api = Api()
kelly = kelly_adapter()   # kelly/qloapps_adapter.py
seed = json.loads((LAB / "results" / "seed.json").read_text())
HOTEL = seed["hotel_id"]
RT = seed["room_types"]
CUST = seed["customers"]
BK = seed["bookings"]
CONTAINER = "qloapps-lab"
for line in (LAB / ".env").read_text().splitlines():
    if line.startswith("QLO_CONTAINER="):
        CONTAINER = line.split("=", 1)[1]

EXPECTED = {"Deluxe Room": 9500, "Premier Room": 12500, "Club Room": 16500,
            "Junior Suite": 24000, "Executive Suite": 38000, "Presidential Suite": 125000}
GSTIN_DEMO = "29AAACG1234A1Z5"   # fake, format-valid Karnataka GSTIN for the experiment
GSTIN_RE = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")

results = []


def check(cid, name):
    def deco(fn):
        start = len(api.calls)
        ev = {}
        try:
            status = fn(ev)
        except ApiError as e:
            status = "FAIL"
            ev["error"] = f"{e.method} {e.path} -> HTTP {e.status}: {e.body[:500]}"
        except Exception as e:  # keep going, record the failure
            status = "FAIL"
            ev["error"] = f"{type(e).__name__}: {e}"
        calls = api.calls[start:]
        results.append({"id": cid, "name": name, "status": status, "evidence": ev,
                        "calls": [f"{c['method']} {c['path']} {c['status']} {c['ms']}ms" for c in calls]})
        print(f"[{status:7}] {cid} {name}")
        return fn
    return deco


def ari(date_from, date_to, id_room_type=None):
    rt = f"<id_room_type>{id_room_type}</id_room_type>" if id_room_type else ""
    x = ('<?xml version="1.0" encoding="UTF-8"?><prestashop><hotel_ari>'
         f"<id_hotel>{HOTEL}</id_hotel><date_from>{date_from}</date_from><date_to>{date_to}</date_to>{rt}"
         "<get_available_rooms>1</get_available_rooms><get_booked_rooms>1</get_booked_rooms>"
         "<get_unavailable_rooms>1</get_unavailable_rooms><get_partial_available_rooms>1</get_partial_available_rooms>"
         "</hotel_ari></prestashop>")
    return api.request("POST", "hotel_ari", data=x)["hotel_ari"]


def ari_summary(a):
    out = {}
    for rt in a.get("room_types", []):
        rooms = rt.get("rooms", {})
        out[rt["name"]] = {
            "available": len(rooms.get("available") or []),
            "booked": len(rooms.get("booked") or {}),
            "partial": len(rooms.get("partially_available") or []),
            "unavailable": len(rooms.get("unavailable") or []),
            "base_price": rt.get("base_price"), "base_price_with_tax": rt.get("base_price_with_tax"),
            "total_price": rt.get("total_price"), "total_price_with_tax": rt.get("total_price_with_tax"),
        }
    return out


def booking_body(cust, id_rt, cin, cout, extra=None, room_extra=None):
    room = {"adults": 2, "child": 0, **(room_extra or {})}
    b = {"id_property": HOTEL, "currency": "INR", "booking_status": 1, "payment_status": 3, "source": "kelly-lab-check",
         "associations": {
             "customer_detail": {"id_customer": cust["id"], "firstname": cust["firstname"], "lastname": cust["lastname"],
                                 "email": cust["email"], "phone": cust["phone"], "address": "Lab address",
                                 "city": "Bengaluru", "zip": "560025", "state_code": "KA", "country_code": "IN"},
             "room_types": [{"id_room_type": id_rt, "checkin_date": cin, "checkout_date": cout,
                             "number_of_rooms": 1, "rooms": [room]}]}}
    for k, v in (extra or {}).items():
        if k == "associations":
            b["associations"].update(v)
        else:
            b[k] = v
    return {"booking": b}


def order_state(oid):
    return int(api.get(f"orders/{oid}")["order"]["current_state"])


def invoice_text(oid):
    """Render the order's invoice PDF inside the container (no API for PDFs) and extract text."""
    import pypdf
    subprocess.run(["docker", "cp", str(LAB / "php" / "invoice_pdf.php"), f"{CONTAINER}:/tmp/invoice_pdf.php"], check=True)
    p = subprocess.run(["docker", "exec", "-u", "qloapps", CONTAINER, "php", "/tmp/invoice_pdf.php", str(oid)],
                       capture_output=True, check=True)
    pdf = p.stdout
    (LAB / "results" / f"invoice_order_{oid}.pdf").write_bytes(pdf)
    return "\n".join(pg.extract_text() for pg in pypdf.PdfReader(io.BytesIO(pdf)).pages)


OS = {c: int(api.get("configurations", display="full", **{"filter[name]": f"[{c}]"})["configurations"][0]["value"])
      for c in ("PS_OS_CANCELED", "PS_OS_REFUND", "PS_OS_PAYMENT_ACCEPTED", "PS_OS_AWAITING_PAYMENT")}


def probe_booking(rt_name, remark, paid=False, start=dt.date(2027, 9, 1)):
    """One-night probe booking on the first free night from `start`."""
    rt = RT[rt_name]
    d = next(start + dt.timedelta(days=i) for i in range(0, 300)
             if ari_summary(ari((start + dt.timedelta(days=i)).isoformat(),
                                (start + dt.timedelta(days=i + 1)).isoformat(), rt))[rt_name]["available"] >= 1)
    cin, cout = d.isoformat(), (d + dt.timedelta(days=1)).isoformat()
    body = booking_body(CUST["two"], rt, cin, cout, {"remark": remark, "payment_status": 1 if paid else 3})
    return int(api.post_json("bookings", body)["booking"]["id"]), cin, cout


MAIL_DIR = LAB / "mail"


def wait_for_mail(seen, timeout=15):
    """New .eml files written by lab/mailcatcher.py since `seen` (parsed)."""
    import email
    from email import policy
    end = time.time() + timeout
    while time.time() < end:
        new = sorted(set(MAIL_DIR.glob("*.eml")) - seen) if MAIL_DIR.exists() else []
        if new:
            return [email.message_from_bytes(f.read_bytes(), policy=policy.default) for f in new]
        time.sleep(0.5)
    return []


def slip_text(id_slip):
    """Render a credit slip PDF inside the container and extract text."""
    import pypdf
    subprocess.run(["docker", "cp", str(LAB / "php" / "slip_pdf.php"), f"{CONTAINER}:/tmp/slip_pdf.php"], check=True)
    p = subprocess.run(["docker", "exec", "-u", "qloapps", CONTAINER, "php", "/tmp/slip_pdf.php", str(id_slip)],
                       capture_output=True, check=True)
    (LAB / "results" / f"credit_slip_{id_slip}.pdf").write_bytes(p.stdout)
    return "\n".join(pg.extract_text() for pg in pypdf.PdfReader(io.BytesIO(p.stdout)).pages)


def cleanup_probes():
    """Cancel + release any probe booking left by an earlier (interrupted) run, via the Kelly adapter."""
    n = 0
    for b in api.get("bookings", display="full").get("bookings", []):
        if any(r.startswith("probe:") for r in b.get("remarks") or []):
            try:
                if not kelly.cancel_booking(int(b["id"])).already_cancelled:
                    n += 1
            except Exception as e:  # keep going; report it
                print(f"  could not clean up probe booking {b['id']}: {e}")
    return n


print(f"probe bookings from earlier runs released: {cleanup_probes()}")
for old_pdf in [*(LAB / "results").glob("invoice_order_*.pdf"), *(LAB / "results").glob("credit_slip_*.pdf")]:
    old_pdf.unlink()
CALLS_BEFORE_CHECKS = len(api.calls)

# ======================================================================= checks
@check("1", "Room types and prices by exact name")
def _(ev):
    ok = True
    ev["rows"] = []
    for name, price in EXPECTED.items():
        r = api.get("room_types", display="[id,name,price,id_tax_rules_group]", **{"filter[name]": f"[{name}]"})
        rows = [x for x in r.get("room_types", []) if lang_value(x["name"]) == name]
        hrt = api.get("hotel_room_types", display="full", **{"filter[id_product]": f"[{rows[0]['id']}]"})["hotel_room_types"][0] if rows else {}
        got = float(rows[0]["price"]) if rows else None
        row_ok = len(rows) == 1 and got == price
        ok &= row_ok
        ev["rows"].append({"name": name, "matches": len(rows), "price": got, "expected": price,
                           "tax_group": rows[0]["id_tax_rules_group"] if rows else None,
                           "max_guests": hrt.get("max_guests"), "ms": api.last_ms(), "ok": row_ok})
    # exact-match semantics: a partial name must not match
    partial = api.get("room_types", display="[id,name]", **{"filter[name]": "[Deluxe]"}).get("room_types", [])
    ev["partial_name_'Deluxe'_matches"] = len(partial)
    like = api.get("room_types", display="[id,name]", **{"filter[name]": "%[Suite]%"}).get("room_types", [])
    ev["like_filter_%[Suite]%"] = sorted(lang_value(x["name"]) for x in like)
    return "PASS" if ok else "FAIL"


@check("2a", "Availability for 10-12 Dec 2026 (all room types)")
def _(ev):
    a = ari("2026-12-10", "2026-12-12")
    ev["ms"] = api.last_ms()
    ev["totals"] = {k: a[k] for k in a if k.startswith("total")}
    ev["by_room_type"] = ari_summary(a)
    deluxe = ev["by_room_type"].get("Deluxe Room", {})
    # booking A holds one Deluxe room for 10-12 Dec -> 2 of 3 available
    return "PASS" if deluxe.get("available") == 2 and deluxe.get("booked") == 1 else "FAIL"


@check("2b", "Deluxe shows sold out on 24 Dec 2026")
def _(ev):
    a = ari("2026-12-24", "2026-12-25", RT["Deluxe Room"])
    ev["ms"] = api.last_ms()
    ev["totals"] = {k: a[k] for k in a if k.startswith("total")}
    ev["deluxe"] = ari_summary(a).get("Deluxe Room")
    return "PASS" if a["total_available_rooms"] == 0 and a["total_booked_rooms"] == 3 else "FAIL"


@check("2c", "14-day availability and per-night rates in one call (date_wise_breakdown, seasonal rate)")
def _(ev):
    dlx = RT["Deluxe Room"]
    start, special = dt.date(2027, 3, 1), dt.date(2027, 3, 6)
    end = start + dt.timedelta(days=14)
    # a lab price rule: fixed INR 15000 on one night (needs customer groups, or it never applies: defect 21)
    fp = api.request("POST", "feature_prices", data=to_xml("feature_price", {
        "id_product": dlx, "impact_way": 3, "impact_type": 2, "impact_value": 15000, "active": 1,
        "feature_price_name": {"lang": {1: "lab: special night", 2: "lab: special night"}},
        "associations": {"groups": {"_item": "group", "items": [{"id": 1}, {"id": 2}, {"id": 3}]},
                         "restrictions": {"_item": "price_rule", "items": [{
                             "date_from": special.isoformat(), "date_to": special.isoformat(), "date_selection_type": 1,
                             "is_special_days_exists": 0, "special_days": ""}]}}}))["feature_price"]
    try:
        x = ('<?xml version="1.0" encoding="UTF-8"?><prestashop><hotel_ari>'
             f"<id_hotel>{HOTEL}</id_hotel><date_from>{start}</date_from><date_to>{end}</date_to>"
             "<get_available_rooms>1</get_available_rooms><date_wise_breakdown>1</date_wise_breakdown>"
             "</hotel_ari></prestashop>")
        t0 = time.perf_counter()
        r = api.request("POST", "hotel_ari", data=x)
        ms = (time.perf_counter() - t0) * 1000
        nights = r["hotel_aris"]
        dl = {n["date_from"]: next(t for t in n["room_types"] if int(t["id_room_type"]) == dlx) for n in nights}
        ev["call"] = {"ms": round(ms, 1), "bytes": len(json.dumps(r)), "nights": len(nights),
                      "room_types_per_night": len(nights[0]["room_types"])}
        ev["deluxe_per_night_with_tax"] = {d: t["total_price_with_tax"] for d, t in dl.items()}
        ev["deluxe_free_rooms_per_night"] = {d: len(t["rooms"].get("available") or {}) for d, t in dl.items()}
        whole = api.request("POST", "hotel_ari", data=x.replace("<date_wise_breakdown>1</date_wise_breakdown>", "")
                            .replace("<get_available_rooms>", f"<id_room_type>{dlx}</id_room_type><get_available_rooms>"))
        ev["deluxe_whole_range_total_with_tax"] = whole["hotel_ari"]["room_types"][0]["total_price_with_tax"]
        expected_total = round(11210 * 13 + 15000 * 1.18)
        ev["expected_total_with_tax"] = expected_total
        ev["note"] = ("without date_wise_breakdown, hotel_ari returns one total and counts a room as available "
                      "only if it is free on every night of the range")
        ok = (len(nights) == 14 and dl[special.isoformat()]["total_price_with_tax"] == round(15000 * 1.18)
              and dl[start.isoformat()]["total_price_with_tax"] == 11210
              and round(ev["deluxe_whole_range_total_with_tax"]) == expected_total)
        return "PASS" if ok else "FAIL"
    finally:
        api.request("DELETE", f"feature_prices/{fp['id']}")


@check("3", "Prices include 18% GST correctly")
def _(ev):
    ok = True
    a = ari_summary(ari("2026-12-26", "2026-12-27"))
    ev["ari"] = []
    for name, price in EXPECTED.items():
        x = a.get(name, {})
        exp = round(price * 1.18, 2)
        row_ok = x.get("base_price") == price and abs((x.get("base_price_with_tax") or 0) - exp) < 0.01
        ok &= row_ok
        ev["ari"].append({"name": name, "base": x.get("base_price"), "with_tax": x.get("base_price_with_tax"), "expected": exp, "ok": row_ok})
    ev["bookings"] = []
    for key, b in BK.items():
        d = api.get(f"bookings/{b['id']}")["booking"]["associations"]
        net = float(d["price_details"]["total_price_without_tax"])
        tax = float(d["price_details"].get("total_tax", 0))
        row_ok = abs(tax - round(net * 0.18, 2)) < 0.01
        ok &= row_ok
        ev["bookings"].append({"booking": key, "net": net, "tax": tax, "tax_pct": round(tax / net * 100, 3) if net else None, "ok": row_ok})
    ev["note"] = "room_types.price is tax-exclusive; tax-inclusive price is only exposed by hotel_ari and booking totals"
    return "PASS" if ok else "FAIL"


@check("4", "Booking lookup by ID and by customer")
def _(ev):
    a = BK["A"]
    one = api.get(f"bookings/{a['id']}")["booking"]
    ev["by_id"] = {"id": one["id"], "ms": api.last_ms(), "customer": one["associations"]["customer_detail"]["email"],
                   "room_types": [(r["name"], r["checkin_date"], r["checkout_date"]) for r in one["associations"]["room_types"]]}
    cust1 = CUST["one"]
    by_id_customer = api.get("bookings", display="full", **{"filter[id_customer]": f"[{cust1['id']}]"}).get("bookings", [])
    ev["by_id_customer"] = {"ids": sorted(b["id"] for b in by_id_customer), "ms": api.last_ms()}
    by_email = api.get("bookings", display="[id]", **{"filter[customer]": cust1["email"]}).get("bookings", [])
    ev["by_email_filter[customer]"] = {"ids": sorted(b["id"] for b in by_email), "ms": api.last_ms()}
    by_lastname = api.get("bookings", display="[id]", **{"filter[customer]": "Guest One"}).get("bookings", [])
    ev["by_lastname_filter[customer]=Guest One"] = sorted(b["id"] for b in by_lastname)
    by_ref = api.get("bookings", display="[id]", **{"filter[reference]": f"[{api.get('orders/%d' % a['id'])['order']['reference']}]"}).get("bookings", [])
    ev["by_order_reference"] = sorted(b["id"] for b in by_ref)
    cust_lookup = api.get("customers", display="[id,email]", **{"filter[email]": f"[{cust1['email']}]"})
    ev["customer_by_email"] = cust_lookup.get("customers")
    # seeded bookings of Guest One must all be found, and every hit must belong to Guest One
    # (probe bookings from checks.py also belong to Guest One, so this is a superset test)
    expected = sorted(b["id"] for b in BK.values() if b["customer"] == "one")
    owners = {b["associations"]["customer_detail"]["email"] for b in by_id_customer}
    ok = (set(expected) <= set(ev["by_id_customer"]["ids"]) and set(expected) <= set(ev["by_email_filter[customer]"]["ids"])
          and owners == {cust1["email"]})
    ev["expected_seeded_ids_guest_one"] = expected
    ev["owners_of_hits"] = sorted(owners)
    return "PASS" if ok else "FAIL"


def phone_pattern(caller):
    """Caller ID -> LIKE pattern on the last 10 digits, any separators in between."""
    d = "".join(ch for ch in caller if ch.isdigit())[-10:]
    return "%[" + "%".join(d) + "]"


def bookings_by_phone(caller, today):
    """Caller's upcoming, not-cancelled bookings: addresses (incl. deleted) -> customers -> bookings."""
    a = api.get("addresses", display="[id_customer]", **{"filter[phone]": phone_pattern(caller)}).get("addresses", [])
    ids = sorted({int(x["id_customer"]) for x in a})
    if not ids:
        return ids, []
    b = api.get("bookings", display="full", **{"filter[id_customer]": "[" + "|".join(map(str, ids)) + "]",
                                               "filter[checkout_date]": f">[{today}]", "filter[is_cancelled]": "[0]"})
    return ids, [int(x["id"]) for x in b.get("bookings", [])]


@check("4b", "Find the caller's bookings by phone number (caller-ID formats, number changes)")
def _(ev):
    rt = RT["Club Room"]
    email = "probe.phone@example.com"
    cust = api.get("customers", display="[id]", **{"filter[email]": f"[{email}]"}).get("customers", [])
    first, second = "+91 98450-12345", "98450 67890"
    def book_with(phone):
        cd = {"firstname": "Probe", "lastname": "Phone", "email": email, "phone": phone}
        found = api.get("customers", display="[id]", **{"filter[email]": f"[{email}]"}).get("customers", [])
        if found:
            cd["id_customer"] = found[0]["id"]
        d = next(dt.date(2027, 10, 1) + dt.timedelta(days=i) for i in range(300)
                 if ari_summary(ari((dt.date(2027, 10, 1) + dt.timedelta(days=i)).isoformat(),
                                    (dt.date(2027, 10, 1) + dt.timedelta(days=i + 1)).isoformat(), rt))["Club Room"]["available"] >= 1)
        body = booking_body({**CUST["two"], **cd, "id": cd.get("id_customer", 0)}, rt, d.isoformat(),
                            (d + dt.timedelta(days=1)).isoformat(), {"remark": "probe:phone"})
        if "id_customer" not in cd:
            body["booking"]["associations"]["customer_detail"].pop("id_customer")
        return int(api.post_json("bookings", body)["booking"]["id"])
    b1 = book_with(first)      # guest gives a formatted number
    b2 = book_with(second)     # same guest (same email), later booking with a new number
    oid_cust = int(api.get(f"orders/{b2}")["order"]["id_customer"])
    c = api.get(f"customers/{oid_cust}")["customer"]
    ev["stored"] = {"customer_phone": c["phone"], "booking_1_phone_given": first, "booking_2_phone_given": second,
                    "bookings_filter_phone": None}
    try:
        api.get("bookings", **{"filter[phone]": "[9845012345]"})
    except ApiError as e:
        ev["stored"]["bookings_filter_phone"] = f"HTTP {e.status} (no phone filter on bookings)"
    lines = api.get("room_bookings", display="full", **{"filter[id_order]": f"[{b2}]"}).get("bookings", [])
    ev["room_line_phone_is_hotel_phone"] = [l.get("phone") for l in lines]
    today = dt.datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    results = {}
    for caller in ("+919845012345", "09845012345", "+91 98450 67890", "+919999999999"):
        t0 = time.perf_counter()
        ids, bks = bookings_by_phone(caller, today)
        results[caller] = {"customers": ids, "upcoming_bookings": bks, "ms": round((time.perf_counter() - t0) * 1000, 1)}
    ev["lookup"] = results
    ev["customers_filter_old_number"] = api.get("customers", display="[id]", **{"filter[phone]": phone_pattern(first)}).get("customers", [])
    ev["how"] = ("addresses?filter[phone]=%[9%8%4%...] (last 10 digits, any separators, deleted addresses included) "
                 "-> id_customer -> bookings?filter[id_customer]=[a|b]&filter[checkout_date]=>[today]&filter[is_cancelled]=[0]")
    current_ok = (oid_cust in results["+91 98450 67890"]["customers"]
                  and {b1, b2} <= set(results["+91 98450 67890"]["upcoming_bookings"])
                  and not results["+919999999999"]["customers"])
    old_ok = oid_cust in results["+919845012345"]["customers"] and oid_cust in results["09845012345"]["customers"]
    ev["finding"] = ("current number: found in every caller-ID format" if current_ok else "current number NOT found") + "; " + (
        "earlier number: still found" if old_ok else
        "earlier number: lost. A guest's first booking is not linked to their address, so a later booking with a "
        "new number overwrites that address in place (from the second booking on, old addresses are kept as deleted "
        "and still match)")
    ev["first_order_address"] = api.get(f"orders/{b1}")["order"]["id_address_invoice"]
    for o in (b1, b2):
        kelly.cancel_booking(o)
    return "PASS" if current_ok and old_ok else "PARTIAL" if current_ok else "FAIL"


@check("5", "Booking creation time is readable (25-hour cancellation rule)")
def _(ev):
    now = dt.datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None)
    tz = api.get("configurations", display="full", **{"filter[name]": "[PS_TIMEZONE]"})["configurations"][0]["value"]
    rows = []
    for key, b in BK.items():
        d = api.get(f"bookings/{b['id']}")["booking"]
        o = api.get(f"orders/{b['id']}")["order"]
        created = dt.datetime.strptime(d["booking_date"], "%Y-%m-%d %H:%M:%S")
        age_h = (now - created).total_seconds() / 3600
        rows.append({"booking": key, "booking_date": d["booking_date"], "order.date_add": o["date_add"],
                     "age_hours": round(age_h, 2), "within_25h": age_h <= 25})
    ev["shop_timezone"] = tz
    ev["now_Asia/Kolkata"] = now.strftime("%Y-%m-%d %H:%M:%S")
    ev["rows"] = rows
    ev["note"] = "booking_date has no UTC offset; it is local time of PS_TIMEZONE. Kelly must apply the timezone itself."
    sane = all(-0.1 < r["age_hours"] < 24 * 365 and r["booking_date"] == r["order.date_add"] for r in rows)
    return "PASS" if sane and tz == "Asia/Kolkata" else "FAIL"


PROBE = {}


@check("6a", "API can change booking dates (probe booking)")
def _(ev):
    cust = CUST["two"]
    rt = RT["Presidential Suite"]
    stamp = time.strftime("%Y%m%d%H%M%S")
    # pick a free night in Jan 2027 so re-runs don't collide
    base = dt.date(2027, 1, 4)
    for i in range(0, 300, 3):
        d1 = base + dt.timedelta(days=i)
        if ari_summary(ari(d1.isoformat(), (d1 + dt.timedelta(days=3)).isoformat(), rt))["Presidential Suite"]["available"] == 1:
            break
    cin, cout = d1.isoformat(), (d1 + dt.timedelta(days=1)).isoformat()
    ncin, ncout = (d1 + dt.timedelta(days=1)).isoformat(), (d1 + dt.timedelta(days=3)).isoformat()
    b = api.post_json("bookings", booking_body(cust, rt, cin, cout, {"remark": f"probe:{stamp}"}))["booking"]
    PROBE.update(id=int(b["id"]), cust=cust, rt=rt, cin=ncin, cout=ncout)
    ev["created"] = {"id": b["id"], "dates": [cin, cout], "net": b["associations"]["price_details"]["total_price_without_tax"], "ms": api.last_ms()}
    upd = api.put_json(f"bookings/{b['id']}", booking_body(cust, rt, ncin, ncout, {"id": int(b["id"])}))["booking"]
    ev["put_ms"] = api.last_ms()
    rts = upd["associations"]["room_types"]
    ev["after_put"] = {"room_types": [(r["name"], r["checkin_date"][:10], r["checkout_date"][:10]) for r in rts],
                       "net": upd["associations"]["price_details"]["total_price_without_tax"],
                       "tax": upd["associations"]["price_details"].get("total_tax")}
    old = ari_summary(ari(cin, cout, rt))["Presidential Suite"]
    new = ari_summary(ari(ncin, ncout, rt))["Presidential Suite"]
    ev["ari_old_night"] = {"available": old["available"], "booked": old["booked"]}
    ev["ari_new_nights"] = {"available": new["available"], "booked": new["booked"]}
    ok = ([(r["checkin_date"][:10], r["checkout_date"][:10]) for r in rts] == [(ncin, ncout)]
          and float(ev["after_put"]["net"]) == 2 * EXPECTED["Presidential Suite"]
          and old["available"] == 1 and new["booked"] == 1)
    ev["how"] = "PUT /bookings/{id} with the same room type and new checkin/checkout: the old room line is removed and a new one added"
    return "PASS" if ok else "FAIL"


@check("6b", "API can cancel a booking")
def _(ev):
    if not PROBE:
        ev["error"] = "no probe booking"
        return "FAIL"
    p = PROBE
    api.put_json(f"bookings/{p['id']}", booking_body(p["cust"], p["rt"], p["cin"], p["cout"], {"id": p["id"], "booking_status": 3}))
    ev["put_booking_status_3_ms"] = api.last_ms()
    st = order_state(p["id"])
    ev["order_current_state"] = st
    ev["order_state_is_Canceled"] = st == OS["PS_OS_CANCELED"]
    listed = api.get("bookings", display="full", **{"filter[id_order]": f"[{p['id']}]"})["bookings"][0]
    ev["bookings_list_booking_status"] = listed["booking_status"]
    ev["bookings_list_room_status"] = listed["associations"]["room_types"][0]["room_status"]
    a = ari_summary(ari(p["cin"], p["cout"], p["rt"]))["Presidential Suite"]
    ev["ari_after_order_cancel"] = {"available": a["available"], "booked": a["booked"]}
    inventory_released = a["available"] == 1
    # finish it with the Kelly adapter (releases the room line, see check 6c)
    t0 = time.perf_counter()
    r = kelly.cancel_booking(p["id"])
    ev["kelly_adapter_finish"] = {"order_cancelled_now": r.order_cancelled_now, "released_room_lines": r.released_room_lines,
                                  "ms": round((time.perf_counter() - t0) * 1000, 1)}
    a2 = ari_summary(ari(p["cin"], p["cout"], p["rt"]))["Presidential Suite"]
    ev["ari_after_room_line_cancel"] = {"available": a2["available"], "booked": a2["booked"]}
    if ev["order_state_is_Canceled"] and inventory_released:
        return "PASS"
    if ev["order_state_is_Canceled"] and a2["available"] == 1:
        ev["verdict"] = ("Order is cancelled but the room stays blocked until the room line is also set to "
                         "status 5 via PUT /room_bookings/{id}. Two calls needed (wrapped by the Kelly adapter, 6c); "
                         "no refund record is created.")
        return "PARTIAL"
    return "FAIL"


@check("6c", "Kelly adapter cancels in one call (order + room release, verified, idempotent)")
def _(ev):
    cust, rt = CUST["two"], RT["Presidential Suite"]
    d1 = next(dt.date(2027, 5, 1) + dt.timedelta(days=i) for i in range(0, 200)
              if ari_summary(ari((dt.date(2027, 5, 1) + dt.timedelta(days=i)).isoformat(),
                                 (dt.date(2027, 5, 1) + dt.timedelta(days=i + 1)).isoformat(), rt))["Presidential Suite"]["available"] == 1)
    cin, cout = d1.isoformat(), (d1 + dt.timedelta(days=1)).isoformat()
    oid = int(api.post_json("bookings", booking_body(cust, rt, cin, cout, {"remark": "probe:kelly-cancel"}))["booking"]["id"])
    ev["probe"] = {"id": oid, "dates": [cin, cout],
                   "available_while_booked": ari_summary(ari(cin, cout, rt))["Presidential Suite"]["available"]}
    t0 = time.perf_counter()
    r = kelly.cancel_booking(oid)
    ev["cancel_booking"] = {"ms": round((time.perf_counter() - t0) * 1000, 1), "order_state": r.order_state,
                            "order_cancelled_now": r.order_cancelled_now, "released_room_lines": r.released_room_lines,
                            "room_numbers": r.room_numbers, "warnings": r.warnings}
    a = ari_summary(ari(cin, cout, rt))["Presidential Suite"]
    ev["ari_after"] = {"available": a["available"], "booked": a["booked"]}
    ev["is_cancelled"] = kelly.is_cancelled(oid)
    again = kelly.cancel_booking(oid)
    ev["second_call_already_cancelled"] = again.already_cancelled
    ok = (r.order_state == OS["PS_OS_CANCELED"] and r.released_room_lines and a["available"] == 1
          and ev["is_cancelled"] and again.already_cancelled)
    ev["how"] = "kelly/qloapps_adapter.py QloAppsAdapter.cancel_booking(); tests: python3 -m pytest kelly"
    return "PASS" if ok else "FAIL"


@check("6d", "Idempotent booking create: unique key in `source`, survives a client timeout")
def _(ev):
    import uuid
    import requests
    from qlo import load_env
    rt = RT["Junior Suite"]
    d = next(dt.date(2027, 11, 1) + dt.timedelta(days=i) for i in range(300)
             if ari_summary(ari((dt.date(2027, 11, 1) + dt.timedelta(days=i)).isoformat(),
                                (dt.date(2027, 11, 1) + dt.timedelta(days=i + 1)).isoformat(), rt))["Junior Suite"]["available"] >= 1)
    cin, cout = d.isoformat(), (d + dt.timedelta(days=1)).isoformat()
    key = "kelly-voice:" + uuid.uuid4().hex
    body = booking_body(CUST["two"], rt, cin, cout, {"remark": "probe:idempotency", "source": key})
    lookup = lambda: [int(b["id"]) for b in api.get("bookings", display="[id]", **{"filter[source]": f"[{key}]"}).get("bookings", [])]
    env = load_env()
    s = requests.Session()
    s.trust_env = False
    s.auth = (env["QLO_KEY"], "")
    t0 = time.perf_counter()
    try:
        s.post(env["QLO_URL"] + "/api/bookings", params={"output_format": "JSON"}, data=json.dumps(body),
               headers={"Content-Type": "application/json"}, timeout=(3, 0.05))
        ev["client"] = "POST answered within 50 ms (no timeout to simulate)"
    except requests.exceptions.ReadTimeout:
        ev["client"] = "POST timed out on the client after 50 ms (simulated); QloApps carried on"
    found, polls = [], 0
    while not found and time.perf_counter() - t0 < 8:
        found = lookup()
        polls += 1
        if not found:
            time.sleep(0.1)
    ev["found_by_key"] = {"ids": found, "after_ms": round((time.perf_counter() - t0) * 1000), "polls": polls}
    if not lookup():
        api.post_json("bookings", body)
        ev["retry"] = "POSTed again"
    else:
        ev["retry"] = "skipped: booking with this key already exists"
    after = lookup()
    ev["bookings_with_key"] = len(after)
    ev["source_stored"] = api.get(f"orders/{after[0]}")["order"]["source"] if after else None
    for o in after:
        kelly.cancel_booking(o)
    ev["source_after_cancel"] = api.get(f"orders/{after[0]}")["order"]["source"] if after else None
    ev["channel_prefix_filter"] = "filter[source]=[kelly-voice:]% works for reporting by channel"
    ok = len(after) == 1 and ev["source_stored"] == key and ev["source_after_cancel"] == key
    return "PASS" if ok else "FAIL"


@check("7", "Refund rules: read / set via API")
def _(ev):
    rules = api.get("hotel_refund_rules", display="full").get("hotel_refund_rules", [])
    ev["existing_rules"] = [{"id": r["id"], "name": lang_value(r["name"]), "days": r["days"],
                             "payment_type": r["payment_type"], "deduction_full_pay": r["deduction_value_full_pay"]} for r in rules]
    name = "Kelly lab: free cancellation up to 2 days before"
    rule = next((r for r in rules if lang_value(r["name"]) == name), None)
    if not rule:
        langs = [l["id"] for l in api.get("languages", display="[id]")["languages"]]
        rule = api.post_xml("hotel_refund_rules", "hotel_refund_rule", {
            "payment_type": 2, "days": 2, "deduction_value_full_pay": 0, "deduction_value_adv_pay": 0,
            "name": {"lang": {i: name for i in langs}}, "description": {"lang": {i: "Lab rule" for i in langs}}})["hotel_refund_rule"]
        ev["created_rule"] = {"id": rule["id"], "ms": api.last_ms()}
    ev["rule_id"] = int(rule["id"])
    h = api.get(f"hotels/{HOTEL}")["hotel"]
    linked = [int(x["id"]) for x in (h.get("associations", {}).get("hotel_refund_rules") or [])]
    ev["hotel_active_refund_before"] = h["active_refund"]
    if int(rule["id"]) not in linked or not int(h["active_refund"]):
        langs = [l["id"] for l in api.get("languages", display="[id]")["languages"]]
        L = lambda f: {"lang": {i: lang_value(h[f], i) or "" for i in langs}}
        fields = {"id": HOTEL, "hotel_name": L("hotel_name"), "short_description": L("short_description"),
                  "description": L("description"), "policies": L("policies")}
        for k in ("phone", "email", "address", "city", "zipcode", "id_country", "id_state", "id_property_type", "check_in",
                  "check_out", "active", "rating", "use_global_max_checkout_offset", "max_checkout_offset",
                  "use_global_min_booking_offset", "min_booking_offset", "latitude", "longitude", "fax"):
            fields[k] = h.get(k)
        fields["active_refund"] = 1
        fields["associations"] = {"hotel_refund_rules": {"_item": "hotel_refund_rule", "items": [{"id": i} for i in sorted(set(linked + [int(rule["id"])]))]}}
        try:
            api.put_xml(f"hotels/{HOTEL}", "hotel", fields)
            ev["put_hotel"] = f"HTTP 200 in {api.last_ms()}ms"
        except ApiError as e:
            ev["put_hotel"] = f"HTTP {e.status}: {e.body[:250]}"
    h2 = api.get(f"hotels/{HOTEL}")["hotel"]
    ev["hotel_active_refund_after"] = h2["active_refund"]
    ev["hotel_refund_rules_after"] = [int(x["id"]) for x in (h2.get("associations", {}).get("hotel_refund_rules") or [])]
    ev["hotel_check_in_out_after"] = [h2["check_in"], h2["check_out"]]
    root = api.request("GET", "", raw=True).text
    ev["refund_request_endpoint_in_api"] = any(x in root for x in ("order_returns", "order_return", "refund_requests"))
    ev["note"] = ("Rules are only 'days before check-in' + fixed/percentage deduction. No API endpoint to create a refund "
                  "request or compute the refund for a booking; no hour-level (25h after booking) rule type.")
    can_set = int(rule["id"]) in ev["hotel_refund_rules_after"] and int(ev["hotel_active_refund_after"]) == 1
    return "PARTIAL" if can_set else "FAIL"


@check("7b", "Refund recorded in QloApps after a gateway refund (Kelly adapter record_refund)")
def _(ev):
    oid, cin, cout = probe_booking("Deluxe Room", "probe:refund-record", paid=True)
    kelly.cancel_booking(oid)
    o = api.get(f"orders/{oid}")["order"]
    ev["probe"] = {"id": oid, "dates": [cin, cout], "total_paid_real": o["total_paid_real"]}
    seen = set(MAIL_DIR.glob("*.eml")) if MAIL_DIR.exists() else set()
    ref = f"rfnd_lab_{oid}"
    t0 = time.perf_counter()
    r = kelly.record_refund(oid, float(o["total_paid_real"]), gateway_ref=ref, reason="lab: cancelled within 25 h")
    ev["record_refund"] = {"ms": round((time.perf_counter() - t0) * 1000, 1), "order_state": r.order_state,
                           "note_added": r.note_added, "warnings": [w[:160] for w in r.warnings]}
    pays = api.get("order_payments", display="full", **{"filter[order_reference]": f"[{o['reference']}]"})["order_payments"]
    ev["payments"] = [{"amount": p["amount"], "method": p["payment_method"], "transaction_id": p["transaction_id"]} for p in pays]
    mails = wait_for_mail(seen)
    ev["guest_email"] = [m["Subject"] for m in mails]
    ev["order_after"] = {k: api.get(f"orders/{oid}")["order"][k] for k in ("current_state", "total_paid_real")}
    ev["second_call_already_recorded"] = kelly.record_refund(oid, float(o["total_paid_real"]), gateway_ref=ref, reason="retry").already_recorded
    ev["not_covered"] = ("QloApps keeps total_paid_real unchanged and the refund is not in Order Refund Requests "
                         "(order_return is not in the API); no credit slip (see 7c)")
    ok = (r.order_state == OS["PS_OS_REFUND"] and any(p["transaction_id"] == ref and float(p["amount"]) < 0 for p in pays)
          and r.note_added and ev["second_call_already_recorded"] and any("Refund" in s for s in ev["guest_email"]))
    return "PASS" if ok else "FAIL"


@check("7c", "Credit slip (GST credit note) created through the API")
def _(ev):
    oid, *_ = probe_booking("Deluxe Room", "probe:credit-slip", paid=True)
    kelly.cancel_booking(oid)
    o = api.get(f"orders/{oid}")["order"]
    d = api.get("order_details", display="full", **{"filter[id_order]": f"[{oid}]"})["order_details"][0]
    slip = api.post_xml("order_slip", "order_slip", {
        "id_customer": o["id_customer"], "id_order": oid, "conversion_rate": 1,
        "total_products_tax_excl": d["total_price_tax_excl"], "total_products_tax_incl": d["total_price_tax_incl"],
        "total_shipping_tax_excl": 0, "total_shipping_tax_incl": 0, "amount": d["total_price_tax_incl"],
        "shipping_cost": 0, "shipping_cost_amount": 0, "partial": 0, "order_slip_type": 0, "remark": "probe credit slip",
        "associations": {"order_slip_details": {"_item": "order_slip_detail", "items": [{
            "id_order_detail": d["id"], "product_quantity": d["product_quantity"],
            "amount_tax_excl": d["total_price_tax_excl"], "amount_tax_incl": d["total_price_tax_incl"]}]}}})["order_slip"]
    ev["order_slip"] = {"id": slip["id"], "amount": slip["amount"], "status": api.calls[-1]["status"]}
    txt = slip_text(slip["id"])
    ev["pdf_totals"] = [l for l in txt.splitlines() if re.search(r"Total|₹", l)][:6]
    ev["why"] = ("the API's order_slip_detail writer never sets id_htl_booking (OrderSlip.php), and the slip PDF "
                 "builds its room lines from that booking link, so a slip made through the API renders the room and "
                 "totals as INR 0 although the stored amount is right")
    amounts = re.findall(r"₹\s*([\d,]+\.\d\d)", txt)
    nonzero = any(a.replace(",", "") not in ("0.00",) for a in amounts)
    return "PASS" if nonzero else "FAIL"


def tax_details(txt):
    sec = txt.split("Tax Details", 1)[-1].split("Total (Tax excl.)", 1)[0]
    return [l for l in sec.splitlines() if l.strip()]


@check("8a", "Invoice shows CGST + SGST split (seeded booking F, Grandview room type tax group)")
def _(ev):
    f = BK["F"]
    rt = api.get(f"room_types/{RT[f['room_type']]}")["room_type"]
    grp = api.get(f"tax_rule_groups/{rt['id_tax_rules_group']}")["tax_rule_group"]
    ev["room_type_tax_group"] = {"id": grp["id"], "name": grp["name"]}
    ev["tax_rules"] = [{"tax": lang_value(api.get(f"taxes/{r['id_tax']}")["tax"]["name"]), "behavior": r["behavior"]}
                       for r in api.get("tax_rules", display="full", **{"filter[id_tax_rules_group]": f"[{grp['id']}]"}).get("tax_rules", [])]
    brk = api.get("configurations", display="full", **{"filter[name]": "[PS_INVOICE_TAXES_BREAKDOWN]"}).get("configurations", [])
    ev["PS_INVOICE_TAXES_BREAKDOWN"] = brk[0]["value"] if brk else None
    inv = api.get("order_invoices", display="full", **{"filter[id_order]": f"[{f['id']}]"}).get("order_invoices", [])
    ev["order_invoices_api"] = [{k: i[k] for k in ("id", "number", "total_paid_tax_excl", "total_paid_tax_incl", "shop_address")} for i in inv]
    txt = invoice_text(f["id"])
    sec = tax_details(txt)
    ev["pdf_tax_details_section"] = sec
    ev["pdf_rate_column"] = [l for l in txt.split("Tax Details", 1)[0].splitlines() if "%" in l]
    cg = [l for l in sec if "CGST" in l]
    sg = [l for l in sec if "SGST" in l]
    ev["cgst_sgst_found"] = bool(cg and sg)
    # F: 2 nights Executive Suite = 76000 net -> CGST 6840 + SGST 6840
    ev["amounts_ok"] = bool(cg and sg and "6,840.00" in cg[0] and "6,840.00" in sg[0])
    ev["pdf_saved"] = f"lab/results/invoice_order_{f['id']}.pdf"
    ev["note"] = "Invoice PDFs are not exposed by the webservice; rendered inside the container with lab/php/invoice_pdf.php"
    return "PASS" if ev["cgst_sgst_found"] and ev["amounts_ok"] else "FAIL"


@check("8b", "Invoice shows the hotel GSTIN")
def _(ev):
    f = BK["F"]
    h = api.get(f"hotels/{HOTEL}")["hotel"]
    ev["hotel_has_gstin_field"] = any("gst" in k.lower() or "vat" in k.lower() or "tax" in k.lower() for k in h)
    before = invoice_text(f["id"])
    ev["gstin_before_config"] = bool(GSTIN_RE.search(before))
    # Workaround: GSTIN as free text in PS_SHOP_DETAILS (rendered in every invoice footer)
    cfg = api.get("configurations", display="full", **{"filter[name]": "[PS_SHOP_DETAILS]"}).get("configurations", [])
    val = f"GSTIN: {GSTIN_DEMO}"
    if cfg:
        if cfg[0]["value"] != val:
            api.put_xml(f"configurations/{cfg[0]['id']}", "configuration", {"id": cfg[0]["id"], "name": "PS_SHOP_DETAILS", "value": val})
    else:
        api.post_xml("configurations", "configuration", {"name": "PS_SHOP_DETAILS", "value": val})
    ev["PS_SHOP_DETAILS_set_via_api"] = val
    after = invoice_text(f["id"])
    ev["pdf_footer"] = [l for l in after.splitlines() if "GSTIN" in l or "Tel:" in l]
    ev["gstin_after_config"] = bool(GSTIN_RE.search(after))
    ev["note"] = "No structured GSTIN field on hotel or shop; free text in the footer is the only option (shop-wide, not per hotel)"
    return "PARTIAL" if ev["gstin_after_config"] else "FAIL"


@check("8c", "Per-room tax override in POST /bookings (id_tax_rules_group)")
def _(ev):
    cust = CUST["one"]
    pres = RT["Presidential Suite"]
    india_pack = next(g for g in api.get("tax_rule_groups", display="full")["tax_rule_groups"]
                      if g["name"].startswith("18% GST Rate Slab"))
    d1 = next(dt.date(2027, 3, 1) + dt.timedelta(days=i) for i in range(0, 300, 2)
              if ari_summary(ari((dt.date(2027, 3, 1) + dt.timedelta(days=i)).isoformat(),
                                 (dt.date(2027, 3, 1) + dt.timedelta(days=i + 1)).isoformat(), pres))["Presidential Suite"]["available"] == 1)
    cin, cout = d1.isoformat(), (d1 + dt.timedelta(days=1)).isoformat()
    try:
        api.post_json("bookings", booking_body(cust, pres, cin, cout, {"remark": "probe:tax-override"},
                                               room_extra={"id_tax_rules_group": int(india_pack["id"])}))
        ev["response"] = "HTTP 200"
    except ApiError as e:
        ev["response"] = f"HTTP {e.status}: {e.body[:260]}"
    ov = [b for b in api.get("bookings", display="full", **{"filter[id_room_type]": f"[{pres}]"}).get("bookings", [])
          if "probe:tax-override" in (b.get("remarks") or []) and order_state(int(b["id"])) != OS["PS_OS_CANCELED"]]
    if ov:
        ev["order_saved_anyway"] = {"id": ov[0]["id"], "price_details": api.get(f"bookings/{ov[0]['id']}")["booking"]["associations"]["price_details"]}
    cleanup_probes()
    return "PASS" if ev["response"] == "HTTP 200" else "FAIL"


@check("8d", "Invoice PDF emailed to the guest (Kelly adapter mark_paid / resend_invoice)")
def _(ev):
    oid, cin, cout = probe_booking("Deluxe Room", "probe:invoice-mail")
    seen = set(MAIL_DIR.glob("*.eml")) if MAIL_DIR.exists() else set()
    ev["probe"] = {"id": oid, "dates": [cin, cout], "state_before": order_state(oid)}
    t0 = time.perf_counter()
    r = kelly.mark_paid(oid)
    ev["mark_paid"] = {"ms": round((time.perf_counter() - t0) * 1000, 1), "order_state": r.order_state,
                       "invoice_number": r.invoice_number, "warnings": [w[:200] for w in r.warnings]}
    mails = wait_for_mail(seen)
    def summary(m):
        att = [p for p in m.walk() if p.get_filename()]
        return {"to": str(m["To"]), "subject": m["Subject"],
                "attachments": [(p.get_filename(), p.get_content_type(), len(p.get_payload(decode=True))) for p in att]}
    ev["email"] = [summary(m) for m in mails]
    pdf_ok = False
    for m in mails:
        for p in m.walk():
            if p.get_content_type() == "application/pdf":
                import pypdf
                t = "\n".join(pg.extract_text() for pg in pypdf.PdfReader(io.BytesIO(p.get_payload(decode=True))).pages)
                ev["pdf_has"] = {"CGST 9%": "CGST 9%" in t, "SGST 9%": "SGST 9%" in t, "GSTIN": bool(GSTIN_RE.search(t))}
                pdf_ok = all(ev["pdf_has"].values())
    seen = set(MAIL_DIR.glob("*.eml"))
    again = kelly.resend_invoice(oid)
    ev["resend_invoice"] = {"invoice_number": again.invoice_number, "emails": len(wait_for_mail(seen))}
    ev["note"] = ("a booking created already paid (payment_status=1) gets no email; create it unpaid and call "
                  "mark_paid(), or call resend_invoice(). The 500 in warnings is a lab artifact: the invoice logo URL "
                  "(localhost:8080) is not reachable from inside the container")
    kelly.cancel_booking(oid)
    ok = r.order_state == OS["PS_OS_PAYMENT_ACCEPTED"] and r.invoice_number > 0 and pdf_ok and ev["resend_invoice"]["emails"] >= 1
    return "PASS" if ok else "FAIL"


@check("9", "JSON output and input")
def _(ev):
    rows = []
    for path in ("room_types", "hotels", "hotel_rooms", "bookings", "customers", "orders", "order_invoices", "hotel_refund_rules"):
        r = api.request("GET", path, params={"output_format": "JSON", "display": "full", "limit": 2}, raw=True)
        ok = r.headers.get("Content-Type", "").startswith("application/json")
        try:
            json.loads(r.text)
        except ValueError:
            ok = False
        rows.append({"GET": path, "content_type": r.headers.get("Content-Type"), "parses": ok, "ms": api.last_ms()})
    ev["get"] = rows
    # Header alternative to ?output_format=JSON
    r = api.s.get(api.base + "room_types", params={"display": "[id]", "limit": 1}, headers={"Io-Format": "JSON"}, timeout=60)
    ev["Io-Format_header"] = r.headers.get("Content-Type")
    # JSON input on hotel_ari (XML-only by design)
    try:
        api.post_json("hotel_ari", {"hotel_ari": {"id_hotel": HOTEL, "date_from": "2026-12-10", "date_to": "2026-12-12"}})
        ev["hotel_ari_json_body"] = "accepted"
    except ApiError as e:
        ev["hotel_ari_json_body"] = f"HTTP {e.status}: {e.body[:200]}"
    ev["json_input"] = {"bookings": "JSON accepted (POST/PUT)",
                        "room_types/hotels/customers/hotel_rooms/configurations": "XML only (standard PrestaShop WS input)",
                        "hotel_ari": "XML only"}
    ev["empty_collection"] = "returned as [] instead of {\"resource\": []}"
    return "PASS" if all(x["parses"] for x in rows) else "FAIL"


@check("10", "Response time per call")
def _(ev):
    by = defaultdict(list)
    for c in api.calls[CALLS_BEFORE_CHECKS:]:
        res = c["path"].split("/")[0] or "(root)"
        key = f"{c['method']} {res}" + ("/{id}" if "/" in c["path"] else "")
        by[key].append(c["ms"])
    table = []
    for k, v in sorted(by.items()):
        v = sorted(v)
        table.append({"call": k, "n": len(v), "median_ms": round(statistics.median(v), 1),
                      "p95_ms": round(v[min(len(v) - 1, int(len(v) * 0.95))], 1), "max_ms": max(v)})
    ev["table"] = table
    allms = sorted(c["ms"] for c in api.calls[CALLS_BEFORE_CHECKS:])
    ev["overall"] = {"calls": len(allms), "median_ms": round(statistics.median(allms), 1), "max_ms": max(allms)}
    ev["note"] = "Single container on the same VM (no network latency); Kelly should budget extra for WAN + TLS."
    return "PASS" if max(r["p95_ms"] for r in table) < 1500 else "PARTIAL"


# ======================================================================= output
out = {"generated": dt.datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"), "results": results, "calls": api.calls}
(LAB / "results" / "checks.json").write_text(json.dumps(out, indent=2, default=str))
md = ["| # | Check | Result |", "|---|---|---|"] + [f"| {r['id']} | {r['name']} | **{r['status']}** |" for r in results]
md += ["", "## Evidence", ""]
for r in results:
    md += [f"### {r['id']}. {r['name']} — {r['status']}", "", "```json", json.dumps(r["evidence"], indent=2, default=str), "```", ""]
(LAB / "results" / "checks.md").write_text("\n".join(md))
print("\n".join(md[:len(results) + 2]))

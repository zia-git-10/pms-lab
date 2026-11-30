#!/usr/bin/env python3
"""Fit checks for Kelly (hotel voice agent) against the QloApps webservice.

Each check records PASS / FAIL / PARTIAL with evidence. Every API call is
timed. Results: lab/results/checks.json and lab/results/checks.md.

Mutations (all on the lab instance only): a probe booking per run on the
Presidential Suite in Jan 2027 (date-changed, then cancelled), an extra
refund rule, a CGST/SGST split tax group, and PS_SHOP_DETAILS (GSTIN text).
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

from qlo import LAB, Api, ApiError, lang_value

api = Api()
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


def free_room_lines(oid):
    for rb in api.get("room_bookings", display="full", **{"filter[id_order]": f"[{oid}]"}).get("bookings", []):
        if int(rb["id_status"]) != 5:
            api.put_xml(f"room_bookings/{rb['id']}", "booking",
                        {**{k: v for k, v in rb.items() if k not in ("date_add", "date_upd")}, "id_status": 5})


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


def cleanup_probes():
    """Cancel + release any probe booking left by an earlier (interrupted) run."""
    n = 0
    for b in api.get("bookings", display="full").get("bookings", []):
        if any(r.startswith("probe:") for r in b.get("remarks") or []):
            oid = int(b["id"])
            if order_state(oid) != OS["PS_OS_CANCELED"]:
                d = b["associations"]
                rt = d["room_types"][0]
                c = d["customer_detail"]
                cust = {"id": c["id_customer"], "firstname": c["firstname"], "lastname": c["lastname"],
                        "email": c["email"], "phone": c["phone"]}
                try:
                    api.put_json(f"bookings/{oid}", booking_body(cust, rt["id_room_type"], rt["checkin_date"][:10],
                                                                 rt["checkout_date"][:10], {"id": oid, "booking_status": 3,
                                                                                            "id_property": b["id_property"]}))
                except ApiError:
                    pass
            free_room_lines(oid)
            n += 1
    return n


print(f"probe bookings from earlier runs released: {cleanup_probes()}")
for old_pdf in (LAB / "results").glob("invoice_order_*.pdf"):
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
    free_room_lines(p["id"])
    ev["workaround_put_room_bookings_ms"] = api.last_ms()
    a2 = ari_summary(ari(p["cin"], p["cout"], p["rt"]))["Presidential Suite"]
    ev["ari_after_room_line_cancel"] = {"available": a2["available"], "booked": a2["booked"]}
    if ev["order_state_is_Canceled"] and inventory_released:
        return "PASS"
    if ev["order_state_is_Canceled"] and a2["available"] == 1:
        ev["verdict"] = ("Order is cancelled but the room stays blocked until the room line is also set to "
                         "status 5 via PUT /room_bookings/{id}. Two calls needed; no refund record is created.")
        return "PARTIAL"
    return "FAIL"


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


@check("8a", "Invoice of seeded booking F (India-pack tax group): hotel GSTIN and split GST")
def _(ev):
    f = BK["F"]
    inv = api.get("order_invoices", display="full", **{"filter[id_order]": f"[{f['id']}]"}).get("order_invoices", [])
    ev["order_invoices_api"] = [{k: i[k] for k in ("id", "number", "total_paid_tax_excl", "total_paid_tax_incl", "shop_address")} for i in inv]
    txt = invoice_text(f["id"])
    ev["pdf_tax_lines"] = [l for l in txt.splitlines() if "%" in l]
    ev["pdf_footer"] = [l for l in txt.splitlines() if "Tel:" in l or " - India" in l or "GSTIN" in l]
    ev["gstin_found"] = bool(GSTIN_RE.search(txt))
    ev["cgst_sgst_found"] = "CGST" in txt and "SGST" in txt
    ev["pdf_saved"] = f"lab/results/invoice_order_{f['id']}.pdf"
    ev["note"] = "Invoice PDFs are not exposed by the webservice; rendered inside the container with lab/php/invoice_pdf.php"
    return "PASS" if ev["gstin_found"] and ev["cgst_sgst_found"] else "FAIL"


@check("8b", "Invoice workaround: GSTIN text + CGST/SGST tax group (configured via API)")
def _(ev):
    # (1) GSTIN as free text in shop details (shown in invoice footer)
    cfg = api.get("configurations", display="full", **{"filter[name]": "[PS_SHOP_DETAILS]"}).get("configurations", [])
    val = f"GSTIN: {GSTIN_DEMO}"
    if cfg:
        if cfg[0]["value"] != val:
            api.put_xml(f"configurations/{cfg[0]['id']}", "configuration", {"id": cfg[0]["id"], "name": "PS_SHOP_DETAILS", "value": val})
    else:
        api.post_xml("configurations", "configuration", {"name": "PS_SHOP_DETAILS", "value": val})
    ev["PS_SHOP_DETAILS_set_via_api"] = val
    # show one tax-details row per tax (needed to see CGST and SGST separately)
    brk = api.get("configurations", display="full", **{"filter[name]": "[PS_INVOICE_TAXES_BREAKDOWN]"}).get("configurations", [])
    if brk and str(brk[0]["value"]) != "1":
        api.put_xml(f"configurations/{brk[0]['id']}", "configuration", {"id": brk[0]["id"], "name": "PS_INVOICE_TAXES_BREAKDOWN", "value": 1})
    elif not brk:
        api.post_xml("configurations", "configuration", {"name": "PS_INVOICE_TAXES_BREAKDOWN", "value": 1})
    ev["PS_INVOICE_TAXES_BREAKDOWN_set_via_api"] = 1
    # (2) CGST 9% + SGST 9% combined in one tax rule group
    langs = [l["id"] for l in api.get("languages", display="[id]")["languages"]]
    taxes = {lang_value(t["name"]): t for t in api.get("taxes", display="full").get("taxes", [])}
    ids = {}
    for n in ("CGST 9%", "SGST 9%"):
        t = taxes.get(n) or api.post_xml("taxes", "tax", {"rate": 9, "active": 1, "name": {"lang": {i: n for i in langs}}})["tax"]
        ids[n] = int(t["id"])
    gname = "GST 18% (CGST 9% + SGST 9%)"
    grp = next((g for g in api.get("tax_rule_groups", display="full")["tax_rule_groups"] if g["name"] == gname), None)
    if not grp:
        grp = api.post_xml("tax_rule_groups", "tax_rule_group", {"name": gname, "active": 1})["tax_rule_group"]
        country = api.get("countries", display="[id]", **{"filter[iso_code]": "[IN]"})["countries"][0]["id"]
        for n in ("CGST 9%", "SGST 9%"):
            # behavior 1 = combine with the other tax on the same rule scope
            api.post_xml("tax_rules", "tax_rule", {"id_tax_rules_group": grp["id"], "id_country": country, "id_state": 0,
                                                   "zipcode_from": 0, "zipcode_to": 0, "id_tax": ids[n], "behavior": 1,
                                                   "description": n})
    ev["split_tax_group_id"] = int(grp["id"])
    # (3a) the bookings API allows a per-room id_tax_rules_group override: record what it does
    cust = CUST["one"]
    pres = RT["Presidential Suite"]
    d1 = next(dt.date(2027, 3, 1) + dt.timedelta(days=i) for i in range(0, 300, 2)
              if ari_summary(ari((dt.date(2027, 3, 1) + dt.timedelta(days=i)).isoformat(),
                                 (dt.date(2027, 3, 1) + dt.timedelta(days=i + 1)).isoformat(), pres))["Presidential Suite"]["available"] == 1)
    cin, cout = d1.isoformat(), (d1 + dt.timedelta(days=1)).isoformat()
    try:
        api.post_json("bookings", booking_body(cust, pres, cin, cout, {"remark": "probe:tax-override"},
                                               room_extra={"id_tax_rules_group": int(grp["id"])}))
        ev["per_room_tax_override"] = "HTTP 200"
    except ApiError as e:
        ev["per_room_tax_override"] = f"HTTP {e.status}: {e.body[:260]}"
    ov = [b for b in api.get("bookings", display="full", **{"filter[id_room_type]": f"[{pres}]"}).get("bookings", [])
          if "probe:tax-override" in (b.get("remarks") or []) and order_state(int(b["id"])) != OS["PS_OS_CANCELED"]]
    if ov:
        o = api.get(f"bookings/{ov[0]['id']}")["booking"]["associations"]["price_details"]
        ev["per_room_tax_override_order"] = {"id": ov[0]["id"], "saved_anyway": True, "price_details": o}
    # (3b) proper route: a room type whose tax rule group is the split group.
    # Kept out of the Grandview hotel: lives in the installer's demo hotel (id 1).
    pname = "Tax probe room"
    prt = next((r for r in api.get("room_types", display="full", **{"filter[name]": f"[{pname}]"}).get("room_types", [])), None)
    if not prt:
        L = lambda t: {"lang": {i: t for i in langs}}
        cats, c = [], int(api.get("hotels/1")["hotel"]["id_category"])
        while c > 1:
            cats.append(c)
            c = int(api.get(f"categories/{c}")["category"]["id_parent"])
        # show_at_front must be 1: hidden room types are not bookable through the API either
        prt = api.post_xml("room_types", "room_type", {
            "id_hotel": 1, "adults": 2, "children": 0, "name": L(pname), "link_rewrite": L("tax-probe-room"),
            "price": 10000, "id_tax_rules_group": grp["id"], "active": 1, "show_at_front": 1, "available_for_order": 1,
            "show_price": 1, "is_virtual": 1, "visibility": "both", "condition": "new", "minimal_quantity": 1,
            "id_category_default": cats[0],
            "associations": {"categories": {"_item": "category", "items": [{"id": x} for x in cats]},
                             "advance_payments": {"_item": "advance_payment", "items": []}}})["room_type"]
        api.post_xml("hotel_rooms", "room", {"id_product": prt["id"], "room_num": "TAX-1", "id_status": 1, "floor": "0", "comment": ""})
    prid = int(prt["id"])
    ev["tax_probe_room_type"] = prid
    d1 = dt.date(2027, 3, 1)
    cin, cout = d1.isoformat(), (d1 + dt.timedelta(days=1)).isoformat()
    total = round(10000 * 1.18, 2)
    body = booking_body(cust, prid, cin, cout, {
        "id_property": 1, "booking_status": 1, "payment_status": 1, "remark": "probe:invoice",
        "associations": {"price_details": {"total_paid": total},
                         "payment_detail": {"payment_type": "remote", "payment_method": "Bank transfer", "transaction_id": "LAB-INV"}}})
    b = api.post_json("bookings", body)["booking"]
    oid = int(b["id"])
    ev["probe_order"] = oid
    ev["probe_totals"] = b["associations"]["price_details"]
    txt = invoice_text(oid)
    tax_section = txt.split("Tax Details", 1)[-1].split("Total (Tax excl.)", 1)[0]
    ev["pdf_tax_details_section"] = [l for l in tax_section.splitlines() if l.strip()]
    ev["pdf_rate_column"] = [l for l in txt.split("Tax Details", 1)[0].splitlines() if "%" in l]
    ev["pdf_footer"] = [l for l in txt.splitlines() if "GSTIN" in l or "Tel:" in l]
    ev["gstin_found"] = bool(GSTIN_RE.search(txt))
    ev["cgst_sgst_found"] = "CGST" in tax_section and "SGST" in tax_section
    cleanup_probes()
    if ev["gstin_found"] and ev["cgst_sgst_found"]:
        return "PASS"
    return "PARTIAL" if ev["gstin_found"] or ev["cgst_sgst_found"] else "FAIL"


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

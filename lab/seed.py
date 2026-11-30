#!/usr/bin/env python3
"""Seed the Grandview Test hotel through the QloApps webservice API.

Idempotent: every object is looked up first (hotel by name, room types by name,
rooms by number, customers by email, bookings by their `seed:<X>` remark) and
only created when missing. Writes lab/results/seed.json (ids, API notes, timings).
"""
import json
import secrets
import sys

from qlo import LAB, Api, ApiError, lang_value

HOTEL = {
    "name": "Grandview Test",
    "address": "12 Residency Road, Ashok Nagar",
    "city": "Bengaluru", "state_iso": "KA", "country_iso": "IN", "zipcode": "560025",
    "phone": "08000000000", "email": "frontdesk@example.com",
    "check_in": "14:00", "check_out": "12:00",
}
# name, price (pre-tax, per night), max guests, room numbers
ROOM_TYPES = [
    ("Deluxe Room", 9500, 2, ["301", "302", "303"]),
    ("Premier Room", 12500, 3, ["701", "702", "703"]),
    ("Club Room", 16500, 3, ["1001", "1002", "1003"]),
    ("Junior Suite", 24000, 3, ["1201", "1202"]),
    ("Executive Suite", 38000, 4, ["1214", "1215"]),
    ("Presidential Suite", 125000, 4, ["1401"]),
]
CUSTOMERS = {
    "one": ("Test", "Guest One", "guest1@example.com", "9000000001"),
    "two": ("Test", "Guest Two", "guest2@example.com", "9000000002"),
}
# key, customer, room type, check-in, check-out, rooms, occupancy per room, post-action
BOOKINGS = [
    ("A", "one", "Deluxe Room", "2026-12-10", "2026-12-12", 1, (2, 0), None),
    ("B", "two", "Premier Room", "2026-12-15", "2026-12-18", 1, (2, 1), None),
    ("C", "one", "Club Room", "2026-12-20", "2026-12-21", 2, (2, 0), None),
    ("D", "two", "Junior Suite", "2026-12-01", "2026-12-02", 1, (2, 0), None),
    ("E", "one", "Deluxe Room", "2026-12-05", "2026-12-06", 1, (2, 0), "cancel"),
    ("F", "two", "Executive Suite", "2026-12-03", "2026-12-05", 1, (2, 0), "paid"),
    ("G", "one", "Deluxe Room", "2026-12-24", "2026-12-25", 3, (2, 0), None),  # all 3 Deluxe rooms
]
GST_GROUP_NAME = "GST 18% (CGST 9% + SGST 9%)"
SPLIT_TAXES = ("CGST 9%", "SGST 9%")

api = Api()
notes = []   # API quirks / workarounds -> REPORT.md


def note(kind, msg):
    notes.append({"kind": kind, "msg": msg})
    print(f"  [{kind}] {msg}")


def L(text):
    return {"lang": {i: text for i in LANGS}}


def one(resource, node, **filters):
    params = {f"filter[{k}]": f"[{v}]" for k, v in filters.items()}
    rows = api.get(resource, display="full", **params)
    rows = rows.get(node, []) if isinstance(rows, dict) else []
    return rows[0] if rows else None


# ---------------------------------------------------------------- lookups
LANGS = [l["id"] for l in api.get("languages", display="[id]")["languages"]]
country = one("countries", "countries", iso_code=HOTEL["country_iso"])
state = [s for s in api.get("states", display="full", **{"filter[id_country]": f"[{country['id']}]"})["states"]
         if s["iso_code"] == HOTEL["state_iso"]][0]
inr = one("currencies", "currencies", iso_code="INR")

print("Tax rule group")
# Intra-state supply (Karnataka hotel): 18% GST = CGST 9% + SGST 9%. The India pack's
# "18% GST Rate Slab" is a single 18% tax, so invoices can't show the split. Build a group
# with two 9% taxes combined (behavior 1) and use it on every Grandview room type.
taxes = {lang_value(t["name"]): t for t in api.get("taxes", display="full").get("taxes", [])}
split_tax = {}
for tname in SPLIT_TAXES:
    t = taxes.get(tname)
    if not t:
        t = api.post_xml("taxes", "tax", {"rate": 9, "active": 1, "name": L(tname)})["tax"]
        print(f"  + tax {tname} id={t['id']}")
    split_tax[tname] = int(t["id"])
groups = api.get("tax_rule_groups", display="full")["tax_rule_groups"]
gst = next((g for g in groups if g["name"] == GST_GROUP_NAME), None)
if not gst:
    gst = api.post_xml("tax_rule_groups", "tax_rule_group", {"name": GST_GROUP_NAME, "active": 1})["tax_rule_group"]
    print(f"  + group '{GST_GROUP_NAME}' id={gst['id']}")
have_rules = {int(r["id_tax"]) for r in api.get("tax_rules", display="full",
              **{"filter[id_tax_rules_group]": f"[{gst['id']}]"}).get("tax_rules", [])}
for tname, tid in split_tax.items():
    if tid not in have_rules:
        api.post_xml("tax_rules", "tax_rule", {"id_tax_rules_group": gst["id"], "id_country": country["id"], "id_state": 0,
                                               "zipcode_from": 0, "zipcode_to": 0, "id_tax": tid, "behavior": 1,
                                               "description": tname})
GST_ID = int(gst["id"])
print(f"  using '{GST_GROUP_NAME}' id={GST_ID} (taxes {split_tax})")
OS_CANCELED = int(api.get("configurations", display="full", **{"filter[name]": "[PS_OS_CANCELED]"})["configurations"][0]["value"])

# ---------------------------------------------------------------- hotel
print("Hotel")
hotel = next((h for h in api.get("hotels", display="full").get("hotels", [])
              if lang_value(h["hotel_name"]) == HOTEL["name"]), None)
hotel_fields = {
    "hotel_name": L(HOTEL["name"]), "short_description": L(HOTEL["name"]), "description": L(HOTEL["name"]),
    "policies": L("Check-in 14:00, check-out 12:00. Lab data."),
    "phone": HOTEL["phone"], "email": HOTEL["email"], "address": HOTEL["address"], "city": HOTEL["city"],
    "zipcode": HOTEL["zipcode"], "id_country": country["id"], "id_state": state["id"], "id_property_type": 1,
    "check_in": HOTEL["check_in"], "check_out": HOTEL["check_out"], "active": 1, "rating": 4, "active_refund": 0,
    "use_global_max_checkout_offset": 1, "max_checkout_offset": 365,
    "use_global_min_booking_offset": 1, "min_booking_offset": 0,
}
if not hotel:
    try:
        api.post_xml("hotels", "hotel", hotel_fields)
    except ApiError as e:
        # QloApps 1.8.0: POST /hotels saves the hotel but answers HTTP 500 with PHP
        # warnings from the Google Hotel connector module. Accept it if the hotel exists.
        note("api-defect", f"POST hotels returned HTTP {e.status} but saved the hotel: {e.body[:220]}")
    hotel = next((h for h in api.get("hotels", display="full")["hotels"]
                  if lang_value(h["hotel_name"]) == HOTEL["name"]), None)
    if not hotel:
        sys.exit("hotel creation failed")
HOTEL_ID = int(hotel["id"])
print(f"  hotel id={HOTEL_ID} check_in={hotel['check_in']} check_out={hotel['check_out']}")

# shop-level contact details (the invoice footer uses these, not the hotel's address)
print("Shop contact config")
SHOP_CFG = {"PS_SHOP_NAME": HOTEL["name"], "PS_SHOP_ADDR1": HOTEL["address"], "PS_SHOP_ADDR2": "",
            "PS_SHOP_CODE": HOTEL["zipcode"], "PS_SHOP_CITY": HOTEL["city"], "PS_SHOP_COUNTRY_ID": country["id"],
            "PS_SHOP_STATE_ID": state["id"], "PS_SHOP_PHONE": HOTEL["phone"], "PS_SHOP_EMAIL": HOTEL["email"]}
for k, v in SHOP_CFG.items():
    cfg = api.get("configurations", display="full", **{"filter[name]": f"[{k}]"}).get("configurations", [])
    if cfg and str(cfg[0]["value"]) != str(v):
        api.put_xml(f"configurations/{cfg[0]['id']}", "configuration", {"id": cfg[0]["id"], "name": k, "value": v})
        print(f"  {k} updated")
    elif not cfg:
        api.post_xml("configurations", "configuration", {"name": k, "value": v})
        print(f"  {k} created")
# one tax-details row per tax on invoices, so CGST and SGST show separately
cfg = api.get("configurations", display="full", **{"filter[name]": "[PS_INVOICE_TAXES_BREAKDOWN]"}).get("configurations", [])
if cfg and str(cfg[0]["value"]) != "1":
    api.put_xml(f"configurations/{cfg[0]['id']}", "configuration",
                {"id": cfg[0]["id"], "name": "PS_INVOICE_TAXES_BREAKDOWN", "value": 1})
    print("  PS_INVOICE_TAXES_BREAKDOWN updated")
elif not cfg:
    api.post_xml("configurations", "configuration", {"name": "PS_INVOICE_TAXES_BREAKDOWN", "value": 1})
    print("  PS_INVOICE_TAXES_BREAKDOWN created")

# category chain of the hotel (room types must sit in it to show on the front office)
cats, c = [], int(hotel["id_category"])
while c > 1:
    cats.append(c)
    c = int(api.get(f"categories/{c}")["category"]["id_parent"])

# ---------------------------------------------------------------- room types + rooms
print("Room types")
existing_rt = {lang_value(r["name"]): r for r in api.get("room_types", display="full").get("room_types", [])
               if int(r.get("id_hotel") or 0) == HOTEL_ID}
room_type_ids, room_ids = {}, {}
for name, price, max_guests, numbers in ROOM_TYPES:
    rt = existing_rt.get(name)
    slug = name.lower().replace(" ", "-")
    fields = {
        "id_hotel": HOTEL_ID, "adults": 2, "children": 0,
        "name": L(name), "link_rewrite": L(slug), "description": L(name), "description_short": L(name),
        "price": price, "id_tax_rules_group": GST_ID, "id_category_default": cats[0],
        "active": 1, "show_at_front": 1, "available_for_order": 1, "show_price": 1,
        "is_virtual": 1, "visibility": "both", "condition": "new", "minimal_quantity": 1,
        "associations": {
            "categories": {"_item": "category", "items": [{"id": x} for x in cats]},
            # empty advance_payments association => advance payment disabled for this room type
            "advance_payments": {"_item": "advance_payment", "items": []},
        },
    }
    if not rt:
        rt = api.post_xml("room_types", "room_type", fields)["room_type"]
        print(f"  + {name} id={rt['id']}")
    elif int(rt["id_tax_rules_group"]) != GST_ID or float(rt["price"]) != price:
        # Update with the full hand-built field set. Do NOT round-trip the XML from GET:
        # Product::setWsRoomTypeInfo() re-reads the raw body and (int)-casts the xlink'd
        # id_hotel/adults/children nodes to 1 (room type moves to hotel 1), and the
        # advance_payments setter forces active=1 for any listed entry.
        # The PUT recreates the htl_room_type row; occupancy is re-applied just below.
        api.put_xml(f"room_types/{rt['id']}", "room_type", {"id": rt["id"], **fields})
        print(f"  ~ {name} id={rt['id']}: tax group {rt['id_tax_rules_group']} -> {GST_ID}")
    rid = int(rt["id"])
    room_type_ids[name] = rid
    # occupancy lives in hotel_room_types (htl_room_type)
    hrt = one("hotel_room_types", "hotel_room_types", id_product=rid)
    want = {"adults": 2, "children": 0, "max_adults": max_guests, "max_children": max_guests - 1, "max_guests": max_guests}
    if any(int(hrt[k]) != v for k, v in want.items()) or int(hrt["id_hotel"]) != HOTEL_ID or not hrt["id_selling_object"]:
        api.put_xml(f"hotel_room_types/{hrt['id']}", "hotel_room_type", {
            "id": hrt["id"], "id_product": rid, "id_hotel": HOTEL_ID, "id_selling_object": hrt["id_selling_object"] or 1,
            "min_los": hrt["min_los"] or 1, "max_los": hrt["max_los"] or 0, **want})
    have = {r["room_num"]: r for r in api.get("hotel_rooms", display="full", **{"filter[id_product]": f"[{rid}]"}).get("rooms", [])}
    for num in numbers:
        if num not in have:
            # note: id_hotel is not writable on hotel_rooms; it is derived from the room type
            have[num] = api.post_xml("hotel_rooms", "room", {"id_product": rid, "room_num": num, "id_status": 1,
                                                             "floor": num[:-2], "comment": ""})["room"]
        room_ids[num] = int(have[num]["id"])
    print(f"  {name}: id={rid} price={price} max_guests={max_guests} rooms={numbers}")

# ---------------------------------------------------------------- customers
print("Customers")
customers = {}
for key, (fn, ln, email, phone) in CUSTOMERS.items():
    c = one("customers", "customers", email=email)
    if not c:
        c = api.post_xml("customers", "customer", {
            "firstname": fn, "lastname": ln, "email": email, "phone": phone, "passwd": secrets.token_hex(8),
            "active": 1, "id_default_group": 3, "id_lang": 1, "newsletter": 0, "optin": 0,
            "associations": {"groups": {"_item": "group", "items": [{"id": 3}]}}})["customer"]
        print(f"  + {email}")
    customers[key] = {"id": int(c["id"]), "firstname": fn, "lastname": ln, "email": email, "phone": phone}
    print(f"  {email}: id={c['id']}")

# ---------------------------------------------------------------- bookings
print("Bookings")


def booking_body(cust, rt_name, cin, cout, n, occ, extra=None):
    adults, child = occ
    room = {"adults": adults, "child": child}
    if child:
        room["child_ages"] = [8] * child
    b = {"id_property": HOTEL_ID, "currency": "INR", "booking_status": 1, "payment_status": 3, "source": "kelly-lab",
         "associations": {
             "customer_detail": {"id_customer": cust["id"], "firstname": cust["firstname"], "lastname": cust["lastname"],
                                 "email": cust["email"], "phone": cust["phone"], "address": "Lab address",
                                 "city": "Bengaluru", "zip": "560025", "state_code": "KA", "country_code": "IN"},
             "room_types": [{"id_room_type": room_type_ids[rt_name], "checkin_date": cin, "checkout_date": cout,
                             "number_of_rooms": n, "rooms": [dict(room) for _ in range(n)]}]}}
    b.update(extra or {})
    return {"booking": b}


existing = {}
for b in api.get("bookings", display="full", **{"filter[id_property]": f"[{HOTEL_ID}]"}).get("bookings", []):
    for r in b.get("remarks") or []:
        if r.startswith("seed:"):
            existing[r[5:]] = b

bookings = {}
for key, ck, rt_name, cin, cout, n, occ, action in BOOKINGS:
    cust = customers[ck]
    b = existing.get(key)
    if not b:
        try:
            b = api.post_json("bookings", booking_body(cust, rt_name, cin, cout, n, occ, {"remark": f"seed:{key}"}))["booking"]
            print(f"  + {key}: id={b['id']} {rt_name} x{n} {cin}->{cout} ({api.last_ms()} ms)")
        except ApiError as e:
            note("error", f"booking {key} failed: HTTP {e.status} {e.body[:300]}")
            continue
    bid = int(b["id"])
    full = api.get("bookings", display="full", **{"filter[id_order]": f"[{bid}]"})["bookings"][0]
    # bookings list `booking_status` is unreliable (see REPORT.md), use the order's real state
    state = int(api.get(f"orders/{bid}")["order"]["current_state"])
    if action == "cancel" and state != OS_CANCELED:
        try:
            api.put_json(f"bookings/{bid}", booking_body(cust, rt_name, cin, cout, n, occ, {"id": bid, "booking_status": 3}))
            print(f"  ~ {key}: cancelled via PUT bookings/{bid} (booking_status=3)")
        except ApiError as e:
            note("error", f"cancel {key} failed: HTTP {e.status} {e.body[:300]}")
    if action == "cancel":
        # Order-level cancel leaves the room line allotted (inventory stays blocked).
        # Workaround: also set the room line status to 5 (cancelled) via room_bookings.
        for rb in api.get("room_bookings", display="full", **{"filter[id_order]": f"[{bid}]"}).get("bookings", []):
            if int(rb["id_status"]) != 5:
                api.put_xml(f"room_bookings/{rb['id']}", "booking",
                            {**{k: v for k, v in rb.items() if k not in ("date_add", "date_upd")}, "id_status": 5})
                print(f"  ~ {key}: room line {rb['id']} set to cancelled via PUT room_bookings (frees inventory)")
    if action == "paid" and float(full["associations"]["price_details"]["total_paid"] or 0) <= 0:
        total = float(full["associations"]["price_details"]["total_price_without_tax"]) + \
            sum(float(rt["total_tax"]) for rt in full["associations"]["room_types"])
        try:
            api.put_json(f"bookings/{bid}", booking_body(cust, rt_name, cin, cout, n, occ, {
                "id": bid, "booking_status": 1, "payment_status": 1,
                "associations": {**booking_body(cust, rt_name, cin, cout, n, occ)["booking"]["associations"],
                                 "price_details": {"total_paid": round(total, 2)},
                                 "payment_detail": {"payment_type": "remote", "payment_method": "Bank transfer",
                                                    "transaction_id": f"LAB-{bid}"}}}))
            print(f"  ~ {key}: marked paid via PUT bookings/{bid} (payment_status=1, total_paid={total:.2f})")
        except ApiError as e:
            note("error", f"mark paid {key} failed: HTTP {e.status} {e.body[:300]}")
    bookings[key] = {"id": bid, "customer": ck, "room_type": rt_name, "checkin": cin, "checkout": cout,
                     "rooms": n, "occupancy": occ, "action": action}

state_out = {
    "hotel_id": HOTEL_ID, "tax_rules_group_id": GST_ID, "currency_id": int(inr["id"]),
    "room_types": room_type_ids, "rooms": room_ids, "customers": customers, "bookings": bookings,
    "notes": notes, "calls": api.calls,
}
(LAB / "results").mkdir(exist_ok=True)
(LAB / "results" / "seed.json").write_text(json.dumps(state_out, indent=2))
print(f"done: {len(api.calls)} API calls, results in lab/results/seed.json")

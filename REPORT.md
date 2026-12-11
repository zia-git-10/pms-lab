# QloApps PMS lab: fit report for Kelly

**Tested:** QloApps 1.8.0 (PHP 8.4, MySQL), image `webkul/qloapps_docker:latest`
(`sha256:9b3c7817a53a…bf51e402`), single container on the lab VM, 30 Nov 2026.
**Raw evidence:** `lab/results/checks.md` / `checks.json` (every check, every call, every timing),
`lab/results/seed.json`, and the rendered invoice of booking F (`lab/results/invoice_order_6.pdf`).

## Verdict: fit for Kelly, with three caveats

QloApps has a real hotel API, not just the PrestaShop product API. It includes availability (`hotel_ari`),
bookings, rooms and refund rules. For Kelly's read path it does well. Exact-name room type lookup,
availability per date range, GST-inclusive prices, booking lookup by ID or by guest, and booking creation
time all work over the API. Reads answer in about 50–70 ms. Creating and changing bookings also works.

What Kelly would have to handle itself:

1. **Cancellation takes two calls; the Kelly adapter now does both.** `PUT /bookings/{id}` with
   `booking_status=3` cancels the order, but the room stays blocked in inventory. A second call,
   `PUT /room_bookings/{id}` with `id_status=5`, releases it. `kelly/qloapps_adapter.py`
   (`QloAppsAdapter.cancel_booking`) wraps both and verifies them (check 6c, see "Kelly adapter" below).
   The refund record is a separate step (caveat 2).
2. **Refunds: Kelly decides and pays, QloApps only records.** Refund rules can be read and created, but
   they only express "N days before check-in, deduct X", and there is no endpoint to request or compute a
   refund. **The 25-hour rule has to live in Kelly** (the data it needs, `booking_date`, is available), and
   the money moves through the payment gateway. Afterwards `record_refund()` in the adapter writes the
   record to QloApps: "Refunded" state (QloApps emails the guest), a negative payment carrying the
   gateway's refund ID, and a private note on the order (check 7b). Not covered:
   - QloApps' paid total doesn't change.
   - The refund doesn't appear in its Order Refund Requests list.
   - A GST **credit note** (credit slip) can't be made through the API: one created that way renders as
     ₹0 (check 7c). If the accountant needs credit notes for refunds of invoiced bookings, the front desk
     creates them in the back office, or we add a small module.
3. **GSTIN is free text only, and the invoice PDF is not exposed by the API.** The CGST/SGST split is
   now set up: the seeder puts all six Grandview room types on a "GST 18% (CGST 9% + SGST 9%)" group
   and turns on `PS_INVOICE_TAXES_BREAKDOWN`, all through the API. Invoices show the two 9% lines
   (check 8a). The GSTIN has no field of its own. It can only go in as shop-wide footer text
   (`PS_SHOP_DETAILS`), which is enough for a single property. The API can't return the invoice PDF,
   but Kelly doesn't need it: `mark_paid()` in the adapter moves the booking to "Complete payment
   received" and QloApps emails the guest the invoice PDF itself, with the CGST/SGST lines and GSTIN.
   `resend_invoice()` sends it again (check 8d).

Also watch for API defects, listed below. Some write calls return HTTP 500 even though they succeeded,
and `booking_status` in the bookings list is wrong for cancelled bookings. Kelly should read
`orders/{id}.current_state` instead.

## Results

| # | Check | Result | Evidence (short) |
|---|---|---|---|
| 1 | Room types + prices by exact name | **PASS** | `GET room_types?filter[name]=[Deluxe Room]` → 1 match, price 9500.00; all six correct, tax group 5 (CGST+SGST), max guests 2/3/3/3/4/4. `filter[name]=[Deluxe]` → 0 (exact match); `%[Suite]%` → the 3 suites |
| 2a | Availability 10–12 Dec | **PASS** | `POST hotel_ari`: 14 rooms, 13 available, 1 booked (Deluxe 2 free / 1 booked by A; all other types fully free) |
| 2b | Deluxe sold out 24 Dec | **PASS** | `hotel_ari` Deluxe 24→25 Dec: `total_available_rooms 0`, `total_booked_rooms 3` (rooms 301/302/303) |
| 2c | 14-day availability + per-night rates | **PASS** | `hotel_ari` with `date_wise_breakdown=1`: one call returns 14 nights × 6 room types, each night with its price (excl./incl. GST) and free rooms. 324 ms, 25 KB. A lab price rule (₹15,000 on 6 Mar 2027) shows on that night only (₹17,700 with GST), and the 14-night total matches to the rupee (₹1,63,430). A booking across a special night is charged exactly what `hotel_ari` quoted. Without the breakdown, `hotel_ari` gives one total and counts a room as free only if it's free on **every** night |
| 3 | Prices include 18% GST | **PASS** | `hotel_ari` `base_price_with_tax` = price × 1.18 for all 6 (e.g. 9500 → 11210, 125000 → 147500). All 7 bookings: tax / net = 18.000% (A: 19000 + 3420) |
| 4 | Booking lookup by ID / customer | **PASS** | `GET bookings/1` ✓; `filter[id_customer]=[2]` → 1,3,5,7 ✓; `filter[customer]=guest1@example.com` → same ✓; `filter[reference]=[…]` ✓ |
| 4b | Caller's bookings by phone | **PARTIAL** | No phone filter on `bookings` (HTTP 400). Route: `addresses?filter[phone]=%[9%8%4%5%0%6%7%8%9%0]` (last 10 digits, any separators) → `id_customer` → `bookings?filter[id_customer]=[…]&filter[checkout_date]=>[today]&filter[is_cancelled]=[0]`. 2 calls, about 40–120 ms. The guest's **current** number is found in every caller-ID format (`+91…`, `0…`, with spaces or dashes). An **earlier** number from the guest's first booking is lost (defect 20) |
| 5 | Booking creation time readable | **PASS** | `booking_date` = `orders.date_add`, e.g. `2026-11-30 16:01:45`, local time of `PS_TIMEZONE=Asia/Kolkata`, **no UTC offset** |
| 6a | Change dates via API | **PASS** | `PUT bookings/{id}` with new dates: Presidential 4→5 Jan became 5→7 Jan, net 125000 → 250000, old night freed, new nights booked |
| 6b | Cancel via raw API | **PARTIAL** | After `booking_status=3`: order state 4 "Canceled" ✓, but `hotel_ari` still shows the room **booked** (0 available). The adapter then releases the room line → 1 available ✓ |
| 6c | Cancel via Kelly adapter | **PASS** | `cancel_booking(id)` on a fresh Presidential booking: order state 4, room line released, `hotel_ari` 0 → 1 available, `is_cancelled` true, second call is a no-op. About 0.5 s (around 8 API calls, incl. verification) |
| 6d | Idempotent booking create | **PASS** | QloApps has no idempotency key, but `source` (free text, 255 characters) is stored and filterable. With `source=kelly-voice:<uuid>`: the client gave up after 50 ms while QloApps carried on, a lookup with `filter[source]=[key]` found the booking after 255 ms (2 polls of about 20 ms), and the retry was skipped. One booking, and the key survives a cancel. `filter[source]=[kelly-voice:]%` still groups bookings by channel |
| 7 | Refund rules read/set | **PARTIAL** | `GET/POST hotel_refund_rules` ✓, linking to the hotel with `PUT hotels/2` (association + `active_refund=1`) ✓. No refund-request endpoint (`order_returns` not in the API root); no hour-based rules |
| 7b | Refund record (adapter `record_refund`) | **PASS** | Paid Deluxe probe, cancelled, then `record_refund(11210, gateway_ref=…)`: state 5 "Refunded", guest email "[Grandview Test] Refunded", payment `-11210.00` with the gateway ID, private note on the order; second call is a no-op. About 0.7 s. Not covered: `total_paid_real` stays 11210 and nothing appears in Order Refund Requests (`order_return` isn't in the API) |
| 7c | Credit slip (GST credit note) via API | **FAIL** | `POST order_slip` → 201 with amount 11210, but the slip PDF shows the room and every total as **₹0.00** (defect 16) |
| 8a | Invoice shows CGST + SGST split | **PASS** | Booking F (Executive Suite, ₹76,000 net), tax details: `CGST 9% 9.000 % ₹ 6,840.00` / `SGST 9% 9.000 % ₹ 6,840.00`. Invoice PDF is not available from the API (rendered in the container) |
| 8b | Invoice shows hotel GSTIN | **PARTIAL** | No GSTIN field on hotel or shop; none on the invoice by default. After `PS_SHOP_DETAILS="GSTIN: 29AAACG1234A1Z5"` (fake) via `PUT /configurations`, the footer shows it. Free text, shop-wide, not per hotel |
| 8c | Per-room tax override in `POST /bookings` | **FAIL** | `rooms[].id_tax_rules_group` → HTTP 500 `Undefined array key 3 (…WebserviceSpecificManagementBookings.php, line 1105)`, order saved anyway (defect 4) |
| 8d | Invoice PDF emailed to guest (adapter `mark_paid`) | **PASS** | Unpaid Deluxe probe → `mark_paid()`: state 2, invoice #IN000004, email "Complete payment received" to the guest with `#IN000004.pdf` attached (CGST 9% / SGST 9% / GSTIN in the PDF). `resend_invoice()` sends it again with the same invoice number and no extra payment. About 0.7 s |
| 9 | JSON output | **PASS** | `?output_format=JSON` and the `Io-Format: JSON` header both give `application/json` for every resource tested. JSON **input** only works on `bookings`; everything else, `hotel_ari` included, needs XML |
| 10 | Response time | **PASS** | 142 calls in the checks run: median 50 ms, max 898 ms (the max is the lab's own price-rule setup in 2c; Kelly's calls stay under 0.45 s). Table below; the adapter's own calls are timed per operation in 6c, 7b and 8d |

### Response times (checks run, same VM, no TLS/WAN)

| Call | n | median ms | p95 ms | max ms |
|---|---|---|---|---|
| GET room_types (filter by name) | 9 | 53 | 60 | 60 |
| POST hotel_ari (availability) | 16 | 80 | 126 | 142 |
| GET bookings/{id} | 16 | 68 | 85 | 101 |
| GET bookings (filtered list) | 9 | 85 | 207 | 207 |
| GET orders/{id} | 15 | 50 | 64 | 65 |
| GET order_invoices | 2 | 54 | 55 | 55 |
| GET hotel_refund_rules | 2 | 52 | 56 | 56 |
| POST bookings (create) | 6 | 237 | 255 | 255 |
| PUT bookings/{id} (date change) | 2 | 170 | 226 | 226 |
| Adapter `cancel_booking` / `record_refund` / `mark_paid` (whole operation) | 1 each | 483 / 657 / 688 | | |

Run of 9 Dec 2026, straight after a from-scratch rebuild. The adapter operations each make several
calls including verification; they are slower on the first run after install (cold caches).

Seeding outliers: `POST hotel_rooms` took a median of **895 ms** (max 1.1 s) per room, and `POST customers`
took about 290 ms. These are one-off admin writes and don't affect Kelly's live calls.
Full per-call log: `lab/results/checks.json` → `calls`.

## What worked through the API

- **Hotel:** `POST /hotels` with name, address, Karnataka/India, check-in 14:00 and check-out 12:00.
  The hotel is saved correctly, but the call returns HTTP 500 (see defects).
- **GST tax group:** the India localization pack ships "18% GST Rate Slab (18%)" as a single 18% tax,
  which can't show a split on invoices. Seed creates `CGST 9%` and `SGST 9%` (`POST /taxes`), a group
  "GST 18% (CGST 9% + SGST 9%)" (`POST /tax_rule_groups`) and two India rules with behavior 1 = combine
  (`POST /tax_rules`), then sets `PS_INVOICE_TAXES_BREAKDOWN=1` (`/configurations`). Tax-inclusive prices are
  unchanged (×1.18).
- **Room types:** `POST /room_types` with price, the CGST+SGST group, and advance payment off (empty
  `advance_payments` association → `active: 0`). Max guests is set with `PUT /hotel_room_types/{id}`
  (`max_guests`, `max_adults`, `max_children`). If a room type already exists with another tax group,
  seed moves it with a full `PUT /room_types/{id}` (see defect 14 for why it must be a full hand-built body).
  **A tax-group change only applies to new bookings.** Existing orders keep the tax they were booked with.
  Before the rebuild, booking F still invoiced `GST 18% 18.000 %` after its room type had been moved.
- **Rooms:** `POST /hotel_rooms` for 301–303, 701–703, 1001–1003, 1201–1202, 1214–1215 and 1401.
- **Customers:** `POST /customers` for guest1@example.com and guest2@example.com.
- **Bookings:** `POST /bookings` (JSON) for A–D, E, F and G (G is all 3 Deluxe rooms, 24–25 Dec).
  B is 2 adults + 1 child (age 8).
  - E: cancelled with `PUT /bookings/5` `booking_status=3`, then `PUT /room_bookings/{id}` `id_status=5`
    to release the room.
  - F: marked paid with `PUT /bookings/6` (`payment_status=1`, `total_paid=89680`). The order became
    "Complete payment received" and invoice #IN000001 was generated.
- **Shop contact details** used on the invoice footer: `PUT /configurations/{id}`
  (`PS_SHOP_ADDR1`, `PS_SHOP_CITY`, …).
- **Re-running:** `seed.py` and `checks.py` are idempotent. Seed looks objects up by name, room number,
  email, or a `seed:<X>` remark on the booking. Checks cancel and release their own probe bookings.

## What was not done through the API (and how)

| Step | Why not API | What we did |
|---|---|---|
| Install | No API before install | CLI installer `install/index_cli.php` (`--country=in --timezone=Asia/Kolkata --name="Grandview Test"`), about 25 s; `install/` deleted afterwards |
| Enable webservice + first API key | Chicken-and-egg: the API needs a key | `lab/php/post_install.php`, run in the container through QloApps' own classes (`Configuration::updateValue('PS_WEBSERVICE',1)`, `WebserviceKey` + `setPermissionForAccount` for all 83 resources). The same script sets INR as default currency, the timezone and the `.htaccess` |
| Read the invoice PDF | No PDF endpoint | `lab/php/invoice_pdf.php` renders it read-only in the container (`PDF::TEMPLATE_INVOICE`); `checks.py` extracts the text with pypdf. For guests, QloApps emails the PDF itself (8d) |
| Read the credit slip PDF | No PDF endpoint | `lab/php/slip_pdf.php`, same approach (`PDF::TEMPLATE_ORDER_SLIP`), for check 7c |
| Catch guest emails | Lab must never mail real people | `post_install.php` points QloApps at SMTP `docker-bridge-gateway:1025`, where `lab/mailcatcher.py` (aiosmtpd) saves every message to `lab/mail/*.eml` (git-ignored). `up.sh` starts it |

Nothing else needed direct DB or admin UI access.

## API defects and quirks found (exact errors)

1. **`POST /hotels` returns HTTP 500 but saves the hotel:**
   `{"errors":[{"code":3,"message":"[PHP Warning #2] Undefined property: HotelBranchInformation::$is_google_hotel_enabled (/home/qloapps/www/QloApps/classes/ObjectModel.php, line 920)"},…$id_google_hotel…$google_status…$failure_reason`
   The cause is the bundled Google Hotel connector module. Seed treats this as success if the hotel exists afterwards.
2. **Cancel does not release inventory.** After `booking_status=3`, the order is "Canceled" but
   `htl_booking_detail.id_status` stays 1 (allotted), and `hotel_ari` keeps the room booked. A second call,
   `PUT /room_bookings/{id}` `id_status=5`, is needed; `kelly/qloapps_adapter.py` does both. That second
   call bypasses QloApps' refund workflow, so there is no order slip or refund record.
3. **`booking_status` in `GET /bookings?display=full` is wrong for cancelled bookings.** It returns `"5"`.
   `getApiBookingStatus()` is called with an *order-state* id but switches on *API status codes*, so order
   state 4 (Canceled) falls into the API "refunded" branch and comes back as `PS_OS_REFUND` (5).
   `GET /bookings/{id}` has no status field at all. Use `GET /orders/{id}` → `current_state`.
4. **The per-room tax override in `POST /bookings` is broken.** With `rooms[].id_tax_rules_group` the
   response is HTTP 500:
   `[PHP Warning #2] Undefined array key 3 (…/WebserviceSpecificManagementBookings.php, line 1105)`
   (the key is the requested group id). The order is still saved, but in an earlier run its invoice showed
   **0%** tax and an empty tax table. Set tax on the room type instead.
5. **The paid booking's payment method is ignored.** `payment_detail.payment_method` and `transaction_id`
   sent on PUT are stored as `"Order from API"` and an empty value. `addOrderPayment()` checks
   `payment_detail` but reads `payment_details`.
6. **`room_types` POST/PUT must be XML.** `Product::setWsRoomTypeInfo()` re-parses the raw body as XML
   to link the room type to a hotel. It also writes `htl_room_type.date_add` with `date('Y-m-d h:i:s')`
   (12-hour clock), so a type created at 15:52 shows `03:52`.
7. **Field rules:**
   - `hotel_rooms`: `parameter "id_hotel" not writable. Please remove this attribute of this XML` (code 93).
   - `customers`: `Validation error: "Phone is required field."`.
   - `hotels`: `Validation error: "Maximum checkout offset is required."` unless the offset fields are sent.
8. **Room types with `show_at_front=0` are invisible to the API.** `hotel_ari` returns nothing for them,
   and `POST /bookings` answers `Requested room(s) not available.` So Kelly can't sell rooms that are
   hidden from the website.
9. **`filter[customer]` is odd.** It takes a raw value without the usual `[...]` and does a LIKE on first
   name **or** email only. `filter[customer]=Guest One` (the last name) finds nothing, and
   `filter[customer]=Test` matches every guest. Look up by email or `id_customer`.
10. **Misleading booking fields:**
    - `unit_price_without_tax` in booking responses is the total for the stay (19000 for 2 × 9500), not
      the nightly rate.
    - `booking_date` has no timezone offset.
11. **An empty collection comes back as `[]`**, not `{"resource": []}`.
12. **`hotel_ari` only accepts XML.** A JSON body gives
    `HTTP 400 … simplexml_load_string(): Entity: line 1: parser error : Start tag expected`.
13. **The installer leaves demo data** (hotel 1 "The Hotel Prime", its room types and rooms). It was left in
    place. Kelly must always filter by `id_property` / `id_hotel` = 2.
14. **Updating a room type is risky:**
    - **Re-sending the XML from `GET /room_types/{id}` corrupts it.** `setWsRoomTypeInfo()` deletes the
      hotel link and re-inserts it by `(int)`-casting the `id_hotel`/`adults`/`children` nodes. Those nodes
      carry `xlink` attributes, so the casts give 1. Deluxe moved to **hotel 1** with 1 adult / 1 child.
      The advance-payment setter also forces `active=1` for any listed entry, which **turned advance
      payment on**. Its `position_in_category` is empty and is rejected with
      `You cannot set a negative position, the minimum for a position is 0.` (code 134).
    - **A PUT rejected with HTTP 400** (`Property Product->link_rewrite is empty`) **still changed** the hotel
      link and occupancy: the setters run before validation.
    - **Every successful PUT** resets `date_add` to now and recreates the `hotel_room_types` row (new id,
      `max_children` 0, `id_selling_object` empty), so occupancy has to be re-applied.

    What works: a full hand-built body (plain values, lang fields, empty `advance_payments`), then
    `PUT /hotel_room_types/{id}`.
15. **Apache doesn't come back after an unclean container stop.** The image's entrypoint sees a stale
    `apache2.pid` and believes Apache is running. `up.sh` now detects this and restarts it. (Lab issue, not API.)
16. **Credit slips made through the API render as ₹0.** `POST /order_slip` saves the amount, but its
    `order_slip_details` writer (`OrderSlip.php`) only stores `id_order_detail`, quantity and amounts.
    The slip PDF builds its room lines from `id_htl_booking`, which the API can't set, so the PDF shows
    `Total (Tax Incl.) ₹ 0.00` and PHP warns `Undefined array key "date_from"`. It also doesn't update
    `product_quantity_refunded`.
17. **A booking created as paid sends no email.** `POST /bookings` with `payment_status=1` goes straight
    to "Complete payment received" with an invoice, but QloApps emails nobody. Moving the order to that
    state with `POST /order_histories?sendemail=1` does send the mail with the invoice PDF. A refund
    payment (`POST /order_payments`) requires `payment_type` (1 online, 2 pay at hotel, 3 remote), which
    the schema doesn't flag. It is not linked to the invoice and leaves `total_paid_real` unchanged.
18. **`customer_threads` always answers HTTP 500**, on POST and GET alike:
    `Undefined property: CustomerThread::$id_product (WebserviceOutputBuilder.php, line 547)`. The thread is
    saved and the body still holds it, so the adapter reads the ID from the 500 response. `status` is an
    integer here, not PrestaShop's `open`/`closed`.
19. **In the lab, `order_histories` to a paid state answers 500** with `getimagesize(http://localhost:8080/
    img/logo_invoice.jpg): Connection refused`. The shop domain isn't reachable from inside the container
    while the invoice PDF is rendered. The state, invoice and email are all fine. This is a lab artifact,
    but it's another case of "verify, then decide".
20. **Phone numbers:**
    - **No phone filter on bookings.** `bookings?filter[phone]` → HTTP 400 `This filter does not exist`.
    - **Stored as typed.** "+91 98450-12345" is saved with its spaces and dash, so an exact match on caller
      ID fails. A LIKE pattern on the digits (`%[9%8%4%…]`) works, because the webservice passes `%` through.
    - **The customer's phone is overwritten** by each booking's `customer_detail.phone`, and so is the
      `customer_detail.phone` shown on the guest's **older** bookings.
    - **Earlier numbers are partly kept.** From the second booking on, the order is linked to an address,
      and a later number change soft-deletes that address (`deleted=1`), so the old number still matches.
      A guest's **first** booking has no address linked (`id_address_invoice=0`), so the address is
      updated in place and that first number is gone.
    - **The room line's `phone` is the hotel's**, not the guest's.
21. **A price rule (`feature_prices`) created without customer groups never applies.** `POST` answers 201,
    but `hotel_ari` and bookings ignore it until `associations.groups` lists the groups (1 visitor,
    2 guest, 3 customer). `impact_way`: 1 decrease, 2 increase, 3 fixed price; `impact_type`: 1 percent,
    2 amount. Seasonal rates are normally set in the back office, so this matters only if something creates
    them through the API.
22. **No idempotency key on `POST /bookings`**, and `remark` can't be filtered. Use `source` as the key
    (check 6d). QloApps doesn't enforce uniqueness, so the client must look up by key before retrying.

## Kelly adapter (`kelly/qloapps_adapter.py`)

A standalone module (only needs `requests`) that Kelly can use as-is:

```python
from qloapps_adapter import QloAppsAdapter, CannotCancel, CannotRefund

pms = QloAppsAdapter("https://pms.example", api_key)
result = pms.cancel_booking(booking_id)   # CancelResult
pms.is_cancelled(booking_id)              # order cancelled AND no room still held
pms.get_order_state(booking_id)           # real status (don't use the bookings-list booking_status)
pms.mark_paid(booking_id)                 # paid -> QloApps emails the guest the invoice PDF
pms.resend_invoice(booking_id)            # email the invoice again (paid bookings only)
pms.record_refund(booking_id, 11210.0,    # after Kelly refunded through the gateway
                  gateway_ref="rfnd_…", reason="cancelled within 25 h of booking")
```

What `cancel_booking` does:

1. Reads the order state and the room lines. It refuses with `CannotCancel` if a room is checked in,
   checked out or a no-show, and raises `BookingNotFound` for an unknown id.
2. Cancels the order with `PUT /bookings/{id}` (`booking_status=3`). The body is rebuilt from
   `GET /bookings/{id}` without prices, because GET reports the stay total as the unit price and sending
   it back would reprice the room. Child ages are taken from the room lines. If this call errors, the
   adapter re-reads the order before deciding, because some QloApps writes return 500 even when they succeed.
3. Releases each room line still holding inventory with `PUT /room_bookings/{id}` (`id_status=5`).
4. Re-reads and verifies both. If anything is still open it raises `PmsError`. Calling it again finishes
   a half-done cancel, so it is idempotent.

`mark_paid` / `resend_invoice` set "Complete payment received" through `POST /order_histories?sendemail=1`
and verify that the state and a new history row exist. Email delivery itself can't be confirmed through
the API; the lab confirms it with the mail catcher. Create bookings unpaid and call `mark_paid()` when the
money is in, because a booking created as paid gets no email (defect 17).

`record_refund(id, amount, gateway_ref=, reason=)` refuses with `CannotRefund` unless the booking is
cancelled and the amount is within what was paid minus earlier refunds. It then sets "Refunded" (guest
email; `notify_guest=False` to skip), adds a negative payment with the gateway ID, and a private note. It
verifies the result and is idempotent on `gateway_ref`. It doesn't decide the amount: the 25-hour rule
stays in Kelly.

The lab uses the adapter too: seed cancels booking E with it, and `checks.py` uses it for 6b, 6c, 7b, 8d
and probe clean-up.

Tests: `python3 -m pytest kelly` runs 10 integration tests against the lab:
- releases inventory;
- idempotent;
- finishes a cancel left half done by the plain API call;
- multi-room booking with a child (occupancy kept);
- refuses when a guest is checked in;
- unknown id;
- `mark_paid` emails the invoice PDF to the guest (checked in the mail catcher), refuses a second time,
  and `resend_invoice` sends it again;
- `resend_invoice` refuses an unpaid booking;
- `record_refund` refuses a booking that isn't cancelled;
- `record_refund` records the refund, refuses an amount above what was paid, is idempotent, and refuses
  a second refund once nothing is left.

## How to reproduce

```bash
RESET=1 lab/all.sh
```

`all.sh` runs three steps, which can also be run separately:

- `lab/up.sh` starts the container (port 8080), installs QloApps and writes `QLO_URL` / `QLO_KEY` to
  `lab/.env`. That file is git-ignored and the key is never printed.
- `python3 lab/seed.py` creates the hotel, room types, rooms, customers and bookings. Output goes to
  `lab/results/seed.json`.
- `python3 lab/checks.py` runs the checks. Output goes to `lab/results/checks.{json,md}`, invoice and
  credit slip PDFs. Guest emails land in `lab/mail/` (`lab/mailcatcher.py`, started by `up.sh`).
- `python3 -m pytest kelly` runs the adapter's integration tests against the lab.

A full rebuild from nothing takes about 1 minute. It needs Docker, Python 3 with `requests` and `pypdf`
and `aiosmtpd` (`lab/requirements.txt`), and starts `dockerd` itself if it isn't running.

## Recommendations if we go ahead

- Build the rest of the Kelly adapter on `kelly/qloapps_adapter.py`, which already has cancel and status.
  It already has cancel, status, invoice email and refund records. Still to add: availability (XML for
  `hotel_ari`), booking creation (always unpaid, then `mark_paid`) and date change. Keep the same rule of
  treating a 500 as "verify, then decide".
- Put the 25-hour cancellation and refund policy in Kelly, computed from `booking_date` (Asia/Kolkata).
  The flow is `cancel_booking` → gateway refund → `record_refund`. Use QloApps refund rules only for display.
- Ask the accountant whether a refund of an invoiced booking needs a GST credit note. If it does, the
  API can't make one (defect 16): the front desk issues it in the back office, or we add a small module.
- Configure real SMTP in QloApps (back office → Email) and the shop logo, so the invoice and refund
  emails go out on production.
- GST: keep the CGST 9% + SGST 9% group from `seed.py` on all room types, and put the real GSTIN in
  `PS_SHOP_DETAILS`. Check with the accountant whether an IGST rule is needed for some guests; the group
  applies to every booking.
- Don't let Kelly (or anything else) edit room types through the API; see defect 14.
- Re-test on a production-like host (TLS, remote DB) before committing to latency budgets. Also measure
  the phone lookup with a realistic number of addresses: its leading-wildcard LIKE can't use an index.

### Answers for the P-series handoffs (scope change of 3 Dec 2026)

- **P2/P3 call-start fetch:**
  - Room types and 14-day availability with per-night rates: one `hotel_ari` call with
    `date_wise_breakdown=1` (2c), about 0.3 s in the lab.
  - The caller's bookings by phone: 2 calls (4b), about 0.1 s. Map `pms_hotel_id` to `id_hotel`, and
    `pms_room_type_id` to `id_room_type` (QloApps product ID).
- **P3 caveat:** the guest's latest number is reliable, but a number from their first booking may be
  lost. When phone lookup finds nothing, Kelly should ask for the booking reference or the email. If
  several customers share a number, return all and confirm by name.
- **P4 writes:**
  - Use a unique key per write in `source`, e.g. `kelly-voice:<uuid>`.
  - On a timeout or a 500, look up by key, polling for up to the write limit, before retrying once.
  - After a retry, look up again; if there are two, cancel the extra one.
  - Re-check the price with `hotel_ari` just before booking; the booking is charged what it quoted (2c).
  - Create bookings unpaid; then `mark_paid` when paid.
- **P5:** cancel and refund records are in the adapter (6c, 7b). Date change works (6a) but isn't in the
  adapter yet; send no prices, or QloApps reprices the booking.

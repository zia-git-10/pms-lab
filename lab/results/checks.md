| # | Check | Result |
|---|---|---|
| 1 | Room types and prices by exact name | **PASS** |
| 2a | Availability for 10-12 Dec 2026 (all room types) | **PASS** |
| 2b | Deluxe shows sold out on 24 Dec 2026 | **PASS** |
| 2c | 14-day availability and per-night rates in one call (date_wise_breakdown, seasonal rate) | **PASS** |
| 3 | Prices include 18% GST correctly | **PASS** |
| 4 | Booking lookup by ID and by customer | **PASS** |
| 4b | Find the caller's bookings by phone number (caller-ID formats, number changes) | **PARTIAL** |
| 5 | Booking creation time is readable (25-hour cancellation rule) | **PASS** |
| 6a | API can change booking dates (probe booking) | **PASS** |
| 6b | API can cancel a booking | **PARTIAL** |
| 6c | Kelly adapter cancels in one call (order + room release, verified, idempotent) | **PASS** |
| 6d | Idempotent booking create: unique key in `source`, survives a client timeout | **PASS** |
| 7 | Refund rules: read / set via API | **PARTIAL** |
| 7b | Refund recorded in QloApps after a gateway refund (Kelly adapter record_refund) | **PASS** |
| 7c | Credit slip (GST credit note) created through the API | **FAIL** |
| 8a | Invoice shows CGST + SGST split (seeded booking F, Grandview room type tax group) | **PASS** |
| 8b | Invoice shows the hotel GSTIN | **PARTIAL** |
| 8c | Per-room tax override in POST /bookings (id_tax_rules_group) | **FAIL** |
| 8d | Invoice PDF emailed to the guest (Kelly adapter mark_paid / resend_invoice) | **PASS** |
| 9 | JSON output and input | **PASS** |
| 10 | Response time per call | **PASS** |

## Evidence

### 1. Room types and prices by exact name — PASS

```json
{
  "rows": [
    {
      "name": "Deluxe Room",
      "matches": 1,
      "price": 9500.0,
      "expected": 9500,
      "tax_group": 5,
      "max_guests": 2,
      "ms": 54.1,
      "ok": true
    },
    {
      "name": "Premier Room",
      "matches": 1,
      "price": 12500.0,
      "expected": 12500,
      "tax_group": 5,
      "max_guests": 3,
      "ms": 46.4,
      "ok": true
    },
    {
      "name": "Club Room",
      "matches": 1,
      "price": 16500.0,
      "expected": 16500,
      "tax_group": 5,
      "max_guests": 3,
      "ms": 45.7,
      "ok": true
    },
    {
      "name": "Junior Suite",
      "matches": 1,
      "price": 24000.0,
      "expected": 24000,
      "tax_group": 5,
      "max_guests": 3,
      "ms": 45.1,
      "ok": true
    },
    {
      "name": "Executive Suite",
      "matches": 1,
      "price": 38000.0,
      "expected": 38000,
      "tax_group": 5,
      "max_guests": 4,
      "ms": 45.0,
      "ok": true
    },
    {
      "name": "Presidential Suite",
      "matches": 1,
      "price": 125000.0,
      "expected": 125000,
      "tax_group": 5,
      "max_guests": 4,
      "ms": 47.7,
      "ok": true
    }
  ],
  "partial_name_'Deluxe'_matches": 0,
  "like_filter_%[Suite]%": [
    "Executive Suite",
    "Junior Suite",
    "Presidential Suite"
  ]
}
```

### 2a. Availability for 10-12 Dec 2026 (all room types) — PASS

```json
{
  "ms": 107.4,
  "totals": {
    "total_rooms": 14,
    "total_available_rooms": 13,
    "total_unavailable_rooms": 0,
    "total_partial_available_rooms": 0,
    "total_booked_rooms": 1
  },
  "by_room_type": {
    "Deluxe Room": {
      "available": 2,
      "booked": 1,
      "partial": 0,
      "unavailable": 0,
      "base_price": 9500,
      "base_price_with_tax": 11210,
      "total_price": 19000,
      "total_price_with_tax": 22420
    },
    "Premier Room": {
      "available": 3,
      "booked": 0,
      "partial": 0,
      "unavailable": 0,
      "base_price": 12500,
      "base_price_with_tax": 14750,
      "total_price": 25000,
      "total_price_with_tax": 29500
    },
    "Club Room": {
      "available": 3,
      "booked": 0,
      "partial": 0,
      "unavailable": 0,
      "base_price": 16500,
      "base_price_with_tax": 19470,
      "total_price": 33000,
      "total_price_with_tax": 38940
    },
    "Junior Suite": {
      "available": 2,
      "booked": 0,
      "partial": 0,
      "unavailable": 0,
      "base_price": 24000,
      "base_price_with_tax": 28320,
      "total_price": 48000,
      "total_price_with_tax": 56640
    },
    "Executive Suite": {
      "available": 2,
      "booked": 0,
      "partial": 0,
      "unavailable": 0,
      "base_price": 38000,
      "base_price_with_tax": 44840,
      "total_price": 76000,
      "total_price_with_tax": 89680
    },
    "Presidential Suite": {
      "available": 1,
      "booked": 0,
      "partial": 0,
      "unavailable": 0,
      "base_price": 125000,
      "base_price_with_tax": 147500,
      "total_price": 250000,
      "total_price_with_tax": 295000
    }
  }
}
```

### 2b. Deluxe shows sold out on 24 Dec 2026 — PASS

```json
{
  "ms": 61.8,
  "totals": {
    "total_rooms": 3,
    "total_available_rooms": 0,
    "total_unavailable_rooms": 0,
    "total_partial_available_rooms": 0,
    "total_booked_rooms": 3
  },
  "deluxe": {
    "available": 0,
    "booked": 3,
    "partial": 0,
    "unavailable": 0,
    "base_price": 9500,
    "base_price_with_tax": 11210,
    "total_price": 9500,
    "total_price_with_tax": 11210
  }
}
```

### 2c. 14-day availability and per-night rates in one call (date_wise_breakdown, seasonal rate) — PASS

```json
{
  "call": {
    "ms": 323.7,
    "bytes": 25400,
    "nights": 14,
    "room_types_per_night": 6
  },
  "deluxe_per_night_with_tax": {
    "2027-03-01": 11210,
    "2027-03-02": 11210,
    "2027-03-03": 11210,
    "2027-03-04": 11210,
    "2027-03-05": 11210,
    "2027-03-06": 17700,
    "2027-03-07": 11210,
    "2027-03-08": 11210,
    "2027-03-09": 11210,
    "2027-03-10": 11210,
    "2027-03-11": 11210,
    "2027-03-12": 11210,
    "2027-03-13": 11210,
    "2027-03-14": 11210
  },
  "deluxe_free_rooms_per_night": {
    "2027-03-01": 3,
    "2027-03-02": 3,
    "2027-03-03": 3,
    "2027-03-04": 3,
    "2027-03-05": 3,
    "2027-03-06": 3,
    "2027-03-07": 3,
    "2027-03-08": 3,
    "2027-03-09": 3,
    "2027-03-10": 3,
    "2027-03-11": 3,
    "2027-03-12": 3,
    "2027-03-13": 3,
    "2027-03-14": 3
  },
  "deluxe_whole_range_total_with_tax": 163430,
  "expected_total_with_tax": 163430,
  "note": "without date_wise_breakdown, hotel_ari returns one total and counts a room as available only if it is free on every night of the range"
}
```

### 3. Prices include 18% GST correctly — PASS

```json
{
  "ari": [
    {
      "name": "Deluxe Room",
      "base": 9500,
      "with_tax": 11210,
      "expected": 11210.0,
      "ok": true
    },
    {
      "name": "Premier Room",
      "base": 12500,
      "with_tax": 14750,
      "expected": 14750.0,
      "ok": true
    },
    {
      "name": "Club Room",
      "base": 16500,
      "with_tax": 19470,
      "expected": 19470.0,
      "ok": true
    },
    {
      "name": "Junior Suite",
      "base": 24000,
      "with_tax": 28320,
      "expected": 28320.0,
      "ok": true
    },
    {
      "name": "Executive Suite",
      "base": 38000,
      "with_tax": 44840,
      "expected": 44840.0,
      "ok": true
    },
    {
      "name": "Presidential Suite",
      "base": 125000,
      "with_tax": 147500,
      "expected": 147500.0,
      "ok": true
    }
  ],
  "bookings": [
    {
      "booking": "A",
      "net": 19000.0,
      "tax": 3420.0,
      "tax_pct": 18.0,
      "ok": true
    },
    {
      "booking": "B",
      "net": 37500.0,
      "tax": 6750.0,
      "tax_pct": 18.0,
      "ok": true
    },
    {
      "booking": "C",
      "net": 33000.0,
      "tax": 5940.0,
      "tax_pct": 18.0,
      "ok": true
    },
    {
      "booking": "D",
      "net": 24000.0,
      "tax": 4320.0,
      "tax_pct": 18.0,
      "ok": true
    },
    {
      "booking": "E",
      "net": 9500.0,
      "tax": 1710.0,
      "tax_pct": 18.0,
      "ok": true
    },
    {
      "booking": "F",
      "net": 76000.0,
      "tax": 13680.0,
      "tax_pct": 18.0,
      "ok": true
    },
    {
      "booking": "G",
      "net": 28500.0,
      "tax": 5130.0,
      "tax_pct": 18.0,
      "ok": true
    }
  ],
  "note": "room_types.price is tax-exclusive; tax-inclusive price is only exposed by hotel_ari and booking totals"
}
```

### 4. Booking lookup by ID and by customer — PASS

```json
{
  "by_id": {
    "id": 1,
    "ms": 65.2,
    "customer": "guest1@example.com",
    "room_types": [
      [
        "Deluxe Room",
        "2026-12-10 00:00:00",
        "2026-12-12 00:00:00"
      ]
    ]
  },
  "by_id_customer": {
    "ids": [
      1,
      3,
      5,
      7
    ],
    "ms": 87.2
  },
  "by_email_filter[customer]": {
    "ids": [
      1,
      3,
      5,
      7
    ],
    "ms": 45.2
  },
  "by_lastname_filter[customer]=Guest One": [],
  "by_order_reference": [
    1
  ],
  "customer_by_email": [
    {
      "id": 2,
      "email": "guest1@example.com"
    }
  ],
  "expected_seeded_ids_guest_one": [
    1,
    3,
    5,
    7
  ],
  "owners_of_hits": [
    "guest1@example.com"
  ]
}
```

### 4b. Find the caller's bookings by phone number (caller-ID formats, number changes) — PARTIAL

```json
{
  "stored": {
    "customer_phone": "98450 67890",
    "booking_1_phone_given": "+91 98450-12345",
    "booking_2_phone_given": "98450 67890",
    "bookings_filter_phone": "HTTP 400 (no phone filter on bookings)"
  },
  "room_line_phone_is_hotel_phone": [
    "08000000000"
  ],
  "lookup": {
    "+919845012345": {
      "customers": [],
      "upcoming_bookings": [],
      "ms": 45.8
    },
    "09845012345": {
      "customers": [],
      "upcoming_bookings": [],
      "ms": 43.2
    },
    "+91 98450 67890": {
      "customers": [
        4
      ],
      "upcoming_bookings": [
        8,
        9
      ],
      "ms": 118.4
    },
    "+919999999999": {
      "customers": [],
      "upcoming_bookings": [],
      "ms": 38.7
    }
  },
  "customers_filter_old_number": [],
  "how": "addresses?filter[phone]=%[9%8%4%...] (last 10 digits, any separators, deleted addresses included) -> id_customer -> bookings?filter[id_customer]=[a|b]&filter[checkout_date]=>[today]&filter[is_cancelled]=[0]",
  "finding": "current number: found in every caller-ID format; earlier number: lost. A guest's first booking is not linked to their address, so a later booking with a new number overwrites that address in place (from the second booking on, old addresses are kept as deleted and still match)",
  "first_order_address": 0
}
```

### 5. Booking creation time is readable (25-hour cancellation rule) — PASS

```json
{
  "shop_timezone": "Asia/Kolkata",
  "now_Asia/Kolkata": "2026-12-11 11:17:46",
  "rows": [
    {
      "booking": "A",
      "booking_date": "2026-12-11 11:17:37",
      "order.date_add": "2026-12-11 11:17:37",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "B",
      "booking_date": "2026-12-11 11:17:38",
      "order.date_add": "2026-12-11 11:17:38",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "C",
      "booking_date": "2026-12-11 11:17:38",
      "order.date_add": "2026-12-11 11:17:38",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "D",
      "booking_date": "2026-12-11 11:17:38",
      "order.date_add": "2026-12-11 11:17:38",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "E",
      "booking_date": "2026-12-11 11:17:39",
      "order.date_add": "2026-12-11 11:17:39",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "F",
      "booking_date": "2026-12-11 11:17:39",
      "order.date_add": "2026-12-11 11:17:39",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "G",
      "booking_date": "2026-12-11 11:17:40",
      "order.date_add": "2026-12-11 11:17:40",
      "age_hours": 0.0,
      "within_25h": true
    }
  ],
  "note": "booking_date has no UTC offset; it is local time of PS_TIMEZONE. Kelly must apply the timezone itself."
}
```

### 6a. API can change booking dates (probe booking) — PASS

```json
{
  "created": {
    "id": 10,
    "dates": [
      "2027-01-04",
      "2027-01-05"
    ],
    "net": 125000,
    "ms": 208.7
  },
  "put_ms": 176.6,
  "after_put": {
    "room_types": [
      [
        "Presidential Suite",
        "2027-01-05",
        "2027-01-07"
      ]
    ],
    "net": 250000,
    "tax": 45000
  },
  "ari_old_night": {
    "available": 1,
    "booked": 0
  },
  "ari_new_nights": {
    "available": 0,
    "booked": 1
  },
  "how": "PUT /bookings/{id} with the same room type and new checkin/checkout: the old room line is removed and a new one added"
}
```

### 6b. API can cancel a booking — PARTIAL

```json
{
  "put_booking_status_3_ms": 87.8,
  "order_current_state": 4,
  "order_state_is_Canceled": true,
  "bookings_list_booking_status": "5",
  "bookings_list_room_status": 1,
  "ari_after_order_cancel": {
    "available": 0,
    "booked": 1
  },
  "kelly_adapter_finish": {
    "order_cancelled_now": false,
    "released_room_lines": [
      14
    ],
    "ms": 228.8
  },
  "ari_after_room_line_cancel": {
    "available": 1,
    "booked": 0
  },
  "verdict": "Order is cancelled but the room stays blocked until the room line is also set to status 5 via PUT /room_bookings/{id}. Two calls needed (wrapped by the Kelly adapter, 6c); no refund record is created."
}
```

### 6c. Kelly adapter cancels in one call (order + room release, verified, idempotent) — PASS

```json
{
  "probe": {
    "id": 11,
    "dates": [
      "2027-05-01",
      "2027-05-02"
    ],
    "available_while_booked": 0
  },
  "cancel_booking": {
    "ms": 368.6,
    "order_state": 4,
    "order_cancelled_now": true,
    "released_room_lines": [
      15
    ],
    "room_numbers": [
      "1401"
    ],
    "warnings": []
  },
  "ari_after": {
    "available": 1,
    "booked": 0
  },
  "is_cancelled": true,
  "second_call_already_cancelled": true,
  "how": "kelly/qloapps_adapter.py QloAppsAdapter.cancel_booking(); tests: python3 -m pytest kelly"
}
```

### 6d. Idempotent booking create: unique key in `source`, survives a client timeout — PASS

```json
{
  "client": "POST timed out on the client after 50 ms (simulated); QloApps carried on",
  "found_by_key": {
    "ids": [
      12
    ],
    "after_ms": 255,
    "polls": 2
  },
  "retry": "skipped: booking with this key already exists",
  "bookings_with_key": 1,
  "source_stored": "kelly-voice:764618b96e484c8aac7ab972523beff1",
  "source_after_cancel": "kelly-voice:764618b96e484c8aac7ab972523beff1",
  "channel_prefix_filter": "filter[source]=[kelly-voice:]% works for reporting by channel"
}
```

### 7. Refund rules: read / set via API — PARTIAL

```json
{
  "existing_rules": [],
  "created_rule": {
    "id": "1",
    "ms": 48.4
  },
  "rule_id": 1,
  "hotel_active_refund_before": 0,
  "put_hotel": "HTTP 200 in 121.4ms",
  "hotel_active_refund_after": 1,
  "hotel_refund_rules_after": [
    1
  ],
  "hotel_check_in_out_after": [
    "14:00",
    "12:00"
  ],
  "refund_request_endpoint_in_api": false,
  "note": "Rules are only 'days before check-in' + fixed/percentage deduction. No API endpoint to create a refund request or compute the refund for a booking; no hour-level (25h after booking) rule type."
}
```

### 7b. Refund recorded in QloApps after a gateway refund (Kelly adapter record_refund) — PASS

```json
{
  "probe": {
    "id": 13,
    "dates": [
      "2027-09-01",
      "2027-09-02"
    ],
    "total_paid_real": "11210.000000"
  },
  "record_refund": {
    "ms": 475.2,
    "order_state": 5,
    "note_added": true,
    "warnings": []
  },
  "payments": [
    {
      "amount": "11210.000000",
      "method": "Order from API",
      "transaction_id": ""
    },
    {
      "amount": "-11210.000000",
      "method": "Refund",
      "transaction_id": "rfnd_lab_13"
    }
  ],
  "guest_email": [
    "[Grandview Test] Refunded"
  ],
  "order_after": {
    "current_state": 5,
    "total_paid_real": "11210.000000"
  },
  "second_call_already_recorded": true,
  "not_covered": "QloApps keeps total_paid_real unchanged and the refund is not in Order Refund Requests (order_return is not in the API); no credit slip (see 7c)"
}
```

### 7c. Credit slip (GST credit note) created through the API — FAIL

```json
{
  "order_slip": {
    "id": "1",
    "amount": "11210.000000",
    "status": 201
  },
  "pdf_totals": [
    "Name / Reference Quantity Total Price",
    "Tax Rate Total Tax",
    "Rooms 9.000 % - \u20b9 0.00",
    "9.000 % - \u20b9 0.00",
    " Total - \u20b9 0.00",
    "Total (Tax Incl.) - \u20b9 0.00"
  ],
  "why": "the API's order_slip_detail writer never sets id_htl_booking (OrderSlip.php), and the slip PDF builds its room lines from that booking link, so a slip made through the API renders the room and totals as INR 0 although the stored amount is right"
}
```

### 8a. Invoice shows CGST + SGST split (seeded booking F, Grandview room type tax group) — PASS

```json
{
  "room_type_tax_group": {
    "id": 5,
    "name": "GST 18% (CGST 9% + SGST 9%)"
  },
  "tax_rules": [
    {
      "tax": "CGST 9%",
      "behavior": 1
    },
    {
      "tax": "SGST 9%",
      "behavior": 1
    }
  ],
  "PS_INVOICE_TAXES_BREAKDOWN": "1",
  "order_invoices_api": [
    {
      "id": 1,
      "number": 1,
      "total_paid_tax_excl": "76000.000000",
      "total_paid_tax_incl": "89680.000000",
      "shop_address": "Grandview Test<br />12 Residency Road, Ashok Nagar<br />560025 Bengaluru<br />India<br />08000000000"
    }
  ],
  "pdf_tax_details_section": [
    "Taxable category Tax Name Tax Rate Total Tax",
    "Rooms CGST 9% 9.000 % \u20b9 6,840.00",
    "SGST 9% 9.000 % \u20b9 6,840.00",
    "Payment Method Order from API \u20b9 89,680.00  Total Rooms Cost (tax excl.) \u20b9 76,000.00"
  ],
  "pdf_rate_column": [
    "9%, 9% \u20b9 38,000.00 02 Adults"
  ],
  "cgst_sgst_found": true,
  "amounts_ok": true,
  "pdf_saved": "lab/results/invoice_order_6.pdf",
  "note": "Invoice PDFs are not exposed by the webservice; rendered inside the container with lab/php/invoice_pdf.php"
}
```

### 8b. Invoice shows the hotel GSTIN — PARTIAL

```json
{
  "hotel_has_gstin_field": true,
  "gstin_before_config": false,
  "PS_SHOP_DETAILS_set_via_api": "GSTIN: 29AAACG1234A1Z5",
  "pdf_footer": [
    "Tel: 08000000000 GSTIN: 29AAACG1234A1Z5"
  ],
  "gstin_after_config": true,
  "note": "No structured GSTIN field on hotel or shop; free text in the footer is the only option (shop-wide, not per hotel)"
}
```

### 8c. Per-room tax override in POST /bookings (id_tax_rules_group) — FAIL

```json
{
  "response": "HTTP 500: {\"errors\":[{\"code\":3,\"message\":\"[PHP Warning #2] Undefined array key 3 (\\/home\\/qloapps\\/www\\/QloApps\\/classes\\/webservice\\/WebserviceSpecificManagementBookings.php, line 1105)\"},{\"code\":3,\"message\":\"[PHP Warning #2] Trying to access array offset on null (\\/ho",
  "order_saved_anyway": {
    "id": 15,
    "price_details": {
      "total_paid": 0,
      "total_price_without_tax": 125000,
      "total_tax": 22500
    }
  }
}
```

### 8d. Invoice PDF emailed to the guest (Kelly adapter mark_paid / resend_invoice) — PASS

```json
{
  "probe": {
    "id": 16,
    "dates": [
      "2027-09-01",
      "2027-09-02"
    ],
    "state_before": 1
  },
  "mark_paid": {
    "ms": 510.6,
    "order_state": 2,
    "invoice_number": 4,
    "warnings": [
      "POST order_histories -> HTTP 500: {\"errors\":[{\"code\":3,\"message\":\"[PHP Warning #2] getimagesize(http:\\/\\/localhost:8080\\/img\\/logo_invoice.jpg): Failed to open stream: Connection refused (\\/home\\/qloa"
    ]
  },
  "email": [
    {
      "to": "Test Guest Two <guest2@example.com>",
      "subject": "[Grandview Test] Complete payment received",
      "attachments": [
        [
          "#IN000004.pdf",
          "application/pdf",
          466744
        ]
      ]
    }
  ],
  "pdf_has": {
    "CGST 9%": true,
    "SGST 9%": true,
    "GSTIN": true
  },
  "resend_invoice": {
    "invoice_number": 4,
    "emails": 1
  },
  "note": "a booking created already paid (payment_status=1) gets no email; create it unpaid and call mark_paid(), or call resend_invoice(). The 500 in warnings is a lab artifact: the invoice logo URL (localhost:8080) is not reachable from inside the container"
}
```

### 9. JSON output and input — PASS

```json
{
  "get": [
    {
      "GET": "room_types",
      "content_type": "application/json",
      "parses": true,
      "ms": 48.0
    },
    {
      "GET": "hotels",
      "content_type": "application/json",
      "parses": true,
      "ms": 37.8
    },
    {
      "GET": "hotel_rooms",
      "content_type": "application/json",
      "parses": true,
      "ms": 40.0
    },
    {
      "GET": "bookings",
      "content_type": "application/json",
      "parses": true,
      "ms": 72.6
    },
    {
      "GET": "customers",
      "content_type": "application/json",
      "parses": true,
      "ms": 43.2
    },
    {
      "GET": "orders",
      "content_type": "application/json",
      "parses": true,
      "ms": 41.2
    },
    {
      "GET": "order_invoices",
      "content_type": "application/json",
      "parses": true,
      "ms": 42.1
    },
    {
      "GET": "hotel_refund_rules",
      "content_type": "application/json",
      "parses": true,
      "ms": 38.8
    }
  ],
  "Io-Format_header": "application/json",
  "hotel_ari_json_body": "HTTP 400: {\"errors\":[{\"code\":3,\"message\":\"[PHP Warning #2] simplexml_load_string(): Entity: line 1: parser error : Start tag expected, '<' not found (\\/home\\/qloapps\\/www\\/QloApps\\/modules\\/hotelreservationsyst",
  "json_input": {
    "bookings": "JSON accepted (POST/PUT)",
    "room_types/hotels/customers/hotel_rooms/configurations": "XML only (standard PrestaShop WS input)",
    "hotel_ari": "XML only"
  },
  "empty_collection": "returned as [] instead of {\"resource\": []}"
}
```

### 10. Response time per call — PASS

```json
{
  "table": [
    {
      "call": "DELETE feature_prices/{id}",
      "n": 1,
      "median_ms": 897.6,
      "p95_ms": 897.6,
      "max_ms": 897.6
    },
    {
      "call": "GET (root)",
      "n": 1,
      "median_ms": 40.5,
      "p95_ms": 40.5,
      "max_ms": 40.5
    },
    {
      "call": "GET addresses",
      "n": 4,
      "median_ms": 44.4,
      "p95_ms": 46.2,
      "max_ms": 46.2
    },
    {
      "call": "GET bookings",
      "n": 14,
      "median_ms": 50.8,
      "p95_ms": 146.7,
      "max_ms": 146.7
    },
    {
      "call": "GET bookings/{id}",
      "n": 16,
      "median_ms": 61.8,
      "p95_ms": 81.6,
      "max_ms": 81.6
    },
    {
      "call": "GET configurations",
      "n": 3,
      "median_ms": 42.6,
      "p95_ms": 43.8,
      "max_ms": 43.8
    },
    {
      "call": "GET customers",
      "n": 6,
      "median_ms": 42.5,
      "p95_ms": 47.2,
      "max_ms": 47.2
    },
    {
      "call": "GET customers/{id}",
      "n": 1,
      "median_ms": 42.8,
      "p95_ms": 42.8,
      "max_ms": 42.8
    },
    {
      "call": "GET hotel_refund_rules",
      "n": 2,
      "median_ms": 39.8,
      "p95_ms": 40.8,
      "max_ms": 40.8
    },
    {
      "call": "GET hotel_room_types",
      "n": 6,
      "median_ms": 46.0,
      "p95_ms": 54.1,
      "max_ms": 54.1
    },
    {
      "call": "GET hotel_rooms",
      "n": 1,
      "median_ms": 40.0,
      "p95_ms": 40.0,
      "max_ms": 40.0
    },
    {
      "call": "GET hotels",
      "n": 1,
      "median_ms": 37.8,
      "p95_ms": 37.8,
      "max_ms": 37.8
    },
    {
      "call": "GET hotels/{id}",
      "n": 3,
      "median_ms": 43.8,
      "p95_ms": 50.7,
      "max_ms": 50.7
    },
    {
      "call": "GET languages",
      "n": 2,
      "median_ms": 43.2,
      "p95_ms": 43.6,
      "max_ms": 43.6
    },
    {
      "call": "GET order_details",
      "n": 1,
      "median_ms": 49.1,
      "p95_ms": 49.1,
      "max_ms": 49.1
    },
    {
      "call": "GET order_invoices",
      "n": 2,
      "median_ms": 41.5,
      "p95_ms": 42.1,
      "max_ms": 42.1
    },
    {
      "call": "GET order_payments",
      "n": 1,
      "median_ms": 40.3,
      "p95_ms": 40.3,
      "max_ms": 40.3
    },
    {
      "call": "GET orders",
      "n": 1,
      "median_ms": 41.2,
      "p95_ms": 41.2,
      "max_ms": 41.2
    },
    {
      "call": "GET orders/{id}",
      "n": 19,
      "median_ms": 43.6,
      "p95_ms": 59.8,
      "max_ms": 59.8
    },
    {
      "call": "GET room_bookings",
      "n": 1,
      "median_ms": 62.8,
      "p95_ms": 62.8,
      "max_ms": 62.8
    },
    {
      "call": "GET room_types",
      "n": 9,
      "median_ms": 46.6,
      "p95_ms": 50.2,
      "max_ms": 50.2
    },
    {
      "call": "GET room_types/{id}",
      "n": 1,
      "median_ms": 50.0,
      "p95_ms": 50.0,
      "max_ms": 50.0
    },
    {
      "call": "GET tax_rule_groups",
      "n": 1,
      "median_ms": 52.0,
      "p95_ms": 52.0,
      "max_ms": 52.0
    },
    {
      "call": "GET tax_rule_groups/{id}",
      "n": 1,
      "median_ms": 43.8,
      "p95_ms": 43.8,
      "max_ms": 43.8
    },
    {
      "call": "GET tax_rules",
      "n": 1,
      "median_ms": 40.0,
      "p95_ms": 40.0,
      "max_ms": 40.0
    },
    {
      "call": "GET taxes/{id}",
      "n": 2,
      "median_ms": 41.7,
      "p95_ms": 43.8,
      "max_ms": 43.8
    },
    {
      "call": "POST bookings",
      "n": 8,
      "median_ms": 178.1,
      "p95_ms": 420.5,
      "max_ms": 420.5
    },
    {
      "call": "POST configurations",
      "n": 1,
      "median_ms": 42.3,
      "p95_ms": 42.3,
      "max_ms": 42.3
    },
    {
      "call": "POST feature_prices",
      "n": 1,
      "median_ms": 763.2,
      "p95_ms": 763.2,
      "max_ms": 763.2
    },
    {
      "call": "POST hotel_ari",
      "n": 21,
      "median_ms": 58.9,
      "p95_ms": 115.4,
      "max_ms": 323.2
    },
    {
      "call": "POST hotel_refund_rules",
      "n": 1,
      "median_ms": 48.4,
      "p95_ms": 48.4,
      "max_ms": 48.4
    },
    {
      "call": "POST order_slip",
      "n": 1,
      "median_ms": 53.0,
      "p95_ms": 53.0,
      "max_ms": 53.0
    },
    {
      "call": "PUT bookings/{id}",
      "n": 2,
      "median_ms": 132.2,
      "p95_ms": 176.6,
      "max_ms": 176.6
    },
    {
      "call": "PUT hotels/{id}",
      "n": 1,
      "median_ms": 121.4,
      "p95_ms": 121.4,
      "max_ms": 121.4
    }
  ],
  "overall": {
    "calls": 137,
    "median_ms": 49.8,
    "max_ms": 897.6
  },
  "note": "Single container on the same VM (no network latency); Kelly should budget extra for WAN + TLS."
}
```

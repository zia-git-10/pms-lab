| # | Check | Result |
|---|---|---|
| 1 | Room types and prices by exact name | **PASS** |
| 2a | Availability for 10-12 Dec 2026 (all room types) | **PASS** |
| 2b | Deluxe shows sold out on 24 Dec 2026 | **PASS** |
| 3 | Prices include 18% GST correctly | **PASS** |
| 4 | Booking lookup by ID and by customer | **PASS** |
| 5 | Booking creation time is readable (25-hour cancellation rule) | **PASS** |
| 6a | API can change booking dates (probe booking) | **PASS** |
| 6b | API can cancel a booking | **PARTIAL** |
| 6c | Kelly adapter cancels in one call (order + room release, verified, idempotent) | **PASS** |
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
      "ms": 59.8,
      "ok": true
    },
    {
      "name": "Premier Room",
      "matches": 1,
      "price": 12500.0,
      "expected": 12500,
      "tax_group": 5,
      "max_guests": 3,
      "ms": 66.6,
      "ok": true
    },
    {
      "name": "Club Room",
      "matches": 1,
      "price": 16500.0,
      "expected": 16500,
      "tax_group": 5,
      "max_guests": 3,
      "ms": 82.0,
      "ok": true
    },
    {
      "name": "Junior Suite",
      "matches": 1,
      "price": 24000.0,
      "expected": 24000,
      "tax_group": 5,
      "max_guests": 3,
      "ms": 76.3,
      "ok": true
    },
    {
      "name": "Executive Suite",
      "matches": 1,
      "price": 38000.0,
      "expected": 38000,
      "tax_group": 5,
      "max_guests": 4,
      "ms": 50.7,
      "ok": true
    },
    {
      "name": "Presidential Suite",
      "matches": 1,
      "price": 125000.0,
      "expected": 125000,
      "tax_group": 5,
      "max_guests": 4,
      "ms": 49.7,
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
  "ms": 141.9,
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
  "ms": 73.1,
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
    "ms": 64.4,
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
    "ms": 117.6
  },
  "by_email_filter[customer]": {
    "ids": [
      1,
      3,
      5,
      7
    ],
    "ms": 75.4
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

### 5. Booking creation time is readable (25-hour cancellation rule) — PASS

```json
{
  "shop_timezone": "Asia/Kolkata",
  "now_Asia/Kolkata": "2026-12-09 15:14:32",
  "rows": [
    {
      "booking": "A",
      "booking_date": "2026-12-09 15:14:26",
      "order.date_add": "2026-12-09 15:14:26",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "B",
      "booking_date": "2026-12-09 15:14:27",
      "order.date_add": "2026-12-09 15:14:27",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "C",
      "booking_date": "2026-12-09 15:14:27",
      "order.date_add": "2026-12-09 15:14:27",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "D",
      "booking_date": "2026-12-09 15:14:28",
      "order.date_add": "2026-12-09 15:14:28",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "E",
      "booking_date": "2026-12-09 15:14:28",
      "order.date_add": "2026-12-09 15:14:28",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "F",
      "booking_date": "2026-12-09 15:14:29",
      "order.date_add": "2026-12-09 15:14:29",
      "age_hours": 0.0,
      "within_25h": true
    },
    {
      "booking": "G",
      "booking_date": "2026-12-09 15:14:29",
      "order.date_add": "2026-12-09 15:14:29",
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
    "id": 8,
    "dates": [
      "2027-01-04",
      "2027-01-05"
    ],
    "net": 125000,
    "ms": 213.7
  },
  "put_ms": 226.1,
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
  "put_booking_status_3_ms": 114.5,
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
      12
    ],
    "ms": 425.0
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
    "id": 9,
    "dates": [
      "2027-05-01",
      "2027-05-02"
    ],
    "available_while_booked": 0
  },
  "cancel_booking": {
    "ms": 483.2,
    "order_state": 4,
    "order_cancelled_now": true,
    "released_room_lines": [
      13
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

### 7. Refund rules: read / set via API — PARTIAL

```json
{
  "existing_rules": [],
  "created_rule": {
    "id": "1",
    "ms": 58.9
  },
  "rule_id": 1,
  "hotel_active_refund_before": 0,
  "put_hotel": "HTTP 200 in 179.8ms",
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
    "id": 10,
    "dates": [
      "2027-09-01",
      "2027-09-02"
    ],
    "total_paid_real": "11210.000000"
  },
  "record_refund": {
    "ms": 656.9,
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
      "transaction_id": "rfnd_lab_10"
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
    "id": 12,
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
    "id": 13,
    "dates": [
      "2027-09-01",
      "2027-09-02"
    ],
    "state_before": 1
  },
  "mark_paid": {
    "ms": 688.2,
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
          466750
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
      "ms": 51.4
    },
    {
      "GET": "hotels",
      "content_type": "application/json",
      "parses": true,
      "ms": 49.7
    },
    {
      "GET": "hotel_rooms",
      "content_type": "application/json",
      "parses": true,
      "ms": 48.2
    },
    {
      "GET": "bookings",
      "content_type": "application/json",
      "parses": true,
      "ms": 84.6
    },
    {
      "GET": "customers",
      "content_type": "application/json",
      "parses": true,
      "ms": 53.8
    },
    {
      "GET": "orders",
      "content_type": "application/json",
      "parses": true,
      "ms": 55.4
    },
    {
      "GET": "order_invoices",
      "content_type": "application/json",
      "parses": true,
      "ms": 54.8
    },
    {
      "GET": "hotel_refund_rules",
      "content_type": "application/json",
      "parses": true,
      "ms": 56.0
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
      "call": "GET (root)",
      "n": 1,
      "median_ms": 55.2,
      "p95_ms": 55.2,
      "max_ms": 55.2
    },
    {
      "call": "GET bookings",
      "n": 8,
      "median_ms": 80.0,
      "p95_ms": 195.5,
      "max_ms": 195.5
    },
    {
      "call": "GET bookings/{id}",
      "n": 16,
      "median_ms": 68.2,
      "p95_ms": 100.6,
      "max_ms": 100.6
    },
    {
      "call": "GET configurations",
      "n": 3,
      "median_ms": 49.5,
      "p95_ms": 55.7,
      "max_ms": 55.7
    },
    {
      "call": "GET customers",
      "n": 2,
      "median_ms": 51.0,
      "p95_ms": 53.8,
      "max_ms": 53.8
    },
    {
      "call": "GET hotel_refund_rules",
      "n": 2,
      "median_ms": 52.0,
      "p95_ms": 56.0,
      "max_ms": 56.0
    },
    {
      "call": "GET hotel_room_types",
      "n": 6,
      "median_ms": 63.2,
      "p95_ms": 82.0,
      "max_ms": 82.0
    },
    {
      "call": "GET hotel_rooms",
      "n": 1,
      "median_ms": 48.2,
      "p95_ms": 48.2,
      "max_ms": 48.2
    },
    {
      "call": "GET hotels",
      "n": 1,
      "median_ms": 49.7,
      "p95_ms": 49.7,
      "max_ms": 49.7
    },
    {
      "call": "GET hotels/{id}",
      "n": 3,
      "median_ms": 67.0,
      "p95_ms": 73.1,
      "max_ms": 73.1
    },
    {
      "call": "GET languages",
      "n": 2,
      "median_ms": 56.9,
      "p95_ms": 58.2,
      "max_ms": 58.2
    },
    {
      "call": "GET order_details",
      "n": 1,
      "median_ms": 61.0,
      "p95_ms": 61.0,
      "max_ms": 61.0
    },
    {
      "call": "GET order_invoices",
      "n": 2,
      "median_ms": 53.9,
      "p95_ms": 54.8,
      "max_ms": 54.8
    },
    {
      "call": "GET order_payments",
      "n": 1,
      "median_ms": 52.3,
      "p95_ms": 52.3,
      "max_ms": 52.3
    },
    {
      "call": "GET orders",
      "n": 1,
      "median_ms": 55.4,
      "p95_ms": 55.4,
      "max_ms": 55.4
    },
    {
      "call": "GET orders/{id}",
      "n": 15,
      "median_ms": 50.0,
      "p95_ms": 65.1,
      "max_ms": 65.1
    },
    {
      "call": "GET room_types",
      "n": 9,
      "median_ms": 53.1,
      "p95_ms": 60.2,
      "max_ms": 60.2
    },
    {
      "call": "GET room_types/{id}",
      "n": 1,
      "median_ms": 64.6,
      "p95_ms": 64.6,
      "max_ms": 64.6
    },
    {
      "call": "GET tax_rule_groups",
      "n": 1,
      "median_ms": 50.5,
      "p95_ms": 50.5,
      "max_ms": 50.5
    },
    {
      "call": "GET tax_rule_groups/{id}",
      "n": 1,
      "median_ms": 62.8,
      "p95_ms": 62.8,
      "max_ms": 62.8
    },
    {
      "call": "GET tax_rules",
      "n": 1,
      "median_ms": 54.5,
      "p95_ms": 54.5,
      "max_ms": 54.5
    },
    {
      "call": "GET taxes/{id}",
      "n": 2,
      "median_ms": 52.1,
      "p95_ms": 55.4,
      "max_ms": 55.4
    },
    {
      "call": "POST bookings",
      "n": 6,
      "median_ms": 236.8,
      "p95_ms": 254.7,
      "max_ms": 254.7
    },
    {
      "call": "POST configurations",
      "n": 1,
      "median_ms": 50.7,
      "p95_ms": 50.7,
      "max_ms": 50.7
    },
    {
      "call": "POST hotel_ari",
      "n": 16,
      "median_ms": 79.7,
      "p95_ms": 141.9,
      "max_ms": 141.9
    },
    {
      "call": "POST hotel_refund_rules",
      "n": 1,
      "median_ms": 58.9,
      "p95_ms": 58.9,
      "max_ms": 58.9
    },
    {
      "call": "POST order_slip",
      "n": 1,
      "median_ms": 65.2,
      "p95_ms": 65.2,
      "max_ms": 65.2
    },
    {
      "call": "PUT bookings/{id}",
      "n": 2,
      "median_ms": 170.3,
      "p95_ms": 226.1,
      "max_ms": 226.1
    },
    {
      "call": "PUT hotels/{id}",
      "n": 1,
      "median_ms": 179.8,
      "p95_ms": 179.8,
      "max_ms": 179.8
    }
  ],
  "overall": {
    "calls": 108,
    "median_ms": 60.0,
    "max_ms": 254.7
  },
  "note": "Single container on the same VM (no network latency); Kelly should budget extra for WAN + TLS."
}
```

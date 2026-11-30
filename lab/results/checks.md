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
| 7 | Refund rules: read / set via API | **PARTIAL** |
| 8a | Invoice of seeded booking F (India-pack tax group): hotel GSTIN and split GST | **FAIL** |
| 8b | Invoice workaround: GSTIN text + CGST/SGST tax group (configured via API) | **PASS** |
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
      "tax_group": 3,
      "max_guests": 2,
      "ms": 42.1,
      "ok": true
    },
    {
      "name": "Premier Room",
      "matches": 1,
      "price": 12500.0,
      "expected": 12500,
      "tax_group": 3,
      "max_guests": 3,
      "ms": 36.3,
      "ok": true
    },
    {
      "name": "Club Room",
      "matches": 1,
      "price": 16500.0,
      "expected": 16500,
      "tax_group": 3,
      "max_guests": 3,
      "ms": 38.0,
      "ok": true
    },
    {
      "name": "Junior Suite",
      "matches": 1,
      "price": 24000.0,
      "expected": 24000,
      "tax_group": 3,
      "max_guests": 3,
      "ms": 44.6,
      "ok": true
    },
    {
      "name": "Executive Suite",
      "matches": 1,
      "price": 38000.0,
      "expected": 38000,
      "tax_group": 3,
      "max_guests": 4,
      "ms": 44.2,
      "ok": true
    },
    {
      "name": "Presidential Suite",
      "matches": 1,
      "price": 125000.0,
      "expected": 125000,
      "tax_group": 3,
      "max_guests": 4,
      "ms": 50.8,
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
  "ms": 98.0,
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
  "ms": 61.9,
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
    "ms": 56.5,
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
      7,
      9,
      10,
      12,
      13
    ],
    "ms": 145.4
  },
  "by_email_filter[customer]": {
    "ids": [
      1,
      3,
      5,
      7,
      9,
      10,
      12,
      13
    ],
    "ms": 47.0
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
  "now_Asia/Kolkata": "2026-11-30 16:02:40",
  "rows": [
    {
      "booking": "A",
      "booking_date": "2026-11-30 16:01:45",
      "order.date_add": "2026-11-30 16:01:45",
      "age_hours": 0.02,
      "within_25h": true
    },
    {
      "booking": "B",
      "booking_date": "2026-11-30 16:01:45",
      "order.date_add": "2026-11-30 16:01:45",
      "age_hours": 0.02,
      "within_25h": true
    },
    {
      "booking": "C",
      "booking_date": "2026-11-30 16:01:46",
      "order.date_add": "2026-11-30 16:01:46",
      "age_hours": 0.02,
      "within_25h": true
    },
    {
      "booking": "D",
      "booking_date": "2026-11-30 16:01:46",
      "order.date_add": "2026-11-30 16:01:46",
      "age_hours": 0.02,
      "within_25h": true
    },
    {
      "booking": "E",
      "booking_date": "2026-11-30 16:01:46",
      "order.date_add": "2026-11-30 16:01:46",
      "age_hours": 0.02,
      "within_25h": true
    },
    {
      "booking": "F",
      "booking_date": "2026-11-30 16:01:47",
      "order.date_add": "2026-11-30 16:01:47",
      "age_hours": 0.01,
      "within_25h": true
    },
    {
      "booking": "G",
      "booking_date": "2026-11-30 16:01:47",
      "order.date_add": "2026-11-30 16:01:47",
      "age_hours": 0.01,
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
    "id": 14,
    "dates": [
      "2027-01-04",
      "2027-01-05"
    ],
    "net": 125000,
    "ms": 186.1
  },
  "put_ms": 170.0,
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
  "put_booking_status_3_ms": 91.8,
  "order_current_state": 4,
  "order_state_is_Canceled": true,
  "bookings_list_booking_status": "5",
  "bookings_list_room_status": 1,
  "ari_after_order_cancel": {
    "available": 0,
    "booked": 1
  },
  "workaround_put_room_bookings_ms": 70.0,
  "ari_after_room_line_cancel": {
    "available": 1,
    "booked": 0
  },
  "verdict": "Order is cancelled but the room stays blocked until the room line is also set to status 5 via PUT /room_bookings/{id}. Two calls needed; no refund record is created."
}
```

### 7. Refund rules: read / set via API — PARTIAL

```json
{
  "existing_rules": [
    {
      "id": 1,
      "name": "Kelly lab: free cancellation up to 2 days before",
      "days": "2",
      "payment_type": 2,
      "deduction_full_pay": "0.000000"
    }
  ],
  "rule_id": 1,
  "hotel_active_refund_before": 1,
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

### 8a. Invoice of seeded booking F (India-pack tax group): hotel GSTIN and split GST — FAIL

```json
{
  "order_invoices_api": [
    {
      "id": 1,
      "number": 1,
      "total_paid_tax_excl": "76000.000000",
      "total_paid_tax_incl": "89680.000000",
      "shop_address": "Grandview Test<br />12 Residency Road, Ashok Nagar<br />560025 Bengaluru<br />India<br />08000000000"
    }
  ],
  "pdf_tax_lines": [
    "18% \u20b9 38,000.00 02 Adults",
    "Rooms GST 18% 18.000 % \u20b9 13,680.00"
  ],
  "pdf_footer": [
    "Grandview Test - 12 Residency Road, Ashok Nagar - 560025 Bengaluru - India",
    "Tel: 08000000000 GSTIN: 29AAACG1234A1Z5"
  ],
  "gstin_found": true,
  "cgst_sgst_found": false,
  "pdf_saved": "lab/results/invoice_order_6.pdf",
  "note": "Invoice PDFs are not exposed by the webservice; rendered inside the container with lab/php/invoice_pdf.php"
}
```

### 8b. Invoice workaround: GSTIN text + CGST/SGST tax group (configured via API) — PASS

```json
{
  "PS_SHOP_DETAILS_set_via_api": "GSTIN: 29AAACG1234A1Z5",
  "PS_INVOICE_TAXES_BREAKDOWN_set_via_api": 1,
  "split_tax_group_id": 5,
  "per_room_tax_override": "HTTP 500: {\"errors\":[{\"code\":3,\"message\":\"[PHP Warning #2] Undefined array key 5 (\\/home\\/qloapps\\/www\\/QloApps\\/classes\\/webservice\\/WebserviceSpecificManagementBookings.php, line 1105)\"},{\"code\":3,\"message\":\"[PHP Warning #2] Trying to access array offset on null (\\/ho",
  "per_room_tax_override_order": {
    "id": 15,
    "saved_anyway": true,
    "price_details": {
      "total_paid": 0,
      "total_price_without_tax": 125000,
      "total_tax": 22500
    }
  },
  "tax_probe_room_type": 17,
  "probe_order": 16,
  "probe_totals": {
    "total_paid": 11800,
    "total_price_without_tax": 10000,
    "total_tax": 1800
  },
  "pdf_tax_details_section": [
    "Taxable category Tax Name Tax Rate Total Tax",
    "Rooms CGST 9% 9.000 % \u20b9 900.00",
    "SGST 9% 9.000 % \u20b9 900.00",
    "Payment Method Order from API \u20b9 11,800.00  Total Rooms Cost (tax excl.) \u20b9 10,000.00"
  ],
  "pdf_rate_column": [
    "9%, 9% \u20b9 10,000.00 02 Adults"
  ],
  "pdf_footer": [
    "Tel: 08000000000 GSTIN: 29AAACG1234A1Z5"
  ],
  "gstin_found": true,
  "cgst_sgst_found": true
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
      "ms": 60.4
    },
    {
      "GET": "hotels",
      "content_type": "application/json",
      "parses": true,
      "ms": 54.8
    },
    {
      "GET": "hotel_rooms",
      "content_type": "application/json",
      "parses": true,
      "ms": 37.2
    },
    {
      "GET": "bookings",
      "content_type": "application/json",
      "parses": true,
      "ms": 92.6
    },
    {
      "GET": "customers",
      "content_type": "application/json",
      "parses": true,
      "ms": 58.4
    },
    {
      "GET": "orders",
      "content_type": "application/json",
      "parses": true,
      "ms": 55.0
    },
    {
      "GET": "order_invoices",
      "content_type": "application/json",
      "parses": true,
      "ms": 65.2
    },
    {
      "GET": "hotel_refund_rules",
      "content_type": "application/json",
      "parses": true,
      "ms": 60.9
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
      "median_ms": 51.1,
      "p95_ms": 51.1,
      "max_ms": 51.1
    },
    {
      "call": "GET bookings",
      "n": 8,
      "median_ms": 69.2,
      "p95_ms": 149.2,
      "max_ms": 149.2
    },
    {
      "call": "GET bookings/{id}",
      "n": 16,
      "median_ms": 69.0,
      "p95_ms": 89.9,
      "max_ms": 89.9
    },
    {
      "call": "GET configurations",
      "n": 3,
      "median_ms": 60.1,
      "p95_ms": 63.8,
      "max_ms": 63.8
    },
    {
      "call": "GET customers",
      "n": 2,
      "median_ms": 51.1,
      "p95_ms": 58.4,
      "max_ms": 58.4
    },
    {
      "call": "GET hotel_refund_rules",
      "n": 2,
      "median_ms": 52.5,
      "p95_ms": 60.9,
      "max_ms": 60.9
    },
    {
      "call": "GET hotel_room_types",
      "n": 6,
      "median_ms": 43.2,
      "p95_ms": 50.8,
      "max_ms": 50.8
    },
    {
      "call": "GET hotel_rooms",
      "n": 1,
      "median_ms": 37.2,
      "p95_ms": 37.2,
      "max_ms": 37.2
    },
    {
      "call": "GET hotels",
      "n": 1,
      "median_ms": 54.8,
      "p95_ms": 54.8,
      "max_ms": 54.8
    },
    {
      "call": "GET hotels/{id}",
      "n": 2,
      "median_ms": 50.1,
      "p95_ms": 56.3,
      "max_ms": 56.3
    },
    {
      "call": "GET languages",
      "n": 1,
      "median_ms": 58.2,
      "p95_ms": 58.2,
      "max_ms": 58.2
    },
    {
      "call": "GET order_invoices",
      "n": 2,
      "median_ms": 57.3,
      "p95_ms": 65.2,
      "max_ms": 65.2
    },
    {
      "call": "GET orders",
      "n": 1,
      "median_ms": 55.0,
      "p95_ms": 55.0,
      "max_ms": 55.0
    },
    {
      "call": "GET orders/{id}",
      "n": 21,
      "median_ms": 50.4,
      "p95_ms": 62.2,
      "max_ms": 62.6
    },
    {
      "call": "GET room_bookings",
      "n": 10,
      "median_ms": 53.2,
      "p95_ms": 61.2,
      "max_ms": 61.2
    },
    {
      "call": "GET room_types",
      "n": 10,
      "median_ms": 44.5,
      "p95_ms": 61.6,
      "max_ms": 61.6
    },
    {
      "call": "GET tax_rule_groups",
      "n": 1,
      "median_ms": 53.6,
      "p95_ms": 53.6,
      "max_ms": 53.6
    },
    {
      "call": "GET taxes",
      "n": 1,
      "median_ms": 58.8,
      "p95_ms": 58.8,
      "max_ms": 58.8
    },
    {
      "call": "POST bookings",
      "n": 3,
      "median_ms": 209.9,
      "p95_ms": 220.9,
      "max_ms": 220.9
    },
    {
      "call": "POST hotel_ari",
      "n": 10,
      "median_ms": 67.5,
      "p95_ms": 98.2,
      "max_ms": 98.2
    },
    {
      "call": "PUT bookings/{id}",
      "n": 4,
      "median_ms": 95.5,
      "p95_ms": 170.0,
      "max_ms": 170.0
    },
    {
      "call": "PUT room_bookings/{id}",
      "n": 3,
      "median_ms": 62.7,
      "p95_ms": 70.0,
      "max_ms": 70.0
    }
  ],
  "overall": {
    "calls": 109,
    "median_ms": 57.3,
    "max_ms": 220.9
  },
  "note": "Single container on the same VM (no network latency); Kelly should budget extra for WAN + TLS."
}
```

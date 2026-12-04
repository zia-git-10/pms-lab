"""QloApps adapter for Kelly.

Wraps the QloApps 1.8 webservice calls Kelly needs and hides the API's
quirks. Standalone (only depends on `requests`) so it can be dropped into
Kelly as-is.

Cancellation workaround (see REPORT.md, defect 2):
    PUT /bookings/{id} with booking_status=3 marks the order "Canceled" but leaves
    every room line allotted, so the room stays blocked in availability. A booking
    is only really cancelled after each room line is also set to status 5
    (cancelled) with PUT /room_bookings/{id}. `cancel_booking()` does both,
    verifies the result, and is safe to call again if it was interrupted halfway.

Order status: never read `booking_status` from GET /bookings (defect 3: a
cancelled booking is reported as 5). `get_order_state()` reads the order itself.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

import requests

# htl_booking_detail.id_status (room line status)
ROOM_ALLOTTED = 1
ROOM_CHECKED_IN = 2
ROOM_CHECKED_OUT = 3
ROOM_NO_SHOW = 4
ROOM_CANCELLED = 5

# bookings API status codes (input side of PUT /bookings)
API_BOOKING_STATUS_CANCELLED = 3


class PmsError(Exception):
    """The PMS answered unexpectedly or a step could not be verified."""


class BookingNotFound(PmsError):
    pass


class CannotCancel(PmsError):
    """The booking is in a state where cancelling makes no sense (guest in house, ...)."""


@dataclass
class CancelResult:
    booking_id: int
    order_state: int                       # order state id after the call (PS_OS_CANCELED)
    already_cancelled: bool                # nothing had to be done
    order_cancelled_now: bool              # step 1 ran in this call
    released_room_lines: list[int] = field(default_factory=list)   # room_bookings ids set to 5 in this call
    room_numbers: list[str] = field(default_factory=list)          # all rooms of the booking
    warnings: list[str] = field(default_factory=list)


class QloAppsAdapter:
    def __init__(self, base_url: str, api_key: str, *, timeout: float = 30.0,
                 session: requests.Session | None = None):
        self.base = base_url.rstrip("/") + "/api/"
        self.s = session or requests.Session()
        self.s.auth = (api_key, "")
        self.timeout = timeout
        self._os_cache: dict[str, int] = {}

    # ------------------------------------------------------------------ http
    def _call(self, method: str, path: str, *, params: dict | None = None,
              json_body: dict | None = None, xml_body: str | None = None,
              ok: tuple[int, ...] = (200, 201)) -> dict:
        params = {"output_format": "JSON", **(params or {})}
        headers, data = {}, None
        if json_body is not None:
            data, headers["Content-Type"] = json.dumps(json_body), "application/json"
        elif xml_body is not None:
            data, headers["Content-Type"] = xml_body.encode("utf-8"), "application/xml"
        r = self.s.request(method, self.base + path, params=params, data=data,
                           headers=headers, timeout=self.timeout)
        if r.status_code == 404:
            raise BookingNotFound(f"{method} {path}: not found")
        if r.status_code not in ok:
            raise PmsError(f"{method} {path} -> HTTP {r.status_code}: {r.text[:300]}")
        if not r.text.strip():
            return {}
        out = r.json()
        return {} if out == [] else out   # QloApps returns [] for an empty collection

    def _order_state_id(self, name: str) -> int:
        if name not in self._os_cache:
            rows = self._call("GET", "configurations",
                              params={"display": "full", f"filter[name]": f"[{name}]"}).get("configurations", [])
            if not rows:
                raise PmsError(f"configuration {name} not found")
            self._os_cache[name] = int(rows[0]["value"])
        return self._os_cache[name]

    # ------------------------------------------------------------------ reads
    def get_order_state(self, booking_id: int) -> int:
        """Current order state id (compare with PS_OS_* ids). Raises BookingNotFound."""
        return int(self._call("GET", f"orders/{int(booking_id)}")["order"]["current_state"])

    def is_cancelled(self, booking_id: int) -> bool:
        """True only if the order is cancelled AND no room line still holds inventory."""
        if self.get_order_state(booking_id) != self._order_state_id("PS_OS_CANCELED"):
            return False
        return all(int(l["id_status"]) == ROOM_CANCELLED for l in self._room_lines(booking_id))

    def _room_lines(self, booking_id: int) -> list[dict]:
        return self._call("GET", "room_bookings", params={
            "display": "full", "filter[id_order]": f"[{int(booking_id)}]"}).get("bookings", [])

    # ------------------------------------------------------------------ cancel
    def cancel_booking(self, booking_id: int) -> CancelResult:
        """Cancel a booking and release its rooms. Idempotent.

        1. PUT /bookings/{id} booking_status=3   (skipped if the order is already cancelled)
        2. PUT /room_bookings/{line} id_status=5 for every room line not yet cancelled
        3. re-read and verify both

        Raises BookingNotFound, CannotCancel (a room is checked in / checked out /
        no-show) or PmsError (a step failed or could not be verified). If it fails
        between steps, calling it again finishes the job.
        """
        booking_id = int(booking_id)
        canceled = self._order_state_id("PS_OS_CANCELED")
        refunded = self._order_state_id("PS_OS_REFUND")
        state = self.get_order_state(booking_id)
        lines = self._room_lines(booking_id)
        if not lines:
            raise PmsError(f"booking {booking_id} has no room lines")
        blocking = {ROOM_CHECKED_IN: "checked in", ROOM_CHECKED_OUT: "checked out", ROOM_NO_SHOW: "no-show"}
        bad = [f"room {l['room_num']} is {blocking[int(l['id_status'])]}" for l in lines if int(l["id_status"]) in blocking]
        if bad:
            raise CannotCancel(f"booking {booking_id}: " + ", ".join(bad))

        result = CancelResult(booking_id=booking_id, order_state=state, already_cancelled=False,
                              order_cancelled_now=False, room_numbers=[l["room_num"] for l in lines])
        open_lines = [l for l in lines if int(l["id_status"]) != ROOM_CANCELLED]
        if state in (canceled, refunded) and not open_lines:
            result.already_cancelled = True
            return result

        # step 1: order
        if state not in (canceled, refunded):
            try:
                self._call("PUT", f"bookings/{booking_id}", json_body=self._cancel_body(booking_id, lines))
            except PmsError as e:
                # Some QloApps writes answer 500 although they succeeded: verify before deciding.
                if self.get_order_state(booking_id) != canceled:
                    raise PmsError(f"booking {booking_id}: order cancel failed: {e}") from e
                result.warnings.append(f"order cancel answered an error but the order is cancelled: {e}")
            result.order_cancelled_now = True
        elif state == refunded:
            result.warnings.append("order was already refunded; only releasing room lines")

        # step 2: room lines (the actual inventory release)
        for line in open_lines:
            fields = {k: v for k, v in line.items() if k not in ("date_add", "date_upd")}
            fields["id_status"] = ROOM_CANCELLED
            try:
                self._call("PUT", f"room_bookings/{line['id']}", xml_body=_xml("booking", fields))
            except PmsError as e:
                result.warnings.append(f"room line {line['id']} (room {line['room_num']}): {e}")
            else:
                result.released_room_lines.append(int(line["id"]))

        # step 3: verify
        result.order_state = self.get_order_state(booking_id)
        still_open = [l["room_num"] for l in self._room_lines(booking_id) if int(l["id_status"]) != ROOM_CANCELLED]
        if result.order_state not in (canceled, refunded) or still_open:
            raise PmsError(f"booking {booking_id}: cancel not complete (order state {result.order_state}, "
                           f"rooms still held: {still_open}); call cancel_booking again. "
                           f"Warnings: {result.warnings}")
        return result

    def _cancel_body(self, booking_id: int, lines: list[dict]) -> dict:
        """PUT /bookings needs the full booking (property, guest, room types); rebuild it from GET.

        Prices are deliberately left out: GET reports `unit_price_without_tax` as the
        total for the stay, and sending it back would reprice the room.
        """
        b = self._call("GET", f"bookings/{booking_id}")["booking"]
        # child ages live on the room lines (GET /bookings/{id} may omit them, and without
        # them QloApps resets the room to 0 children)
        ages = {}
        for l in lines:
            try:
                ages[int(l["id_room"])] = json.loads(l.get("child_ages") or "[]")
            except (TypeError, ValueError):
                ages[int(l["id_room"])] = []
        assoc = b["associations"]
        room_types = []
        for rt in assoc["room_types"]:
            rooms = []
            for r in rt.get("rooms", []):
                room = {"id_room": r["id_room"], "adults": r.get("adults", 1), "child": r.get("child", 0)}
                child_ages = r.get("child_ages") or ages.get(int(r["id_room"])) or []
                if room["child"] and child_ages:
                    room["child_ages"] = child_ages
                rooms.append(room)
            room_types.append({"id_room_type": rt["id_room_type"], "checkin_date": rt["checkin_date"][:10],
                               "checkout_date": rt["checkout_date"][:10], "number_of_rooms": rt["number_of_rooms"],
                               "rooms": rooms})
        return {"booking": {"id": booking_id, "id_property": b["id_property"], "currency": b["currency"],
                            "booking_status": API_BOOKING_STATUS_CANCELLED,
                            "associations": {"customer_detail": assoc["customer_detail"], "room_types": room_types}}}


def _xml(node: str, fields: dict) -> str:
    inner = "".join(f"<{k}>{escape('' if v is None else str(v))}</{k}>" for k, v in fields.items())
    return f'<?xml version="1.0" encoding="UTF-8"?><prestashop><{node}>{inner}</{node}></prestashop>'

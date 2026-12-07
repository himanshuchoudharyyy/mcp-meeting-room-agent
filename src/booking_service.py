import json
import os
import uuid
from datetime import date, datetime, time, timedelta
from pathlib import Path

from src.room_data import ROOMS


BOOKINGS_FILE = Path(os.getenv("BOOKINGS_FILE", Path(__file__).resolve().parent.parent / "data" / "bookings.json"))


def _load_bookings():
    BOOKINGS_FILE.parent.mkdir(parents=True, exist_ok=True)

    if not BOOKINGS_FILE.exists():
        BOOKINGS_FILE.write_text("[]", encoding="utf-8")

    return json.loads(BOOKINGS_FILE.read_text(encoding="utf-8"))


def _save_bookings(bookings):
    BOOKINGS_FILE.write_text(
        json.dumps(bookings, indent=4),
        encoding="utf-8"
    )


def _error(reason, next_action):
    return {
        "isError": True,
        "reason": reason,
        "next_action": next_action
    }


def _validate_slot(date_str, start_time, end_time):
    try:
        booking_date = date.fromisoformat(date_str)
        start = datetime.strptime(start_time, "%H:%M").time()
        end = datetime.strptime(end_time, "%H:%M").time()
    except (ValueError, TypeError):
        return None, None, _error(
            "Invalid date or time format.",
            "Use YYYY-MM-DD for the date and HH:MM for times."
        )

    today = date.today()

    if booking_date <= today:
        return None, None, _error(
            "Bookings must be in the future.",
            "Choose a future date."
        )

    if booking_date > today + timedelta(days=30):
        return None, None, _error(
            "Bookings cannot be more than 30 days in advance.",
            "Choose a date within the next 30 days."
        )

    if booking_date.weekday() >= 5:
        return None, None, _error(
            "Bookings are allowed Monday to Friday only.",
            "Choose a weekday."
        )

    if start.minute % 30 != 0 or end.minute % 30 != 0:
        return None, None, _error(
            "Booking times must use 30-minute steps.",
            "Choose times such as 09:00, 09:30, or 10:00."
        )

    start_dt = datetime.combine(booking_date, start)
    end_dt = datetime.combine(booking_date, end)

    if start_dt <= datetime.now():
        return None, None, _error(
            "The booking start time must be in the future.",
            "Choose a later start time."
        )

    if end_dt <= start_dt:
        return None, None, _error(
            "The end time must be after the start time.",
            "Provide a valid time range."
        )

    duration = (end_dt - start_dt).total_seconds() / 60

    if duration < 30 or duration > 180:
        return None, None, _error(
            "Booking duration must be between 30 minutes and 3 hours.",
            "Choose a valid duration."
        )

    if start < time(9, 0) or end > time(19, 0):
        return None, None, _error(
            "Meeting rooms are available only from 09:00 to 19:00.",
            "Choose a time within operating hours."
        )

    return booking_date, (start_dt, end_dt), None


def _find_room(room_name):
    return next(
        (room for room in ROOMS if room["name"].lower() == room_name.lower()),
        None
    )


def _check_overlap(room_name, start_dt, end_dt):
    bookings = _load_bookings()

    for booking in bookings:
        if booking.get("status", "confirmed") == "cancelled":
            continue
        if booking["room_name"].lower() != room_name.lower():
            continue

        existing_start = datetime.fromisoformat(booking["start"])
        existing_end = datetime.fromisoformat(booking["end"])

        if start_dt < existing_end and end_dt > existing_start:
            return booking

    return None


def find_available_rooms(
    attendees,
    video_call=False,
    date_str=None,
    start_time=None,
    end_time=None
):
    if not isinstance(attendees, int) or isinstance(attendees, bool) or attendees < 1:
        return _error(
            "Attendee count must be a positive whole number.",
            "Provide a valid attendee count."
        )

    if any(value is not None for value in (date_str, start_time, end_time)):
        if not all(value is not None for value in (date_str, start_time, end_time)):
            return _error(
                "Date, start time, and end time must be provided together.",
                "Provide all three booking details."
            )

        booking_date, slot, error = _validate_slot(
            date_str, start_time, end_time
        )
        if error:
            return error

        start_dt, end_dt = slot
    else:
        start_dt = end_dt = None

    available = []

    for room in ROOMS:
        if room["capacity"] < attendees:
            continue

        if video_call and not room["video_call"]:
            continue

        if start_dt and _check_overlap(room["name"], start_dt, end_dt):
            continue

        available.append(room)

    return {
        "isError": False,
        "rooms": available,
        "count": len(available)
    }


def check_availability(room_name, date_str, start_time, end_time, attendees):
    room = _find_room(room_name)

    if not room:
        return _error(
            f"Room '{room_name}' does not exist.",
            "Use find_available_rooms to see the available rooms."
        )

    if not isinstance(attendees, int) or isinstance(attendees, bool) or attendees < 1:
        return _error(
            "Attendee count must be a positive whole number.",
            "Provide a valid attendee count."
        )

    if attendees > room["capacity"]:
        return _error(
            f"{room_name} holds at most {room['capacity']} people.",
            "Use find_available_rooms to find a room with sufficient capacity."
        )

    booking_date, slot, error = _validate_slot(
        date_str, start_time, end_time
    )
    if error:
        return error

    start_dt, end_dt = slot
    conflict = _check_overlap(room_name, start_dt, end_dt)

    if conflict:
        return _error(
            f"{room_name} is already booked from "
            f"{conflict['start'][11:16]} to {conflict['end'][11:16]}.",
            "Use find_available_rooms to find another room."
        )

    return {
        "isError": False,
        "available": True,
        "room": room_name,
        "date": booking_date.isoformat(),
        "start_time": start_time,
        "end_time": end_time
    }


def book_room(
    employee_id,
    room_name,
    date_str,
    start_time,
    end_time,
    purpose,
    attendees
):
    if not employee_id or not employee_id.strip():
        return _error(
            "Employee ID is required.",
            "Provide your employee ID before booking."
        )

    if not purpose or not purpose.strip():
        return _error(
            "Meeting purpose is required.",
            "Provide a meeting title or purpose."
        )

    availability = check_availability(
        room_name, date_str, start_time, end_time, attendees
    )

    if availability["isError"]:
        return availability

    booking_date, slot, _ = _validate_slot(
        date_str, start_time, end_time
    )
    start_dt, end_dt = slot

    booking = {
        "booking_id": str(uuid.uuid4()),
        "status": "confirmed",
        "employee_id": employee_id.strip(),
        "room_name": room_name,
        "date": booking_date.isoformat(),
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "purpose": purpose.strip(),
        "attendees": attendees
    }

    bookings = _load_bookings()
    bookings.append(booking)
    _save_bookings(bookings)

    return {
        "isError": False,
        "message": "Room booked successfully.",
        "booking": booking
    }


def cancel_booking(employee_id, booking_id):
    bookings = _load_bookings()

    booking = next(
        (item for item in bookings if item["booking_id"] == booking_id),
        None
    )

    if not booking:
        return _error(
            "Booking ID was not found.",
            "Check the booking ID and try again."
        )

    if booking["employee_id"] != employee_id:
        return _error(
            "Only the employee who created this booking can cancel it.",
            "Ask the booking owner to cancel the reservation."
        )

    if booking.get("status") == "cancelled":
        return _error(
            "This booking has already been cancelled.",
            "Check the booking ID and choose an active booking."
        )

    booking["status"] = "cancelled"
    booking["cancelled_at"] = datetime.now().isoformat()
    _save_bookings(bookings)

    return {
        "isError": False,
        "message": "Booking cancelled successfully.",
        "booking_id": booking_id
    }

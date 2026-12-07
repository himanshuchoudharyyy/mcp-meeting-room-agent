
import pytest
from datetime import date, timedelta
from src import booking_service


@pytest.fixture
def temp_bookings_file(tmp_path, monkeypatch):
    test_file = tmp_path / "bookings.json"
    test_file.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(booking_service, "BOOKINGS_FILE", test_file)

    return test_file


@pytest.fixture
def future_weekday():
    current = date.today()

    for days in range(1, 31):
        candidate = current + timedelta(days=days)

        if candidate.weekday() < 5:
            return candidate.isoformat()


def test_book_room_success(temp_bookings_file, future_weekday):
    result = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "Team Meeting", 5
    )

    assert result["isError"] is False
    assert result["booking"]["status"] == "confirmed"
    assert result["booking"]["employee_id"] == "TEST001"


def test_book_room_requires_employee_id(temp_bookings_file, future_weekday):
    result = booking_service.book_room(
        "", "Everest", future_weekday,
        "10:00", "11:00", "Team Meeting", 5
    )

    assert result["isError"] is True
    assert result["reason"] == "Employee ID is required."


def test_book_room_requires_purpose(temp_bookings_file, future_weekday):
    result = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "", 5
    )

    assert result["isError"] is True
    assert result["reason"] == "Meeting purpose is required."


def test_book_room_rejects_unknown_room(temp_bookings_file, future_weekday):
    result = booking_service.book_room(
        "TEST001", "Unknown Room", future_weekday,
        "10:00", "11:00", "Team Meeting", 5
    )

    assert result["isError"] is True
    assert "does not exist" in result["reason"]


def test_book_room_rejects_excess_attendees(temp_bookings_file, future_weekday):
    result = booking_service.book_room(
        "TEST001", "Nilgiri", future_weekday,
        "10:00", "11:00", "Team Meeting", 8
    )

    assert result["isError"] is True
    assert "holds at most 6 people" in result["reason"]


def test_book_room_rejects_outside_business_hours(
    temp_bookings_file, future_weekday
):
    result = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "08:00", "09:00", "Team Meeting", 5
    )

    assert result["isError"] is True
    assert "only from 09:00 to 19:00" in result["reason"]


def test_book_room_rejects_duration_over_3_hours(
    temp_bookings_file, future_weekday
):
    result = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "14:00", "Team Meeting", 5
    )

    assert result["isError"] is True
    assert "between 30 minutes and 3 hours" in result["reason"]


def test_book_room_rejects_duration_under_30_minutes(
    temp_bookings_file, future_weekday
):
    result = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "10:00", "Team Meeting", 5
    )

    assert result["isError"] is True
    assert "end time must be after the start time" in result["reason"]


def test_book_room_rejects_invalid_time_increment(
    temp_bookings_file, future_weekday
):
    result = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:15", "11:15", "Team Meeting", 5
    )

    assert result["isError"] is True
    assert "30-minute steps" in result["reason"]


def test_book_room_rejects_overlapping_booking(
    temp_bookings_file, future_weekday
):
    first = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "First Meeting", 5
    )

    second = booking_service.book_room(
        "TEST002", "Everest", future_weekday,
        "10:30", "11:30", "Second Meeting", 5
    )

    assert first["isError"] is False
    assert second["isError"] is True
    assert "already booked" in second["reason"]


def test_book_room_allows_back_to_back_bookings(
    temp_bookings_file, future_weekday
):
    first = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "First Meeting", 5
    )

    second = booking_service.book_room(
        "TEST002", "Everest", future_weekday,
        "11:00", "12:00", "Second Meeting", 5
    )

    assert first["isError"] is False
    assert second["isError"] is False

def test_only_booking_owner_can_cancel(temp_bookings_file, future_weekday):
    booking = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "Team Meeting", 5
    )

    booking_id = booking["booking"]["booking_id"]

    result = booking_service.cancel_booking("TEST002", booking_id)

    assert result["isError"] is True
    assert "Only the employee who created" in result["reason"]


def test_cancel_booking_preserves_audit_history(
    temp_bookings_file, future_weekday
):
    booking = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "Team Meeting", 5
    )

    booking_id = booking["booking"]["booking_id"]

    result = booking_service.cancel_booking("TEST001", booking_id)

    assert result["isError"] is False

    saved_bookings = booking_service._load_bookings()

    assert len(saved_bookings) == 1
    assert saved_bookings[0]["booking_id"] == booking_id
    assert saved_bookings[0]["status"] == "cancelled"
    assert "cancelled_at" in saved_bookings[0]


def test_cancelled_booking_does_not_block_room(
    temp_bookings_file, future_weekday
):
    booking = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "Team Meeting", 5
    )

    booking_id = booking["booking"]["booking_id"]

    booking_service.cancel_booking("TEST001", booking_id)

    result = booking_service.check_availability(
        "Everest", future_weekday, "10:00", "11:00", 5
    )

    assert result["isError"] is False
    assert result["available"] is True

def test_book_room_rejects_weekend(temp_bookings_file):
    current = date.today()

    saturday = next(
        current + timedelta(days=days)
        for days in range(1, 31)
        if (current + timedelta(days=days)).weekday() == 5
    )

    result = booking_service.book_room(
        "TEST001",
        "Everest",
        saturday.isoformat(),
        "10:00",
        "11:00",
        "Team Meeting",
        5
    )

    assert result["isError"] is True

def test_repeated_cancellation_is_rejected(temp_bookings_file, future_weekday):
    booking = booking_service.book_room(
        "TEST001", "Everest", future_weekday,
        "10:00", "11:00", "Team Meeting", 5
    )

    booking_id = booking["booking"]["booking_id"]

    booking_service.cancel_booking("TEST001", booking_id)
    result = booking_service.cancel_booking("TEST001", booking_id)

    assert result["isError"] is True
    assert "already been cancelled" in result["reason"].lower()

def test_book_room_rejects_invalid_date_format(temp_bookings_file):
    result = booking_service.book_room(
        "TEST001",
        "Everest",
        "08-12-2026",
        "10:00",
        "11:00",
        "Team Meeting",
        5
    )

    assert result["isError"] is True
    assert "Invalid date or time format" in result["reason"]

def test_book_room_rejects_more_than_30_days_ahead(temp_bookings_file):
    booking_date = (date.today() + timedelta(days=31)).isoformat()

    result = booking_service.book_room(
        "TEST001",
        "Everest",
        booking_date,
        "10:00",
        "11:00",
        "Team Meeting",
        5
    )

    assert result["isError"] is True
    assert "more than 30 days" in result["reason"]

def test_find_available_rooms_filters_by_capacity_and_video_call(
    temp_bookings_file
):
    result = booking_service.find_available_rooms(
        attendees=6,
        video_call=True
    )

    room_names = [room["name"] for room in result["rooms"]]

    assert result["isError"] is False
    assert result["count"] == 3
    assert "Everest" in room_names
    assert "Nilgiri" in room_names
    assert "K2" in room_names
    assert "Aravalli" not in room_names

@pytest.mark.parametrize("attendees", [0, -1, 2.5, True])
def test_find_available_rooms_rejects_invalid_attendee_count(
    temp_bookings_file, attendees
):
    result = booking_service.find_available_rooms(attendees=attendees)

    assert result["isError"] is True
    assert "positive whole number" in result["reason"]

def test_cancel_booking_rejects_unknown_booking_id(temp_bookings_file):
    result = booking_service.cancel_booking(
        "TEST001",
        "INVALID-BOOKING-ID"
    )

    assert result["isError"] is True
    assert "Booking ID was not found" in result["reason"]

def test_book_room_rejects_invalid_time_format(temp_bookings_file, future_weekday):
    result = booking_service.book_room(
        "TEST001",
        "Everest",
        future_weekday,
        "10 AM",
        "11:00",
        "Team Meeting",
        5
    )

    assert result["isError"] is True
    assert "Invalid date or time format" in result["reason"]

def test_find_available_rooms_rejects_incomplete_time_details(
    temp_bookings_file
):
    result = booking_service.find_available_rooms(
        attendees=5,
        date_str="2026-12-08",
        start_time="10:00"
    )

    assert result["isError"] is True
    assert "must be provided together" in result["reason"]

def test_find_available_rooms_excludes_booked_rooms(
    temp_bookings_file, future_weekday
):
    booking_service.book_room(
        "TEST001",
        "Everest",
        future_weekday,
        "10:00",
        "11:00",
        "Team Meeting",
        5
    )

    result = booking_service.find_available_rooms(
        attendees=5,
        date_str=future_weekday,
        start_time="10:00",
        end_time="11:00"
    )

    room_names = [room["name"] for room in result["rooms"]]

    assert result["isError"] is False
    assert "Everest" not in room_names
    assert result["count"] == 2
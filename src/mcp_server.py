from mcp.server import MCPServer

from src.booking_service import (
    find_available_rooms as find_rooms,
    check_availability as check_room,
    book_room as create_booking,
    cancel_booking as remove_booking,
)


mcp = MCPServer(
    "Meeting Room Booking Server",
    instructions="Manage meeting room availability and bookings. Always check availability before booking."
)


@mcp.tool()
def find_available_rooms(
    attendees: int,
    video_call: bool = False,
    date_str: str = None,
    start_time: str = None,
    end_time: str = None
) -> dict:
    """Find rooms matching attendee count and equipment requirements."""
    return find_rooms(
        attendees, video_call, date_str, start_time, end_time
    )


@mcp.tool()
def check_availability(
    room_name: str,
    date_str: str,
    start_time: str,
    end_time: str,
    attendees: int
) -> dict:
    """Check whether a specific room is available for a time slot."""
    return check_room(
        room_name, date_str, start_time, end_time, attendees
    )


@mcp.tool()
def book_room(
    employee_id: str,
    room_name: str,
    date_str: str,
    start_time: str,
    end_time: str,
    purpose: str,
    attendees: int
) -> dict:
    """Book a room after confirming its availability."""
    return create_booking(
        employee_id,
        room_name,
        date_str,
        start_time,
        end_time,
        purpose,
        attendees
    )


@mcp.tool()
def cancel_booking(employee_id: str, booking_id: str) -> dict:
    """Cancel a booking. Only the booking owner can cancel it."""
    return remove_booking(employee_id, booking_id)


if __name__ == "__main__":
    mcp.run(transport="stdio")

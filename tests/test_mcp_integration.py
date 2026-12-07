import asyncio
import json
from datetime import date, timedelta

from src.mcp_client import MCPRoomClient


def get_future_weekday():
    today = date.today()

    for days in range(1, 31):
        candidate = today + timedelta(days=days)

        if candidate.weekday() < 5:
            return candidate.isoformat()

    raise ValueError("No future weekday found.")


def get_result_data(result):
    assert not result.is_error
    assert result.content

    data = json.loads(result.content[0].text)
    assert data["isError"] is False

    return data


def test_mcp_booking_lifecycle(tmp_path):
    async def run_test():
        bookings_file = tmp_path / "bookings.json"
        bookings_file.write_text("[]", encoding="utf-8")

        async with MCPRoomClient(
            env={"BOOKINGS_FILE": str(bookings_file)}
        ) as client:

            # 1. Discover tools
            tools = await client.list_tools()
            tool_names = {tool.name for tool in tools}

            expected_tools = {
                "find_available_rooms",
                "check_availability",
                "book_room",
                "cancel_booking",
            }

            assert expected_tools.issubset(tool_names)

            booking_date = get_future_weekday()

            # 2. Find suitable rooms
            find_result = await client.call_tool(
                "find_available_rooms",
                {
                    "attendees": 6,
                    "video_call": True,
                    "date_str": booking_date,
                    "start_time": "10:00",
                    "end_time": "11:00",
                },
            )

            find_data = get_result_data(find_result)
            assert find_data["count"] > 0

            # 3. Check room availability
            check_result = await client.call_tool(
                "check_availability",
                {
                    "room_name": "Nilgiri",
                    "date_str": booking_date,
                    "start_time": "10:00",
                    "end_time": "11:00",
                    "attendees": 6,
                },
            )

            check_data = get_result_data(check_result)
            assert check_data["available"] is True

            # 4. Book the room
            book_result = await client.call_tool(
                "book_room",
                {
                    "employee_id": "TEST001",
                    "room_name": "Nilgiri",
                    "date_str": booking_date,
                    "start_time": "10:00",
                    "end_time": "11:00",
                    "purpose": "MCP integration test",
                    "attendees": 6,
                },
            )

            book_data = get_result_data(book_result)
            booking_id = book_data["booking"]["booking_id"]

            assert booking_id

            # 5. Cancel the booking
            cancel_result = await client.call_tool(
                "cancel_booking",
                {
                    "employee_id": "TEST001",
                    "booking_id": booking_id,
                },
            )

            cancel_data = get_result_data(cancel_result)
            assert cancel_data["isError"] is False
            assert cancel_data["booking_id"] == booking_id
            assert "cancelled successfully" in cancel_data["message"].lower()

            # 6. Verify audit history
            saved_bookings = json.loads(
                bookings_file.read_text(encoding="utf-8")
            )

            assert len(saved_bookings) == 1
            assert saved_bookings[0]["booking_id"] == booking_id
            assert saved_bookings[0]["status"] == "cancelled"

    asyncio.run(run_test())

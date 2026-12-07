
# Meeting Room Booking Assistant

An AI-powered meeting room booking assistant built using Python, Groq, and the Model Context Protocol (MCP).

The assistant handles natural-language meeting room requests, checks room availability, creates bookings, suggests alternatives, and manages cancellations.

## Features

- Natural-language interaction using Groq LLM.
- MCP-based client-server architecture.
- Dynamic MCP tool discovery and execution.
- Availability checking before booking.
- Alternative room suggestions.
- Missing booking details clarification.
- Booking creation and cancellation.
- Employee ownership validation.
- Persistent booking storage using JSON.
- Automated tests using pytest.

## Architecture

```mermaid
flowchart TD
    A[User] --> B[Python AI Agent]
    B <--> C[Groq LLM]
    B <--> D[MCP Client]
    D <-->|stdio| E[MCP Server]
    E --> F[Booking Service]
    F --> G[Room Data]
    F --> H[Bookings JSON]
```

## Technology Stack

- Python 3.12
- Groq API
- MCP Python SDK
- python-dotenv
- pytest
- JSON storage

## Project Structure

```text
meeting-room-booking-assistant/
│
├── data/
│   └── bookings.json
│
├── src/
│   ├── __init__.py
│   ├── agent.py
│   ├── booking_service.py
│   ├── main.py
│   ├── mcp_client.py
│   ├── mcp_server.py
│   └── room_data.py
│
├── tests/
│   ├── __init__.py
│   ├── test_booking_service.py
│   └── test_mcp_integration.py
│
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Available Meeting Rooms

| Room | Capacity | Video Call | Projector |
|---|---:|---|---|
| Everest | 10 | Yes | Yes |
| Nilgiri | 6 | Yes | No |
| K2 | 8 | Yes | Yes |
| Aravalli | 4 | No | No |

## Booking Rules

- Monday to Friday only.
- Working hours: 09:00–19:00.
- Booking times must follow 30-minute increments.
- Minimum duration: 30 minutes.
- Maximum duration: 3 hours.
- Bookings must be in the future.
- Maximum booking window: 30 days.
- Attendees cannot exceed room capacity.
- Overlapping bookings in the same room are prohibited.
- Back-to-back bookings are allowed.
- Only the booking owner can cancel a booking.

## Required Booking Details

The assistant requires:

1. Employee ID
2. Room name
3. Date
4. Start time
5. End time
6. Meeting purpose
7. Number of attendees

The assistant asks the user for missing details instead of assuming or inventing information.

## Installation and Setup

### 1. Clone the repository

```bash
git clone <your-github-repository-url>
cd meeting-room-booking-assistant
```

### 2. Create a virtual environment

```powershell
python -m venv .venv
```

### 3. Activate the environment

```powershell
.\.venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
pip install -r requirements.txt
```

### 5. Configure environment variables

Create your `.env` file from the example:

```powershell
Copy-Item .env.example .env
```

Configure your Groq credentials:

```env
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-120b
GROQ_FALLBACK_MODEL=openai/gpt-oss-20b
```

Never commit your actual `.env` file or API key.

## Run the Application

```powershell
python -m src.main
```

## Run Tests

```powershell
python -m pytest -q
```

## Agent Workflow

The AI agent follows a Think → Act → Observe loop.

1. **Think:** Understand the user's request and identify missing information.
2. **Act:** Select and execute an appropriate MCP tool.
3. **Observe:** Process the MCP tool response.
4. **Repeat:** Continue until the task is completed or the maximum of 8 steps is reached.

## MCP Architecture

**MCP Server**
- Owns room and booking operations.
- Exposes booking tools.
- Enforces booking validation rules.
- Returns tool errors with rejection reasons.

**MCP Client**
- Connects to the MCP server using stdio.
- Discovers available tools dynamically.
- Converts MCP tools into Groq-compatible tool definitions.
- Executes tool calls and returns results to the agent.

**AI Agent**
- Understands natural-language requests.
- Requests missing information.
- Checks availability before booking.
- Uses actual MCP responses for booking confirmations.
- Never invents booking IDs or room availability.

## Security

- API keys are stored in environment variables.
- `.env` is excluded from Git.
- Cancellation ownership is validated by the backend.
- Booking rules are enforced by the MCP server.

## License

No license has been added yet.

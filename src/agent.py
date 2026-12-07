import json
import os
import sys

from dotenv import load_dotenv
from groq import Groq

from src.mcp_client import MCPRoomClient


load_dotenv()

MAX_STEPS = 8

PRIMARY_MODEL = os.getenv("GROQ_MODEL")
FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL")

SYSTEM_INSTRUCTION = """
You are a Meeting Room Booking Assistant.

STRICT BOOKING RULES:

1. Required booking details:
   - Employee ID
   - Room name
   - Date
   - Start time
   - End time
   - Meeting purpose
   - Number of attendees

2. Before calling any booking-related MCP tool, verify that
   every required detail has been explicitly provided by the user.

3. Never invent, assume, or generate missing booking details.

4. If any required details are missing:
   - Do not call check_availability.
   - Do not call book_room.
   - Ask the user for all missing details.
   - Wait for the user's response.

5. Once all details are available:
   - Call check_availability first.
   - Call book_room only if availability is confirmed.

6. Never invent booking IDs or booking confirmations.

7. Use MCP results for availability and booking information.

8. Explain actual booking rejection reasons.

9. Suggest suitable alternatives if a room is unavailable.
   Never book an alternative without user confirmation.

10. Confirm successful bookings with room, date, time,
    employee ID, and booking ID.

11. Respect all booking rules enforced by the MCP server.
"""


def create_groq_tools(mcp_tools):
    tools = []

    for tool in mcp_tools:
        tools.append({
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.input_schema
            }
        })

    return tools


def extract_tool_result(result):
    structured = getattr(result, "structured_content", None)

    if structured is None:
        structured = getattr(result, "structuredContent", None)

    if structured is not None:
        data = structured
    else:
        output = []

        for item in result.content:
            if item.type == "text":
                try:
                    output.append(json.loads(item.text))
                except json.JSONDecodeError:
                    output.append(item.text)

        data = output[0] if len(output) == 1 else output

    if getattr(result, "is_error", False):
        return {"isError": True, "result": data}

    return data


def generate_response(client, model, messages, tools):
    try:
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )

        return response, model

    except Exception as primary_error:
        print(f"\nPrimary model failed: {primary_error}")
        print("Trying fallback model...")

        if not FALLBACK_MODEL or FALLBACK_MODEL == model:
            raise

        response = client.chat.completions.create(
            model=FALLBACK_MODEL,
            messages=messages,
            tools=tools,
            tool_choice="auto"
        )

        return response, FALLBACK_MODEL


async def run_agent(user_message):
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("GROQ_API_KEY is missing from .env")

    if not PRIMARY_MODEL:
        raise ValueError("GROQ_MODEL is missing from .env")

    client = Groq(api_key=api_key)

    async with MCPRoomClient() as mcp:
        mcp_tools = await mcp.list_tools()
        groq_tools = create_groq_tools(mcp_tools)

        print("Connected to MCP server.")
        print(f"Primary model: {PRIMARY_MODEL}")
        print(f"Available MCP tools: {len(mcp_tools)}")

        messages = [
            {"role": "system", "content": SYSTEM_INSTRUCTION},
            {"role": "user", "content": user_message}
        ]

        active_model = PRIMARY_MODEL

        for step in range(1, MAX_STEPS + 1):
            print(f"\nAgent step {step}/{MAX_STEPS}")

            response, active_model = generate_response(
                client,
                active_model,
                messages,
                groq_tools
            )

            print(f"Model used: {active_model}")

            if not response.choices:
                print("Groq returned no response.")
                return

            assistant_message = response.choices[0].message
            tool_calls = assistant_message.tool_calls or []

            if not tool_calls:
                print("\nAssistant:")
                print(assistant_message.content or "No text response returned.")
                return

            messages.append({
                "role": "assistant",
                "content": assistant_message.content or "",
                "tool_calls": [
                    call.model_dump(exclude_none=True)
                    for call in tool_calls
                ]
            })

            for tool_call in tool_calls:
                tool_name = tool_call.function.name

                try:
                    arguments = json.loads(
                        tool_call.function.arguments or "{}"
                    )

                    if not isinstance(arguments, dict):
                        raise ValueError("Tool arguments must be a JSON object.")

                    print(f"Calling MCP tool: {tool_name}")
                    print(f"Arguments: {arguments}")

                    result = await mcp.call_tool(tool_name, arguments)
                    observation = extract_tool_result(result)

                except Exception as error:
                    observation = {
                        "isError": True,
                        "reason": str(error),
                        "next_action": "Review the tool arguments and try again."
                    }

                print(f"Observation: {observation}")

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "name": tool_name,
                    "content": json.dumps(observation, default=str)
                })

        print("\nAgent stopped: maximum step limit reached.")



async def run_agent():
    client = Groq()

    async with MCPRoomClient() as mcp:
        mcp_tools = await mcp.list_tools()
        tools = create_groq_tools(mcp_tools)

        messages = [
            {"role": "system", "content": SYSTEM_INSTRUCTION}
        ]

        print("\nMeeting Room Booking Assistant")
        print("Type 'exit' to end the conversation.\n")

        while True:
            user_message = input("You: ").strip()

            if user_message.lower() in {"exit", "quit", "bye"}:
                print("Assistant: Goodbye!")
                break

            if not user_message:
                continue

            messages.append({
                "role": "user",
                "content": user_message
            })

            try:
                for _ in range(MAX_STEPS):
                    response, used_model = generate_response(
                        client,
                        PRIMARY_MODEL,
                        messages,
                        tools
                    )

                    message = response.choices[0].message

                    if not message.tool_calls:
                        answer = message.content or "I couldn't generate a response."
                        print(f"\nAssistant: {answer}\n")
                        messages.append({
                            "role": "assistant",
                            "content": message.content
                        })
                        break

                    messages.append(message.model_dump(exclude_none=True))

                    for tool_call in message.tool_calls:
                        tool_name = tool_call.function.name
                        arguments = json.loads(
                            tool_call.function.arguments
                        )

                        result = await mcp.call_tool(
                            tool_name,
                            arguments
                        )

                        tool_result = extract_tool_result(result)

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps(tool_result)
                        })

                else:
                    print("\nAssistant: Maximum processing steps reached.\n")

            except Exception as error:
                print(f"\nAssistant: Something went wrong: {error}\n")

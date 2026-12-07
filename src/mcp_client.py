
import sys

from mcp import Client, StdioServerParameters


class MCPRoomClient:
    def __init__(self, env=None):
        self.server = StdioServerParameters(
            command=sys.executable,
            args=["-m", "src.mcp_server"],
            env=env
        )
        self.client = None

    async def __aenter__(self):
        self.client = Client(self.server)
        await self.client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.client.__aexit__(exc_type, exc_value, traceback)

    async def list_tools(self):
        result = await self.client.list_tools()
        return result.tools

    async def call_tool(self, tool_name, arguments):
        return await self.client.call_tool(tool_name, arguments)


if __name__ == "__main__":
    import asyncio

    async def main():
        async with MCPRoomClient() as client:
            tools = await client.list_tools()

            print("Connected to MCP server.")
            print("Available tools:")

            for tool in tools:
                print(f"- {tool.name}: {tool.description}")

    asyncio.run(main())

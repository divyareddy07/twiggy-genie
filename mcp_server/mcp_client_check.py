
import asyncio
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def main():
    server_url = os.getenv(
        "MCP_SERVER_URL",
        "http://127.0.0.1:8001/mcp"
    )

    print(f"\nConnecting to: {server_url}")

    async with streamablehttp_client(server_url) as (
        read_stream,
        write_stream,
        _
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            result = await session.list_tools()

            print("\nAvailable MCP tools:")

            for tool in result.tools:
                print("-", tool.name)


if __name__ == "__main__":
    asyncio.run(main())

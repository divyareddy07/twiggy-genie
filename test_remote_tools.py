
import asyncio
import os
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

MCP_URL = "https://twiggy-genie-igjd.onrender.com/mcp"


async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("TWIGGY_TOKEN is missing.")
        return

    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()

            result = await session.call_tool(
                "approve_high_value_order",
                arguments={
                    "token": token,
                    "confirmation_id": "INVALID_TEST_ID"
                }
            )

            print("\n========== APPROVAL SAFETY TEST ==========")

            for item in result.content:
                if item.type == "text":
                    print(item.text)

            print("===========================================")


if __name__ == "__main__":
    asyncio.run(main())

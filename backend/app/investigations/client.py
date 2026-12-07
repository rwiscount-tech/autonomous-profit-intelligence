import asyncio
import os
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@asynccontextmanager
async def mcp_session(settings, context):
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "app.investigations.mcp_server"],
        env={
            "POSTGRES_HOST": settings.postgres_host, "POSTGRES_PORT": str(settings.postgres_port),
            "POSTGRES_DB": settings.postgres_db, "POSTGRES_USER": "profit_reader",
            "POSTGRES_PASSWORD": settings.enterprise_reader_password.get_secret_value(),
            "INVESTIGATION_CONTEXT": context.model_dump_json(), "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    with open(os.devnull, "w") as errors:
        async with stdio_client(params, errlog=errors) as (read, write):
            async with ClientSession(read, write) as session:
                async with asyncio.timeout(10):
                    await session.initialize()
                    discovered = await session.list_tools()
                yield session, {tool.name: tool for tool in discovered.tools}

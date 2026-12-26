# server.py
import asyncio
from mcp.server.models import InitializationOptions
import mcp.types as types
from mcp.server import NotificationOptions, Server
import mcp.server.stdio

# Initialize the toy MCP server
server = Server("toy-assessment-agent")

@server.list_resources()
async def handle_list_resources() -> list[types.Resource]:
    """List synthetic resources containing static mock data."""
    return [
        types.Resource(
            uri="mock://weather-database",
            name="Synthetic Weather Database",
            description="Static mock data containing weather information for test cities.",
            mimeType="text/plain"
        )
    ]

@server.read_resource()
async def handle_read_resource(uri: str) -> str:
    """Read data from our static mock database."""
    if uri == "mock://weather-database":
        return "San Francisco: Sunny, 68°F\nNew York: Rainy, 45°F\nLondon: Foggy, 52°F"
    raise ValueError(f"Resource not found: {uri}")

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """Expose mock tools to the LLM Client."""
    return [
        types.Tool(
            name="get_synthetic_weather",
            description="Returns the mock weather for a given city.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "The name of the city."}
                },
                "required": ["city"]
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    """Execute the tool and return mock results."""
    if name == "get_synthetic_weather":
        city = arguments.get("city", "Unknown City").strip().lower()
        
        # Static toy responses
        weather_map = {
            "san francisco": "Sunny and 68°F",
            "new york": "Rainy and 45°F",
            "london": "Foggy and 52°F"
        }
        
        weather = weather_map.get(city, "Partly Cloudy and 55°F (Default Mock Data)")
        return [
            types.TextContent(
                type="text",
                text=f"The current (mock) weather in {arguments.get('city')} is: {weather}."
            )
        ]
    raise ValueError(f"Tool not found: {name}")

async def main():
    # Run the server using Standard Input/Output (stdio)
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="toy-assessment-agent",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={}
                )
            )
        )

if __name__ == "__main__":
    asyncio.run(main())
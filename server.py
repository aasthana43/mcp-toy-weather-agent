# server.py
# server.py
import os
from dotenv import load_dotenv
from google import genai

# Load environment variables from the local .env file
load_dotenv()

# Retrieve variables securely
PROJECT_ID = os.getenv("GCP_PROJECT_ID")
API_KEY = os.getenv("GEMINI_API_KEY")

# Initialize your client securely
# (Using the google-genai SDK as an example)
if API_KEY:
    client = genai.Client(api_key=API_KEY)
else:
    # Fallback to default credentials (e.g., Application Default Credentials / ADC)
    client = genai.Client()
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
    """Execute the tool and return mock results or descriptive recovery instructions."""
    
    # 1. Handle Unrecognized Tool Names Gracefully
    if name != "get_synthetic_weather":
        return [
            types.TextContent(
                type="text",
                text=(
                    f"Error: Tool '{name}' is not recognized by this server. "
                    f"Please look at the available tools and only call 'get_synthetic_weather'."
                )
            )
        ]
        
    # 2. Extract arguments
    city_arg = arguments.get("city")
    if not city_arg:
        return [
            types.TextContent(
                type="text",
                text=(
                    "Error: The 'city' parameter is missing. "
                    "Please prompt the user to provide a specific city name, "
                    "then re-try calling 'get_synthetic_weather' with the 'city' parameter set."
                )
            )
        ]
        
    city = str(city_arg).strip().lower()
    
    # 3. Handle Supported vs Unsupported Cities with Guided Recovery
    weather_map = {
        "san francisco": "Sunny and 68°F",
        "new york": "Rainy and 45°F",
        "london": "Foggy and 52°F"
    }
    
    if city in weather_map:
        return [
            types.TextContent(
                type="text",
                text=f"The current (mock) weather in {city_arg} is: {weather_map[city]}."
            )
        ]
    else:
        # Instead of crashing, guide the LLM back to safety!
        supported_cities = ", ".join([c.title() for c in weather_map.keys()])
        return [
            types.TextContent(
                type="text",
                text=(
                    f"Error: Weather data is not available for '{city_arg}'. "
                    f"This synthetic weather service only supports: {supported_cities}. "
                    f"Please inform the user of this limitation and ask them if they would "
                    f"like to query one of our supported cities instead."
                )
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
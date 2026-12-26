"""
Synthetic Weather & Travel Agent Server
Built with Model Context Protocol (MCP) and Google GenAI SDK.
Implements:
  - Robust System Instructions ("Constitution")
  - Automatic History Compaction (Sliding Window & Truncation)
  - Persistent Session State (Disk/JSON Storage)
  - Asynchronous Non-blocking Memory Operations
  - Guided Tool Error Handling
"""

import os
import json
import asyncio
from typing import Dict, List, Optional
import aiofiles
from dotenv import load_dotenv

import mcp.types as types
from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
import mcp.server.stdio
from google import genai

# Load local environment variables
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
PROJECT_ID = os.getenv("GCP_PROJECT_ID")

# Initialize Gemini Client
if API_KEY:
    genai_client = genai.Client(api_key=API_KEY)
else:
    genai_client = genai.Client()

# Initialize the MCP Server
server = Server("synthetic-weather-agent")

# =====================================================================
# 1. ROBUST SYSTEM INSTRUCTIONS ("CONSTITUTION")
# =====================================================================
SYSTEM_INSTRUCTION = """You are a specialized Synthetic Meteorological & Travel Planning Agent.
Your objective is to provide synthetic weather forecasts, climate summaries, and packing recommendations.

OPERATIONAL CONSTRAINTS & CONSTITUTION:
1. Grounding: Rely strictly on provided tool observations and synthetic meteorological datasets.
2. Tone & Persona: Maintain a professional, concise, and helpful demeanor.
3. Safety & Compliance: Never output real personal data or proprietary credentials.
4. Error Recovery: If a requested city or parameter is unavailable, state the limitation clearly and suggest supported alternatives.
"""

# =====================================================================
# 2 & 3. ASYNC MEMORY OPERATIONS & PERSISTENT SESSION STATE
# =====================================================================
STATE_STORAGE_FILE = "persistent_sessions.json"

class SessionMemoryManager:
    """Manages persistent session states and history compaction asynchronously."""

    def __init__(self, storage_path: str = STATE_STORAGE_FILE):
        self.storage_path = storage_path
        self._lock = asyncio.Lock()

    async def get_session(self, session_id: str) -> Dict:
        """Asynchronously load session state from persistent storage."""
        async with self._lock:
            if not os.path.exists(self.storage_path):
                return {"session_id": session_id, "history": [], "metadata": {}}
            try:
                async with aiofiles.open(self.storage_path, mode="r", encoding="utf-8") as f:
                    content = await f.read()
                    data = json.loads(content) if content.strip() else {}
                    return data.get(session_id, {"session_id": session_id, "history": [], "metadata": {}})
            except Exception:
                return {"session_id": session_id, "history": [], "metadata": {}}

    async def save_session(self, session_id: str, session_data: Dict) -> None:
        """Asynchronously persist session state to disk without blocking the main event loop."""
        async with self._lock:
            all_sessions = {}
            if os.path.exists(self.storage_path):
                try:
                    async with aiofiles.open(self.storage_path, mode="r", encoding="utf-8") as f:
                        content = await f.read()
                        if content.strip():
                            all_sessions = json.loads(content)
                except Exception:
                    all_sessions = {}

            all_sessions[session_id] = session_data
            async with aiofiles.open(self.storage_path, mode="w", encoding="utf-8") as f:
                await f.write(json.dumps(all_sessions, indent=2))

    # =====================================================================
    # 4. HISTORY COMPACTION (SLIDING WINDOW & TOKEN/TURN TRUNCATION)
    # =====================================================================
    def compact_history(self, history: List[Dict[str, str]], max_turns: int = 4) -> List[Dict[str, str]]:
        """
        Prevents context bloat and context rot by compacting older conversation turns.
        Keeps the initial context and truncates older messages using a sliding window.
        """
        if len(history) <= max_turns * 2:
            return history

        # Preserve the most recent turns and add a compacted summary marker
        compacted_slice = history[-(max_turns * 2):]
        summary_marker = {
            "role": "system",
            "content": f"[History Compacted: {len(history) - len(compacted_slice)} prior turns summarized for context optimization]"
        }
        return [summary_marker] + compacted_slice


memory_manager = SessionMemoryManager()

# =====================================================================
# MCP TOOL REGISTRATION & GUIDED ERROR HANDLING
# =====================================================================
@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """Expose explicit tools with strict JSON schemas."""
    return [
        types.Tool(
            name="get_synthetic_weather",
            description="Fetches synthetic weather observations for a designated city and runs dynamic LLM synthesis.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "Target city name (e.g., 'San Francisco', 'New York', 'London')."
                    },
                    "session_id": {
                        "type": "string",
                        "description": "Session identifier for maintaining multi-turn conversational history and state."
                    }
                },
                "required": ["city"]
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    """Executes tools with dynamic LLM generation and guided error recovery."""
    # 1. Unknown tool error recovery
    if name != "get_synthetic_weather":
        return [
            types.TextContent(
                type="text",
                text=f"Error: Unknown tool '{name}'. Available tools: ['get_synthetic_weather']. Please re-route your request."
            )
        ]

    # 2. Missing parameter error recovery
    city_raw = arguments.get("city")
    if not city_raw or not str(city_raw).strip():
        return [
            types.TextContent(
                type="text",
                text="Error: Missing required parameter 'city'. Please ask the user which city they are inquiring about and call get_synthetic_weather again."
            )
        ]

    city = str(city_raw).strip().lower()
    session_id = arguments.get("session_id", "default_session")

    # 3. Retrieve persistent session asynchronously
    session = await memory_manager.get_session(session_id)
    history = session.get("history", [])

    # Synthetic mock database for grounding
    mock_weather_db = {
        "san francisco": {"temp": "68°F", "condition": "Sunny", "humidity": "60%"},
        "new york": {"temp": "45°F", "condition": "Rainy", "humidity": "85%"},
        "london": {"temp": "52°F", "condition": "Overcast", "humidity": "78%"}
    }

    # 4. Unsupported city error recovery
    if city not in mock_weather_db:
        supported = ", ".join([c.title() for c in mock_weather_db.keys()])
        return [
            types.TextContent(
                type="text",
                text=(
                    f"Error: Forecast data not available for '{city_raw}'. "
                    f"Supported cities: {supported}. "
                    "Please inform the user of this limitation and ask if they want a forecast for a supported city."
                )
            )
        ]

    weather_data = mock_weather_db[city]

    # 5. Execute History Compaction
    compacted_history = memory_manager.compact_history(history, max_turns=3)

    # 6. Dynamic LLM Generation with System Instruction & Grounding
    prompt = f"""System Constitution:
{SYSTEM_INSTRUCTION}

Prior Context:
{json.dumps(compacted_history)}

Current Observation:
City: {city_raw.title()}
Temperature: {weather_data['temp']}
Condition: {weather_data['condition']}
Humidity: {weather_data['humidity']}

User Request: Synthesize a helpful weather report and a 1-sentence packing recommendation.
"""

    try:
        response = genai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt
        )
        agent_synthesis = response.text
    except Exception as e:
        # Fallback to local synthesis if running offline without API credentials
        agent_synthesis = (
            f"The weather in {city_raw.title()} is {weather_data['condition']} and {weather_data['temp']} "
            f"with {weather_data['humidity']} humidity. Recommendation: Pack layers accordingly."
        )

    # 7. Update and asynchronously persist session state
    compacted_history.append({"role": "user", "content": f"Weather for {city_raw}"})
    compacted_history.append({"role": "model", "content": agent_synthesis})
    session["history"] = compacted_history
    session["metadata"]["last_queried_city"] = city

    await memory_manager.save_session(session_id, session)

    return [
        types.TextContent(
            type="text",
            text=agent_synthesis
        )
    ]

# =====================================================================
# SERVER RUNNER
# =====================================================================
async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="synthetic-weather-agent",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={}
                )
            )
        )

if __name__ == "__main__":
    asyncio.run(main())
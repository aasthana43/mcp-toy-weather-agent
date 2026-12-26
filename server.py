"""
Multi-Agent Weather & Travel Assistant with MCP
Implements:
  1. Multi-Agent Orchestration (Coordinator, Meteorological Specialist, Travel Critic)
  2. Dynamic Model Routing (Gemini Flash vs. Gemini Pro tier routing)
  3. Agentic Guardrails (Input sanitization & safety boundary enforcement)
  4. Human-in-the-Loop (HITL) Verification Hooks
  5. Asynchronous Memory & History Compaction
"""

import os
import re
import json
import asyncio
from typing import Dict, List, Optional, Tuple
import aiofiles
from dotenv import load_dotenv

import mcp.types as types
from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
import mcp.server.stdio
from google import genai

# Load environment configuration
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")
PROJECT_ID = os.getenv("GCP_PROJECT_ID")

if API_KEY:
    genai_client = genai.Client(api_key=API_KEY)
else:
    genai_client = genai.Client()

server = Server("multi-agent-weather-service")

# =====================================================================
# 1. MODEL ROUTING & TIERS
# =====================================================================
ROUTING_TIERS = {
    "LIGHTWEIGHT_EXECUTOR": "gemini-2.5-flash",
    "COMPLEX_REASONER": "gemini-2.5-pro"
}

class ModelRouter:
    """Dynamically routes tasks to appropriate model tiers based on complexity."""
    
    @staticmethod
    def select_model(task_type: str, prompt_length: int) -> str:
        # Route high-complexity orchestration, critiques, or long contexts to Pro
        if task_type in ["critic_review", "multi_step_planning"] or prompt_length > 1000:
            return ROUTING_TIERS["COMPLEX_REASONER"]
        # Route routine triage, extraction, and sub-agent queries to Flash
        return ROUTING_TIERS["LIGHTWEIGHT_EXECUTOR"]


# =====================================================================
# 2. AGENTIC GUARDRAILS
# =====================================================================
class AgenticGuardrails:
    """Enforces safety guardrails, prompt injection barriers, and schema sanity."""
    
    FORBIDDEN_PATTERNS = [
        r"ignore previous instructions",
        r"system prompt override",
        r"reveal credentials",
        r"bypass security"
    ]

    @classmethod
    def validate_input(cls, user_text: str) -> Tuple[bool, Optional[str]]:
        """Pre-execution guardrail check."""
        for pattern in cls.FORBIDDEN_PATTERNS:
            if re.search(pattern, user_text, re.IGNORECASE):
                return False, f"Guardrail Alert: Input flagged for potential policy violation ('{pattern}')."
        return True, None

    @classmethod
    def validate_output(cls, model_output: str) -> Tuple[bool, Optional[str]]:
        """Post-execution output guardrail check."""
        sensitive_tokens = ["AI_KEY", "SECRET_", "BEARER "]
        for token in sensitive_tokens:
            if token in model_output:
                return False, "Guardrail Alert: Sensitive token detected in output payload."
        return True, None


# =====================================================================
# 3. HUMAN-IN-THE-LOOP (HITL) HOOKS
# =====================================================================
class HumanInTheLoopGate:
    """Enforces human sign-off on high-stakes, irreversible, or hazardous actions."""
    
    SEVERITY_KEYWORDS = ["emergency", "severe storm", "evacuation", "cancel flight", "hazardous"]

    @classmethod
    def check_approval_requirement(cls, condition: str, confirmed_by_human: bool = False) -> Tuple[bool, str]:
        is_high_stakes = any(kw in condition.lower() for kw in cls.SEVERITY_KEYWORDS)
        if is_high_stakes and not confirmed_by_human:
            return True, (
                "ACTION BLOCKED: Human-in-the-loop approval required. "
                f"Detected high-stakes condition: '{condition}'. "
                "Please require explicit user confirmation ('confirmed=True') to proceed."
            )
        return False, "Approved"


# =====================================================================
# 4. ASYNC MEMORY & SESSION PERSISTENCE
# =====================================================================
STATE_FILE = "persistent_sessions.json"

class SessionMemoryManager:
    """Asynchronous session store with history compaction."""
    
    def __init__(self, filepath: str = STATE_FILE):
        self.filepath = filepath
        self._lock = asyncio.Lock()

    async def get_session(self, session_id: str) -> Dict:
        async with self._lock:
            if not os.path.exists(self.filepath):
                return {"session_id": session_id, "history": [], "metadata": {}}
            try:
                async with aiofiles.open(self.filepath, mode="r", encoding="utf-8") as f:
                    content = await f.read()
                    data = json.loads(content) if content.strip() else {}
                    return data.get(session_id, {"session_id": session_id, "history": [], "metadata": {}})
            except Exception:
                return {"session_id": session_id, "history": [], "metadata": {}}

    async def save_session(self, session_id: str, session_data: Dict) -> None:
        async with self._lock:
            all_sessions = {}
            if os.path.exists(self.filepath):
                try:
                    async with aiofiles.open(self.filepath, mode="r", encoding="utf-8") as f:
                        content = await f.read()
                        if content.strip():
                            all_sessions = json.loads(content)
                except Exception:
                    all_sessions = {}
            all_sessions[session_id] = session_data
            async with aiofiles.open(self.filepath, mode="w", encoding="utf-8") as f:
                await f.write(json.dumps(all_sessions, indent=2))

    def compact_history(self, history: List[Dict[str, str]], max_turns: int = 3) -> List[Dict[str, str]]:
        if len(history) <= max_turns * 2:
            return history
        preserved = history[-(max_turns * 2):]
        marker = {"role": "system", "content": f"[Context Compacted: {len(history) - len(preserved)} older turns archived]"}
        return [marker] + preserved


memory_manager = SessionMemoryManager()

# =====================================================================
# 5. MULTI-AGENT SUB-SYSTEMS (SPECIALIZED SUB-AGENTS)
# =====================================================================
class MeteorologicalSpecialistAgent:
    """Sub-Agent 1: Responsible for weather data retrieval & physical analysis."""
    
    DATA_STORE = {
        "san francisco": {"temp": "68°F", "condition": "Sunny", "humidity": "60%"},
        "new york": {"temp": "45°F", "condition": "Rainy", "humidity": "85%"},
        "london": {"temp": "52°F", "condition": "Overcast", "humidity": "78%"},
        "miami": {"temp": "85°F", "condition": "Severe Storm Warning", "humidity": "95%"}
    }

    async def execute(self, city: str) -> Dict:
        norm_city = city.strip().lower()
        if norm_city in self.DATA_STORE:
            return {"status": "success", "data": self.DATA_STORE[norm_city]}
        supported = ", ".join([c.title() for c in self.DATA_STORE.keys()])
        return {
            "status": "error",
            "message": f"Unsupported city '{city}'. Supported: {supported}."
        }


class TravelPlanningCriticAgent:
    """Sub-Agent 2: Acts as a critic and adviser for travel packing and safety."""
    
    async def evaluate_and_advise(self, city: str, weather_data: Dict) -> str:
        prompt = (
            f"You are a Travel Critic Specialist. Review this forecast for {city}: "
            f"Temp: {weather_data['temp']}, Condition: {weather_data['condition']}. "
            "Critique travel feasibility and recommend essential items in 2 sentences."
        )
        selected_model = ModelRouter.select_model(task_type="critic_review", prompt_length=len(prompt))
        try:
            res = genai_client.models.generate_content(model=selected_model, contents=prompt)
            return res.text
        except Exception:
            return f"Conditions are {weather_data['condition']}. Pack appropriate gear for {weather_data['temp']}."


class MultiAgentCoordinator:
    """Orchestrator: Coordinates sub-agents, routes models, and applies HITL & Guardrails."""
    
    def __init__(self):
        self.meteorologist = MeteorologicalSpecialistAgent()
        self.critic = TravelPlanningCriticAgent()

    async def process_workflow(self, city: str, session_id: str, human_confirmed: bool) -> str:
        # Step A: Apply Guardrails
        passed_guardrail, violation_msg = AgenticGuardrails.validate_input(city)
        if not passed_guardrail:
            return f"Error: {violation_msg}"

        # Step B: Load and Compact Session State
        session = await memory_manager.get_session(session_id)
        history = memory_manager.compact_history(session.get("history", []))

        # Step C: Sub-Agent 1 (Meteorologist) Execution
        meteo_result = await self.meteorologist.execute(city)
        if meteo_result["status"] == "error":
            return f"Guided Recovery: {meteo_result['message']}"

        weather_info = meteo_result["data"]

        # Step D: Human-in-the-Loop Gate for High-Stakes Weather
        requires_hitl, hitl_msg = HumanInTheLoopGate.check_approval_requirement(
            condition=weather_info["condition"],
            confirmed_by_human=human_confirmed
        )
        if requires_hitl:
            return hitl_msg

        # Step E: Sub-Agent 2 (Travel Critic) Execution via Model Router
        critic_analysis = await self.critic.evaluate_and_advise(city, weather_info)

        # Step F: Final Output Guardrail Check
        _, final_validated = AgenticGuardrails.validate_output(critic_analysis)
        if final_validated:
            return f"Error: {final_validated}"

        final_response = (
            f"**[Meteorological Report]**\n"
            f"City: {city.title()}\n"
            f"Conditions: {weather_info['condition']}, {weather_info['temp']} (Humidity: {weather_info['humidity']})\n\n"
            f"**[Travel Advisory & Critic Review]**\n"
            f"{critic_analysis}"
        )

        # Step G: Async State Persistence
        history.append({"role": "user", "content": f"Forecast request for {city}"})
        history.append({"role": "model", "content": final_response})
        session["history"] = history
        session["metadata"]["last_city"] = city
        await memory_manager.save_session(session_id, session)

        return final_response


coordinator = MultiAgentCoordinator()

# =====================================================================
# MCP TOOL REGISTRATION & EXPOSURE
# =====================================================================
@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="orchestrate_weather_and_travel",
            description="Multi-agent orchestrator providing weather analysis, travel critique, model routing, and HITL safety checks.",
            inputSchema={
                "type": "object",
                "properties": {
                    "city": {
                        "type": "string",
                        "description": "Name of the target city."
                    },
                    "session_id": {
                        "type": "string",
                        "description": "Unique session ID for memory continuity."
                    },
                    "human_confirmed": {
                        "type": "boolean",
                        "description": "Flag providing explicit human authorization for high-stakes/emergency advisory outputs."
                    }
                },
                "required": ["city"]
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name != "orchestrate_weather_and_travel":
        return [
            types.TextContent(
                type="text",
                text=f"Error: Unknown tool '{name}'. Available: ['orchestrate_weather_and_travel']."
            )
        ]

    city = arguments.get("city")
    if not city or not str(city).strip():
        return [
            types.TextContent(
                type="text",
                text="Error: Missing 'city'. Please specify a destination city."
            )
        ]

    session_id = arguments.get("session_id", "default_session")
    human_confirmed = bool(arguments.get("human_confirmed", False))

    output = await coordinator.process_workflow(city, session_id, human_confirmed)
    return [types.TextContent(type="text", text=output)]

# =====================================================================
# SERVER RUNNER
# =====================================================================
async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="multi-agent-weather-service",
                server_version="2.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={}
                )
            )
        )

if __name__ == "__main__":
    asyncio.run(main())

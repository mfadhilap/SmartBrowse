import asyncio
from backend.agent.graph import run_agent

asyncio.run(run_agent("Go to duckduckgo.com, search for LangGraph, and tell me the first result title"))
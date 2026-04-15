import sys
import asyncio

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import nest_asyncio
nest_asyncio.apply()

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json

from backend.agent.graph import build_graph
from backend.browser.playwright_controller import BrowserController

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── WebSocket Manager ──────────────────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active: WebSocket = None

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active = ws

    async def send(self, data: dict):
        if self.active:
            try:
                await self.active.send_text(json.dumps(data))
            except Exception:
                pass

    async def disconnect(self):
        self.active = None

manager = ConnectionManager()

# ── Streaming Agent ────────────────────────────────────────────────────────

async def run_agent_streaming(goal: str, ws_manager: ConnectionManager):
    browser = BrowserController()
    await browser.start()

    loop = asyncio.get_event_loop()

    try:
        await ws_manager.send({
            "type": "start",
            "message": f"Starting agent for goal: {goal}"
        })

        # patch nodes to stream updates
        from backend.agent import vision as vision_module
        from backend.agent.graph import AgentState
        from langgraph.graph import StateGraph, END

        def screenshot_node(state: AgentState) -> AgentState:
            screenshot = loop.run_until_complete(browser.screenshot())
            try:
                page_text = loop.run_until_complete(browser.get_page_text())
            except Exception:
                page_text = ""

            # stream screenshot to frontend
            loop.run_until_complete(ws_manager.send({
                "type": "screenshot",
                "data": screenshot
            }))
            loop.run_until_complete(ws_manager.send({
                "type": "step",
                "message": "📸 Taking screenshot..."
            }))

            return {**state, "screenshot": screenshot, "page_text": page_text}

        def vision_node(state: AgentState) -> AgentState:
            loop.run_until_complete(ws_manager.send({
                "type": "step",
                "message": "🧠 GPT-4o thinking..."
            }))

            action = vision_module.decide_action(
                screenshot_base64=state["screenshot"],
                goal=state["goal"],
                history=state["history"],
                page_text=state["page_text"]
            )

            loop.run_until_complete(ws_manager.send({
                "type": "action",
                "message": f"⚡ Action decided: {json.dumps(action)}"
            }))

            return {**state, "current_action": action}

        def action_node(state: AgentState) -> AgentState:
            action = state["current_action"]
            name = action["action"]
            params = action.get("params", {})
            history = state["history"].copy()

            # repeat detection
            if len(history) >= 2:
                current_summary = f"{name} {params}"
                if current_summary in history[-1]:
                    loop.run_until_complete(browser.scroll("down"))
                    history.append("Scrolled down (repeat detected)")
                    loop.run_until_complete(ws_manager.send({
                        "type": "step",
                        "message": "⚠️ Repeat detected, scrolling..."
                    }))
                    return {**state, "history": history, "is_complete": False}

            try:
                if name == "navigate":
                    loop.run_until_complete(browser.navigate(params["url"]))
                    msg = f"🌐 Navigated to {params['url']}"
                    history.append(f"Navigated to {params['url']}")

                elif name == "click":
                    loop.run_until_complete(browser.click(params["x"], params["y"]))
                    msg = f"🖱️ Clicked at ({params['x']}, {params['y']})"
                    history.append(f"Clicked at ({params['x']}, {params['y']})")

                elif name == "type_text":
                    loop.run_until_complete(browser.type_text(params["text"]))
                    msg = f"⌨️ Typed: {params['text']}"
                    history.append(f"Typed: {params['text']}")

                elif name == "press_key":
                    loop.run_until_complete(browser.press_key(params["key"]))
                    msg = f"⌨️ Pressed: {params['key']}"
                    history.append(f"Pressed key: {params['key']}")

                elif name == "scroll":
                    loop.run_until_complete(browser.scroll(params["direction"]))
                    msg = f"📜 Scrolled {params['direction']}"
                    history.append(f"Scrolled {params['direction']}")

                elif name == "go_back":
                    loop.run_until_complete(browser.go_back())
                    msg = "⬅️ Went back"
                    history.append("Went back")

                elif name == "done":
                    loop.run_until_complete(ws_manager.send({
                        "type": "done",
                        "result": params.get("result", "Task complete"),
                        "history": history
                    }))
                    return {
                        **state,
                        "is_complete": True,
                        "result": params.get("result", "Task complete"),
                        "history": history
                    }

                else:
                    msg = f"Unknown action: {name}"

                loop.run_until_complete(ws_manager.send({
                    "type": "step",
                    "message": msg
                }))

            except Exception as e:
                error_msg = f"⚠️ Action failed: {str(e)[:100]}"
                history.append(f"Action failed: {name}")
                loop.run_until_complete(ws_manager.send({
                    "type": "error",
                    "message": error_msg
                }))

            return {**state, "history": history, "is_complete": False}

        def should_continue(state: AgentState) -> str:
            if state["is_complete"]:
                return "end"
            if len(state["history"]) >= 30:
                return "end"
            return "continue"

        # build streaming graph
        graph = StateGraph(AgentState)
        graph.add_node("screenshot", screenshot_node)
        graph.add_node("vision", vision_node)
        graph.add_node("action", action_node)
        graph.set_entry_point("screenshot")
        graph.add_edge("screenshot", "vision")
        graph.add_edge("vision", "action")
        graph.add_conditional_edges(
            "action",
            should_continue,
            {"continue": "screenshot", "end": END}
        )
        compiled = graph.compile()

        initial_state: AgentState = {
            "goal": goal,
            "screenshot": "",
            "page_text": "",
            "history": [],
            "current_action": {},
            "is_complete": False,
            "result": ""
        }

        compiled.invoke(initial_state)

    except Exception as e:
        await ws_manager.send({
            "type": "error",
            "message": f"Agent crashed: {str(e)}"
        })
    finally:
        try:
            await browser.close()
        except Exception:
            pass

# ── WebSocket Route ────────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)

            if payload.get("type") == "run":
                goal = payload.get("goal", "")
                await run_agent_streaming(goal, manager)

    except WebSocketDisconnect:
        await manager.disconnect()

# ── Health check ───────────────────────────────────────────────────────────

@app.get("/")
def root():
    return {"status": "Browser Agent API running"}
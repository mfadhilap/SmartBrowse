import asyncio
import nest_asyncio
nest_asyncio.apply()

from typing import TypedDict
from langgraph.graph import StateGraph, END
from backend.browser.playwright_controller import BrowserController
from backend.agent.vision import decide_action

class AgentState(TypedDict):
    goal: str
    screenshot: str
    page_text: str
    history: list
    current_action: dict
    is_complete: bool
    result: str

loop = asyncio.get_event_loop()

def screenshot_node(state: AgentState, browser: BrowserController) -> AgentState:
    print("\n📸 Taking screenshot...")
    screenshot = loop.run_until_complete(browser.screenshot())
    try:
        page_text = loop.run_until_complete(browser.get_page_text())
    except Exception:
        page_text = ""
    return {**state, "screenshot": screenshot, "page_text": page_text}

def vision_node(state: AgentState) -> AgentState:
    print("🧠 GPT-4o thinking...")
    action = decide_action(
        screenshot_base64=state["screenshot"],
        goal=state["goal"],
        history=state["history"],
        page_text=state["page_text"]
    )
    print(f"⚡ Action decided: {action}")
    return {**state, "current_action": action}

def action_node(state: AgentState, browser: BrowserController) -> AgentState:
    action = state["current_action"]
    name = action["action"]
    params = action.get("params", {})
    history = state["history"].copy()

    # repeat detection
    if len(history) >= 2:
        current_summary = f"{name} {params}"
        if current_summary in history[-1]:
            print("⚠️ Repeat action detected, forcing scroll...")
            loop.run_until_complete(browser.scroll("down"))
            history.append("Scrolled down (repeat detected)")
            return {**state, "history": history, "is_complete": False}

    try:
        if name == "navigate":
            loop.run_until_complete(browser.navigate(params["url"]))
            history.append(f"Navigated to {params['url']}")

        elif name == "click":
            loop.run_until_complete(browser.click(params["x"], params["y"]))
            history.append(f"Clicked at ({params['x']}, {params['y']})")

        elif name == "type_text":
            loop.run_until_complete(browser.type_text(params["text"]))
            history.append(f"Typed: {params['text']}")

        elif name == "press_key":
            loop.run_until_complete(browser.press_key(params["key"]))
            history.append(f"Pressed key: {params['key']}")

        elif name == "scroll":
            loop.run_until_complete(browser.scroll(params["direction"]))
            history.append(f"Scrolled {params['direction']}")

        elif name == "go_back":
            loop.run_until_complete(browser.go_back())
            history.append("Went back")

        elif name == "done":
            return {
                **state,
                "is_complete": True,
                "result": params.get("result", "Task complete"),
                "history": history
            }

    except Exception as e:
        # don't crash — log and continue
        print(f"⚠️ Action failed: {e}")
        history.append(f"Action failed: {name} — {str(e)[:100]}")

    return {**state, "history": history, "is_complete": False}

def should_continue(state: AgentState) -> str:
    if state["is_complete"]:
        return "end"
    if len(state["history"]) >= 30:
        return "end"
    return "continue"

def build_graph(browser: BrowserController):
    graph = StateGraph(AgentState)

    graph.add_node("screenshot", lambda s: screenshot_node(s, browser))
    graph.add_node("vision", vision_node)
    graph.add_node("action", lambda s: action_node(s, browser))

    graph.set_entry_point("screenshot")
    graph.add_edge("screenshot", "vision")
    graph.add_edge("vision", "action")
    graph.add_conditional_edges(
        "action",
        should_continue,
        {"continue": "screenshot", "end": END}
    )

    return graph.compile()

async def run_agent(goal: str):
    browser = BrowserController()
    await browser.start()

    try:
        graph = build_graph(browser)

        initial_state: AgentState = {
            "goal": goal,
            "screenshot": "",
            "page_text": "",
            "history": [],
            "current_action": {},
            "is_complete": False,
            "result": ""
        }

        print(f"\n🎯 Goal: {goal}")
        print("─" * 50)

        final_state = graph.invoke(initial_state)

        print("\n" + "─" * 50)
        print(f"✅ Done!")
        print(f"📋 Result: {final_state['result']}")
        print(f"📜 Steps taken: {len(final_state['history'])}")
        for i, step in enumerate(final_state['history'], 1):
            print(f"  {i}. {step}")

        return final_state

    finally:
        try:
            loop.run_until_complete(browser.close())
        except Exception:
            pass
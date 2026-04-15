import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def decide_action(screenshot_base64: str, goal: str, history: list, page_text: str = "") -> dict:
    history_text = "\n".join(history) if history else "No actions taken yet."
    
    # trim page text to avoid token overload
    page_text_trimmed = page_text[:3000] if page_text else "Not available"

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {
                "role": "system",
                "content": """You are a browser automation agent completing a goal step by step.

Available actions (return ONLY valid JSON, no markdown):
- { "action": "navigate", "params": { "url": "string" } }
- { "action": "click", "params": { "x": int, "y": int } }
- { "action": "type_text", "params": { "text": "string" } }
- { "action": "press_key", "params": { "key": "string" } }
- { "action": "scroll", "params": { "direction": "up or down" } }
- { "action": "go_back", "params": {} }
- { "action": "done", "params": { "result": "your final answer" } }

Rules:
- Study the screenshot AND page text carefully before deciding
- If you already typed in a field, don't type again — press Enter instead
- If something isn't working after 2 tries, try a different approach
- If the goal is achieved, use done immediately with the answer
- Never repeat the same action twice in a row
- Return ONLY the JSON object, nothing else
"""
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": f"""Goal: {goal}

Actions taken so far:
{history_text}

Current page text (first 3000 chars):
{page_text_trimmed}

What is the next single action?"""
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{screenshot_base64}"
                        }
                    }
                ]
            }
        ],
        max_tokens=300
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    return json.loads(raw.strip())
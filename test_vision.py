import asyncio
from backend.browser.playwright_controller import BrowserController
from backend.agent.vision import decide_action

async def test():
    browser = BrowserController()
    await browser.start()
    
    await browser.navigate("https://google.com")
    screenshot = await browser.screenshot()
    
    action = decide_action(
        screenshot_base64=screenshot,
        goal="Search for LangGraph on Google",
        history=[]
    )
    
    print("GPT-4o decided:", action)
    await browser.close()

asyncio.run(test())
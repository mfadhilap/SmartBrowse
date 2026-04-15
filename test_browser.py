import asyncio
from backend.browser.playwright_controller import BrowserController

async def test():
    browser = BrowserController()
    await browser.start()
    
    await browser.navigate("https://google.com")
    screenshot = await browser.screenshot()
    print(f"Screenshot taken, size: {len(screenshot)} chars")
    
    await asyncio.sleep(3)
    await browser.close()

asyncio.run(test())
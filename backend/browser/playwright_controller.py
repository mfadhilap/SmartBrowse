import asyncio
import base64
from playwright.async_api import async_playwright

class BrowserController:
    def __init__(self):
        self.browser = None
        self.page = None
        self.playwright = None

    async def start(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(
            headless=False  # keep visible so you can watch it
        )
        self.page = await self.browser.new_page()
        await self.page.set_viewport_size({"width": 1280, "height": 720})
        print("Browser started")

    async def screenshot(self) -> str:
        """Take screenshot and return as base64 string"""
        screenshot_bytes = await self.page.screenshot()
        return base64.b64encode(screenshot_bytes).decode("utf-8")

    async def navigate(self, url: str):
        await self.page.goto(url)
        await self.page.wait_for_load_state("networkidle")
        print(f"Navigated to {url}")

    async def click(self, x: int, y: int):
        await self.page.mouse.click(x, y)
        await asyncio.sleep(1)  # wait for any reaction
        print(f"Clicked at ({x}, {y})")

    async def type_text(self, text: str):
        await self.page.keyboard.type(text)
        print(f"Typed: {text}")

    async def press_key(self, key: str):
        await self.page.keyboard.press(key)
        print(f"Pressed: {key}")

    async def scroll(self, direction: str):
        if direction == "down":
            await self.page.mouse.wheel(0, 500)
        elif direction == "up":
            await self.page.mouse.wheel(0, -500)
        print(f"Scrolled {direction}")

    async def go_back(self):
        await self.page.go_back()
        await self.page.wait_for_load_state("networkidle")
        print("Went back")

    async def get_page_text(self) -> str:
        try:
            await self.page.wait_for_load_state("domcontentloaded", timeout=5000)
            return await self.page.evaluate("document.body.innerText")
        except Exception:
            return ""  # return empty string if page not ready

    async def close(self):
        await self.browser.close()
        await self.playwright.stop()
        print("Browser closed")
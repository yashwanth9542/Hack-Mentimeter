"""Local DOM regression based on observed, sanitized live participant controls."""
import os
import unittest
from pathlib import Path
from unittest.mock import Mock, AsyncMock
from playwright.async_api import async_playwright
from participant import join, read, submit, OPTIONS, NICKNAME

class LiveDomTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.pw = await async_playwright().start()
        executable = os.getenv("CHROMIUM") or self.pw.chromium.executable_path
        if not Path(executable).is_file():
            await self.pw.stop()
            self.skipTest("Install Playwright Chromium or set CHROMIUM")
        self.addAsyncCleanup(self.pw.stop)
        self.browser = await self.pw.chromium.launch(executable_path=executable, headless=True)
        self.addAsyncCleanup(self.browser.close)
        self.page = await self.browser.new_page()

    async def test_nickname_and_lobby(self):
        fixture = """<div data-testid="voting-background"><div data-testid="quiz-choices-voter">
          <label>Enter your name<input data-testid="quiz-player-name" placeholder="Tweeto"></label>
          <button data-testid="quiz-player-form-submit" type="submit">Join quiz</button>
        </div></div><script>document.querySelector('button').onclick=()=>{
          window.nameSent=document.querySelector('input').value;
          document.querySelector('[data-testid="quiz-choices-voter"]').innerHTML='<h1>Respond quickly to get more points!</h1>';
        }</script>"""
        await join(self.page, "12345678", fixture=fixture, nickname="Fixture Agent", join_wait_ms=2000)
        self.assertEqual(await self.page.evaluate("window.nameSent"), "Fixture Agent")

    async def test_live_options_submit_directly(self):
        await self.page.set_content("""<div data-testid="voting-background"><div data-testid="quiz-choices-voter">
          <h1>What is the capital of Japan?</h1><h1 data-testid="voting-title">What is the capital of Japan?</h1>
          <span>1,000p</span><span>500p</span>
          <button type="submit" aria-label="Seoul"><span>Seoul</span></button>
          <button type="submit" aria-label="Tokyo"><span>Tokyo</span></button>
          <button type="submit" aria-label="Beijing"><span>Beijing</span></button>
        </div><button type="button">Share code</button><button type="button">Change appearance</button></div>
        <script>window.votes=[]; document.querySelectorAll('button[type=submit]').forEach(b=>b.onclick=()=>{
          window.votes.push(b.getAttribute('aria-label'));
          document.querySelector('[data-testid="quiz-choices-voter"]').innerHTML='<h1>Let’s see your results</h1><span>1.2 Seconds</span>';
        })</script>""")
        item = await read(self.page, [], timeout_ms=1000)
        self.assertEqual(item["labels"], ["Seoul", "Tokyo", "Beijing"])
        self.assertEqual(item["question"], "What is the capital of Japan?")
        self.assertEqual(await submit(self.page, item, {"choice_index":1}), "confirmed")
        self.assertEqual(await self.page.evaluate("window.votes"), ["Tokyo"])
        self.assertEqual(await submit(self.page, item, {"choice_index":1}), "stale")
        self.assertEqual(await self.page.evaluate("window.votes"), ["Tokyo"])

class LiveControlTests(unittest.IsolatedAsyncioTestCase):
    async def test_labeled_live_submit_is_single_click(self):
        self.assertIn('quiz-player-name', NICKNAME)
        self.assertIn('button[type="submit"][aria-label]', OPTIONS)
        item = {"question":"Question", "key":"q", "labels":["A","B"], "seconds":None}
        page=Mock()
        root=Mock()
        root.filter.return_value=root
        root.first=root
        root.count=AsyncMock(return_value=1)
        page.locator.return_value=root
        page.evaluate=AsyncMock(return_value=item)
        option=Mock()
        option.evaluate=AsyncMock(return_value=True)
        option.click=AsyncMock()
        options=Mock()
        options.filter.return_value=options
        options.nth.return_value=option
        root.locator.return_value=options
        ack=Mock()
        ack.first=ack
        ack.is_visible=AsyncMock(return_value=False)
        ack.wait_for=AsyncMock()
        root.get_by_text.return_value=ack
        self.assertEqual(await submit(page,item,{"choice_index":1}), "confirmed")
        option.click.assert_awaited_once()
        options.nth.assert_called_once_with(1)
        root.get_by_role.assert_not_called()
        ack.wait_for.assert_awaited_once()

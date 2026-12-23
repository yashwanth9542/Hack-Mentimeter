import re

from playwright.async_api import Error

# Only visible DOM text and controls. Keep selectors together for layout changes.
OPTIONS = '[role=radio], label:has(input[type=radio]), [data-testid="option"]'
FIELD = "textarea,input[type=text],input:not([type])"
READ = r"""({options,field,seen})=>{
 const root=document.querySelector('main')||document.body
 const visible=s=>Array.from(root.querySelectorAll(s)).filter(e=>e.getClientRects().length && getComputedStyle(e).visibility!='hidden')
 const text=root.innerText
 if(/^(session ended|presentation (has )?ended|that's all)[.!]?$/im.test(text))return {end:true}
 const question=visible('[data-testid=question],h1,h2,legend')[0]?.innerText.trim()
 const index=text.match(/^(?:question\s+)?\d+\s*(?:of|\/)\s*\d+$/im)?.[0]||''
 const labels=visible(options).map(e=>e.innerText.trim()||e.getAttribute('aria-label'))
 if(!question||(!visible(field).length && labels.length<2)||labels.some(x=>!x))return false
 const key=JSON.stringify([index,question])
 if(seen.includes(key))return false
 const timer=visible('[role=timer],time,[data-testid=timer]')[0]?.innerText.match(/(?:(\d+):)?(\d+)/)
 return {question,index,key,labels,seconds:timer?60*Number(timer[1]||0)+Number(timer[2]):null}
}"""


async def read(page, seen):
    handle = await page.wait_for_function(
        READ,
        arg={"options": OPTIONS, "field": FIELD, "seen": seen},
        timeout=0,
        polling=100,
    )
    try:
        return await handle.json_value()
    finally:
        await handle.dispose()


async def submit(page, item, answer):
    root = (
        page.locator("main").first
        if await page.locator("main").count()
        else page.locator("body")
    )

    async def current():
        now = await page.evaluate(
            READ, {"options": OPTIONS, "field": FIELD, "seen": []}
        )
        return (
            now
            and now.get("key") == item["key"]
            and now["labels"] == item["labels"]
            and now["seconds"] != 0
        )

    ack = page.get_by_text(
        re.compile(
            r"^(vote received|answer submitted|thanks for voting|your (vote|answer) has been (received|submitted|recorded))[.!]?$",
            re.IGNORECASE,
        )
    ).first
    try:
        if await ack.is_visible() or not await current():
            return "stale"
        if item["labels"]:
            await (
                root.locator(OPTIONS)
                .filter(visible=True)
                .nth(answer["choice_index"])
                .click()
            )
        else:
            await root.locator(FIELD).filter(visible=True).first.fill(answer["text"])
        button = root.get_by_role(
            "button", name=re.compile("^(submit( answer)?|send|vote)$", re.IGNORECASE)
        ).first
        if await button.is_visible() and await current():
            await button.click()
        await ack.wait_for(timeout=2000)
        return "confirmed"
    except Error:
        return "unverified"


async def image_text(page):
    """Only capture an explicitly selected question image."""
    import asyncio

    image = (
        page.locator('main img[data-testid="question-image"], main figure img')
        .filter(visible=True)
        .first
    )
    if not await image.count():
        return None
    png = await image.screenshot(timeout=1000)
    proc = await asyncio.create_subprocess_exec(
        "tesseract",
        "stdin",
        "stdout",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        out, _ = await proc.communicate(png)
        return out.decode().strip()[:1500]
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()

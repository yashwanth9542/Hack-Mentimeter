import re
import asyncio

from playwright.async_api import Error

# Only visible DOM text and controls. Keep selectors together for layout changes.
LIVE_ROOT = '[data-testid="voting-background"]'
LIVE_CHOICES = '[data-testid="quiz-choices-voter"] button[type="submit"][aria-label]:not([disabled]):not([aria-disabled="true"])'
OPTIONS = '[role=radio], label:has(input[type=radio]), [data-testid="option"], ' + LIVE_CHOICES
FIELD = "textarea,input[type=text]:not([data-testid=quiz-player-name]):not([data-testid=vote-code]),input:not([type]):not([data-testid=quiz-player-name])"
READ = r"""({options,field,seen})=>{
 const root=document.querySelector('[data-testid="voting-background"]')||document.querySelector('main')||document.body
 const visible=s=>Array.from(root.querySelectorAll(s)).filter(e=>e.getClientRects().length && getComputedStyle(e).visibility!='hidden')
 const text=root.innerText
 if(/^(session ended|presentation (has )?ended|this presentation is closed|that's all)[.!]?$/im.test(text))return {end:true}
 const question=(visible('[data-testid="voting-title"]')[0]||visible('[data-testid=question],h1,h2,legend')[0])?.innerText.trim()
 if(!question || visible('[placeholder="1234 5678"],input[placeholder*="code" i],input[placeholder*="nickname" i],input[data-testid=quiz-player-name]').length || /^(join|enter (a |your |the )?(code|name|nickname)|choose (a |your )?(name|nickname)|waiting|wait for|welcome|get ready|respond quickly|let.s see your results|you (didn.t|haven.t) respond|correct$|incorrect$)/i.test(question))return false
 const index=text.match(/^(?:question\s+)?\d+\s*(?:of|\/)\s*\d+$/im)?.[0]||''
 const labels=visible(options).map(e=>e.innerText.trim()||e.getAttribute('aria-label'))
 if(!question||(!visible(field).length && labels.length<2)||labels.some(x=>!x))return false
 const key=JSON.stringify([index,question])
 if(seen.includes(key))return false
 const timer=visible('[role=timer],time,[data-testid=timer]')[0]?.innerText.match(/(?:(\d+):)?(\d+)/)
 return {question,index,key,labels,seconds:timer?60*Number(timer[1]||0)+Number(timer[2]):null}
}"""



class JoinError(RuntimeError):
    pass


CODE = 'input[placeholder*="code" i], input[placeholder="1234 5678"], input[aria-label*="code" i], input[name*="code" i]'
NICKNAME = 'input[data-testid="quiz-player-name"], input[placeholder*="nickname" i], input[aria-label*="nickname" i], input[name*="nickname" i], input[placeholder*="your name" i], input[aria-label*="your name" i]'
JOIN_BUTTON = re.compile(r"^(join( quiz| presentation)?|submit|go)$", re.I)
NICKNAME_BUTTON = re.compile(r"^(join( quiz)?|start|continue|ready|play)$", re.I)


async def join(page, code, *, fixture=None, nickname="Hackathon Agent", attempts=3, timeout_ms=12000, join_wait_ms=60000):
    """Use only visible participant controls. Preserve the device and never guess a code."""
    async def inspect():
        return await page.evaluate(r"""({code,nick})=>{
          const visible=s=>Array.from(document.querySelectorAll(s)).some(e=>e.getClientRects().length&&getComputedStyle(e).visibility!='hidden')
          const text=document.body.innerText
          if(/(?:invalid|expired|incorrect|wrong|not found).{0,30}(?:code|presentation)|(?:code|presentation).{0,30}(?:invalid|expired|incorrect|not found)/i.test(text))return 'rejected'
          if(visible(nick))return 'nickname'
          if(visible(code))return 'code'
          if(/waiting for|wait for|quiz (?:will|is about to) start|presentation (?:has )?not started|you.re in|session ended/i.test(text))return 'joined'
          if(visible('[data-testid="quiz-choices-voter"]') && /respond quickly to get more points|get ready to play/i.test(text))return 'joined'
          return 'unknown'
        }""", {"code": CODE, "nick": NICKNAME})

    async def visible_one(selector):
        fields = page.locator(selector).filter(visible=True)
        return fields.first if await fields.count() == 1 else None

    async def press(pattern):
        button = page.get_by_role("button", name=pattern).filter(visible=True)
        if await button.count() != 1:
            raise JoinError("Expected one clearly labelled join/continue button.")
        await button.first.click(timeout=timeout_ms)

    last = "unable to see the join form"
    loaded = False
    for attempt in range(attempts):
        submitted = False
        nickname_sent = False
        try:
            if not loaded:
                if fixture is None:
                    await page.goto("https://www.menti.com/", wait_until="domcontentloaded", timeout=timeout_ms)
                else:
                    await page.set_content(fixture, timeout=timeout_ms)
                loaded = True
            # An optional-cookie rejection is safe; do not grant extra consent.
            decline = page.get_by_role("button", name=re.compile(r"^(reject all|decline|only necessary cookies|use necessary cookies only)$", re.I)).filter(visible=True)
            if await decline.count() == 1:
                await decline.first.click(timeout=1000)
            state = await inspect()
            if state == "joined" or await page.evaluate(READ, {"options": OPTIONS, "field": FIELD, "seen": []}):
                return
            if state != "nickname":
                field = page.locator(CODE).filter(visible=True).first
                await field.wait_for(state="visible", timeout=timeout_ms)
                field = await visible_one(CODE)
                if field is None:
                    raise JoinError("Cannot identify one code field.")
                await field.fill(code, timeout=timeout_ms)
                submitted = True
                try:
                    await press(JOIN_BUTTON)
                except Error:
                    # A navigation during the click may mean it succeeded.
                    # Observe the current page before deciding whether to retry.
                    pass
            # Keep the browser open while a slow or unfamiliar post-join
            # screen settles. The wait is independent of quiz answer time.
            print(f"Waiting up to {join_wait_ms / 1000:g} seconds for the quiz lobby or first question...", flush=True)
            ambiguous = state == "nickname"
            polls = max(1, (join_wait_ms + 249) // 250)
            for poll in range(polls):
                try:
                    state = await inspect()
                    if state == "rejected":
                        last = "The platform rejected the join code. Check the current host code."
                        break
                    if state != "code":
                        ambiguous = True
                    if state == "nickname" and not nickname_sent:
                        field = await visible_one(NICKNAME)
                        if field is None:
                            # The screen might still be rendering.
                            await asyncio.sleep(.25)
                            continue
                        await field.fill(nickname, timeout=timeout_ms)
                        submitted = True
                        nickname_sent = True
                        await press(NICKNAME_BUTTON)
                    if state == "joined" or await page.evaluate(READ, {"options": OPTIONS, "field": FIELD, "seen": []}):
                        print("Participant joined; waiting for quiz questions.", flush=True)
                        return
                except Error:
                    # Transient navigation errors are not evidence of rejection.
                    ambiguous = True
                if poll and poll % 40 == 0:
                    print("Still waiting for a recognizable quiz screen...", flush=True)
                await asyncio.sleep(.25)
            else:
                if ambiguous or state != "code":
                    raise JoinError(
                        f"After {join_wait_ms / 1000:g} seconds the quiz lobby/question was not recognized. "
                        "Check that the host is on the first quiz slide, not the final leaderboard; not resubmitting."
                    )
                last = "Join form remained visible; retrying the same code."
        except Error as exc:
            last = type(exc).__name__
            # Before the click, a slow page/navigation may safely be retried.
            if not submitted:
                loaded = False
            else:
                # After a click, don't retry unless the same code form is visible
                # or the platform explicitly rejected it.
                try:
                    state = await inspect()
                    if state == "joined" or await page.evaluate(READ, {"options": OPTIONS, "field": FIELD, "seen": []}):
                        return
                    if state not in {"code", "rejected"}:
                        raise JoinError("Join may have succeeded; not creating a second participant.") from exc
                except Error:
                    raise JoinError("Join acknowledgement could not be read; not submitting again.") from exc
        if attempt + 1 < attempts:
            print(f"Join attempt {attempt + 1} did not complete; retrying.", flush=True)
            await asyncio.sleep(.5)
    raise JoinError(f"Join failed after {attempts} attempts: {last}")


async def read(page, seen, timeout_ms=30000):
    handle = await page.wait_for_function(
        READ,
        arg={"options": OPTIONS, "field": FIELD, "seen": seen},
        timeout=timeout_ms,
        polling=100,
    )
    try:
        return await handle.json_value()
    finally:
        await handle.dispose()


async def submit(page, item, answer):
    live = page.locator(LIVE_ROOT).filter(visible=True)
    is_live = await live.count() == 1
    root = live.first if is_live else (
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

    ack = root.get_by_text(
        re.compile(
            r"^(vote received|answer submitted|thanks for voting|your (vote|answer) has been (received|submitted|recorded)|your answer is (?:correct|incorrect)"
            + (r"|let[’']s see your results|correct|incorrect" if is_live else "")
            + r")[.!]?$",
            re.IGNORECASE,
        )
    ).first
    try:
        if await ack.is_visible() or not await current():
            return "stale"
        if item["labels"]:
            option = root.locator(OPTIONS).filter(visible=True).nth(answer["choice_index"])
            direct = await option.evaluate("(e) => e.matches('button[type=submit]')")
            await option.click()
            if direct:
                # The live choice button itself submits the answer.
                await ack.wait_for(timeout=4000)
                return "confirmed"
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

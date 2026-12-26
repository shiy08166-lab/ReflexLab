"""Native input for an isolated catalog tab. Never click a verification prompt."""

from __future__ import annotations

import asyncio

from .models import Stopped, now
from .pointer import Pointer, Takeover

CHALLENGE = r"""() => {
  const visible = e => {
    const b = e.getBoundingClientRect(), s = getComputedStyle(e);
    return b.width > 3 && b.height > 3 && s.visibility === "visible" && s.opacity !== "0" &&
      !e.closest('[hidden],[aria-hidden="true"],.grecaptcha-badge');
  };
  const challenge = /\b(?:verify (?:that )?you(?:'re| are) (?:a )?human|human verification|captcha|security check|are you (?:a )?robot|i(?:'m| am) not a robot|checking (?:your browser|if the site connection is secure)|just a moment)\b|人机验证|人機驗證|请完成安全验证|验证您是真人|確認您是人類/i;
  if (challenge.test(document.title) || /\/(?:verify_human|captcha|challenge-platform)(?:\/|$)/i.test(location.pathname)) return true;
  for (const e of document.querySelectorAll(
    'h1,h2,[role="heading"],[role="dialog"],[role="alert"],label,iframe,.g-recaptcha,.h-captcha,.cf-turnstile,[id="challenge-form"],[data-sitekey]'
  )) {
    if (!visible(e)) continue;
    if (e.matches('iframe')) {
      if (/(?:captcha|challenges\.cloudflare\.com|turnstile|human verification)/i.test(e.src + " " + e.title)) return true;
    } else if (e.matches('.g-recaptcha,.h-captcha,.cf-turnstile,#challenge-form,[data-sitekey]') ||
               challenge.test(e.innerText?.slice(0,500))) return true;
  }
  return false;
}"""

# A multi-line link can have an empty center. Use an actual visible text fragment.
POINT = """node => {
  if (!node.isConnected || !document.hasFocus() || visualViewport.scale !== 1 ||
      node.closest('[aria-busy="true"],[inert]')) return null;
  for (const rect of node.getClientRects()) {
    const l = Math.max(0, rect.left), r = Math.min(innerWidth, rect.right);
    const t = Math.max(0, rect.top), b = Math.min(innerHeight-12, rect.bottom);
    if (r-l < 4 || b-t < 4) continue;
    for (const ratio of [0.5,0.25,0.75]) {
      const x = Math.floor(l + (r-l)*ratio), y = Math.floor((t+b)/2);
      const hit = document.elementFromPoint(x,y);
      if (hit && node.contains(hit) && !hit.closest('iframe,[inert]') &&
          (hit.closest('a,button') === node || !hit.closest('a,button'))) return [x,y];
    }
  }
  return null;
}"""


class Verification(Takeover):
    pass


class NativeCatalog:
    def __init__(self, job, speed):
        self.job = job
        self.page = job.page
        self.speed = speed
        self.pointer = None
        self.pid = None

    async def attach(self):
        from .mac_pointer import MacInput

        page = self.page
        if self.pid is None:
            session = await page.context.browser.new_browser_cdp_session()
            try:
                processes = (await session.send("SystemInfo.getProcessInfo"))[
                    "processInfo"
                ]
                (self.pid,) = (
                    int(p["id"]) for p in processes if p["type"] == "browser"
                )
            finally:
                await session.detach()
        bounds = page.viewport_size
        if not bounds:
            raise Stopped("A fixed browser viewport is required.")
        backend = MacInput(self.pid, viewport=(bounds["width"], bounds["height"]))
        self.pointer = Pointer(backend, self.speed, guard=self.job.require_running)

    def close(self):
        if self.pointer:
            self.pointer.backend.close()
            self.pointer = None

    async def inspect(self):
        if await self.page.evaluate(CHALLENGE):
            raise Verification("Complete verification in the task window and resume.")
        if self.pointer is None:
            await self.attach()
        self.pointer.check()

    async def target(self, node, kind, metadata, locator):
        await locator.verify_control(node, kind, metadata)
        pos = await node.evaluate(POINT)
        if not pos:
            return None
        area = self.pointer.backend.region
        return area.check((area.x + pos[0], area.y + pos[1]))

    async def click(self, node, kind, metadata, locator):
        """Revalidate on resume. A gesture interrupted before down has no side effects."""
        while True:
            await self.job.checkpoint()
            try:
                await node.scroll_into_view_if_needed(timeout=3500)
                point = await self.target(node, kind, metadata, locator)
                if point is None:
                    self.pointer.check()
                    await node.evaluate(
                        "n => n.scrollIntoView({block:'center',behavior:'instant'})"
                    )
                    await asyncio.sleep(0.06)
                    point = await self.target(node, kind, metadata, locator)
                if point is None:
                    raise Stopped("No unobstructed native click point.")

                async def verify():
                    await self.inspect()
                    if await self.target(node, kind, metadata, locator) != point:
                        raise Stopped("The control moved during pointer travel.")

                self.pointer.reset()
                await self.pointer.click(point, verify=verify)
                locator.trace[-1]["native"] = dict(self.pointer.stats)
                return
            except Takeover as exc:
                self.job.hold(exc)

    async def check_focus(self, node):
        # A Quartz post is asynchronous. Wait for confirmation without clicking twice.
        deadline = now() + 800
        while now() < deadline:
            deadline += await self.wait_safe()
            if await node.evaluate(
                "n => n === document.activeElement && document.hasFocus()"
            ):
                try:
                    self.pointer.check()
                    return
                except Takeover as exc:
                    self.job.hold(exc)
            await asyncio.sleep(0.016)
        raise Stopped("Native search field did not receive focus.")

    async def wait_safe(self):
        start = now()
        await self.job.checkpoint()
        return now() - start

// This function runs in the main frame. All three locators use the same action boundary.
// No synthetic event handlers, DOM mutations, store-specific selectors or href templates.
function inspect(request, source) {
  const {kind, origin, mode} = request;
  if (location.origin !== origin) return null;
  const field = 'input[type="search"],input[type="text"],input:not([type])';
  const facet = 'a[href],label,summary,button,[role="link"],[role="button"],[role="tab"],' +
    '[role="option"],[role="radio"],[role="checkbox"],[aria-expanded],input[type="radio"],input[type="checkbox"]';
  const selector = kind === "search" ? field : kind === "detail" ? "a[href]" : facet;
  const pool = Array.from(document.querySelectorAll(selector));
  const plain = s => (s || "").normalize("NFKC").replace(/\s+/g, " ").trim();
  const unsafe = /\b(cart|checkout|wishlist|donate|delete|remove|subscribe|purchase|buy|logout|login|pay|download|upload|register|order|sign in|log in)\b/i;
  function describe(e, index) {
    if (!e || index < 0 || !e.isConnected || !e.getClientRects().length ||
        e.closest('[inert],[hidden],[aria-hidden="true"],[aria-disabled="true"]') ||
        e.matches(":disabled") || e.hasAttribute("download")) return null;
    const box = e.getBoundingClientRect(), style = getComputedStyle(e);
    if (box.width < 2 || box.height < 2 || box.right < 0 || box.left >= innerWidth ||
        style.visibility !== "visible" || style.opacity === "0") return null;
    let text = plain(e.innerText), href = "";
    const firstLine = plain((e.innerText || "").trim().split("\n")[0]);
    if (kind === "search") {
      const form = e.form;
      if (e.readOnly || e.autocomplete === "one-time-code" || !form || form.method !== "get" ||
          (form.target && form.target !== "_self")) return null;
      const endpoint = new URL(form.action);
      if (endpoint.origin !== origin || endpoint.protocol !== "https:" || endpoint.username ||
          endpoint.password || unsafe.test(endpoint.pathname.replace(/[-_]/g, " "))) return null;
      // Enter may activate a submit control whose overrides take precedence over the form.
      for (const control of form.elements) {
        if (control.matches('input[type="password"],input[type="file"],[formaction],[formmethod],[formtarget]')) return null;
      }
      text = plain(e.placeholder);
      const hints = [e.type, text, e.name, e.id, e.getAttribute("aria-label"), form.getAttribute("role"),
        new URL(form.action).pathname, ...Array.from(e.labels || [], x => x.innerText)].join(" ");
      if (!/search|find|query|搜索|搜尋|\bq\b/i.test(hints)) return null;
      href = form.action;
    } else {
      if (e.matches("a[href]")) {
        if (!(e instanceof HTMLAnchorElement)) return null;
        const u = new URL(e.href);
        if (u.origin !== origin || u.protocol !== "https:" || u.username || u.password ||
            unsafe.test(u.pathname.replace(/[-_]/g, " ")) || e.target && e.target !== "_self") return null;
        href = u.href;
      }
      if (kind === "detail" && !href) return null;
      if (e.matches("button") && e.form && e.type === "submit") return null;
      if (e.matches("label") && e.control && !e.control.matches('input[type="radio"],input[type="checkbox"]')) return null;
      if (unsafe.test([text,e.getAttribute("aria-label"),e.title].join(" "))) return null;
    }
    if (text.length > 320) return null;
    const selected = e.matches(":checked") || e.control?.checked ||
      ["aria-selected", "aria-checked", "aria-pressed", "aria-expanded"].some(k => e.getAttribute(k) === "true") ||
      !!e.querySelector('input:checked');
    return {index, text, href, tag:e.localName, selected:!!selected, firstLine};
  }
  if (mode === "list") return pool.map(describe).filter(Boolean);
  if (mode === "ready") {
    // Preserve all matches for ambiguity detection, including controls still busy or covered.
    return pool.map(describe).filter(Boolean).map(row => {
      const e = pool[row.index], b = e.getBoundingClientRect();
      const x = (Math.max(0,b.left) + Math.min(innerWidth,b.right)) / 2;
      const y = (Math.max(0,b.top) + Math.min(innerHeight,b.bottom)) / 2;
      const hit = document.elementFromPoint(x,y);
      row.actionable = !!hit && e.contains(hit) && !e.closest('[aria-busy="true"]') &&
        getComputedStyle(e).pointerEvents !== "none";
      return row;
    });
  }
  if (mode === "filled") {
    const current = describe(source, pool.indexOf(source));
    return !!current && current.href === request.action && source.value === request.query;
  }
  if (mode === "element") {
    const e = pool[request.index];
    const meta = describe(e,request.index);
    if (!meta || ["href","tag","text","selected","firstLine"].some(k => meta[k] !== request.expected[k])) return null;
    return e;
  }
  const node = mode === "point" ? document.elementFromPoint(request.x,request.y) : source;
  const element = node?.closest?.(selector);
  return describe(element,pool.indexOf(element));
}

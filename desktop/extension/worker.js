// The worker uses only the search and optional product tabs it creates for the task.
// No content scripts run on unrelated pages. There is no page-to-host API.
const HOST = "lab.reflexlab.desktop";
let port, task, connecting = false, retries = 0;
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

function attach() {
  if (port || connecting) return;
  connecting = true;
  const channel = chrome.runtime.connectNative(HOST);
  port = channel;
  connecting = false;
  channel.onDisconnect.addListener(() => {
    const reason = chrome.runtime.lastError?.message || "Desktop disconnected";
    if (port !== channel) return;
    discard(task);
    port = task = null;
    chrome.action.setTitle({title: reason + ". Click to reconnect."});
    chrome.action.setBadgeText({text: "!"});
    if (retries++ < 3) setTimeout(attach, 2000);
  });
  channel.onMessage.addListener(cmd => {
    if (channel !== port) return;
    retries = 0;
    chrome.action.setBadgeText({text: cmd.phase === "paused" ? "II" : cmd.phase === "running" ? String(cmd.index + 1) : ""});
    chrome.action.setTitle({title: "ReflexLab · " + cmd.phase});
    if (cmd.phase !== "running" || task?.id !== cmd.id) discard(task);
    if (cmd.phase === "idle") { task = null; return; }
    if (task?.id !== cmd.id) task = {id: cmd.id, tab: null, sent: -1};
    task.phase = cmd.phase;
    task.index = cmd.index;
    if (cmd.phase === "running" && task.sent !== cmd.index) {
      task.sent = cmd.index;
      run(task, cmd, channel);
    }
  });
}
chrome.tabs.onActivated?.addListener(({tabId}) => {
  if (task?.preview?.tab === tabId) task.preview.claimed = true;
});
chrome.runtime.onStartup.addListener(attach);
chrome.runtime.onInstalled.addListener(attach);
chrome.action.onClicked.addListener(attach);
attach();

// Runs in an isolated world, in the top frame of the task tab only.
function inspect(cmd, mode) {
  const apple = cmd.site === "apple-us";
  const origin = apple ? "https://www.apple.com" : "https://www.sanmin.com.tw";
  if (location.origin !== origin) return {error: "tab"};
  const url = new URL(location.href);
  const plain = s => s.normalize("NFKC").replace(/\s+/g, " ").trim();
  const visible = e => e.getClientRects().length && getComputedStyle(e).visibility === "visible";
  const all = sel => Array.from(document.querySelectorAll(sel)).filter(visible);
  const stripped = url.origin + url.pathname;
  if (mode === "detail") {
    if (stripped.replace(/\/$/, "") !== cmd.target.replace(/\/$/, "")) return null;
    const headers = all("h1").map(e => plain(e.innerText)).filter(Boolean);
    const title = headers.find(s => s.toLowerCase() === cmd.title.toLowerCase());
    return title ? {title, url: stripped} : null;
  }
  const search = new URL(cmd.search);
  const matches = apple ?
    url.pathname.replace(/^\/us\//, "/").toLowerCase() === search.pathname.replace(/^\/us\//, "/").toLowerCase() :
    url.pathname === "/search" && url.searchParams.get("k") === search.searchParams.get("k");
  if (!matches) return null;
  const category = cmd.category;
  const controls = apple ? all('button[role="tab"]') : all(".Facets.商品類型 a");
  const label = e => plain((e.querySelector(".text") || e).innerText).replace(/\s*\(\d+\)$/, "");
  const categories = [...new Set(controls.map(label).filter(Boolean))].slice(0, 24);
  const target = controls.find(e => label(e) === category);
  // Report the actual location, dropping tracking parameters before the local handoff.
  const observed = apple ? stripped : stripped + "?k=" + encodeURIComponent(url.searchParams.get("k"));
  if (mode === "search") return categories.length ? {url: observed, categories} : null;
  if (mode === "choose") {
    if (!target) return null;
    if (apple) {
      if (category !== "Accessories") return {error: "changed"};
      if (target.getAttribute("aria-selected") !== "true") target.click();
      return {clicked: true};
    }
    const href = new URL(target.href);
    if (href.origin !== origin || href.pathname !== "/search" ||
        href.searchParams.get("pt") !== cmd.code || href.searchParams.get("k") !== search.searchParams.get("k")) {
      return {error: "changed"};
    }
    return {destination: cmd.search + "&pt=" + encodeURIComponent(cmd.code)};
  }
  const selected = apple ? target?.getAttribute("aria-selected") === "true" :
    url.searchParams.get("pt") === cmd.code && all(".Facets.商品類型 .active a").some(el => label(el) === category);
  if (!selected) return null;
  const result = [];
  const seen = new Set();
  const anchors = apple ? '.rf-accessories-section-results .rf-producttile-name a[href*="/shop/product/"]' :
    '.ProductView .sProduct .Title a[href^="/product/index/"]';
  for (const a of all(anchors)) {
    const u = new URL(a.href);
    const title = plain((apple ? a : a.querySelector("h3"))?.innerText || "");
    if (u.origin !== origin || !title || seen.has(u.pathname)) continue;
    if (apple ? !u.pathname.startsWith("/shop/product/") : !/^\/product\/index\/\d+$/.test(u.pathname)) continue;
    seen.add(u.pathname);
    result.push({title, url: origin + u.pathname});
    if (result.length >= 10) break;
  }
  if (!result.length || (result.length < cmd.position && document.readyState === "loading")) return null;
  if (mode === "recheck") {
    const item = result[cmd.position - 1];
    return item?.url === cmd.target && item.title === cmd.title ? {verified: true} : {error: "changed"};
  }
  const page = apple ? observed : observed + "&pt=" + encodeURIComponent(url.searchParams.get("pt"));
  return {url: page, selected: category, products: result};
}

// Only for explicit Apple accessory requests in the dedicated testing profile.
// A prediction never supplies a receipt, triggers a click or overrides the visible list.
const STORE = "https://www.apple.com";
const MAX_BYTES = 1024 * 1024;

function predictedItem(data, position) {
  const group = data?.body?.results?.accessories?.accessories;
  const items = group?.tiles?.items;
  if (String(data?.head?.status) !== "200" || data.body.pageNumber !== 1 ||
      group?.type !== "accessories" || group.hasResults !== true ||
      !Array.isArray(items) || items.length < position || items.length > 100 ||
      !Number.isInteger(position) || position < 1 || position > 10) return null;
  const seen = new Set();
  for (let i = 0; i < position; i++) {
    const row = items[i], raw = row?.value?.link?.url, title = row?.value?.title;
    if (row?.index !== i || row.position !== i + 1 ||
        typeof raw !== "string" || raw.length > 2048 ||
        typeof title !== "string" || !title.trim() || title.length > 280) return null;
    // A relative path from the public results schema, with tracking discarded.
    const path = raw.split(/[?#]/, 1)[0];
    if (!/^\/shop\/product\/[a-z0-9_-]+(?:\/[a-z0-9_-]+)*\/?$/i.test(path) ||
        /\b(?:cart|checkout|account|login|logout|add|buy|delete|order|pay|subscribe)\b/i.test(path) ||
        seen.has(path)) return null;
    seen.add(path);
    if (i + 1 === position) {
      return {url: STORE + path, title: title.normalize("NFKC").replace(/\s+/g, " ").trim()};
    }
  }
  return null;
}

async function readCatalog(query, position, signal) {
  const endpoint = STORE + "/shop/searchresults/internalmvc?find=" +
    encodeURIComponent(query) + "&src=aos&tab=accessories";
  const response = await fetch(endpoint, {
    credentials: "omit", redirect: "error", referrerPolicy: "no-referrer",
    headers: {Accept: "application/json"}, signal,
  });
  if (response.status !== 200 || !/^application\/json\b/i.test(response.headers.get("content-type")) ||
      Number(response.headers.get("content-length")) > MAX_BYTES || !response.body) return null;
  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", {fatal: true});
  let text = "", bytes = 0;
  try {
    for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      bytes += value.byteLength;
      if (bytes > MAX_BYTES) return null;
      text += decoder.decode(value, {stream: true});
    }
    return predictedItem(JSON.parse(text + decoder.decode()), position);
  } finally {
    reader.cancel().catch(() => {});
  }
}

function ownedPreview(p, tab) {
  return tab && tab.id === p.tab && tab.windowId === p.window &&
    tab.openerTabId === p.parent && !tab.active && !tab.pinned && !p.claimed &&
    (tab.pendingUrl || tab.url) === p.item.url;
}

function discard(job) {
  const p = job?.preview;
  if (!p) return;
  p.cancelled = true;
  p.controller.abort();
  if (p.tab == null || p.claimed || p.closing) return;
  p.closing = true;
  // Leave user-activated, repurposed or moved tabs alone.
  chrome.tabs.get(p.tab).then(tab => {
    if (ownedPreview(p, tab)) return chrome.tabs.remove(tab.id);
  }).catch(() => {});
}

async function prepare(job, cmd, opening, started) {
  const p = job.preview = {
    controller: new AbortController(), started, stats: {catalog_requested: 1},
  };
  const allowed = () => task === job && !p.cancelled && job.phase === "running" && job.index < 2;
  const timer = setTimeout(() => p.controller.abort(), 4000);
  try {
    p.item = await readCatalog(cmd.catalogQuery, cmd.position, p.controller.signal);
    p.stats.catalog_ms = performance.now() - started;
    p.stats.catalog_resolved = Number(!!p.item);
    if (!p.item || !allowed()) return;
    const source = await opening;
    if (!allowed()) return;
    const parent = await chrome.tabs.get(source.id);
    if (!allowed() || !parent.active || parent.windowId !== source.windowId) return;
    const current = parent.pendingUrl || parent.url;
    if (current && current !== "about:blank" && !sameSearch(current, cmd.search)) return;
    p.parent = source.id;
    p.window = source.windowId;
    p.stats.preview_start_ms = performance.now() - started;
    const tab = await chrome.tabs.create({
      active: false, windowId: p.window, openerTabId: p.parent, url: p.item.url,
    });
    p.tab = tab.id;
    if (!allowed()) discard(job);
  } catch {
    p.stats.catalog_unavailable = 1;
  } finally {
    clearTimeout(timer);
    p.controller.abort();
  }
}

function sameSearch(value, expected) {
  const current = new URL(value);
  const path = url => url.pathname.replace(/^\/us\//, "/").toLowerCase();
  return current.origin === STORE && path(current) === path(new URL(expected));
}

async function promote(job, cmd, timing, active) {
  const p = job.preview;
  if (!p) return false;
  Object.assign(timing, p.stats);
  timing.preview_reused = 0;
  timing.catalog_match = Number(p.item?.url === cmd.target && p.item.title === cmd.title);
  if (!timing.catalog_match || p.tab == null || p.cancelled) return false;
  const [origin, tab] = await Promise.all([job.tab, p.tab].map(id => chrome.tabs.get(id).catch(() => null)));
  if (!origin?.active || !sameSearch(origin.pendingUrl || origin.url || "about:blank", cmd.search)) {
    throw Error("tab");
  }
  if (!ownedPreview(p, tab) || !active() || p.cancelled || job.phase !== "running") return false;
  p.claimed = true;
  const start = performance.now();
  timing.preview_lead_ms = start - p.started - p.stats.preview_start_ms;
  const selected = await chrome.tabs.update(p.tab, {active: true}).catch(() => null);
  if (!selected?.active) return false;
  job.tab = selected.id;
  timing.preview_reused = 1;
  timing.promote_ms = performance.now() - start;
  return true;
}

async function run(job, cmd, channel) {
  const active = () => task === job && job.index === cmd.index && port === channel;
  const ready = async () => {
    while (active() && job.phase === "paused") await delay(80);
    if (!active()) throw Error("cancelled");
  };
  const timing = {format: 4, checks: 0};
  const zero = performance.now();
  const send = data => {
    if (active()) channel.postMessage({id: cmd.id, index: cmd.index, timing, ...data});
  };
  const apple = cmd.site === "apple-us";
  const prefix = apple ? "https://www.apple.com" : "https://www.sanmin.com.tw";
  async function observe(mode) {
    let elapsed = 0;
    while (elapsed < 75000) {
      await ready();
      const begin = performance.now();
      const tab = await chrome.tabs.get(job.tab).catch(() => null);
      if (!tab) throw Error("tab");
      if (tab.url && tab.url !== "about:blank" && !tab.url.startsWith(prefix + "/")) throw Error("tab");
      if (tab.url?.startsWith(prefix + "/")) {
        await ready();
        const url = new URL(tab.url);
        const navigated = mode === "detail" ? (url.origin + url.pathname).replace(/\/$/, "") === cmd.target.replace(/\/$/, "") :
          mode === "filter" && !apple ? url.searchParams.get("pt") === cmd.code :
          mode === "search" || (mode === "filter" && apple);
        // Chrome can still report the previous document while the next response is pending.
        // Inspect it only for a pre-action check, never while waiting for the new page.
        if (!navigated && mode !== "choose" && mode !== "recheck") {
          await delay(110);
          elapsed += performance.now() - begin;
          continue;
        }
        if (navigated && timing.location_ms === undefined) timing.location_ms = performance.now() - zero;
        let result;
        timing.checks++;
        try {
          const frames = await chrome.scripting.executeScript({
            target: {tabId: job.tab}, func: inspect, args: [cmd, mode], injectImmediately: true,
          });
          result = frames[0]?.result;
          if (navigated && timing.inspection_ms === undefined) timing.inspection_ms = performance.now() - zero;
          if (navigated && result && !result.error) {
            timing.verified_ms = performance.now() - zero;
            if (!(apple && mode === "filter")) {
              const page = await chrome.scripting.executeScript({
                target: {tabId: job.tab}, injectImmediately: true, func: () => {
                  const nav = performance.getEntriesByType("navigation")[0];
                  return {page_age_ms: performance.now(), response_start_ms: nav?.responseStart,
                          response_end_ms: nav?.responseEnd, interactive_ms: nav?.domInteractive};
                }
              }).catch(() => []);
              Object.assign(timing, page[0]?.result || {});
            }
          }
        } catch (e) {
          if (mode === "choose") throw Error("changed");
          if (/permission|cannot access/i.test(e.message)) throw Error("permission");
        }
        if (result?.error) throw Error(result.error);
        if (result) return result;
        if (mode === "choose" || mode === "recheck") throw Error("changed");
      } else if (tab.status === "complete" && !tab.url) {
        throw Error("permission");
      }
      await delay(110);
      elapsed += performance.now() - begin;
    }
    throw Error("timeout");
  }
  try {
    await ready();
    if (cmd.index === 0) {
      if (!cmd.search.startsWith(prefix + (apple ? "/us/search/" : "/search?k="))) throw Error("changed");
      const opening = chrome.tabs.create({url: cmd.search, active: true});
      if (apple && cmd.category === "Accessories" && typeof cmd.catalogQuery === "string" &&
          cmd.catalogQuery.length > 0 && cmd.catalogQuery.length <= 128 &&
          cmd.search === STORE + "/us/search/" + encodeURIComponent(cmd.catalogQuery).replace(/[!'()*]/g,
            c => "%" + c.charCodeAt(0).toString(16).toUpperCase())) {
        prepare(job, cmd, opening, zero);
      }
      job.tab = (await opening).id;
      send({observation: await observe("search")});
    } else if (cmd.index === 1) {
      const chosen = await observe("choose");
      if (chosen.destination) {
        await ready();
        await chrome.tabs.update(job.tab, {url: chosen.destination});
      }
      send({observation: await observe("filter")});
    } else if (cmd.index === 2) {
      if (!cmd.target.startsWith(prefix + (apple ? "/shop/product/" : "/product/index/"))) throw Error("changed");
      await observe("recheck");
      await ready();
      if (!await promote(job, cmd, timing, active)) {
        discard(job);
        await ready();
        await chrome.tabs.update(job.tab, {url: cmd.target});
      }
      send({observation: await observe("detail")});
    }
  } catch (e) {
    send({error: ["changed","tab","permission","timeout"].includes(e.message) ? e.message : "unavailable"});
  }
}

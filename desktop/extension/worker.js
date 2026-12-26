// This worker owns only the tab that it creates for the current task.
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

async function run(job, cmd, channel) {
  const active = () => task === job && job.index === cmd.index && port === channel;
  const ready = async () => {
    while (active() && job.phase === "paused") await delay(80);
    if (!active()) throw Error("cancelled");
  };
  const timing = {format: 2, checks: 0};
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
      const tab = await chrome.tabs.create({url: cmd.search, active: true});
      job.tab = tab.id;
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
      await chrome.tabs.update(job.tab, {url: cmd.target});
      send({observation: await observe("detail")});
    }
  } catch (e) {
    send({error: ["changed","tab","permission","timeout"].includes(e.message) ? e.message : "unavailable"});
  }
}

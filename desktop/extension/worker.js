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
    if (cmd.phase === "paused") task.pauses = (task.pauses || 0) + 1;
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
function inspect(cmd, mode, budget = 0) {
  const apple = cmd.site === "apple-us";
  const origin = apple ? "https://www.apple.com" : "https://www.sanmin.com.tw";
  function read() {
    if (location.origin !== origin) return {error: "tab"};
    const url = new URL(location.href);
    const plain = s => s.normalize("NFKC").replace(/\s+/g, " ").trim();
    const visible = e => e.getClientRects().length && getComputedStyle(e).visibility === "visible" &&
      !e.closest('[hidden],[inert],[aria-hidden="true"]');
    const busy = e => e.closest('[aria-busy="true"]');
    const usable = e => !busy(e) && !e.matches(':disabled,[aria-disabled="true"]') &&
      getComputedStyle(e).pointerEvents !== "none";
    const all = sel => Array.from(document.querySelectorAll(sel)).filter(visible);
    const stripped = url.origin + url.pathname;
    if (mode === "detail") {
      if (stripped.replace(/\/$/, "") !== cmd.target.replace(/\/$/, "")) return null;
      const headers = all("h1").filter(e => !busy(e)).map(e => plain(e.innerText)).filter(Boolean);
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
    const matching = controls.filter(e => label(e) === category);
    const target = matching[0];
    // Report the actual location, dropping tracking parameters before the local handoff.
    const observed = apple ? stripped : stripped + "?k=" + encodeURIComponent(url.searchParams.get("k"));
    if (mode === "search" && !cmd.needsFilter) {
      return controls.some(usable) && categories.length ? {url: observed, categories} : null;
    }
    if (matching.length > 1) return {error: "changed"};
    if (!target || !usable(target)) return null;
    if (mode === "search") return {url: observed, categories};
    if (mode === "choose") {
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
      if (u.username || u.password) return {error: "changed"};
      const title = plain((apple ? a : a.querySelector("h3"))?.innerText || "");
      if (u.origin !== origin) return {error: "changed"};
      if (apple ? !u.pathname.startsWith("/shop/product/") : !/^\/product\/index\/\d+$/.test(u.pathname)) return {error: "changed"};
      if (seen.has(u.pathname)) continue;
      // Never promote a later card past a visible placeholder or a disabled link.
      if (!title || !usable(a)) {
        if (result.length < cmd.position) return null;
        break;
      }
      seen.add(u.pathname);
      result.push({title, url: origin + u.pathname});
      if (result.length >= 10) break;
    }
    if (result.length < cmd.position) return null;
    if (mode === "recheck") {
      const item = result[cmd.position - 1];
      return item?.url === cmd.target && item.title === cmd.title ? {verified: true} : {error: "changed"};
    }
    const page = apple ? observed : observed + "&pt=" + encodeURIComponent(url.searchParams.get("pt"));
    return {url: page, selected: category, products: result};
  }

  // Click and pre-navigation recheck are single-shot. Only passive reads may repeat.
  if (!budget || mode === "choose" || mode === "recheck") return read();
  const started = performance.now();
  const stats = {dom_checks: 0, mutation_batches: 0, timer_wakes: 0};
  return new Promise((resolve, reject) => {
    let finished = false, wake, guard, deadline;
    const observer = new MutationObserver(() => {
      if (wake !== undefined) return;
      stats.mutation_batches++;
      wake = setTimeout(check, 0);
    });
    function done(value, error) {
      if (finished) return;
      finished = true;
      observer.disconnect();
      clearTimeout(guard);
      clearTimeout(wake);
      clearTimeout(deadline);
      document.removeEventListener("readystatechange", check);
      window.removeEventListener("pagehide", leave);
      if (error) return reject(error);
      stats.dom_wait_ms = performance.now() - started;
      if (value && !value.error) {
        const nav = performance.getEntriesByType("navigation")[0];
        stats.before_load = Number(document.readyState !== "complete");
        if (!(apple && mode === "filter")) {
          Object.assign(stats, {page_age_ms: performance.now(), response_start_ms: nav?.responseStart,
            response_end_ms: nav?.responseEnd, interactive_ms: nav?.domInteractive});
        }
      }
      resolve({value, stats});
    }
    function leave() { done(null); }
    function check() {
      if (finished) return;
      clearTimeout(wake);
      wake = undefined;
      try {
        stats.dom_checks++;
        const value = read();
        if (value) return done(value);
      } catch (error) {
        return done(null, error);
      }
      // Layout can change with no mutation (e.g. a stylesheet becomes available).
      if (guard === undefined) guard = setTimeout(() => {
        guard = undefined;
        stats.timer_wakes++;
        check();
      }, 180);
    }
    observer.observe(document, {subtree: true, childList: true, characterData: true,
      attributes: true, attributeFilter: ["aria-selected", "aria-hidden", "aria-disabled",
        "aria-busy", "disabled", "inert", "hidden", "href", "class", "style", "role"]});
    document.addEventListener("readystatechange", check);
    window.addEventListener("pagehide", leave);
    deadline = setTimeout(leave, budget);
    check();
  });
}

// Request at most one public product as the host validates the filtered list.
// Ignore its contents. Navigation still needs a fresh position, path and title check.
function warmProduct(cmd, target) {
  const apple = cmd.site === "apple-us";
  const origin = apple ? "https://www.apple.com" : "https://www.sanmin.com.tw";
  if (location.origin !== origin || !target || target.length > 2048) return false;
  const page = new URL(location.href);
  const search = new URL(cmd.search);
  if (apple ? page.pathname.replace(/^\/us\//, "/").toLowerCase() !==
      search.pathname.replace(/^\/us\//, "/").toLowerCase() :
      page.pathname !== "/search" || page.searchParams.get("k") !== search.searchParams.get("k") ||
        page.searchParams.get("pt") !== cmd.code) return false;
  const url = new URL(target);
  const path = url.pathname;
  if (target !== origin + path || url.origin !== origin ||
      (apple ? !/^\/shop\/product\/[a-zA-Z0-9_-]+(?:\/[a-zA-Z0-9_-]+)*\/?$/.test(path) :
        !/^\/product\/index\/\d+$/.test(path))) return false;
  if (/\b(?:cart|checkout|account|login|logout|add|buy|delete|order|pay|subscribe)\b/i.test(path)) return false;
  try {
    fetch(target, {mode: "same-origin", credentials: "omit", redirect: "error",
      referrerPolicy: "no-referrer", priority: "low", signal: AbortSignal.timeout(3500)})
      .catch(() => {});
    return true;
  } catch {
    return false;
  }
}

// Listen only while a task is waiting for Chrome to commit a navigation.
function navigationSignal(id, timeout = 100) {
  let finish;
  const promise = new Promise(resolve => {
    const changed = (tabId, info) => {
      if (tabId === id && (info.status || info.url)) finish(true);
    };
    const fallback = setTimeout(() => finish(false), timeout);
    finish = signal => {
      clearTimeout(fallback);
      chrome.tabs.onUpdated.removeListener(changed);
      resolve(signal);
    };
    chrome.tabs.onUpdated.addListener(changed);
  });
  return {promise, cancel: () => finish(false)};
}

async function run(job, cmd, channel) {
  const active = () => task === job && job.index === cmd.index && port === channel;
  const ready = async () => {
    while (active() && job.phase === "paused") await delay(80);
    if (!active()) throw Error("cancelled");
  };
  const timing = {format: 3, checks: 0, navigation_wakes: 0};
  const zero = performance.now();
  const send = data => {
    if (active()) channel.postMessage({id: cmd.id, index: cmd.index, timing, ...data});
  };
  const apple = cmd.site === "apple-us";
  const prefix = apple ? "https://www.apple.com" : "https://www.sanmin.com.tw";
  const execute = (func, args) => chrome.scripting.executeScript({
    target: {tabId: job.tab}, func, args, injectImmediately: true,
  });
  async function observe(mode) {
    const passive = mode !== "choose" && mode !== "recheck";
    let elapsed = 0;
    while (elapsed < 75000) {
      await ready();
      const begin = performance.now();
      const pauses = job.pauses;
      // Subscribe before reading the tab, so a fast commit cannot be missed.
      const signal = navigationSignal(job.tab);
      try {
        const tab = await chrome.tabs.get(job.tab).catch(() => null);
        if (!tab) throw Error("tab");
        if (tab.url && tab.url !== "about:blank" && !tab.url.startsWith(prefix + "/")) throw Error("tab");
        if (tab.status === "complete" && !tab.url && !tab.pendingUrl) throw Error("permission");
        const url = tab.url?.startsWith(prefix + "/") ? new URL(tab.url) : null;
        const arrived = url && (mode === "detail" ?
          (url.origin + url.pathname).replace(/\/$/, "") === cmd.target.replace(/\/$/, "") :
          mode !== "filter" || apple || url.searchParams.get("pt") === cmd.code);
        if (!arrived) {
          if (await signal.promise) timing.navigation_wakes++;
          continue;
        }
      } finally {
        signal.cancel();
        elapsed += performance.now() - begin;
      }
      if (passive) timing.location_ms ??= performance.now() - zero;
      await ready();
      const sent = performance.now();
      let frame, errorPage = false;
      timing.checks++;
      try {
        [frame] = await execute(inspect, [cmd, mode, passive ? 1200 : 0]);
      } catch (error) {
        if (!passive) throw Error("changed");
        if (/permission|cannot access/i.test(error.message)) throw Error("permission");
        errorPage = /showing error page/i.test(error.message);
      }
      if (passive && !frame?.result) {
        // A committed URL can still be Chrome's own error document. There is no
        // store DOM to inspect until the tab changes. Never reload it ourselves.
        timing.document_retries = (timing.document_retries || 0) + 1;
        if (await navigationSignal(job.tab, errorPage ? 1500 : 80).promise) {
          timing.navigation_wakes++;
        }
        elapsed += performance.now() - sent;
        continue;
      }
      elapsed += performance.now() - sent;
      if (!active()) throw Error("cancelled");
      if (passive && pauses !== job.pauses) continue;
      let result = frame?.result;
      if (passive) {
        timing.inspection_ms ??= sent - zero;
        const {stats, value} = result;
        for (const [key, n] of Object.entries(stats)) {
          if (typeof n === "number") timing[key] = (timing[key] || 0) + n;
        }
        result = value;
        if (result && !result.error) timing.verified_ms = performance.now() - zero;
      }
      if (result?.error) throw Error(result.error);
      if (result) return result;
      if (!passive) throw Error("changed");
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
      const observation = await observe("filter");
      if (active() && job.phase === "running" && cmd.preload) {
        const address = observation.products[cmd.position - 1].url;
        job.warm = {address, started: performance.now(), requested: false};
        execute(warmProduct, [cmd, address]).then(frames => {
          job.warm.requested = frames[0]?.result === true;
        }).catch(() => {});
        timing.preload_dispatched = 1;
      }
      send({observation});
    } else if (cmd.index === 2) {
      if (!cmd.target.startsWith(prefix + (apple ? "/shop/product/" : "/product/index/"))) throw Error("changed");
      let before;
      do {
        before = job.pauses;
        await observe("recheck");
        await ready();
      } while (before !== job.pauses);
      if (job.warm) {
        timing.preload_requested = Number(job.warm.requested);
        timing.preload_match = Number(job.warm.address === cmd.target);
        timing.preload_lead_ms = performance.now() - job.warm.started;
      }
      await chrome.tabs.update(job.tab, {url: cmd.target});
      send({observation: await observe("detail")});
    }
  } catch (e) {
    send({error: ["changed","tab","permission","timeout"].includes(e.message) ? e.message : "unavailable"});
  }
}

// Run the actual MV3 worker in a local, deterministic Chrome stub. No browser or network needed.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {test} = require("node:test");
const vm = require("node:vm");

const code = fs.readFileSync(require.resolve("../desktop/extension/worker.js"), "utf8");
const search = "https://www.sanmin.com.tw/search?k=Python";
const second = "https://www.sanmin.com.tw/product/index/12";
const plan = {
  id: "job", phase: "running", index: 0, site: "sanmin", search,
  code: "t", category: "繁體書", position: 2, title: "Second", target: second,
};
const tick = () => new Promise(resolve => setImmediate(resolve));

function setup() {
  let dispatch;
  const sent = [], moves = [], checks = [], timers = [];
  const event = {addListener() {}};
  const listeners = new Set();
  const updated = {addListener: f => listeners.add(f), removeListener: f => listeners.delete(f)};
  const navigate = url => {
    tab.url = url;
    for (const f of [...listeners]) f(tab.id, {url});
  };
  const port = {
    onMessage: {addListener(f) { dispatch = f; }},
    onDisconnect: event,
    postMessage(value) { sent.push(value); },
  };
  const tab = {id: 1, url: search};
  const chrome = {
    runtime: {onStartup: event, onInstalled: event, connectNative: () => port},
    action: {onClicked: event, setBadgeText() {}, setTitle() {}},
    tabs: {
      onUpdated: updated,
      async create(options) { moves.push(options.url); return tab; },
      async get(id) { assert.equal(id, 1); return tab; },
      async update(id, options) { assert.equal(id, 1); moves.push(options.url); },
    },
    scripting: {
      async executeScript({func, args, target}) {
        assert.equal(target.tabId, tab.id);
        if (func.name === "warmProduct") {
          checks.push("preload");
          return [{result: true}];
        }
        const mode = args[1];
        checks.push(mode);
        const value = mode === "choose" ? {destination: search + "&pt=t"} :
          mode === "filter" ? {url: tab.url, products: [{}, {url: second}]} : {url: tab.url};
        return [{result: args[2] ? {value, stats: {dom_checks: 1}} : value}];
      },
    },
  };
  const env = vm.createContext({
    URL, chrome, performance, AbortSignal,
    setTimeout(fn) { timers.push(fn); return fn; },
    clearTimeout(fn) { const i = timers.indexOf(fn); if (i >= 0) timers.splice(i, 1); },
    getComputedStyle: () => ({visibility: "visible"}),
  });
  vm.runInContext(code, env);
  return {env, tab, moves, checks, sent, timers, listeners, navigate, send: fields => dispatch({...plan, ...fields})};
}

test("filter must be active and the requested item must still occupy its position", () => {
  const {env} = setup();
  const element = (innerText, href) => ({
    innerText, href, getClientRects: () => [1], querySelector: () => ({innerText}),
    closest: () => null, matches: () => false,
  });
  const category = element(plan.category, search + "&pt=t");
  const items = [element("First", second + "0"), element("Second", second)];
  let active = false;
  env.location = new URL(search + "&pt=t");
  env.document = {
    readyState: "complete",
    querySelectorAll(selector) {
      if (selector.includes(".active")) return active ? [category] : [];
      if (selector.includes(".Facets")) return [category];
      if (selector.startsWith(".ProductView ")) return items;
      return [];
    },
  };
  assert.equal(env.inspect(plan, "filter"), null);
  active = true;
  assert.equal(env.inspect(plan, "filter").products[1].title, "Second");
  assert.equal(env.inspect(plan, "recheck").verified, true);
  items.reverse();
  assert.equal(env.inspect(plan, "recheck").error, "changed");
});

test("do not inspect an old document while a category navigation is pending", async () => {
  const t = setup();
  t.send({});
  await tick();
  assert.equal(t.sent.length, 1);
  t.send({index: 1});
  await tick();
  assert.deepEqual(t.moves, [search, search + "&pt=t"]);
  assert.deepEqual(t.checks, ["search", "choose"]);
  assert.equal(t.listeners.size, 1);
  t.navigate(search + "&pt=t");
  await tick();
  assert.deepEqual(t.checks, ["search", "choose", "filter"]);
  assert.equal(t.sent.length, 2);
  assert.equal(t.sent[1].timing.navigation_wakes, 1);
  assert.equal(t.listeners.size, 0);
  assert.equal(t.timers.length, 0);
});

test("stop during a paused action discards the old job and never opens a detail page", async () => {
  const t = setup();
  t.send({});
  await tick();
  t.send({index: 2});
  t.send({index: 2, phase: "paused"});
  await tick();
  t.send({phase: "idle"});
  for (const resume of t.timers) resume();
  await tick();
  assert.deepEqual(t.moves, [search]);
  assert.equal(t.sent.length, 1);
});

test("a tab moved to another site is never inspected or reused", async () => {
  const t = setup();
  t.tab.url = "https://example.org/";
  t.send({});
  await tick();
  assert.equal(t.sent[0].error, "tab");
  assert.deepEqual(t.checks, []);
  assert.deepEqual(t.moves, [search]);
});

// A minimal page environment keeps mutation, navigation and fallback timing deterministic.
const apple = {
  ...plan, site: "apple-us", search: "https://www.apple.com/us/search/mac",
  category: "Accessories", position: 1, needsFilter: true, title: "Case",
  target: "https://www.apple.com/shop/product/P1/a/case",
};
function pageFixture() {
  const {env} = setup();
  const tags = new Map(), listeners = new Map(), pending = new Map();
  let notify, connected = false, clicks = 0;
  const tab = {
    disabled: true, selected: false, innerText: apple.category,
    getClientRects: () => [1], matches() { return this.disabled; },
    querySelector: () => null, closest: () => null,
    getAttribute() { return String(this.selected); },
    click() { clicks++; this.selected = true; },
  };
  tags.set('button[role="tab"]', [tab]);
  const events = {
    addEventListener(type, cb) { listeners.set(type, cb); },
    removeEventListener(type) { listeners.delete(type); },
  };
  Object.assign(env, {
    location: new URL(apple.search),
    document: {...events, readyState: "loading", querySelectorAll: sel =>
      tags.get(sel.startsWith(".rf-accessories") ? "cards" : sel) || []},
    window: events,
    setTimeout(cb, delay) { pending.set(cb, delay); return cb; },
    clearTimeout(cb) { pending.delete(cb); },
    MutationObserver: class {
      constructor(cb) { notify = cb; }
      observe() { connected = true; }
      disconnect() { connected = false; }
    },
  });
  function flush(ms) {
    const cb = [...pending].find(([, delay]) => delay === ms)?.[0];
    assert.ok(cb);
    pending.delete(cb);
    cb();
  }
  function closed() {
    assert.equal(connected, false);
    assert.equal(pending.size, 0);
    assert.equal(listeners.size, 0);
  }
  return {env, tab, tags, listeners, pending, flush, closed, clicks: () => clicks, notify: () => notify()};
}

test("coalesce mutations and wait for a usable category, even during initial parsing", async () => {
  const t = pageFixture();
  const read = t.env.inspect(apple, "search", 1200);
  assert.equal(t.env.inspect(apple, "choose"), null);
  assert.equal(t.clicks(), 0);
  t.tab.disabled = false;
  t.notify();
  t.notify();
  t.flush(0);
  const {value, stats} = await read;
  assert.equal(value.categories[0], "Accessories");
  assert.equal(stats.mutation_batches, 1);
  assert.equal(stats.dom_checks, 2);
  assert.equal(stats.before_load, 1);
  assert.equal(stats.timer_wakes, 0);
  t.closed();
  assert.equal(t.env.inspect(apple, "choose", 1200).clicked, true);
  assert.equal(t.clicks(), 1);
});

test("a timeout, layout wake or pagehide always detaches the observer", async () => {
  for (const cause of ["deadline", "layout", "hide"]) {
    const t = pageFixture();
    const read = t.env.inspect(apple, "search", 1200);
    if (cause === "hide") t.listeners.get("pagehide")();
    if (cause === "deadline") t.flush(1200);
    if (cause === "layout") {
      t.tab.disabled = false;
      t.flush(180);
    }
    const {value, stats} = await read;
    assert.equal(Boolean(value), cause === "layout");
    assert.equal(stats.timer_wakes, Number(cause === "layout"));
    t.closed();
  }
});

test("never skip an incomplete first card or accept a mismatched product heading", async () => {
  const t = pageFixture();
  t.tab.disabled = false;
  t.tab.selected = true;
  const first = {...t.tab, innerText: "", href: apple.target};
  const later = {...t.tab, innerText: "Later", href: apple.target + "-other"};
  t.tags.set("cards", [first, later]);
  const read = t.env.inspect(apple, "filter", 1200);
  first.innerText = "Case";
  t.notify();
  t.flush(0);
  const {value} = await read;
  assert.equal(value.products[0].url, apple.target);
  t.closed();
  t.tags.set("cards", [later, first]);
  assert.equal(t.env.inspect(apple, "recheck").error, "changed");
  t.env.location = new URL(apple.target);
  t.tags.set("h1", [later]);
  assert.equal(t.env.inspect(apple, "detail"), null);
  t.tags.set("h1", [first]);
  assert.equal(t.env.inspect(apple, "detail").title, "Case");
});

test("allow only a canonical anonymous product read and ignore failed warmups", async () => {
  const t = pageFixture();
  const hints = [];
  t.env.fetch = (url, flags) => { hints.push({url, flags}); return Promise.reject(Error("offline")); };
  for (const target of [
    "https://example.org/shop/product/P1", apple.target + "?track=1",
    apple.target + "#cart", apple.target + "/%2e%2e/x", apple.target + "/checkout",
    "https://www.apple.com/shop/bag", "https://www.apple.com/shop/product/../bag",
  ]) assert.equal(t.env.warmProduct(apple, target), false);
  assert.equal(t.env.warmProduct(apple, apple.target), true);
  t.env.location = new URL(search + "&pt=t");
  assert.equal(t.env.warmProduct(apple, apple.target), false);
  assert.equal(t.env.warmProduct(plan, second), true);
  t.env.location = new URL(search);
  assert.equal(t.env.warmProduct(plan, second), false);
  await tick();
  assert.equal(hints.length, 2);
  for (const {flags} of hints) {
    assert.equal(flags.credentials, "omit");
    assert.equal(flags.mode, "same-origin");
    assert.equal(flags.redirect, "error");
    assert.equal(flags.referrerPolicy, "no-referrer");
    assert.ok(flags.signal);
  }
});

test("on-demand warmup overlaps the receipt but cannot replace the position check", async () => {
  const t = setup();
  t.send({});
  await tick();
  t.send({index: 1, preload: true});
  await tick();
  t.navigate(search + "&pt=t");
  await tick();
  assert.equal(t.sent[1].timing.preload_dispatched, 1);
  assert.equal(t.moves.length, 2);
  t.send({index: 2});
  await tick();
  t.navigate(second);
  await tick();
  assert.deepEqual(t.checks, ["search", "choose", "filter", "preload", "recheck", "detail"]);
  assert.deepEqual(t.moves, [search, search + "&pt=t", second]);
  assert.equal(t.sent[2].timing.preload_requested, 1);
  assert.equal(t.sent[2].timing.preload_match, 1);
});

test("a Chrome error document waits for a new navigation, never an automatic reload", async () => {
  const t = setup();
  const api = t.env.chrome.scripting;
  const script = api.executeScript;
  let count = 0;
  api.executeScript = async request => {
    if (++count === 1) throw Error("Frame with ID 0 is showing error page");
    return script(request);
  };
  t.send({});
  await tick();
  assert.equal(t.sent.length, 0);
  assert.equal(t.listeners.size, 1);
  assert.equal(t.timers.length, 1);
  t.navigate(search);
  await tick();
  assert.equal(t.sent[0].timing.document_retries, 1);
  assert.equal(t.sent[0].timing.navigation_wakes, 1);
  assert.deepEqual(t.moves, [search]);
  assert.equal(t.listeners.size, 0);
  assert.equal(t.timers.length, 0);
});

test("discard a passive observation that straddles pause and resume", async () => {
  const t = setup();
  const api = t.env.chrome.scripting;
  const script = api.executeScript;
  let resolve;
  api.executeScript = request => new Promise(done => { resolve = done; });
  t.send({});
  await tick();
  t.send({phase: "paused"});
  api.executeScript = script;
  t.send({phase: "running"});
  resolve([{result: {value: {url: "stale"}, stats: {}}}]);
  await tick();
  assert.equal(t.sent.length, 1);
  assert.equal(t.sent[0].observation.url, search);
  assert.equal(t.sent[0].timing.checks, 2);
});

test("stopping a pending filter prevents late preload and host receipts", async () => {
  const t = setup();
  t.send({});
  await tick();
  t.send({index: 1, preload: true});
  await tick();
  t.send({phase: "idle"});
  t.navigate(search + "&pt=t");
  await tick();
  assert.deepEqual(t.checks, ["search", "choose"]);
  assert.equal(t.sent.length, 1);
  assert.equal(t.listeners.size, 0);
});

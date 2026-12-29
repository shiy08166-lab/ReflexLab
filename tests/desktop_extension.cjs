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
      async create(options) { moves.push(options.url); return tab; },
      async get(id) { assert.equal(id, 1); return tab; },
      async update(id, options) { assert.equal(id, 1); moves.push(options.url); },
    },
    scripting: {
      async executeScript({args, target}) {
        assert.equal(target.tabId, tab.id);
        if (!args) return [];
        const mode = args[1];
        checks.push(mode);
        return [{result: mode === "choose" ? {destination: search + "&pt=t"} : {url: tab.url}}];
      },
    },
  };
  const env = vm.createContext({
    URL, chrome, performance, AbortController, Response, TextDecoder,
    clearTimeout() {}, setTimeout: fn => timers.push(fn),
    getComputedStyle: () => ({visibility: "visible"}),
  });
  vm.runInContext(code, env);
  return {env, tab, moves, checks, sent, timers, send: fields => dispatch({...plan, ...fields})};
}

test("filter must be active and the requested item must still occupy its position", () => {
  const {env} = setup();
  const element = (innerText, href) => ({
    innerText, href, getClientRects: () => [1], querySelector: () => ({innerText}),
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
  t.tab.url = search + "&pt=t";
  t.timers.shift()();
  await tick();
  assert.deepEqual(t.checks, ["search", "choose", "filter"]);
  assert.equal(t.sent.length, 2);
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

const apple = {
  ...plan, site: "apple-us", search: "https://www.apple.com/us/search/iPhone",
  catalogQuery: "iPhone", category: "Accessories", position: 1,
  title: "Phone case", target: "https://www.apple.com/shop/product/P1/a/case",
};
const row = (n, address, title = "Phone case") => ({
  position: n, index: n - 1, value: {title, link: {url: address}},
});
const product = row(1, "/shop/product/P1/a/case?tracking=omit");
const catalog = (...items) => ({
  head: {status: "200"}, body: {pageNumber: 1, results: {accessories: {accessories: {
    type: "accessories", hasResults: true, tiles: {items},
  }}}},
});
const reply = data => new Response(JSON.stringify(data), {headers: {"Content-Type": "application/json; charset=utf-8"}});

test("network selection preserves the exact ordinal and rejects ambiguous or unsafe paths", () => {
  const {env} = setup();
  const item = env.predictedItem(catalog(product), 1);
  assert.equal(item.title, apple.title);
  assert.equal(item.url, apple.target);
  const next = row(2, "/shop/product/P2", "Second");
  assert.equal(env.predictedItem(catalog(product, next), 2).title, "Second");
  for (const path of ["https://example.org/product", "//www.apple.com/shop/product/P1",
    "/shop/product/bag/../a", "/shop/product/P%2Fitem", "/shop/product/x/checkout", "/cart"]) {
    assert.equal(env.predictedItem(catalog(row(1, path)), 1), null);
  }
  assert.equal(env.predictedItem(catalog(product, {...product, index: 1, position: 2}), 2), null);
  assert.equal(env.predictedItem(catalog(next), 1), null);
  assert.equal(env.predictedItem(catalog(product), 2), null);
  assert.equal(env.predictedItem({body: {}}, 1), null);
});

function shopping(response = async () => reply(catalog(product))) {
  const t = setup();
  const tabs = new Map(), requests = [], closed = [], focus = [], opens = [];
  const api = t.env.chrome.tabs;
  t.env.fetch = (...args) => { requests.push(args); return response(...args); };
  api.create = async opts => {
    opens.push(opts.url);
    const tab = {id: tabs.size + 1, windowId: 12, ...opts};
    tabs.set(tab.id, tab);
    return tab;
  };
  api.get = async id => tabs.get(id);
  api.update = async (id, opts) => {
    if (opts.url) opens.push(opts.url);
    if (opts.active) focus.push(id);
    return Object.assign(tabs.get(id), opts);
  };
  api.remove = async id => { closed.push(id); tabs.delete(id); };
  t.env.chrome.scripting.executeScript = async ({args, target}) => {
    if (!args) return [];
    t.checks.push([args[1], target.tabId]);
    return [{result: {url: tabs.get(target.tabId).url}}];
  };
  const step = async (index, extra) => {
    t.send({...apple, index, ...extra});
    await tick();
  };
  return {...t, tabs, requests, closed, focus, opens, step};
}

test("early GET has no credentials, keeps the real selection, and verifies in the promoted tab", async () => {
  const t = shopping();
  await t.step(0);
  assert.deepEqual(t.opens, [apple.search, apple.target]);
  assert.equal(t.requests.length, 1);
  const [url, opts] = t.requests[0];
  assert.equal(url, "https://www.apple.com/shop/searchresults/internalmvc?find=iPhone&src=aos&tab=accessories");
  assert.equal(opts.credentials, "omit");
  assert.equal(opts.redirect, "error");
  assert.equal(opts.referrerPolicy, "no-referrer");
  assert.equal(t.tabs.get(2).active, false);
  await t.step(1);
  await t.step(2);
  assert.deepEqual(t.checks, [["search", 1], ["choose", 1], ["filter", 1], ["recheck", 1], ["detail", 2]]);
  assert.deepEqual(t.focus, [2]);
  assert.equal(t.sent[2].timing.preview_reused, 1);
  assert.equal(t.sent[2].timing.catalog_match, 1);
  await t.step(2, {phase: "idle"});
  assert.deepEqual(t.closed, []);
});

test("a changed filtered result discards the hint and follows the verified DOM", async () => {
  const t = shopping();
  await t.step(0);
  await t.step(1);
  const target = "https://www.apple.com/shop/product/UPDATED";
  await t.step(2, {title: "Updated", target});
  assert.deepEqual(t.focus, []);
  assert.deepEqual(t.closed, [2]);
  assert.equal(t.opens.at(-1), target);
  assert.equal(t.sent[2].timing.preview_reused, 0);
  assert.deepEqual(t.checks.at(-1), ["detail", 1]);
});

test("unsupported, slow, oversized and failed responses never hold up navigation", async () => {
  for (const response of [
    async () => new Response("<html></html>"), async () => reply({}),
    async () => { throw Error("offline"); }, async () => new Promise(() => {}),
    async () => reply({large: "x".repeat(1024 * 1024)}),
  ]) {
    const t = shopping(response);
    await t.step(0);
    await t.step(1);
    await t.step(2);
    assert.deepEqual(t.opens, [apple.search, apple.target]);
    assert.equal(t.sent[2].timing.preview_reused, 0);
    assert.equal(t.requests[0][1].signal.aborted, true);
  }
});

test("pause cancels a late catalog reply and user-owned tabs survive cleanup", async () => {
  let resolve;
  const t = shopping(() => new Promise(done => { resolve = done; }));
  await t.step(0);
  await t.step(0, {phase: "paused"});
  resolve(reply(catalog(product)));
  await tick();
  assert.deepEqual(t.opens, [apple.search]);
  for (const state of [{active: true}, {pinned: true}, {windowId: 100}, {url: "https://example.org/"}]) {
    const changed = shopping();
    await changed.step(0);
    Object.assign(changed.tabs.get(2), state);
    await changed.step(0, {phase: "idle"});
    assert.deepEqual(changed.closed, []);
  }
});

test("missing permission or a query mismatch never starts speculative traffic", async () => {
  for (const catalogQuery of [undefined, "Other"]) {
    const t = shopping();
    await t.step(0, {catalogQuery});
    assert.equal(t.requests.length, 0);
  }
});

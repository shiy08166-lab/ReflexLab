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
    URL, chrome, performance, setTimeout: fn => timers.push(fn),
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

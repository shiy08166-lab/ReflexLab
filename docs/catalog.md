# Generic catalog locator

This experiment tests whether the same lookup code can complete a small browsing task on multiple public catalogs. The [Desktop alpha](desktop.md#named-catalog-results) exposes the locator to SwiftUI and MCP for three named catalogs. The command line below also accepts an explicit, trusted public starting page.

## Try a public search

Use Python 3.11+ and the web extra from a source checkout. A fresh browser window will open. The optional vision step requires macOS and Xcode Command Line Tools.

~~~sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[web]'
python -m playwright install chromium
python -m reflexlab.catalog --start https://www.gutenberg.org/ \
  --query austen --facet Authors --title "Austen, Jane" \
  --heading "Books by Austen, Jane" --vision --out reports/author.json
~~~

Omit `--vision` on other platforms. Use `--browser` to select a Chrome for Testing executable and `--group` if a filter panel needs opening. Each run requires an unused report path. Only use sites you trust with a public query and a visible GET search form. The search, filter and detail must stay on one HTTPS origin. The filter must change the URL and preserve the query. A site may append a single wildcard to the URL query if a visible text input in a GET form still shows the original word. The detail must have a matching link and a visible top-level heading.

The tool fills in a real search field and presses Enter, selects a facet and clicks the named result. It cannot handle every search widget, consent banner, redirect, selector, shadow root or challenge. The tool should stop when the result is ambiguous. Do not enter private information. Site scripts can change page behavior, so use public, read-only test tasks in a fresh browser. To cancel from the terminal, press Control + C.

## How a control is located

1. **DOM** checks the rendered labels of search inputs, links and filter controls. It accepts a visible first line for a multi-line label and ignores trailing result counts on facets. Distinct matches must point to one control or the same detail link.
2. **AX** asks Chromium for its accessibility tree when the DOM check cannot choose. A matching computed name and role must resolve to an eligible page element.
3. **Vision** uses local macOS Vision OCR after the earlier checks miss. It reads only a PNG of the tab viewport in memory. English text, a confidence check and a browser hit test are required. A recognized line alone cannot authorize a click.

All routes recheck the element before acting. The browser driver receives a starting URL and visible labels. There are no store-specific selectors, route tables or product URLs in the locator. Reports include step times, lookup attempts, selected routes and outcomes. They exclude page dumps, accessibility trees, cookies and screenshots.

## Adaptive waits

Add `--adaptive` to a catalog command to try the experimental path. Both the CLI and [prepared Desktop worker](desktop.md#named-catalog-results) keep the original behavior by default.

- While a page is changing, a temporary `MutationObserver` watches added or removed nodes, text and selected attributes. It batches wakeups on an animation frame. Navigation, DOM readiness and bounded timers also wake the worker. Each wakeup runs the usual checks again.
- During HTML parsing the worker can proceed when the next control is unambiguous, visible, enabled and unobstructed. A busy container blocks this shortcut. The URL, query and any required wildcard echo must still match. The actual interaction uses the normal DOM, AX and Vision lookup and browser actionability checks.
- Before selecting the filter, the worker can request one matching public item in parallel with the next action. It must find a unique link in the current results. Only simple same-origin HTTPS content paths qualify. Query strings, fragments, credentials, redirects and links with inline click handlers are excluded. The extra GET omits cookies and referrer and has a four-second timeout. It can consume bandwidth and may finish after a pause or cancellation. Use this option only on trusted public catalogs.

The worker checks the filter again before clicking. It locates the requested item afresh on the filtered page, clicks it and verifies the heading. The preview never supplies a destination or a substitute response. `lookup.readiness` records wake counts, early checks and the prefetch decision. A request alone cannot establish that the browser used cached data.

## Repeat the comparison tasks

The following structured commands supply the other two goals from the [original paired trials](benchmark.md#generic-catalog-comparison). Their results depend on live catalogs and may change. The CLI measures its own verification times. The comparison used a separate observer for both tools.

~~~sh
python -m reflexlab.catalog --start https://www.adafruit.com/ \
  --query keyboard --facet "Mechanical Keyboards" \
  --title "Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases" \
  --vision --out reports/keyboard.json

python -m reflexlab.catalog --start https://store.arduino.cc/search \
  --query uno --facet Board --title "Arduino Uno Rev3" \
  --vision --out reports/board.json
~~~

## Check all three routes offline

After installing the dependencies above, run this check on a Mac.

~~~sh
python scripts/smoke_catalog.py
~~~

The test intercepts all requests locally. It checks that a hidden field cannot confirm a wildcard and that a changed form or submit override blocks the search. Its search field has a DOM label, the facet has an accessible name and the last link contains a picture of text drawn on a canvas. A pass requires all three routes and the expected detail heading. The same check sends a natural-language goal through the MCP request handler and reads the desktop receipt from temporary storage. It leaves the installed app and user history untouched. The adaptive fixture holds the HTML parser open, covers a facet, changes a link and delays a speculative response until the filter request arrives. It checks that the preview omits cookies and referrer, and that the filtered link wins even if it changes. The fixture is separate from the live comparison.

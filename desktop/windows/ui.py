"""Small Windows control panel for the shared ReflexLab task engine."""

import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from desktop.windows import codex
from desktop.windows.host import mcp_command, register
from desktop.windows.hotkey import Hotkey
from desktop.windows.profiles import PRESETS, grant_request
from desktop.windows.strings import (
    LANGUAGES,
    STRINGS,
    remember_language,
    saved_language,
)
from reflexlab.desktop import LIVE
from reflexlab.live_models import configure
from reflexlab.models import Stopped
from reflexlab.trial_demo import local_demo

PAPER, INK, MUTED = "#f2f5fa", "#17253f", "#4b607d"
BLUE, TEAL = "#2257cd", "#06725b"


def theme(window):
    style = ttk.Style(window)
    style.theme_use("clam")
    face = "Segoe UI" if os.name == "nt" else "Helvetica"
    style.configure(".", font=(face, 10), foreground=INK, background="white")
    style.configure("Page.TFrame", background=PAPER)
    style.configure("Page.TLabel", background=PAPER, foreground=MUTED)
    style.configure("Brand.TLabel", background=PAPER, font=(face, 17, "bold"))
    style.configure("Title.TLabel", font=(face, 14, "bold"))
    style.configure("Note.TLabel", foreground=MUTED)
    style.configure("Value.TLabel", font=(face, 13, "bold"))
    style.configure(
        "TButton",
        padding=(12, 7),
        background="#e8effa",
        borderwidth=0,
        foreground="#183966",
        focusthickness=1,
        focuscolor=BLUE,
    )
    style.map(
        "TButton",
        background=[
            ("disabled", "#f1f3f6"),
            ("pressed", "#c8dafb"),
            ("active", "#d5e6ff"),
        ],
        foreground=[("disabled", "#7c8798")],
    )
    style.configure(
        "Primary.TButton", background=BLUE, foreground="white", focuscolor="white"
    )
    style.map(
        "Primary.TButton", background=[("disabled", "#e0e5ee"), ("active", "#143fa9")]
    )
    style.configure("TNotebook", background=PAPER, borderwidth=0, tabmargins=0)
    style.configure("TNotebook.Tab", padding=(18, 9), borderwidth=0)
    style.map(
        "TNotebook.Tab",
        padding=[("selected", (18, 9)), ("!selected", (18, 9))],
        foreground=[("selected", BLUE), ("!selected", MUTED)],
        background=[("selected", "white"), ("!selected", PAPER)],
    )
    for kind in ("TEntry", "TCombobox"):
        style.configure(kind, padding=6, fieldbackground="white", bordercolor="#c9d4e5")
        style.map(
            kind, fieldbackground=[("readonly", "white")], bordercolor=[("focus", BLUE)]
        )


class Panel:
    def __init__(self, window, engine, folder):
        self.window, self.engine, self.folder = window, engine, folder
        window.title("ReflexLab Desktop")
        if os.name == "nt":
            window.iconbitmap(str(Path(__file__).with_name("ReflexLab.ico")))
        theme(window)
        window.configure(background=PAPER)
        self.locale = saved_language(engine.root)
        self.translated = {}
        self.state = {}
        self.notice = ("", {})
        self.shortcut = Hotkey()
        self.shortcut_state = "ready"
        self.timer = None
        self.checking = False
        self.check_results = queue.SimpleQueue()
        self.diagnostics = ("unchecked",) * 3
        self._layout()
        self._translate()
        self.example("apple")
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind(
            "<Control-Return>",
            lambda event: self.start() if self.tabs.index("current") == 0 else None,
        )
        self.tick()

    @property
    def words(self):
        return STRINGS[self.locale]

    def label(self, parent, key, style="Note.TLabel"):
        widget = ttk.Label(parent, style=style, justify="left", anchor="w")
        self.translated[widget] = key
        return widget

    def paragraph(self, parent, key):
        line = self.label(parent, key)
        line.configure(wraplength=640)
        line.pack(anchor="w", fill="x", pady=(5, 9))
        line.bind(
            "<Configure>",
            lambda event: line.configure(wraplength=max(200, event.width - 4))
            if abs(line.winfo_pixels(line.cget("wraplength")) - event.width + 4) > 1
            else None,
        )
        return line

    def button(self, parent, key, callback, primary=False):
        widget = ttk.Button(
            parent, command=callback, style="Primary.TButton" if primary else "TButton"
        )
        self.translated[widget] = key
        widget.pack(side="left", padx=(0, 8))
        return widget

    def _layout(self):
        root = self.window
        header = ttk.Frame(root, style="Page.TFrame", padding=(22, 15, 22, 13))
        header.pack(fill="x")
        mark = tk.Canvas(
            header, bg="#103641", width=30, height=30, highlightthickness=0
        )
        mark.pack(side="left", padx=(0, 9))
        mark.create_polygon(
            3, 17, 16, 7, 15, 13, 27, 12, 14, 23, 15, 17, fill="#6cfac6"
        )
        ttk.Label(header, text="ReflexLab", style="Brand.TLabel").pack(side="left")
        self.chooser = ttk.Combobox(
            header, values=list(LANGUAGES.values()), width=12, state="readonly"
        )
        self.chooser.current(list(LANGUAGES).index(self.locale))
        self.chooser.pack(side="right")
        self.chooser.bind("<<ComboboxSelected>>", self.switch)
        self.connection = ttk.Label(header, style="Page.TLabel")
        self.connection.pack(side="right", padx=14)

        footer = ttk.Frame(root, style="Page.TFrame", padding=(22, 10, 22, 13))
        footer.pack(fill="x", side="bottom")
        self.hint = ttk.Label(footer, style="Page.TLabel")
        self.hint.pack(side="right", padx=(10, 0))
        self.message = ttk.Label(footer, style="Page.TLabel", wraplength=500)
        self.message.pack(side="left", fill="x", expand=True)
        self.message.bind(
            "<Configure>",
            lambda ev: self.message.configure(wraplength=max(ev.width - 4, 180))
            if abs(
                self.message.winfo_pixels(self.message.cget("wraplength"))
                - ev.width
                + 4
            )
            > 1
            else None,
        )
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(padx=18, fill="both", expand=True)
        self.pages = {}
        for key, build in (
            ("task", self._task),
            ("setup", self._setup),
            ("codexTab", self._codex),
            ("models", self._models),
        ):
            view = ttk.Frame(self.tabs, padding=(22, 18))
            self.pages[key] = view
            self.tabs.add(view)
            build(view)
        self.tabs.bind("<<NotebookTabChanged>>", lambda event: self.notify(""))

    def _task(self, page):
        self.label(page, "goal", "Title.TLabel").pack(anchor="w")
        self.paragraph(page, "scope")
        self.input = tk.Text(
            page,
            width=1,
            height=3,
            wrap="word",
            font=("Segoe UI", 12),
            relief="flat",
            background="#f8faff",
            foreground=INK,
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightcolor=BLUE,
            highlightbackground="#c9d4e5",
            undo=False,
        )
        self.input.pack(fill="x")
        self.input.bind(
            "<Tab>",
            lambda event: (event.widget.tk_focusNext().focus_set(), "break")[-1],
        )
        samples = ttk.Frame(page)
        samples.pack(fill="x", pady=(10, 19))
        self.label(samples, "examples").pack(side="left", padx=(0, 12))
        for site, name in (("apple", "Apple US"), ("sanmin", "Sanmin")):
            ttk.Button(samples, text=name, command=lambda s=site: self.example(s)).pack(
                side="left", padx=(0, 8)
            )
        actions = ttk.Frame(page)
        actions.pack(fill="x")
        self.launch = self.button(actions, "run", self.start, True)
        self.pause = self.button(actions, "pause", self.toggle_pause)
        self.stop = self.button(actions, "stop", lambda: self.control("stop"))
        self.demo = self.button(actions, "try", self.practice)
        ttk.Separator(page).pack(fill="x", pady=19)
        summary = ttk.Frame(page)
        summary.pack(fill="x")
        self.phase = ttk.Label(summary, style="Title.TLabel")
        self.phase.pack(side="left")
        self.button(summary, "reports", self.reports).pack_configure(
            side="right", padx=0
        )
        metrics = ttk.Frame(page)
        metrics.pack(fill="x", pady=(14, 10))
        self.metrics = {}
        for i, key in enumerate(("search", "filter", "open", "total")):
            metrics.columnconfigure(i, weight=1, uniform="metric")
            self.label(metrics, key).grid(column=i, row=0, sticky="w")
            value = ttk.Label(metrics, style="Value.TLabel")
            value.grid(column=i, row=1, sticky="w", pady=3)
            self.metrics[key] = value
        self.info = ttk.Label(
            page, style="Note.TLabel", wraplength=620, anchor="w", justify="left"
        )
        self.info.pack(fill="x")

    def _setup(self, page):
        self.label(page, "chromeSetup", "Title.TLabel").pack(anchor="w")
        self.paragraph(page, "step1")
        actions = ttk.Frame(page)
        actions.pack(fill="x", pady=(0, 12))
        self.button(actions, "register", lambda: self.connection_change(False), True)
        self.button(actions, "remove", lambda: self.connection_change(True))
        self.paragraph(page, "step2")
        self.button(
            ttk_row(page),
            "copyFolder",
            lambda: self.copy(str(self.folder / "extension")),
        )
        ttk.Separator(page).pack(fill="x", pady=18)
        self.label(page, "mcpSetup", "Title.TLabel").pack(anchor="w")
        self.paragraph(page, "afterChrome")
        links = ttk_row(page)
        self.button(links, "codexTab", lambda: self.tabs.select(self.pages["codexTab"]))
        self.button(links, "openChecklist", self.open_checklist)

    def open_checklist(self):
        try:
            path = self.folder / codex.CHECKLIST
            if not path.is_file():
                raise FileNotFoundError
            os.startfile(path)
        except (OSError, AttributeError):
            self.notify("checklistError")

    def _codex(self, page):
        self.label(page, "mcpSetup", "Title.TLabel").pack(anchor="w")
        self.paragraph(page, "mcpGuide")
        row = ttk_row(page)
        self.install = self.button(
            row, "addCodex", lambda: self.diagnose("install"), True
        )
        self.recheck = self.button(row, "checkMcp", self.diagnose)
        self.disconnect = self.button(row, "removeCodex", self.remove_codex)
        grid = ttk.Frame(page)
        grid.pack(fill="x", pady=(14, 8))
        grid.columnconfigure(1, weight=1)
        self.results = []
        for index, title in enumerate(("configTitle", "toolsTitle", "chromeTitle")):
            self.label(grid, title).grid(
                row=index, column=0, sticky="nw", padx=(0, 16), pady=5
            )
            value = ttk.Label(grid, wraplength=480, justify="left")
            value.grid(row=index, column=1, sticky="ew", pady=5)
            self.results.append(value)
        ttk.Separator(page).pack(fill="x", pady=8)
        self.paragraph(page, "agentGuide")
        links = ttk_row(page)
        self.button(
            links,
            "copyPrompt",
            lambda: self.copy(
                self.words["agentPrompt"] + "\n" + STRINGS["en"]["apple"]
            ),
        )
        self.button(links, "copyCommand", lambda: self.copy(mcp_command(self.folder)))

    def show_checks(self):
        for label, key in zip(self.results, self.diagnostics, strict=True):
            color = (
                TEAL
                if key in {"configured", "toolsReady", "connected"}
                else (
                    MUTED
                    if key
                    in {"checking", "unchecked", "configMissing", "configRemoved"}
                    else "#994119"
                )
            )
            label.configure(text=self.words[key], foreground=color)
        for button in (self.install, self.recheck, self.disconnect):
            button.state(["disabled" if self.checking else "!disabled"])

    def remove_codex(self):
        if messagebox.askokcancel(
            "ReflexLab", self.words["removeConfirm"], parent=self.window
        ):
            self.diagnose("remove")

    def diagnose(self, action="check"):
        if self.checking:
            return
        self.checking = True
        self.diagnostics = ("checking",) * 3
        self.show_checks()
        self.notify("checking")

        def run():
            try:
                result = codex.check(self.engine, self.folder, action)
            except Exception:
                # Never put provider/configuration values or subprocess errors into the UI.
                result = ("configError", "unchecked", "unchecked")
            self.check_results.put(result)

        threading.Thread(target=run, daemon=True).start()

    def _models(self, page):
        self.label(page, "optional", "Title.TLabel").pack(anchor="w")
        self.paragraph(page, "consent")
        grid = ttk.Frame(page)
        grid.pack(fill="x")
        self.fields = {}
        for col, (role, (url, model)) in enumerate(PRESETS.items()):
            grid.columnconfigure(col, weight=1, uniform="role")
            box = ttk.Frame(grid, padding=(10 if col else 0, 1, 0 if col else 10, 0))
            box.grid(column=col, row=0, sticky="nsew")
            box.columnconfigure(1, weight=1)
            self.label(box, role, "Value.TLabel").grid(
                column=0, row=0, columnspan=2, sticky="w", pady=(0, 4)
            )
            fields = [tk.StringVar(value=v) for v in (url, model, "")]
            self.fields[role] = fields
            for i, key in enumerate(("url", "model", "key")):
                self.label(box, key).grid(column=0, row=i + 1, sticky="w", padx=(0, 6))
                edit = ttk.Entry(
                    box,
                    textvariable=fields[i],
                    show="*" if i == 2 else "",
                    width=16,
                    exportselection=False,
                )
                edit.grid(column=1, row=i + 1, sticky="ew", pady=3)
            fields[0].trace_add("write", lambda *args, secret=fields[2]: secret.set(""))
        self.paragraph(page, "modelHelp")
        self.adaptive = tk.BooleanVar(value=True)
        option = ttk.Checkbutton(page, variable=self.adaptive)
        self.translated[option] = "adapt"
        option.pack(anchor="w", pady=(0, 10))
        row = ttk_row(page)
        self.client = ttk.Combobox(
            row, values=("Desktop", "Codex MCP"), state="readonly", width=12
        )
        self.client.current(0)
        self.client.pack(side="left", padx=(0, 10))
        self.arm = self.button(row, "authorize", lambda: self.grant(True), True)
        self.revoke = self.button(row, "revoke", lambda: self.grant(False))

    def _translate(self):
        for widget, key in self.translated.items():
            widget.configure(text=self.words[key])
        for key, page in self.pages.items():
            self.tabs.tab(page, text=self.words[key])
        self.show_checks()
        self.show_message()

    def switch(self, event=None):
        previous = self.words
        language = list(LANGUAGES)[self.chooser.current()]
        if language == self.locale:
            return
        self.locale = language
        self._translate()
        for name in ("apple", "sanmin"):
            if self.goal() == previous[name]:
                self.example(name)
                break
        self.render(self.state)
        try:
            remember_language(self.engine.root, language)
        except OSError:
            self.notify("busy")

    def goal(self):
        return self.input.get("1.0", "end-1c")

    def example(self, name):
        self.input.delete("1.0", "end")
        self.input.insert("1.0", self.words[name])
        self.notify("")

    def notify(self, key, **values):
        self.notice = (key, values)
        self.show_message()

    def show_message(self):
        key, values = self.notice
        if not key:
            key = "local"
            grant = self.state.get("model_ready")
            if grant:
                key, values = (
                    "granted",
                    {"client": "Desktop" if grant == "desktop" else "Codex MCP"},
                )
            elif self.state.get("phase") in LIVE and self.state.get("models"):
                key = "live"
        self.message.configure(text=self.words[key].format(**values))
        self.hint.configure(
            text=(self.words["shortcut"] + "   Ctrl+Alt+Space")
            if self.shortcut_state == "ready"
            else self.words["unavailable"]
        )

    def practice(self):
        self.notify("tested", **local_demo())

    def reports(self):
        try:
            folder = self.engine.root / "runs"
            folder.mkdir(exist_ok=True)
            os.startfile(folder)
        except (OSError, AttributeError):
            self.notify("busy")

    def connection_change(self, remove):
        try:
            register(self.engine, self.folder, remove=remove)
        except (OSError, Stopped, ValueError):
            self.notify("hostError")
        else:
            self.notify("removed" if remove else "registered")
            self.diagnostics = (*self.diagnostics[:2], "unchecked")
            self.show_checks()

    def copy(self, value):
        self.window.clipboard_clear()
        self.window.clipboard_append(value)
        self.notify("copied")

    def grant(self, allow):
        try:
            request = {"method": "revoke_models"}
            if allow:
                request = grant_request(
                    {
                        k: tuple(v.get() for v in fields)
                        for k, fields in self.fields.items()
                    },
                    client=("desktop", "mcp")[self.client.current()],
                    adaptive=self.adaptive.get(),
                )
            self.render(configure(self.engine, request))
            self.notify("")
        except (OSError, Stopped, ValueError):
            self.notify("badModels")
        finally:
            for fields in self.fields.values():
                fields[2].set("")

    def start(self):
        if self.state.get("phase") in LIVE:
            return
        if not self.state.get("connected"):
            self.notify("needsChrome")
            return
        live = self.state.get("model_ready") == "desktop"
        try:
            state = self.engine.request(
                "run", goal=self.goal(), models="live" if live else None
            )
            self.render(state)
            self.notify("")
        except Stopped:
            self.notify("badGoal" if self.engine.online() else "needsChrome")
        except (OSError, ValueError):
            self.notify("busy")

    def toggle_pause(self):
        self.control("resume" if self.state.get("phase") == "paused" else "pause")

    def control(self, verb):
        try:
            self.render(self.engine.request(verb, task_id=self.state.get("id")))
            self.notify("")
            return True
        except (OSError, Stopped, ValueError):
            self.notify("busy")
            return False

    def render(self, state):
        if self.state.get("connected") != state.get("connected") and self.diagnostics[
            -1
        ] in {"connected", "needsExtension"}:
            self.diagnostics = (*self.diagnostics[:2], "unchecked")
            if self.notice[0] == "codexReady":
                self.notice = ("", {})
            self.show_checks()
        self.state = state
        words = self.words
        phase = state.get("phase", "idle")
        running = phase in LIVE
        grant = state.get("model_ready")
        self.phase.configure(
            text=words[phase],
            foreground={"done": TEAL, "failed": "#ab302b"}.get(phase, INK),
        )
        self.connection.configure(
            text=words["connected" if state.get("connected") else "offline"],
            foreground=TEAL if state.get("connected") else MUTED,
        )
        self.launch.configure(text=words["live" if grant == "desktop" else "run"])
        self.pause.configure(text=words["resume" if phase == "paused" else "pause"])
        for widget, enabled in (
            (self.launch, not running),
            (self.pause, running),
            (self.stop, running),
            (self.arm, not running and not grant),
            (self.revoke, bool(grant)),
            (self.demo, not running),
        ):
            widget.state(["!disabled" if enabled else "disabled"])
        steps = state.get("steps", [])
        times = {step["action"]: step["elapsed_ms"] for step in steps}
        times["total"] = state.get("total_ms")
        for name, widget in self.metrics.items():
            value = times.get(name)
            widget.configure(text="—" if value is None else f"{value:,.1f} ms")
        detail = state.get("plan", {}).get("query", "")
        if phase == "failed":
            detail = words["verify"]
        elif steps:
            detail = steps[-1].get("label", "")
        self.info.configure(text=detail[:105] + ("…" if len(detail) > 105 else ""))
        self.show_message()

    def tick(self):
        if not self.check_results.empty():
            self.diagnostics = self.check_results.get_nowait()
            self.checking = False
            self.show_checks()
            ok = self.diagnostics == ("configured", "toolsReady", "connected")
            self.notify("codexReady" if ok else "")
        while not self.shortcut.messages.empty():
            message = self.shortcut.messages.get_nowait()
            if message == "show":
                self.window.deiconify()
                self.window.lift()
                self.tabs.select(self.pages["task"])
                self.input.focus_force()
            else:
                self.shortcut_state = message
                self.show_message()
        try:
            state = self.engine.request("status")
            if state != self.state:
                if state.get("id") != self.state.get("id"):
                    self.notice = ("", {})
                self.render(state)
        except (OSError, Stopped, ValueError):
            self.notify("busy")
        self.timer = self.window.after(160, self.tick)

    def close(self):
        if self.checking:
            self.notify("checking")
            return
        if self.state.get("phase") in LIVE:
            if not messagebox.askokcancel(
                "ReflexLab", self.words["close"], parent=self.window
            ):
                return
            if not self.control("stop"):
                return
        if self.timer:
            self.window.after_cancel(self.timer)
        self.shortcut.close()
        self.window.destroy()


def ttk_row(page):
    row = ttk.Frame(page)
    row.pack(fill="x")
    return row


def run(engine, folder):
    if os.name == "nt":
        import ctypes

        ctypes.windll.user32.SetProcessDPIAware()
    window = tk.Tk()
    Panel(window, engine, folder)
    window.update_idletasks()
    width = max(790, window.winfo_reqwidth())
    height = max(600, window.winfo_reqheight() + 26)
    window.minsize(
        min(width, window.winfo_screenwidth() - 40),
        min(height, window.winfo_screenheight() - 85),
    )
    window.mainloop()

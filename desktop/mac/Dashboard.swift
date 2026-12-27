import AppKit
import SwiftUI

private let ink = Color(red: 0.055, green: 0.12, blue: 0.16)
private let teal = Color(red: 0.01, green: 0.425, blue: 0.38)
private let pale = Color(red: 0.92, green: 0.967, blue: 0.956)
private let muted = Color(red: 0.34, green: 0.41, blue: 0.45)
private let edge = Color(red: 0.85, green: 0.89, blue: 0.90)
private let wash = Color(red: 0.958, green: 0.97, blue: 0.975)

struct Dashboard: View {
  @ObservedObject var engine: Bridge
  @FocusState private var focus: Bool
  @State private var copied = false
  var task: Snapshot { engine.task }
  var canRun: Bool {
    engine.available && !task.active
      && !engine.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
  }
  func t(_ en: String, _ cn: String) -> String { engine.tr(en, cn) }
  var apple: String {
    t(
      "Search Apple for iPhone, filter Accessories and open the first result",
      "在苹果官网搜索 iPhone，筛选配件，打开第一项")
  }
  var books: String {
    t(
      "Find Python on Sanmin, filter Traditional Chinese books and open the second result",
      "在三民书局搜索 Python，筛选繁体书，打开第二本")
  }
  var boards: String {
    t(
      "On Arduino, search for “uno”, filter by “Board” and open “Arduino Uno Rev3”",
      "在 Arduino 搜索“uno”，筛选“Board”，打开“Arduino Uno Rev3”")
  }
  var parts: String {
    t(
      "On Adafruit, search for “keyboard”, filter by “Mechanical Keyboards” and open “Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases”",
      "在 Adafruit 搜索“keyboard”，筛选“Mechanical Keyboards”，打开“Anodized Aluminum Metal Keyboard Plate for 60% / GH60 Cases”"
    )
  }
  var dragExample: String {
    t(
      "Drag Ocean.txt, Pine.txt, Coral.txt from Finder to RL-List in TextEdit.",
      "从 Finder 的 RL-Files 窗口依次把 Ocean.txt、Pine.txt、Coral.txt 逐个拖到右侧文本编辑的 RL-List 文稿末尾。")
  }
  var authors: String {
    t(
      "On Project Gutenberg, search for “austen”, filter by “Authors” and open “Austen, Jane” with heading “Books by Austen, Jane”",
      "在 Project Gutenberg 搜索“austen”，筛选“Authors”，打开“Austen, Jane”，确认标题为“Books by Austen, Jane”")
  }
  var message: String {
    if task.paused && task.pauseReason == "verification" {
      return t(
        "Complete the website check yourself, then resume. No input will be sent while paused.",
        "请手动完成网页验证，再点继续。暂停期间不会发送输入。")
    }
    if task.paused && task.pauseReason == "takeover" {
      switch task.takeoverCause {
      case "input": return t("Input detected. Resume when ready.", "检测到其他输入。准备好后再继续。")
      case "monitor":
        return t(
          "Input monitoring stopped. Check permissions before resuming.", "输入监听已中断。请确认权限后再继续。")
      case "position":
        return t("Pointer position changed. Check the file before resuming.", "鼠标位置有变化。请核对文件后再继续。")
      case "focus":
        return t(
          "Finder lost focus. Check the sample window before resuming.", "访达失去焦点。请确认样例窗口后再继续。")
      case "window":
        return t("Check that both sample windows are visible before resuming.", "请确认两个样例窗口都可见后再继续。")
      default: break
      }
      return t(
        "You have control. Bring the task window forward and resume when ready.",
        "已交给你操作。请把任务窗口切回前台，准备好后再继续。")
    }
    let error = engine.warning.isEmpty ? task.error ?? "" : engine.warning
    guard engine.zh && !error.isEmpty else { return error }
    if error.contains("Model") || error.contains("model") || error.contains("Decision did") {
      return "模型未能确认此步骤，已停止。请在「试用设置 → 模型」中检查配置并重新授权。"
    }
    if error.contains("Trial setup") { return "请先在试用设置中选择浏览器。" }
    if error.contains("Input Monitoring") { return "原生鼠标需要辅助功能与输入监控权限。" }
    if error.contains("mac extra") { return "请在网页运行环境中安装 mac 依赖。" }
    if error.contains("Prepare a Finder drag") { return "请先选择原生鼠标速度，再从「更多」中准备 Finder 拖拽。" }
    if error.contains("sample names") || error.contains("prepared file names") {
      return "请使用本次准备的 1 到 3 个不同的文本文件名。"
    }
    if error.contains("speed chosen") { return "请选用准备工作区时的鼠标速度。" }
    if error.contains("Interrupted after pressing") { return "拖拽被中断，已释放鼠标。请检查文稿后重新准备。" }
    if error.contains("native pointer speed") { return "原生鼠标支持按名称打开的目录任务，请选择网站示例。" }
    if error.hasPrefix("Try Drag") { return "请从「更多」菜单准备拖拽，然后按示例填写文件名。" }
    if error.hasPrefix("Try a named result") { return "请指定网站、搜索词、筛选项和完整标题。可在「更多」菜单选择示例。" }
    if error.contains("catalog browser") { return "请检查独立测试浏览器和 Playwright 运行环境。" }
    if error.contains("catalog") || error.contains("No unique")
      || error.contains("confirm the requested step")
    {
      return "未能唯一确认网页上的目标。请检查测试页面、筛选条件和目标名称。"
    }
    if error.hasPrefix("Try ") { return "请指定店铺、关键词和操作。例如「在三民书局搜索 Python，筛选繁体书，打开第二本」。" }
    if error.contains("timeout") || error.contains("Timed out") {
      return "网页或扩展响应超时。请检查 Chrome 中的任务标签页，再重新运行。"
    }
    if error.contains("Choose a result") { return "请在前 10 个搜索结果中选择一项。" }
    if error.contains("Choose Apple") { return "暂不支持该网站。请从示例中选择支持的网站。" }
    if error.contains("Only search") { return "仅支持搜索、分类筛选和查看详情。无法购买、登录或提交信息。" }
    if error.contains("filter") || error.contains("categor") || error.hasPrefix("Specify ") {
      return "筛选条件不可用。Apple 支持配件，三民书局支持繁体书、简体书和外文书。"
    }
    if error.contains("enough matching") { return "符合条件的商品不足，请选择更靠前的结果。" }
    if error.contains("did not connect") || error.contains("extension enabled") {
      return "未连接扩展。请打开 Chrome，确认已启用 ReflexLab 扩展后重试。"
    }
    if error.contains("tab closed") || error.contains("selection changed") {
      return "任务页面或选中商品已变化。请检查 Chrome 后重新运行。"
    }
    if error.contains("disconnected") || error.contains("restarted") {
      return "Chrome 连接已中断。请检查任务标签页后重新运行。"
    }
    return error
  }
  var body: some View {
    if Bridge.trial && engine.showTrial {
      TrialView(engine: engine)
    } else {
      taskPanel
    }
  }
  private var taskPanel: some View {
    VStack(alignment: .leading, spacing: 0) {
      header.padding(.bottom, 14)
      if Bridge.trial || task.catalogAvailable == true { pointerControls.padding(.bottom, 12) }
      editor
      if !message.isEmpty {
        HStack(spacing: 6) {
          Image(systemName: "exclamationmark.triangle.fill")
          Text(message).lineLimit(3).font(.system(size: 12)).fixedSize(
            horizontal: false, vertical: true)
        }.foregroundStyle(Color(red: 0.68, green: 0.22, blue: 0.10)).padding(.top, 10)
      }
      if let plan = task.plan {
        timeline(plan)
      } else {
        quickStart
      }
      Spacer(minLength: 6)
      footer
    }
    .padding(22).frame(width: 502, height: 596, alignment: .topLeading)
    .background(wash).foregroundColor(ink).preferredColorScheme(.light)
    .onAppear { focus = true }
    .onReceive(NotificationCenter.default.publisher(for: .reflexFocus)) { _ in focus = !task.active
    }
    .onChange(of: task.id) {
      copied = false
      if task.active { focus = false }
    }
  }
  var header: some View {
    HStack(spacing: 10) {
      ZStack {
        RoundedRectangle(cornerRadius: 10).fill(ink)
        Image(systemName: "bolt.horizontal.fill").font(.system(size: 21, weight: .semibold))
          .foregroundColor(Color(red: 0.42, green: 0.98, blue: 0.78))
      }.frame(width: 36, height: 36)
      Text("ReflexLab").font(.system(size: 20, weight: .bold, design: .rounded))
      Text("α 0.3").font(.system(size: 11, weight: .semibold, design: .monospaced))
        .padding(.horizontal, 7).padding(.vertical, 3).background(edge.opacity(0.65), in: Capsule())
      Spacer()
      if Bridge.trial {
        Button(t("Trial setup","试用设置")) { engine.showTrial = true }
          .disabled(task.active).accessibilityIdentifier("trialSetup")
      }
      Menu {
        Button(engine.zh ? "English" : "简体中文") { engine.switchLanguage() }
        Button(t("Show local reports", "查看本地报告")) {
          let base = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(
            Bridge.trial ? "Library/Application Support/ReflexLab Trial" : "Library/Application Support/ReflexLab")
          let folder = base.appendingPathComponent("runs")
          NSWorkspace.shared.open(
            FileManager.default.fileExists(atPath: folder.path) ? folder : base)
        }
        Divider()
        Button(t("Quit ReflexLab", "退出 ReflexLab")) { NSApplication.shared.terminate(nil) }
          .keyboardShortcut("q")
      } label: {
        Image(systemName: "ellipsis.circle").font(.system(size: 17))
      }.menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().accessibilityLabel(
        t("Settings", "设置"))
      Button {
        engine.dismiss()
      } label: {
        Image(systemName: "xmark").font(.system(size: 13, weight: .semibold)).frame(
          width: 24, height: 24)
      }.buttonStyle(.plain).help(t("Hide panel", "隐藏面板")).accessibilityLabel(
        t("Hide panel", "隐藏面板"))
    }
  }
  var pointerControls: some View {
    VStack(alignment: .leading, spacing: 5) {
      HStack(spacing: 12) {
        Label(t("Pointer", "鼠标"), systemImage: "cursorarrow.motionlines")
          .font(.system(size: 13, weight: .semibold)).foregroundColor(teal)
        Picker(
          t("Catalog pointer", "目录鼠标模式"),
          selection: Binding(
            get: { task.active ? task.pointerSpeed ?? "browser" : engine.pointerSpeed },
            set: { engine.pointerSpeed = $0 }
          )
        ) {
          Text(t("Browser", "浏览器")).tag("browser")
          Text(t("Slow", "慢速")).tag("slow")
          Text(t("Normal", "标准")).tag("normal")
          Text(t("Fast", "快速")).tag("fast")
          Text(t("Rapid", "极速")).tag("rapid")
        }
        .labelsHidden().pickerStyle(.segmented).disabled(task.active)
        .accessibilityIdentifier("pointerSpeed")
      }
      if (task.active ? task.pointerSpeed : engine.pointerSpeed) == "rapid" {
        Text(
          t(
            "Rapid is for prepared Finder drags. Move or type to take over.",
            "极速仅用于准备好的 Finder 拖拽。移动鼠标或输入即可接管。")
        )
        .font(.system(size: 12)).foregroundColor(muted)
      } else {
        Text(
          (task.active ? task.pointerSpeed == nil : engine.pointerSpeed == "browser")
            ? t(
              "Choose a speed for native catalog clicks or a Finder drag.",
              "选择速度即可使用原生点击或准备 Finder 拖拽。")
            : t(
              "Move the mouse or type to take over. Resume with ⌃⌥P.",
              "移动鼠标或输入即可接管。按 ⌃⌥P 继续。")
        )
        .font(.system(size: 12)).foregroundColor(muted)
      }
    }
  }
  var editor: some View {
    VStack(alignment: .leading, spacing: 8) {
      TextField(
        "",
        text: Binding(
          get: {
            guard task.active, task.source == "mcp", let p = task.plan else { return engine.text }
            var label = p.displayName + "   ·   " + p.query
            if p.count > 1 { label += "   ·   " + p.category }
            if p.count > 2 { label += "   ·   " + (p.title ?? ("#" + String(p.position ?? 1))) }
            return label
          },
          set: {
            // Restoring focus can repeat the unchanged draft after rejection.
            if !task.active && engine.text != $0 {
              engine.text = $0
              engine.warning = ""
            }
          }),
        prompt: Text(t("Enter a search or Finder drag", "输入搜索或 Finder 拖拽指令")).foregroundColor(
          muted),
        axis: .vertical
      )
      .textFieldStyle(.plain).font(.system(size: 16, weight: .medium))
      .lineLimit(2...3).focused($focus).disabled(task.active)
      .accessibilityLabel(t("Task", "操作指令")).accessibilityIdentifier("goal")
      .frame(height: 62, alignment: .topLeading)
      HStack(spacing: 8) {
        if task.active {
          if task.source == "mcp" { badge("MCP") }
          Text(
            task.paused
              ? t("Paused", "已暂停")
              : task.models?.phase == "planning" ? t("Planning", "模型规划中")
              : task.models?.phase == "deciding" ? t("Choosing", "模型决策中")
              : task.engine == "drag"
                ? t("Dragging files", "正在拖拽")
                : task.connected == true
                  ? t("Waiting for page", "正在等待网页") : t("Opening Chrome", "正在启动 Chrome")
          )
          .font(.system(size: 13, weight: .semibold)).foregroundColor(teal)
          Spacer()
          Button {
            engine.togglePause()
          } label: {
            Label(
              task.paused ? t("Resume", "继续") : t("Pause", "暂停"),
              systemImage: task.paused ? "play.fill" : "pause.fill")
          }.buttonStyle(Pill(background: pale, foreground: teal)).help("⌃⌥P")
            .accessibilityIdentifier("pause")
          Button {
            engine.send("stop")
          } label: {
            Label(t("Stop", "停止"), systemImage: "stop.fill")
          }.buttonStyle(
            Pill(background: Color(red: 0.73, green: 0.21, blue: 0.18), foreground: .white)
          ).help("⌃⌥S · Esc")
            .accessibilityIdentifier("stop")
        } else {
          sample("Apple US", "apple.logo", apple)
          sample(t("Sanmin", "三民书局"), "book.closed", books)
          if Bridge.trial || task.catalogAvailable == true {
            Menu {
              if task.catalogAvailable == true {
                Button("Arduino") { useSample(boards) }
                Button("Adafruit") { useSample(parts) }
                Button("Project Gutenberg") { useSample(authors) }
                Divider()
              }
              if let speed = task.dragSpeed {
                Button(t("Use drag example", "填入拖拽示例")) {
                  engine.pointerSpeed = speed
                  useSample(dragExample)
                }
              } else {
                Button(t("Prepare Finder drag…", "准备 Finder 拖拽…")) {
                  if engine.text.isEmpty { useSample(dragExample) }
                  engine.prepareDrag()
                }.disabled(engine.pointerSpeed == "browser")
              }
            } label: {
              Label(t("More", "更多"), systemImage: "ellipsis.circle")
                .font(.system(size: 13, weight: .semibold)).foregroundStyle(teal)
            }.menuStyle(.borderlessButton).fixedSize().accessibilityIdentifier("catalogs")
          }
          Spacer()
          Button {
            if canRun {
              focus = false
              engine.send("run")
            }
          } label: {
            HStack(spacing: 8) {
              Text(task.modelReady == "desktop" ? t("Run with models", "模型运行") : t("Run", "运行"))
              Text("⌘↩").font(.system(size: 12, weight: .medium)).opacity(0.8)
            }
          }.buttonStyle(Pill(background: canRun ? teal : edge, foreground: canRun ? .white : muted))
            .disabled(!canRun).keyboardShortcut(.return, modifiers: .command).accessibilityLabel(
              t("Run", "运行")
            )
            .accessibilityIdentifier("run")
        }
      }
    }
    .padding(14)
    .background(Color.white, in: RoundedRectangle(cornerRadius: 15))
    .overlay(
      RoundedRectangle(cornerRadius: 15).stroke(focus ? teal.opacity(0.65) : edge, lineWidth: 1.2))
  }
  func useSample(_ goal: String) {
    engine.text = goal
    engine.warning = ""
    focus = true
  }
  func sample(_ title: String, _ icon: String, _ goal: String) -> some View {
    Button {
      useSample(goal)
    } label: {
      Label(title, systemImage: icon)
    }.buttonStyle(Pill(background: wash, foreground: ink)).help(goal)
  }
  func badge(_ text: String) -> some View {
    Text(text).font(.system(size: 11, weight: .semibold)).foregroundStyle(teal)
      .padding(.horizontal, 8).padding(.vertical, 4).background(pale, in: Capsule())
  }
  var quickStart: some View {
    VStack(alignment: .leading, spacing: 11) {
      Text(t("Try a task", "示例任务")).font(.system(size: 13, weight: .semibold)).foregroundStyle(
        muted)
      example(apple, symbol: "headphones")
      example(books, symbol: "books.vertical")
      if task.catalogAvailable == true { example(boards, symbol: "cpu") }
    }.padding(.top, 18)
  }
  func example(_ label: String, symbol: String) -> some View {
    Button {
      engine.warning = ""
      engine.text = label
      focus = true
    } label: {
      HStack(spacing: 12) {
        Image(systemName: symbol).font(.system(size: 17, weight: .medium)).foregroundStyle(teal)
          .frame(width: 32, height: 32).background(pale, in: RoundedRectangle(cornerRadius: 9))
        Text(label).font(.system(size: 13)).lineLimit(2).multilineTextAlignment(.leading)
        Spacer(minLength: 0)
        Image(systemName: "arrow.up.left").font(.system(size: 12, weight: .semibold))
          .foregroundStyle(muted)
      }.padding(.horizontal, 12).frame(height: 57).background(
        .white, in: RoundedRectangle(cornerRadius: 12))
    }.buttonStyle(.plain)
  }
  var stateTitle: String {
    switch task.phase {
    case "paused": return t("Paused", "已暂停")
    case "done": return t("Verified", "已核验")
    case "stopped": return t("Stopped", "已停止")
    case "failed": return t("Needs attention", "未完成")
    default: return t("In progress", "执行中")
    }
  }
  func timeline(_ plan: Plan) -> some View {
    let steps = task.steps ?? []
    let names =
      task.engine == "drag"
      ? Array(repeating: t("Drag", "拖拽"), count: 3)
      : [t("Search", "搜索"), t("Filter", "筛选"), t("Open", "打开")]
    let labels = [
      plan.query, plan.category,
      plan.title ?? (t("Result #", "第 ") + String(plan.position ?? 1) + (engine.zh ? " 项" : "")),
    ]
    return VStack(alignment: .leading, spacing: 7) {
      HStack {
        Text(plan.site == "sanmin" ? t("Sanmin", "三民书局") : plan.displayName).fontWeight(.semibold)
        badge(stateTitle)
        if task.source == "mcp" && !task.active { badge("MCP") }
        Spacer()
        if let time = task.totalMs {
          Text(String(format: "%.2f s", time / 1000)).monospacedDigit().foregroundStyle(muted)
        } else {
          if let created = task.created {
            TimelineView(.periodic(from: .now, by: 1)) { context in
              let elapsed = max(0, context.date.timeIntervalSince1970 - created)
              Text(String(format: "%.0f s", elapsed)).monospacedDigit().foregroundStyle(muted)
            }
          }
          Text("·  \(steps.count) / \(plan.count)").monospacedDigit().foregroundStyle(muted)
        }
      }.font(.system(size: 13))
      ForEach(0..<plan.count, id: \.self) { i in
        let step = i < steps.count ? steps[i] : nil
        let current = i == steps.count && task.active
        let failed = i == steps.count && task.phase == "failed"
        HStack(spacing: 9) {
          if current && !task.paused {
            ProgressView().controlSize(.small).frame(width: 18)
          } else if failed {
            Image(systemName: "exclamationmark.circle.fill")
              .foregroundStyle(Color(red: 0.68, green: 0.22, blue: 0.10)).frame(width: 18)
          } else {
            Image(
              systemName: step != nil
                ? "checkmark.circle.fill" : current ? "pause.circle" : "circle"
            )
            .foregroundColor(step != nil || current ? teal : muted).frame(width: 18)
          }
          Text(names[i]).foregroundStyle(muted).frame(width: 51, alignment: .leading)
          Text(step?.label ?? labels[i]).lineLimit(1).help(step?.label ?? labels[i])
          Spacer(minLength: 0)
          if let step {
            if let route = step.via {
              badge(route == "vision" ? "OCR" : route.uppercased())
            }
            Text(String(format: "%.2f s", step.elapsedMs / 1000)).monospacedDigit()
              .foregroundStyle(muted)
          }
        }.font(.system(size: 13)).frame(height: 25)
      }
      if task.phase == "done", let url = steps.last?.url {
        Button {
          NSPasteboard.general.clearContents()
          NSPasteboard.general.setString(url, forType: .string)
          copied = true
        } label: {
          Label(
            copied ? t("Copied", "已复制") : t("Copy link", "复制链接"),
            systemImage: copied ? "checkmark" : "link"
          )
          .font(.system(size: 12, weight: .medium)).foregroundColor(teal)
        }.buttonStyle(.plain).help(url)
      } else if task.active {
        Text(
          engine.controlKeys
            ? t("⌃⌥P  Pause / resume     ⌃⌥S  Stop", "⌃⌥P  暂停或继续     ⌃⌥S  停止")
            : t("Use the panel controls. A shortcut is busy.", "快捷键被占用，请使用面板按钮。")
        )
        .font(.system(size: 11)).foregroundStyle(muted)
      }
    }.padding(.top, 16)
  }
  var footer: some View {
    VStack(spacing: 10) {
      Divider()
      HStack(spacing: 6) {
        Circle().fill(task.connected == true ? teal : muted.opacity(0.5)).frame(width: 6, height: 6)
        Text(
          task.dragSpeed != nil
            ? t("Finder drag ready", "拖拽已就绪")
            : task.engine == "drag"
              ? t("Finder → TextEdit", "访达 → 文本编辑")
              : task.connected == true
                ? t("Chrome connected", "Chrome 已连接") : t("Chrome opens on run", "运行时打开 Chrome"))
        Text("·")
        Text(
          task.engine == "drag" || task.dragSpeed != nil
            ? t("Samples only", "仅样本")
            : task.engine == "catalog"
              ? t("Isolated · Read-only", "隔离 · 只读") : t("Read-only", "只读浏览"))
        Spacer()
        if let ready = task.modelReady {
          let client = ready == "mcp" ? t("MCP ready", "MCP 已授权") : t("Desktop ready", "桌面已授权")
          let policy = task.modelPolicy == "adaptive" ? t("On demand", "按需决策") : t("Models", "模型")
          Text(policy + " · " + client).foregroundStyle(teal)
        } else if let m = task.models {
          let local = m.policy == "adaptive" ? t(" · Local ", " · 本地 ") + String(m.localDecisions ?? 0) : ""
          Text(t("Plan ", "规划 ") + String(m.plannerRequests) + local + t(" · Decisions ", " · 决策 ") + String(m.decisionRequests)).foregroundStyle(teal)
        } else {
          Text(engine.shortcut ? t("Show  ⌃⌥R", "唤醒  ⌃⌥R") : t("Use menu bar", "使用菜单栏"))
        }
      }.font(.system(size: 11, weight: .medium)).foregroundStyle(muted)
    }
  }
}

struct Pill: ButtonStyle {
  var background: Color
  var foreground: Color
  func makeBody(configuration: Configuration) -> some View {
    configuration.label.font(.system(size: 13, weight: .semibold)).foregroundColor(foreground)
      .padding(.horizontal, 12).frame(height: 33).background(
        background, in: RoundedRectangle(cornerRadius: 9)
      )
      .opacity(configuration.isPressed ? 0.65 : 1)
  }
}

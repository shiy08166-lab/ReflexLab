import AppKit
import Foundation
import SwiftUI
import UniformTypeIdentifiers

private struct TrialReply: Decodable {
  var result: String
  var passed, total, verified, steps: Int?
  var mean: Double?
}

// A separate, short-lived helper owns each sample. The MCP task engine never
// receives provider keys or even exposes a cloud operation to an agent.
private final class TrialActions: ObservableObject {
  @Published var reply: TrialReply?
  @Published var busy = false
  @Published var browser = ""
  private var worker: Process?
  private var deadline: DispatchWorkItem?

  func run(_ request: [String: String]) {
    guard !busy, let base = Bundle.main.resourceURL,
      let data = try? JSONSerialization.data(withJSONObject: request)
    else { return }
    guard data.count <= 8192 else {
      reply = TrialReply(result: "tooLong")
      return
    }
    let process = Process()
    let input = Pipe()
    let output = Pipe()
    process.executableURL = base.appendingPathComponent("reflexlab-setup")
    process.currentDirectoryURL = base
    process.standardInput = input
    process.standardOutput = output
    process.standardError = FileHandle.nullDevice
    worker = process
    busy = true
    reply = nil
    process.terminationHandler = { [weak self] child in
      let bytes = output.fileHandleForReading.readDataToEndOfFile()
      let value = try? JSONDecoder().decode(TrialReply.self, from: bytes)
      DispatchQueue.main.async {
        guard let self, self.worker === child else { return }
        self.worker = nil
        self.deadline?.cancel()
        self.busy = false
        let result = value ?? TrialReply(result: "setupFailed")
        if ["regular", "dedicated", "notConfigured"].contains(result.result) {
          self.browser = result.result
        }
        self.reply = result
      }
    }
    do {
      try process.run()
      try input.fileHandleForWriting.write(contentsOf: data)
      try input.fileHandleForWriting.close()
      let watchdog = DispatchWorkItem { [weak self, weak process] in
        guard let self, let process, self.worker === process else { return }
        self.cancel()
        self.reply = TrialReply(result: "timedOut")
      }
      deadline = watchdog
      DispatchQueue.main.asyncAfter(deadline: .now() + 65, execute: watchdog)
    } catch {
      cancel()
      reply = TrialReply(result: "setupFailed")
    }
  }
  func cancel() {
    deadline?.cancel()
    if let worker, worker.isRunning { worker.terminate() }
    worker = nil
    busy = false
  }
}

private struct ModelSlot {
  let preset: String
  var kind: String
  var url = ""
  var model = ""
  var key = ""

  init(_ preset: String) {
    self.preset = preset
    self.kind = preset
  }
  var isPreset: Bool { kind == preset }
  var local: Bool {
    guard !isPreset, let address = URL(string: url), let host = address.host else { return false }
    return ["localhost", "127.0.0.1", "::1", "[::1]"].contains(host.lowercased())
  }
  var complete: Bool {
    if isPreset { return !key.isEmpty }
    return !url.isEmpty && !model.isEmpty && (!key.isEmpty || local)
  }
  var destination: String { kind + " " + url }
  func fields(_ role: String) -> [String: String] {
    var values = [role: kind, role + "Key": key]
    if !isPreset {
      values[role + "URL"] = url
      values[role + "Model"] = model
    }
    return values
  }
}

struct TrialView: View {
  @ObservedObject var engine: Bridge
  @StateObject private var actions = TrialActions()
  @State private var tab = 0
  @State private var planner = ModelSlot("deepseek")
  @State private var chooser = ModelSlot("qwen")
  @State private var workspace = ""
  @State private var tokenPlan = true
  @State private var confirm = false
  @State private var purpose = "sample"
  @State private var policy = "serial"
  @State private var regular = false
  @State private var copied = false

  private let tint = Color(red: 0.01, green: 0.40, blue: 0.36)
  private let navy = Color(red: 0.055, green: 0.12, blue: 0.16)
  private let background = Color(red: 0.958, green: 0.97, blue: 0.975)
  private var resources: URL { Bundle.main.resourceURL! }

  private func tr(_ en: String, _ zh: String) -> String { engine.tr(en, zh) }

  private func forget() {
    planner.key = ""
    chooser.key = ""
    workspace = ""
    confirm = false
  }
  private func close() {
    forget()
    UserDefaults.standard.set(true, forKey: "StartedTrial")
    engine.showTrial = false
  }
  private func copy(_ text: String) {
    NSPasteboard.general.clearContents()
    NSPasteboard.general.setString(text, forType: .string)
    copied = true
  }
  private func chooseBrowser() {
    let dialog = NSOpenPanel()
    dialog.allowedContentTypes = [.applicationBundle]
    dialog.directoryURL = URL(fileURLWithPath: "/Applications")
    dialog.canChooseDirectories = false
    dialog.allowsMultipleSelection = false
    dialog.message = tr("Choose Google Chrome for Testing.app", "选择 Google Chrome for Testing.app")
    if dialog.runModal() == .OK, let chosen = dialog.url {
      actions.run(["method": "dedicated", "app": chosen.path])
    }
  }

  private func heading(_ icon: String, _ title: String) -> some View {
    Label(title, systemImage: icon)
      .font(.system(size: 19, weight: .bold, design: .rounded))
  }
  private func note(_ text: String) -> some View {
    Text(text).font(.system(size: 13)).foregroundColor(.secondary)
      .lineSpacing(2).fixedSize(horizontal: false, vertical: true)
  }

  var body: some View {
    VStack(alignment: .leading, spacing: 15) {
      HStack(spacing: 10) {
        Image(systemName: "bolt.horizontal.fill").font(.title2)
          .foregroundColor(Color(red: 0.42, green: 0.98, blue: 0.78))
          .frame(width: 36, height: 36).background(navy, in: RoundedRectangle(cornerRadius: 10))
        Text("ReflexLab").font(.system(size: 20, weight: .bold, design: .rounded))
        Text("0.3.0 α2").font(.system(size: 11, weight: .semibold, design: .monospaced))
          .foregroundColor(tint)
        Spacer()
        Button(engine.zh ? "English" : "简体中文") { engine.switchLanguage() }
          .buttonStyle(.plain).foregroundStyle(tint)
        Button {
          engine.dismiss()
        } label: {
          Image(systemName: "xmark").frame(width: 24, height: 24)
        }
        .buttonStyle(.plain).help(tr("Hide", "隐藏"))
      }
      Picker(tr("Trial setup", "试用设置"), selection: $tab) {
        Text(tr("Try it", "体验")).tag(0)
        Text(tr("Browser", "浏览器")).tag(1)
        Text(tr("Models", "模型")).tag(2)
        Text("Codex").tag(3)
      }.labelsHidden().pickerStyle(.segmented).disabled(actions.busy)
      ScrollView {
        VStack(alignment: .leading, spacing: 13) {
          switch tab {
          case 1: browserView
          case 2: models
          case 3: codex
          default: welcome
          }
          if actions.busy {
            HStack {
              ProgressView().controlSize(.small)
              Text(tr("Working…", "正在处理…"))
              Spacer()
              Button(tr("Stop", "停止")) { actions.cancel() }
            }
          } else if let reply = actions.reply {
            status(reply)
          }
        }.frame(maxWidth: .infinity, alignment: .leading).padding(16)
      }
      .background(.white, in: RoundedRectangle(cornerRadius: 14))
      HStack {
        Button(tr("Quit", "退出")) { NSApp.terminate(nil) }.buttonStyle(.plain)
          .keyboardShortcut("q")
        Spacer()
        Text("⌃⌥R").font(.system(.caption, design: .monospaced)).foregroundStyle(.secondary)
        Button(tr("Open task panel", "打开操作面板")) { close() }
          .buttonStyle(.borderedProminent).disabled(actions.busy)
      }
    }
    .padding(22).frame(width: 502, height: 596)
    .background(background).foregroundColor(navy).tint(tint).preferredColorScheme(.light)
    .onChange(of: tab) { _, _ in
      forget()
      copied = false
      actions.reply = nil
      if tab == 1 { actions.run(["method": "inspect"]) }
    }
    .onDisappear {
      forget()
      actions.cancel()
    }
    .onChange(of: actions.browser) { _, mode in
      if ["regular", "dedicated"].contains(mode) { regular = mode == "regular" }
    }
    .onReceive(NotificationCenter.default.publisher(for: .reflexClear)) { _ in
      forget()
      if tab == 2 { actions.cancel() }
    }
    .onReceive(NotificationCenter.default.publisher(for: NSApplication.willTerminateNotification)) {
      _ in
      actions.cancel()
    }
  }

  private var welcome: some View {
    Group {
      heading("play.circle", tr("Start with a local test", "从本地测试开始"))
      note(
        tr(
          "Run four practice tasks with twelve simulated choices. Nothing is clicked on your Mac. No browser, permissions or API keys are needed.",
          "用 4 项练习测试 12 次模拟选择。不会点击真实桌面，也无需浏览器、系统权限或 API Key。"))
      Button(tr("Run offline test", "运行离线测试")) { actions.run(["method": "offline"]) }
        .buttonStyle(.borderedProminent).disabled(actions.busy).accessibilityIdentifier("trialRun")
      Divider()
      heading("cube", tr("Explore the 3D results", "查看 3D 实测结果"))
      note(
        tr(
          "Rotate the matched parts and compare two measured runs. The report opens in your default browser and works offline.",
          "旋转模型，对比两轮实测数据。报告用默认浏览器打开，无需网络。"))
      Button(tr("Open benchmark explorer", "打开交互报告")) {
        NSWorkspace.shared.open(resources.appendingPathComponent("Explorer.html"))
      }
      Divider()
      note(
        tr(
          "For a real read-only search, set up a browser first. Cloud samples and Codex are independent options.",
          "如需真实只读搜索，请先配置浏览器。云端示例和 Codex 可单独选用。"))
    }
  }
  private var browserView: some View {
    Group {
      heading("globe", tr("Choose a browser", "选择浏览器"))
      Picker("", selection: $regular) {
        Text("Chrome for Testing").tag(false)
        Text("Google Chrome").tag(true)
      }.labelsHidden().pickerStyle(.segmented).disabled(actions.busy)
      if (regular && actions.browser == "dedicated") || (!regular && actions.browser == "regular") {
        note(
          tr(
            "Finish any tasks and quit the previous browser before switching. Only one browser can be active.",
            "切换前请结束任务并退出原浏览器。一次仅启用一个浏览器。"))
      }
      if regular {
        note(
          tr(
            "For Apple US and Sanmin only. This registers a per-user native host in Chrome. Sites can see your existing sign-in state. Existing host registrations are preserved.",
            "仅支持苹果美国官网和三民书局。将为当前用户注册 Chrome 本机通信程序。网站可能使用现有登录状态。已有注册不会被覆盖。"))
        Button(tr("Register Chrome host", "注册 Chrome 通信程序")) {
          actions.run(["method": "regular"])
        }.disabled(actions.busy)
        if actions.browser == "regular" {
          note(
            tr(
              "Open chrome://extensions in Chrome. Turn on Developer mode and choose Load unpacked. Press ⇧⌘G and paste the extension folder. Leave Chrome open.",
              "在 Chrome 打开 chrome://extensions，启用开发者模式，选择「加载已解压的扩展程序」。按 ⇧⌘G 粘贴扩展目录并保持 Chrome 打开。"))
          Button(copied ? tr("Copied", "已复制") : tr("Copy folder path", "复制扩展目录")) {
            copy(resources.appendingPathComponent("extension").path)
          }
        }
      } else {
        note(
          tr(
            "Recommended for all five sites and optional pointer controls. Select the official Apple Silicon app. ReflexLab registers the extension in a separate testing profile.",
            "推荐此模式，可使用全部五个网站及可选原生鼠标。请选择官方 Apple 芯片版应用。扩展使用独立测试配置。"))
        Link(
          tr(
            "Get Chrome for Testing · Stable · mac-arm64",
            "下载 Chrome for Testing · Stable · mac-arm64"),
          destination: URL(string: "https://googlechromelabs.github.io/chrome-for-testing/")!)
        note(
          tr(
            "Unzip the download and move the browser to Applications before choosing it here.",
            "解压下载文件，将浏览器移到「应用程序」后再选择。"))
        Button(tr("Choose browser app…", "选择浏览器应用…")) { chooseBrowser() }
          .buttonStyle(.borderedProminent).disabled(actions.busy)
      }
      Divider()
      note(
        tr(
          "Use the task panel to try “Search Apple for iPhone”. A live search sends your query to the website. No paid model is used.",
          "打开操作面板试试「在苹果官网搜索 iPhone」。搜索词会发送到目标网站，不调用付费模型。"))
    }
  }

  private func customFields(_ slot: Binding<ModelSlot>, role: String) -> some View {
    let endpoint = slot.wrappedValue.kind == "systemone" ? "/systemone" : "/chat/completions"
    return VStack(alignment: .leading, spacing: 6) {
      TextField(tr("API URL ending in /v1 or ", "接口地址以 /v1 或以下路径结尾 ") + endpoint, text: slot.url)
        .textContentType(.none).accessibilityIdentifier(role + "URL")
      HStack(spacing: 8) {
        TextField(tr("Model ID", "模型 ID"), text: slot.model)
          .textContentType(.none).accessibilityIdentifier(role + "Model")
        if slot.wrappedValue.local && slot.wrappedValue.url.lowercased().hasPrefix("http://") {
          note(tr("Local HTTP · No key", "本机 HTTP · 无需密钥"))
        } else {
          SecureField(tr("API key", "API 密钥"), text: slot.key).accessibilityIdentifier(role + "Key")
        }
      }
    }
  }

  @ViewBuilder private var models: some View {
    if let scope = engine.task.modelReady {
      heading(
        "checkmark.shield",
        scope == "mcp"
          ? tr("One MCP task authorized", "已授权一次 MCP 任务")
          : tr("One desktop task authorized", "已授权一次桌面任务"))
      note(
        engine.task.modelPolicy == "adaptive"
          ? tr("On demand · Explicit steps run locally while the planner works.",
               "按需决策 · 本地执行明确步骤，规划模型同时工作。")
          : tr("Every step · Wait for a model decision before each action.",
               "逐步决策 · 每次操作前等待模型确认。"))
      note(
        scope == "mcp"
          ? tr(
            "Keep this app open. Ask Codex to call reflexlab_shop or reflexlab_drag with models set to live.",
            "请保持应用运行。让 Codex 调用 reflexlab_shop 或 reflexlab_drag，把 models 设为 live。")
          : tr(
            "Open the task panel and run a supported search or prepared Finder drag.",
            "打开操作面板，运行支持的搜索或已准备的访达拖拽。"))
      note(
        tr(
          "The unused grant expires in five minutes. Revoking it or quitting the app removes access.",
          "授权未使用时五分钟失效，可随时撤销或退出应用。"))
      Button(tr("Revoke authorization", "撤销授权")) {
        engine.configureModels(["method": "revoke_models"])
      }.accessibilityIdentifier("revokeModels")
    } else {
      modelForm
      if !engine.modelMessage.isEmpty { note(engine.modelMessage) }
    }
  }

  private var modelForm: some View {
    VStack(alignment: .leading, spacing: 8) {
      HStack {
        heading("slider.horizontal.3", tr("Choose your models", "选择模型"))
        Spacer()
        if planner.isPreset && chooser.isPreset {
          Label(tr("Recommended", "推荐组合"), systemImage: "checkmark.circle")
            .font(.system(size: 12, weight: .medium)).foregroundStyle(tint)
        } else {
          Button(tr("Use recommended pair", "恢复推荐组合")) {
            forget()
            planner = ModelSlot("deepseek")
            chooser = ModelSlot("qwen")
            tokenPlan = true
            actions.reply = nil
          }.controlSize(.small).accessibilityIdentifier("resetModels")
        }
      }

      Picker(tr("Use for", "使用场景"), selection: $purpose) {
        Text(tr("Practice", "练习")).tag("sample")
        Text(tr("Next desktop task", "下一次桌面任务")).tag("desktop")
        Text(tr("Next MCP task", "下一次 MCP 任务")).tag("mcp")
      }.pickerStyle(.segmented).labelsHidden().accessibilityIdentifier("modelPurpose")
      if purpose != "sample" {
        HStack {
          Text(tr("Mode", "模式")).font(.headline)
          Spacer()
          Picker(tr("Decisions", "决策方式"), selection: $policy) {
            Text(tr("Every step", "逐步决策")).tag("serial")
            Text(tr("On demand", "按需决策")).tag("adaptive")
          }.pickerStyle(.segmented).fixedSize().labelsHidden().accessibilityIdentifier("decisionPolicy")
        }
      }
      HStack {
        Text(tr("Planner", "规划模型")).font(.headline)
        Spacer()
        Picker(tr("Planner", "规划模型"), selection: $planner.kind) {
          Text("DeepSeek Flash").tag("deepseek")
          Text(tr("Custom chat", "自定义对话")).tag("chat")
        }.labelsHidden().pickerStyle(.segmented).fixedSize().accessibilityIdentifier("plannerKind")
      }
      if planner.isPreset {
        SecureField("DeepSeek API key", text: $planner.key).accessibilityIdentifier("plannerKey")
      } else {
        customFields($planner, role: "planner")
      }
      Divider()
      HStack {
        Text(tr("Decision", "决策模型")).font(.headline)
        Spacer()
        Picker(tr("Decision", "决策模型"), selection: $chooser.kind) {
          Text(tr("Qwen", "千问")).tag("qwen")
          Text(tr("Custom chat", "自定义对话")).tag("chat")
          Text("System One").tag("systemone")
        }.labelsHidden().pickerStyle(.segmented).fixedSize().accessibilityIdentifier("decisionKind")
      }
      if chooser.isPreset {
        Picker(tr("Qwen account", "千问账户"), selection: $tokenPlan) {
          Text("Token Plan").tag(true)
          Text(tr("Model Studio · Beijing", "百炼 · 北京地域")).tag(false)
        }.pickerStyle(.segmented).labelsHidden()
        if !tokenPlan {
          TextField(tr("Model Studio workspace ID", "百炼业务空间 ID"), text: $workspace)
            .textContentType(.none).accessibilityIdentifier("qwenWorkspace")
        }
        SecureField(tokenPlan ? "Qwen Token Plan API key" : "Qwen API key", text: $chooser.key)
          .accessibilityIdentifier("decisionKey")
      } else {
        customFields($chooser, role: "decision")
      }
      if purpose == "sample" {
        note(
          tr(
            "Sends only practice text and choices. Keys clear on submission or when you leave.",
            "仅发送练习文本和选项。提交或离开时清空密钥。"))
      } else {
        if policy == "adaptive" {
          note(tr(
            "Planning runs in parallel. Explicit steps run locally. The decision model checks inferred filters and result numbers.",
            "后台规划，本地执行明确步骤。未指定筛选项或结果序号时，才请决策模型确认。"))
        }
        note(tr(
          "Shares search terms, public labels or sample names. Keys stay in memory. Start within 5 min.",
          "会发送搜索词、公开标签或样本名。密钥仅存于内存，5 分钟内有效。"))
      }
      Toggle(
        tr(
          "I agree to 1 planning request and up to 3 decisions. Charges may apply.",
          "同意 1 次规划请求和最多 3 次决策请求，可能产生费用。"), isOn: $confirm
      )
      .font(.system(size: 12)).fixedSize(horizontal: false, vertical: true)
      .accessibilityIdentifier("modelConsent")
      Button(
        purpose == "sample"
          ? tr("Run once with my models", "用所选模型运行一次")
          : purpose == "mcp"
            ? tr("Authorize one MCP task", "授权一次 MCP 任务")
            : tr("Authorize one desktop task", "授权一次桌面任务")
      ) {
        var request = planner.fields("planner").merging(chooser.fields("decision")) { a, _ in a }
        if chooser.isPreset { request["workspace"] = tokenPlan ? "token-plan" : workspace }
        if purpose == "sample" {
          request["method"] = "cloud"
          request["consent"] = "one-sample"
          actions.run(request)
        } else {
          request["method"] = "arm_models"
          request["consent"] = "one-task"
          request["for"] = purpose
          request["policy"] = policy
          engine.configureModels(request)
        }
        forget()
      }.buttonStyle(.borderedProminent)
        .accessibilityIdentifier("runModelPair")
        .disabled(
          !confirm || !planner.complete || !chooser.complete
            || (purpose != "sample" && !engine.available)
            || (chooser.isPreset && !tokenPlan && (workspace.isEmpty || workspace == "token-plan")))
    }
    .disabled(actions.busy)
    .onChange(of: policy) { _, _ in
      confirm = false
      engine.modelMessage = ""
    }
    .onChange(of: purpose) { _, _ in
      confirm = false
      actions.reply = nil
      engine.modelMessage = ""
    }
    .onChange(of: planner.destination) { _, _ in
      planner.key = ""
      confirm = false
      actions.reply = nil
    }
    .onChange(of: chooser.destination) { _, _ in
      chooser.key = ""
      workspace = ""
      confirm = false
      actions.reply = nil
    }
    .onChange(of: tokenPlan) { _, _ in
      chooser.key = ""
      workspace = ""
      confirm = false
      actions.reply = nil
    }
    .onChange(of: workspace) { _, _ in
      chooser.key = ""
      confirm = false
    }
    .onChange(of: planner.model) { _, _ in
      confirm = false
      actions.reply = nil
    }
    .onChange(of: chooser.model) { _, _ in
      confirm = false
      actions.reply = nil
    }
  }

  private var codex: some View {
    Group {
      heading("link", tr("Connect Codex", "接入 Codex"))
      note(
        tr(
          "This adds a local MCP server named reflexlab-trial with your installed Codex CLI. Existing entries are kept. Start a fresh Codex session after connecting.",
          "使用已安装的 Codex CLI 添加本机 MCP 服务 reflexlab-trial。保留已有配置。连接后请新建 Codex 会话。"))
      note(
        tr(
          "Agents can search or perform a prepared drag. A model-assisted task requires one-time authorization in Models. Agents cannot read keys or set endpoints.",
          "Agent 可以搜索或执行已准备的拖拽。使用模型须先在「模型」中单独授权一次。Agent 不能读取密钥或设置接口。"))
      Button(tr("Add to Codex", "添加到 Codex")) { actions.run(["method": "codex"]) }
        .buttonStyle(.borderedProminent).disabled(actions.busy)
      Divider()
      note(
        tr(
          "Other MCP clients can launch the same stdio executable without arguments. Keep the app in its installed location.",
          "其他 MCP 客户端可以无参数启动同一 stdio 程序。配置后请保留应用位置。"))
      Button(copied ? tr("Copied", "已复制") : tr("Copy MCP executable path", "复制 MCP 程序路径")) {
        copy(resources.appendingPathComponent("reflexlab-mcp").path)
      }
    }
  }

  private func status(_ r: TrialReply) -> some View {
    let messages = [
      "dedicated": tr("Chrome for Testing configured. Try the task panel.", "已配置独立浏览器，可以打开操作面板。"),
      "regular": tr(
        "Chrome host registered. Load the extension in Chrome.", "Chrome 通信程序已注册，请加载扩展。"),
      "notConfigured": tr("No browser connected yet.", "尚未配置浏览器。"),
      "codex": tr("Added. Open a new Codex session.", "已添加，请新建 Codex 会话。"),
      "registered": tr("This MCP name already exists. Nothing was changed.", "已有同名 MCP，未更改配置。"),
      "noCodex": tr(
        "Codex CLI not found. Use the executable path below.", "未找到 Codex CLI，可以复制程序路径。"),
      "browserBusy": tr(
        "Finish any task and quit the active browser before changing setup.",
        "请先结束任务，退出已连接的浏览器后再更改配置。"),
      "tooLong": tr("Check the length of your input.", "请检查输入长度。"),
      "hostConflict": tr(
        "An existing host uses a different app path. Nothing was overwritten.",
        "已有通信程序使用其他应用路径，未覆盖。"),
      "moveFirst": tr(
        "Move the app to Applications, eject the disk image and reopen.", "请先将应用移到「应用程序」，推出映像后重新打开。"
      ),
      "badPlanner": tr(
        "Check the planner URL, model ID and key. No request was sent.",
        "请检查规划模型的地址、模型 ID 和密钥。尚未发送请求。"),
      "badDecision": tr(
        "Check the decision model, URL, workspace and key. No request was sent.",
        "请检查决策模型、接口地址、业务空间和密钥。尚未发送请求。"),
      "cloudFailed": tr(
        "Sample stopped. Check model access, response format and keys. No automatic retry.",
        "示例已停止。请检查模型权限、返回格式和密钥。不会自动重试。"),
      "timedOut": tr("Stopped after the time limit. No automatic retry.", "已超时停止，不会自动重试。"),
    ]
    let summary =
      tr(r.total == 1 ? "task" : "tasks", "个任务") + " · " + String(r.verified ?? 0) + "/"
      + String(r.steps ?? 0)
      + " " + tr("choices verified", "次选择正确")
    let message =
      r.passed != nil
      ? "\(r.passed!)/\(r.total ?? 0) " + summary
      : messages[r.result]
        ?? tr("Setup failed. Check the app location and try again.", "配置失败，请检查应用位置后重试。")
    return Text(message).font(.system(size: 13, weight: .medium)).foregroundStyle(navy)
      .fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading)
      .padding(11).background(tint.opacity(0.09), in: RoundedRectangle(cornerRadius: 9))
      .accessibilityIdentifier("trialResult")
  }
}

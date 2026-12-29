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

  private func tr(_ phrase: Phrase) -> String { engine.tr(phrase) }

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
    dialog.message = tr(.chooseChrome)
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
        LanguagePicker(engine: engine).pickerStyle(.menu).frame(width: 116)
        Button {
          engine.dismiss()
        } label: {
          Image(systemName: "xmark").frame(width: 24, height: 24)
        }
        .buttonStyle(.plain).help(tr(.hide))
      }
      Picker(tr(.setup), selection: $tab) {
        Text(tr(.tryIt)).tag(0)
        Text(tr(.browser)).tag(1)
        Text(tr(.models)).tag(2)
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
              Text(tr(.working))
              Spacer()
              Button(tr(.stop)) { actions.cancel() }
            }
          } else if let reply = actions.reply {
            status(reply)
          }
        }.frame(maxWidth: .infinity, alignment: .leading).padding(16)
      }
      .background(.white, in: RoundedRectangle(cornerRadius: 14))
      HStack {
        Button(tr(.quit)) { NSApp.terminate(nil) }.buttonStyle(.plain)
          .keyboardShortcut("q")
        Spacer()
        Text("⌃⌥R").font(.system(.caption, design: .monospaced)).foregroundStyle(.secondary)
        Button(tr(.openPanel)) { close() }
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
      heading("play.circle", tr(.startLocal))
      note(
        tr(.practiceHelp))
      Button(tr(.offlineTest)) { actions.run(["method": "offline"]) }
        .buttonStyle(.borderedProminent).disabled(actions.busy).accessibilityIdentifier("trialRun")
      Divider()
      heading("cube", tr(.explore3D))
      note(
        tr(.exploreHelp))
      Button(tr(.openExplorer)) {
        NSWorkspace.shared.open(resources.appendingPathComponent("Explorer.html"))
      }
      Divider()
      note(
        tr(.liveHelp))
    }
  }
  private var browserView: some View {
    Group {
      heading("globe", tr(.chooseBrowser))
      Picker("", selection: $regular) {
        Text("Chrome for Testing").tag(false)
        Text("Google Chrome").tag(true)
      }.labelsHidden().pickerStyle(.segmented).disabled(actions.busy)
      if (regular && actions.browser == "dedicated") || (!regular && actions.browser == "regular") {
        note(
          tr(.switchBrowser))
      }
      if regular {
        note(
          tr(.regularChrome))
        Button(tr(.registerChrome)) {
          actions.run(["method": "regular"])
        }.disabled(actions.busy)
        if actions.browser == "regular" {
          note(
            tr(.loadUnpacked))
          Button(copied ? tr(.copied) : tr(.copyFolder)) {
            copy(resources.appendingPathComponent("extension").path)
          }
        }
      } else {
        note(
          tr(.dedicatedChrome))
        Link(
          tr(.downloadChrome),
          destination: URL(string: "https://googlechromelabs.github.io/chrome-for-testing/")!)
        note(
          tr(.moveChrome))
        Button(tr(.selectApp)) { chooseBrowser() }
          .buttonStyle(.borderedProminent).disabled(actions.busy)
      }
      Divider()
      note(
        tr(.firstSearch))
    }
  }

  private func customFields(_ slot: Binding<ModelSlot>, role: String) -> some View {
    let endpoint = slot.wrappedValue.kind == "systemone" ? "/systemone" : "/chat/completions"
    return VStack(alignment: .leading, spacing: 6) {
      TextField(tr(.apiURL) + endpoint, text: slot.url)
        .textContentType(.none).accessibilityIdentifier(role + "URL")
      HStack(spacing: 8) {
        TextField(tr(.modelID), text: slot.model)
          .textContentType(.none).accessibilityIdentifier(role + "Model")
        if slot.wrappedValue.local && slot.wrappedValue.url.lowercased().hasPrefix("http://") {
          note(tr(.localHTTP))
        } else {
          SecureField(tr(.apiKey), text: slot.key).accessibilityIdentifier(role + "Key")
        }
      }
    }
  }

  @ViewBuilder private var models: some View {
    if let scope = engine.task.modelReady {
      heading(
        "checkmark.shield",
        scope == "mcp"
          ? tr(.mcpAuthorized)
          : tr(.desktopAuthorized))
      note(
        engine.task.modelPolicy == "adaptive"
          ? tr(.onDemandHelp)
          : tr(.everyStepHelp))
      note(
        scope == "mcp"
          ? tr(.mcpInstruction)
          : tr(.desktopInstruction))
      note(
        tr(.grantLifetime))
      Button(tr(.revoke)) {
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
        heading("slider.horizontal.3", tr(.chooseModels))
        Spacer()
        if planner.isPreset && chooser.isPreset {
          Label(tr(.recommended), systemImage: "checkmark.circle")
            .font(.system(size: 12, weight: .medium)).foregroundStyle(tint)
        } else {
          Button(tr(.useRecommended)) {
            forget()
            planner = ModelSlot("deepseek")
            chooser = ModelSlot("qwen")
            tokenPlan = true
            actions.reply = nil
          }.controlSize(.small).accessibilityIdentifier("resetModels")
        }
      }

      Picker(tr(.useFor), selection: $purpose) {
        Text(tr(.practice)).tag("sample")
        Text(tr(.nextDesktop)).tag("desktop")
        Text(tr(.nextMCP)).tag("mcp")
      }.pickerStyle(.segmented).labelsHidden().accessibilityIdentifier("modelPurpose")
      if purpose != "sample" {
        HStack {
          Text(tr(.mode)).font(.headline)
          Spacer()
          Picker(tr(.decisions), selection: $policy) {
            Text(tr(.everyStep)).tag("serial")
            Text(tr(.onDemand)).tag("adaptive")
          }.pickerStyle(.segmented).fixedSize().labelsHidden().accessibilityIdentifier(
            "decisionPolicy")
        }
      }
      HStack {
        Text(tr(.planner)).font(.headline)
        Spacer()
        Picker(tr(.planner), selection: $planner.kind) {
          Text("DeepSeek Flash").tag("deepseek")
          Text(tr(.customChat)).tag("chat")
        }.labelsHidden().pickerStyle(.segmented).fixedSize().accessibilityIdentifier("plannerKind")
      }
      if planner.isPreset {
        SecureField(tr(.deepSeekKey), text: $planner.key).accessibilityIdentifier("plannerKey")
      } else {
        customFields($planner, role: "planner")
      }
      Divider()
      HStack {
        Text(tr(.decision)).font(.headline)
        Spacer()
        Picker(tr(.decision), selection: $chooser.kind) {
          Text(tr(.qwen)).tag("qwen")
          Text(tr(.customChat)).tag("chat")
          Text("System One").tag("systemone")
        }.labelsHidden().pickerStyle(.segmented).fixedSize().accessibilityIdentifier("decisionKind")
      }
      if chooser.isPreset {
        Picker(tr(.qwenAccount), selection: $tokenPlan) {
          Text("Token Plan").tag(true)
          Text(tr(.studio)).tag(false)
        }.pickerStyle(.segmented).labelsHidden()
        if !tokenPlan {
          TextField(tr(.workspace), text: $workspace)
            .textContentType(.none).accessibilityIdentifier("qwenWorkspace")
        }
        SecureField(tr(tokenPlan ? .qwenPlanKey : .qwenKey), text: $chooser.key)
          .accessibilityIdentifier("decisionKey")
      } else {
        customFields($chooser, role: "decision")
      }
      if purpose == "sample" {
        note(
          tr(.sampleConsent))
      } else {
        if policy == "adaptive" {
          note(tr(.adaptiveHelp))
        }
        note(tr(.liveConsent))
      }
      Toggle(
        tr(.agree), isOn: $confirm
      )
      .font(.system(size: 12)).fixedSize(horizontal: false, vertical: true)
      .accessibilityIdentifier("modelConsent")
      Button(
        purpose == "sample"
          ? tr(.runOnce)
          : purpose == "mcp"
            ? tr(.allowMCP)
            : tr(.allowDesktop)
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
      heading("link", tr(.connectCodex))
      note(
        tr(.codexHelp))
      note(
        tr(.agentHelp))
      Button(tr(.addCodex)) { actions.run(["method": "codex"]) }
        .buttonStyle(.borderedProminent).disabled(actions.busy)
      Divider()
      note(
        tr(.stdioHelp))
      Button(copied ? tr(.copied) : tr(.copyMCP)) {
        copy(resources.appendingPathComponent("reflexlab-mcp").path)
      }
    }
  }

  private func status(_ r: TrialReply) -> some View {
    let messages = [
      "dedicated": tr(.dedicatedDone),
      "regular": tr(.registered),
      "notConfigured": tr(.noBrowser),
      "codex": tr(.added),
      "registered": tr(.alreadyExists),
      "noCodex": tr(.noCLI),
      "browserBusy": tr(.browserBusy),
      "tooLong": tr(.tooLong),
      "hostConflict": tr(.hostConflict),
      "moveFirst": tr(.moveFirst),
      "badPlanner": tr(.badPlanner),
      "badDecision": tr(.badDecision),
      "cloudFailed": tr(.cloudFailed),
      "timedOut": tr(.timedOut),
    ]
    let summary =
      tr(r.total == 1 ? .oneTask : .manyTasks) + " · " + String(r.verified ?? 0) + "/"
      + String(r.steps ?? 0)
      + " " + tr(.choicesVerified)
    let message =
      r.passed != nil
      ? "\(r.passed!)/\(r.total ?? 0) " + summary
      : messages[r.result]
        ?? tr(.setupFailed)
    return Text(message).font(.system(size: 13, weight: .medium)).foregroundStyle(navy)
      .fixedSize(horizontal: false, vertical: true).frame(maxWidth: .infinity, alignment: .leading)
      .padding(11).background(tint.opacity(0.09), in: RoundedRectangle(cornerRadius: 9))
      .accessibilityIdentifier("trialResult")
  }
}

import AppKit
import Foundation
import QuartzCore
import SwiftUI

struct Plan: Decodable, Equatable {
  let query, category, site: String
  let count: Int
  let position: Int?
  let name, title: String?
  var displayName: String { name ?? (site == "apple-us" ? "Apple US" : "Sanmin") }
}
struct Step: Decodable, Equatable {
  let action, label: String
  let url, via: String?
  let elapsedMs: Double
}
struct ModelProgress: Decodable, Equatable {
  var policy: String?
  var localDecisions: Int?
  var phase: String
  var plannerRequests, decisionRequests: Int
}
struct Snapshot: Decodable, Equatable {
  var modelReady, modelPolicy: String?
  var models: ModelProgress?
  var phase: String?
  var id, error, rejected, source: String?
  var connected, catalogAvailable: Bool?
  var engine, pointerSpeed, pauseReason, dragSpeed, takeoverCause: String?
  var plan: Plan?
  var steps: [Step]?
  var totalMs, created: Double?
  var active: Bool { phase == "running" || phase == "paused" }
  var paused: Bool { phase == "paused" }
}

final class Bridge: ObservableObject {
  static let trial = Bundle.main.object(forInfoDictionaryKey: "ReflexLabTrial") as? Bool == true
  @Published var showTrial = Bridge.trial && !UserDefaults.standard.bool(forKey: "StartedTrial")
  @Published var task = Snapshot()
  @Published var text = ""
  @Published var pointerSpeed = "browser" {
    didSet {
      if pointerSpeed != oldValue { speedChanged?(pointerSpeed) }
    }
  }
  var speedChanged: ((String) -> Void)?
  @Published var warning = ""
  @Published var modelMessage = ""
  private var configuring: Int?
  @Published var available = false
  @Published var shortcut = true
  @Published var controlKeys = true
  @Published var zh =
    UserDefaults.standard.object(forKey: "Chinese") as? Bool
    ?? (Locale.preferredLanguages.first?.hasPrefix("zh") ?? false)
  var changed: ((Snapshot) -> Void)?
  var dismiss: () -> Void = {}
  var restore: () -> Void = {}
  // The local bridge replies once per request, in order, including status polls.
  private var sent = 0
  private var received = 0
  private var hiddenForReply: Int?
  private var process: Process?
  private var input: FileHandle?
  private let decoder: JSONDecoder = {
    let decoder = JSONDecoder()
    decoder.keyDecodingStrategy = .convertFromSnakeCase
    return decoder
  }()
  private var buffer = Data()
  private var timer: Timer?
  private var ending = false
  private var ticks = 0
  func tr(_ en: String, _ cn: String) -> String { zh ? cn : en }
  func switchLanguage() {
    zh.toggle()
    UserDefaults.standard.set(zh, forKey: "Chinese")
  }
  func start() {
    guard let resource = Bundle.main.resourceURL else { return }
    let child = Process()
    let toEngine = Pipe()
    let fromEngine = Pipe()
    child.executableURL = resource.appendingPathComponent("reflexlab-ui")
    child.currentDirectoryURL = resource
    child.standardInput = toEngine
    child.standardOutput = fromEngine
    fromEngine.fileHandleForReading.readabilityHandler = { [weak self] pipe in
      let chunk = pipe.availableData
      if chunk.isEmpty {
        pipe.readabilityHandler = nil
        return
      }
      DispatchQueue.main.async { self?.read(chunk) }
    }
    child.terminationHandler = { [weak self] _ in
      DispatchQueue.main.async {
        guard let self, !self.ending else { return }
        self.offline()
      }
    }
    do {
      try child.run()
      process = child
      input = toEngine.fileHandleForWriting
      send("status")
      let poll = Timer(timeInterval: 0.25, repeats: true) { [weak self] _ in
        guard let self else { return }
        self.ticks += 1
        if self.task.active || self.ticks % 4 == 0 { self.send("status") }
      }
      RunLoop.main.add(poll, forMode: .common)
      timer = poll
    } catch { offline() }
  }
  private func restoreIfHidden() {
    guard hiddenForReply != nil else { return }
    hiddenForReply = nil
    restore()
  }
  private func offline() {
    timer?.invalidate()
    available = false
    warning = Self.trial ? tr("Cannot start the bundled engine. Reinstall ReflexLab Trial.", "无法启动内置引擎，请重新安装试用版。") : tr(
      "Desktop engine unavailable. Check the Python installation and reopen the app.",
      "无法连接本地引擎。请检查 Python 运行环境后重新打开应用。")
    restoreIfHidden()
  }
  private func read(_ chunk: Data) {
    buffer.append(chunk)
    while let end = buffer.firstIndex(of: 10) {
      let row = Data(buffer[..<end])
      buffer.removeSubrange(...end)
      received += 1
      let alreadyHidden = hiddenForReply == received
      guard let incoming = try? decoder.decode(Snapshot.self, from: row) else {
        warning = tr("Invalid reply from the local engine.", "本地引擎返回了无效数据。")
        if alreadyHidden { restoreIfHidden() }
        continue
      }
      if !available { available = true }
      if configuring == received {
        configuring = nil
        modelMessage = incoming.rejected.map { _ in
          tr("Check both endpoints, model IDs and keys. No task was authorized.",
             "请检查两端地址、模型 ID 和密钥，本次未授权。")
        } ?? ""
        if incoming.rejected != nil { continue }
      }
      if let rejected = incoming.rejected {
        warning = rejected
        if alreadyHidden { restoreIfHidden() }
        continue
      }
      if alreadyHidden { hiddenForReply = nil }
      if incoming != task {
        let new = incoming.id != task.id
        let enteringNative = new || task.paused || task.pointerSpeed == nil
        if incoming.active { showTrial = false }
        task = incoming
        if !alreadyHidden && incoming.pointerSpeed != nil && incoming.phase == "running"
          && enteringNative
        {
          dismiss()
        }
        if new { warning = "" }
        changed?(incoming)
      }
    }
  }
  private var preparation: Process?
  func prepareDrag() {
    guard !task.active, preparation?.isRunning != true, task.dragSpeed == nil,
      pointerSpeed != "browser", let resources = Bundle.main.resourceURL
    else { return }
    let worker = Process()
    worker.executableURL = resources.appendingPathComponent("reflexlab-catalog")
    worker.arguments = ["--prepare-drag", pointerSpeed]
    worker.standardOutput = FileHandle.nullDevice
    worker.standardError = FileHandle.nullDevice
    let failure = tr(
      "Check Accessibility, Input Monitoring and the two test windows.",
      "请检查辅助功能、输入监控权限和两个测试窗口。")
    worker.terminationHandler = { [weak self] process in
      DispatchQueue.main.async {
        guard let self, !self.ending else { return }
        self.preparation = nil
        if process.terminationStatus != 0 { self.warning = failure }
        self.send("status")
      }
    }
    do {
      try worker.run()
      preparation = worker
      warning = ""
    } catch { warning = failure }
  }
  func send(_ method: String) {
    guard let input, process?.isRunning == true else { return }
    var req = ["method": method]
    if method == "run" {
      guard hiddenForReply == nil else { return }
      let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
      if trimmed.lowercased().hasPrefix("drag ")
        || trimmed.hasPrefix("从") && trimmed.contains("逐个拖到")
      {
        req["method"] = "drag"
      }
      req["goal"] = text
      if task.modelReady == "desktop" { req["models"] = "live" }
      if pointerSpeed != "browser" { req["pointer_speed"] = pointerSpeed }
      warning = ""
    }
    if method != "status" && method != "run" {
      guard let id = task.id, task.active else { return }
      req["task_id"] = id
    }
    do {
      var data = try JSONSerialization.data(withJSONObject: req)
      data.append(10)
      sent += 1
      if req["method"] == "drag" && (pointerSpeed == "rapid" || task.dragSpeed == "rapid") {
        // The prepared worker can start before the reply reaches the main queue.
        // Get the nonactivating panel out of its way before consuming the grant.
        hiddenForReply = sent
        dismiss()
      }
      try input.write(contentsOf: data)
      // Let the worker arm its input tap during the WindowServer update.
      if hiddenForReply == sent { CATransaction.flush() }
    } catch { offline() }
  }
  // The private UI pipe owns the credentials. No model configuration goes to MCP.
  func configureModels(_ request: [String:String]) {
    guard Self.trial, let input, process?.isRunning == true, configuring == nil else { return }
    do {
      var data = try JSONSerialization.data(withJSONObject: request)
      guard data.count <= 8192 else {
        modelMessage = tr("Check the length of your input.", "请检查输入长度。")
        return
      }
      data.append(10)
      modelMessage = ""
      sent += 1
      configuring = sent
      try input.write(contentsOf: data)
    } catch { offline() }
  }
  func togglePause() { send(task.paused ? "resume" : "pause") }
  func close() {
    ending = true
    timer?.invalidate()
    if task.active { send("stop") }
    try? input?.close()
  }
}

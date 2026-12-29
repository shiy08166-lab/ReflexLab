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
  func t(_ phrase: Phrase) -> String { engine.tr(phrase) }
  var apple: String {
    t(.appleGoal)
  }
  var books: String {
    t(.bookGoal)
  }
  var boards: String {
    t(.boardsGoal)
  }
  var parts: String {
    t(.partsGoal)
  }
  var dragExample: String {
    t(.dragGoal)
  }
  var authors: String {
    t(.authorsGoal)
  }
  var message: String {
    if task.paused && task.pauseReason == "verification" {
      return t(.verifyManually)
    }
    if task.paused && task.pauseReason == "takeover" {
      switch task.takeoverCause {
      case "input": return t(.inputDetected)
      case "monitor":
        return t(.monitorStopped)
      case "position":
        return t(.pointerChanged)
      case "focus":
        return t(.focusLost)
      case "window":
        return t(.checkBoth)
      default: break
      }
      return t(.takeover)
    }
    let error = engine.warning.isEmpty ? task.error ?? "" : engine.warning
    guard engine.language != .english && !error.isEmpty else { return error }
    if error.contains("Model") || error.contains("model") || error.contains("Decision did") {
      return t(.modelRejected)
    }
    if error.contains("Trial setup") { return t(.chooseFirst) }
    if error.contains("Input Monitoring") { return t(.nativePermissions) }
    if error.contains("mac extra") { return t(.macExtras) }
    if error.contains("Prepare a Finder drag") { return t(.prepareFirst) }
    if error.contains("sample names") || error.contains("prepared file names") {
      return t(.fileNames)
    }
    if error.contains("speed chosen") { return t(.useSpeed) }
    if error.contains("Interrupted after pressing") { return t(.dragInterrupted) }
    if error.contains("native pointer speed") { return t(.catalogOnly) }
    if error.hasPrefix("Try Drag") { return t(.dragHelp) }
    if error.hasPrefix("Try a named result") { return t(.catalogHelp) }
    if error.contains("catalog browser") { return t(.catalogBrowser) }
    if error.contains("catalog") || error.contains("No unique")
      || error.contains("confirm the requested step")
    {
      return t(.ambiguous)
    }
    if error.hasPrefix("Try ") { return t(.shoppingHelp) }
    if error.contains("timeout") || error.contains("Timed out") {
      return t(.pageTimeout)
    }
    if error.contains("Choose a result") { return t(.firstTen) }
    if error.contains("Choose Apple") { return t(.unsupportedStore) }
    if error.contains("Only search") { return t(.readOnlyHelp) }
    if error.contains("filter") || error.contains("categor") || error.hasPrefix("Specify ") {
      return t(.filterHelp)
    }
    if error.contains("enough matching") { return t(.tooFew) }
    if error.contains("did not connect") || error.contains("extension enabled") {
      return t(.noExtension)
    }
    if error.contains("tab closed") || error.contains("selection changed") {
      return t(.changedPage)
    }
    if error.contains("disconnected") || error.contains("restarted") {
      return t(.chromeLost)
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
        Button(t(.setup)) { engine.showTrial = true }
          .disabled(task.active).accessibilityIdentifier("trialSetup")
      }
      Menu {
        Menu(t(.languageLabel)) {
          LanguagePicker(engine: engine).pickerStyle(.inline)
        }
        Button(t(.reports)) {
          let base = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(
            Bridge.trial
              ? "Library/Application Support/ReflexLab Trial"
              : "Library/Application Support/ReflexLab")
          let folder = base.appendingPathComponent("runs")
          NSWorkspace.shared.open(
            FileManager.default.fileExists(atPath: folder.path) ? folder : base)
        }
        Divider()
        Button(t(.quitApp)) { NSApplication.shared.terminate(nil) }
          .keyboardShortcut("q")
      } label: {
        Image(systemName: "ellipsis.circle").font(.system(size: 17))
      }.menuStyle(.borderlessButton).menuIndicator(.hidden).fixedSize().accessibilityLabel(
        t(.settings))
      Button {
        engine.dismiss()
      } label: {
        Image(systemName: "xmark").font(.system(size: 13, weight: .semibold)).frame(
          width: 24, height: 24)
      }.buttonStyle(.plain).help(t(.hidePanel)).accessibilityLabel(
        t(.hidePanel))
    }
  }
  var pointerControls: some View {
    VStack(alignment: .leading, spacing: 5) {
      HStack(spacing: 12) {
        Label(t(.pointer), systemImage: "cursorarrow.motionlines")
          .font(.system(size: 13, weight: .semibold)).foregroundColor(teal)
        Picker(
          t(.catalogPointer),
          selection: Binding(
            get: { task.active ? task.pointerSpeed ?? "browser" : engine.pointerSpeed },
            set: { engine.pointerSpeed = $0 }
          )
        ) {
          Text(t(.browser)).tag("browser")
          Text(t(.slow)).tag("slow")
          Text(t(.normal)).tag("normal")
          Text(t(.fast)).tag("fast")
          Text(t(.rapid)).tag("rapid")
        }
        .labelsHidden().pickerStyle(.segmented).disabled(task.active)
        .accessibilityIdentifier("pointerSpeed")
      }
      if (task.active ? task.pointerSpeed : engine.pointerSpeed) == "rapid" {
        Text(
          t(.rapidHint)
        )
        .font(.system(size: 12)).foregroundColor(muted)
      } else {
        Text(
          (task.active ? task.pointerSpeed == nil : engine.pointerSpeed == "browser")
            ? t(.speedHint)
            : t(.takeoverHint)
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
        prompt: Text(t(.prompt)).foregroundColor(
          muted),
        axis: .vertical
      )
      .textFieldStyle(.plain).font(.system(size: 16, weight: .medium))
      .lineLimit(2...3).focused($focus).disabled(task.active)
      .accessibilityLabel(t(.task)).accessibilityIdentifier("goal")
      .frame(height: 62, alignment: .topLeading)
      HStack(spacing: 8) {
        if task.active {
          if task.source == "mcp" { badge("MCP") }
          Text(
            task.paused
              ? t(.paused)
              : task.models?.phase == "planning"
                ? t(.planning)
                : task.models?.phase == "deciding"
                  ? t(.choosing)
                  : task.engine == "drag"
                    ? t(.dragging)
                    : task.connected == true
                      ? t(.waitingPage) : t(.opening)
          )
          .font(.system(size: 13, weight: .semibold)).foregroundColor(teal)
          Spacer()
          Button {
            engine.togglePause()
          } label: {
            Label(
              task.paused ? t(.resume) : t(.pause),
              systemImage: task.paused ? "play.fill" : "pause.fill")
          }.buttonStyle(Pill(background: pale, foreground: teal)).help("⌃⌥P")
            .accessibilityIdentifier("pause")
          Button {
            engine.send("stop")
          } label: {
            Label(t(.stop), systemImage: "stop.fill")
          }.buttonStyle(
            Pill(background: Color(red: 0.73, green: 0.21, blue: 0.18), foreground: .white)
          ).help("⌃⌥S · Esc")
            .accessibilityIdentifier("stop")
        } else {
          sample("Apple US", "apple.logo", apple)
          sample(t(.sanmin), "book.closed", books)
          if Bridge.trial || task.catalogAvailable == true {
            Menu {
              if task.catalogAvailable == true {
                Button("Arduino") { useSample(boards) }
                Button("Adafruit") { useSample(parts) }
                Button("Project Gutenberg") { useSample(authors) }
                Divider()
              }
              if let speed = task.dragSpeed {
                Button(t(.dragSample)) {
                  engine.pointerSpeed = speed
                  useSample(dragExample)
                }
              } else {
                Button(t(.prepareDrag)) {
                  if engine.text.isEmpty { useSample(dragExample) }
                  engine.prepareDrag()
                }.disabled(engine.pointerSpeed == "browser")
              }
            } label: {
              Label(t(.more), systemImage: "ellipsis.circle")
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
              Text(task.modelReady == "desktop" ? t(.runModels) : t(.run))
              Text("⌘↩").font(.system(size: 12, weight: .medium)).opacity(0.8)
            }
          }.buttonStyle(Pill(background: canRun ? teal : edge, foreground: canRun ? .white : muted))
            .disabled(!canRun).keyboardShortcut(.return, modifiers: .command).accessibilityLabel(
              t(.run)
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
      Text(t(.tryTask)).font(.system(size: 13, weight: .semibold)).foregroundStyle(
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
    case "paused": return t(.paused)
    case "done": return t(.verified)
    case "stopped": return t(.stopped)
    case "failed": return t(.attention)
    default: return t(.active)
    }
  }
  func timeline(_ plan: Plan) -> some View {
    let steps = task.steps ?? []
    let names =
      task.engine == "drag"
      ? Array(repeating: t(.drag), count: 3)
      : [t(.search), t(.filter), t(.openPage)]
    let labels = [
      plan.query, plan.category,
      plan.title
        ?? t(.resultNumber).replacingOccurrences(of: "{n}", with: String(plan.position ?? 1)),
    ]
    return VStack(alignment: .leading, spacing: 7) {
      HStack {
        Text(plan.site == "sanmin" ? t(.sanmin) : plan.displayName).fontWeight(.semibold)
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
            copied ? t(.copied) : t(.copyLink),
            systemImage: copied ? "checkmark" : "link"
          )
          .font(.system(size: 12, weight: .medium)).foregroundColor(teal)
        }.buttonStyle(.plain).help(url)
      } else if task.active {
        Text(
          engine.controlKeys
            ? t(.controlKeys)
            : t(.shortcutBusy)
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
            ? t(.dragReady)
            : task.engine == "drag"
              ? t(.dragRoute)
              : task.connected == true
                ? t(.connected) : t(.opensOnRun))
        Text("·")
        Text(
          task.engine == "drag" || task.dragSpeed != nil
            ? t(.samples)
            : task.engine == "catalog"
              ? t(.isolated) : t(.readOnly))
        Spacer()
        if let ready = task.modelReady {
          let client = ready == "mcp" ? t(.mcpReady) : t(.desktopReady)
          let policy = task.modelPolicy == "adaptive" ? t(.onDemand) : t(.models)
          Text(policy + " · " + client).foregroundStyle(teal)
        } else if let m = task.models {
          let local = m.policy == "adaptive" ? t(.localCount) + String(m.localDecisions ?? 0) : ""
          Text(
            t(.planCount) + String(m.plannerRequests) + local + t(.choiceCount)
              + String(m.decisionRequests)
          ).foregroundStyle(teal)
        } else {
          Text(engine.shortcut ? t(.showPanel) : t(.useMenu))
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

struct LanguagePicker: View {
  @ObservedObject var engine: Bridge

  var body: some View {
    Picker(engine.tr(.languageLabel), selection: $engine.language) {
      ForEach(InterfaceLanguage.allCases, id: \.self) { option in
        Text(verbatim: option.label).tag(option)
      }
    }.labelsHidden().accessibilityIdentifier("interfaceLanguage")
  }
}

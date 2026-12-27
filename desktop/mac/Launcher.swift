import AppKit
import Carbon.HIToolbox
import SwiftUI

extension Notification.Name {
  static let reflexClear = Notification.Name("ReflexLab.clearFields")
  static let reflexFocus = Notification.Name("ReflexLab.focus")
}
final class TaskPanel: NSPanel {
  override var canBecomeKey: Bool { true }
}

final class AppController: NSObject, NSApplicationDelegate {
  private let engine = Bridge()
  private var panel: TaskPanel!
  private var regularOrigin: NSPoint?
  private var item: NSStatusItem!
  private var keys: [UInt32: EventHotKeyRef] = [:]
  private var handler: EventHandlerRef?
  private var monitor: Any?
  private var shownPause: String?

  func applicationDidFinishLaunching(_ note: Notification) {
    item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    item.button?.target = self
    item.button?.action = #selector(toggle)
    item.button?.toolTip = "ReflexLab  ⌃⌥R"
    setIcon("bolt.horizontal.fill")
    let view = NSHostingView(rootView: Dashboard(engine: engine))
    view.safeAreaRegions = []
    panel = TaskPanel(
      contentRect: CGRect(origin: .zero, size: view.fittingSize),
      styleMask: [.titled, .fullSizeContentView, .nonactivatingPanel], backing: .buffered,
      defer: false)
    panel.title = "ReflexLab"
    panel.titleVisibility = .hidden
    panel.titlebarAppearsTransparent = true
    panel.titlebarSeparatorStyle = .none
    panel.isReleasedWhenClosed = false
    panel.isMovableByWindowBackground = true
    panel.hidesOnDeactivate = false
    panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
    panel.level = .floating
    panel.contentView = view
    panel.center()
    engine.dismiss = { [weak self] in
      guard let self else { return }
      NotificationCenter.default.post(name: .reflexClear, object: nil)
      let behavior = self.panel.animationBehavior
      let rapid =
        self.engine.task.pointerSpeed == "rapid" || self.engine.pointerSpeed == "rapid"
        || self.engine.task.dragSpeed == "rapid"
      if rapid { self.panel.animationBehavior = .none }
      self.panel.orderOut(nil)
      self.panel.animationBehavior = behavior
    }
    engine.restore = { [weak self] in self?.show() }
    engine.speedChanged = { [weak self] speed in self?.positionPanel(rapid: speed == "rapid") }
    engine.changed = { [weak self] snapshot in self?.refresh(snapshot) }
    bindKeys()
    monitor = NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] event in
      guard let self, self.panel.isKeyWindow, event.keyCode == 53 else { return event }
      if self.engine.task.active { self.engine.send("stop") } else { self.engine.dismiss() }
      return nil
    }
    engine.start()
    show()
  }
  private func setIcon(_ name: String) {
    let image = NSImage(systemSymbolName: name, accessibilityDescription: "ReflexLab")
    image?.isTemplate = true
    item.button?.image = image
  }
  private func refresh(_ s: Snapshot) {
    if panel.isVisible && s.dragSpeed == "rapid" { positionPanel(rapid: true) }
    setIcon(s.paused ? "pause.circle.fill" : s.active ? "bolt.circle.fill" : "bolt.horizontal.fill")
    if s.paused && s.pointerSpeed != nil {
      if shownPause != s.id {
        shownPause = s.id
        // Explain the pause without taking focus from a website check.
        panel.orderFrontRegardless()
      }
    } else {
      shownPause = nil
    }
    if s.active {
      let pause = register(kVK_ANSI_P, id: 2)
      let stop = register(kVK_ANSI_S, id: 3)
      engine.controlKeys = pause && stop
    } else {
      for id in [UInt32(2), UInt32(3)] {
        if let ref = keys.removeValue(forKey: id) { UnregisterEventHotKey(ref) }
      }
    }
  }
  private func register(_ code: Int, id: UInt32) -> Bool {
    if keys[id] != nil { return true }
    var ref: EventHotKeyRef?
    let hotKey = EventHotKeyID(signature: 0x5246_4C58, id: id)
    let status = RegisterEventHotKey(
      UInt32(code), UInt32(controlKey | optionKey), hotKey,
      GetApplicationEventTarget(), 0, &ref)
    if status == noErr, let ref {
      keys[id] = ref
      return true
    }
    return false
  }
  private func bindKeys() {
    var type = EventTypeSpec(
      eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
    let result = InstallEventHandler(
      GetApplicationEventTarget(),
      { _, event, pointer in
        guard let pointer, let event else { return OSStatus(eventNotHandledErr) }
        var key = EventHotKeyID()
        let err = GetEventParameter(
          event, EventParamName(kEventParamDirectObject),
          EventParamType(typeEventHotKeyID), nil,
          MemoryLayout<EventHotKeyID>.size, nil, &key)
        guard err == noErr && key.signature == 0x5246_4C58 else {
          return OSStatus(eventNotHandledErr)
        }
        let owner = Unmanaged<AppController>.fromOpaque(pointer).takeUnretainedValue()
        switch key.id {
        case 1: owner.toggle()
        case 2: owner.engine.togglePause()
        case 3: owner.engine.send("stop")
        default: return OSStatus(eventNotHandledErr)
        }
        return noErr
      }, 1, &type, Unmanaged.passUnretained(self).toOpaque(), &handler)
    engine.shortcut = result == noErr && register(kVK_ANSI_R, id: 1)
  }
  @objc func toggle() {
    if panel.isVisible && panel.isKeyWindow { engine.dismiss() } else { show() }
  }
  private func positionPanel(rapid: Bool) {
    if rapid, let screen = panel.screen ?? NSScreen.main {
      // Keep the panel to the right of the workspace's short drag route.
      guard regularOrigin == nil, screen.visibleFrame.width >= 1250 else { return }
      regularOrigin = panel.frame.origin
      var origin = panel.frame.origin
      origin.x = screen.visibleFrame.maxX - panel.frame.width - 16
      panel.setFrameOrigin(origin)
    } else if let regularOrigin {
      panel.setFrameOrigin(regularOrigin)
      self.regularOrigin = nil
    }
  }
  func show() {
    let rapid = engine.pointerSpeed == "rapid" || engine.task.dragSpeed == "rapid"
    positionPanel(rapid: rapid)
    if !rapid {
      NSApp.activate(ignoringOtherApps: true)
    }
    panel.makeKeyAndOrderFront(nil)
    panel.orderFrontRegardless()
    NotificationCenter.default.post(name: .reflexFocus, object: nil)
  }
  func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
    show()
    return true
  }
  func applicationWillTerminate(_ note: Notification) {
    engine.close()
    for ref in keys.values { UnregisterEventHotKey(ref) }
    if let handler { RemoveEventHandler(handler) }
    if let monitor { NSEvent.removeMonitor(monitor) }
    NSStatusBar.system.removeStatusItem(item)
  }
}

@main struct DesktopApp {
  static func main() {
    signal(SIGPIPE, SIG_IGN)
    let app = NSApplication.shared
    app.setActivationPolicy(.accessory)
    let controller = AppController()
    app.delegate = controller
    withExtendedLifetime(controller) { app.run() }
  }
}

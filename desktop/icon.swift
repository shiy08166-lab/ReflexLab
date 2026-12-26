// Build a resolution-independent, local app icon. No network assets.
import AppKit

let folder = URL(fileURLWithPath: CommandLine.arguments[1])
for size in [16, 32, 128, 256, 512] {
  for scale in [1, 2] {
    let pixels = size * scale
    let rep = NSBitmapImageRep(
      bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels,
      bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
      colorSpaceName: .deviceRGB,
      bytesPerRow: 0, bitsPerPixel: 0)!
    let context = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = context
    let factor = CGFloat(pixels) / 1024
    context.cgContext.scaleBy(x: factor, y: factor)
    let shape = NSBezierPath(
      roundedRect: NSRect(x: 90, y: 90, width: 844, height: 844), xRadius: 196, yRadius: 196)
    NSGradient(
      starting: NSColor(srgbRed: 0.07, green: 0.25, blue: 0.28, alpha: 1),
      ending: NSColor(srgbRed: 0.035, green: 0.09, blue: 0.13, alpha: 1))!.draw(
        in: shape, angle: -65)
    let mark = NSBezierPath()
    mark.move(to: NSPoint(x: 181, y: 437))
    for p in [(535, 708), (516, 550), (852, 587), (474, 307), (499, 477)] {
      mark.line(to: NSPoint(x: p.0, y: p.1))
    }
    mark.close()
    NSColor(srgbRed: 0.42, green: 0.98, blue: 0.78, alpha: 1).setFill()
    mark.fill()
    NSGraphicsContext.restoreGraphicsState()
    let suffix = scale == 1 ? "" : "@2x"
    let data = rep.representation(using: .png, properties: [:])!
    try data.write(to: folder.appendingPathComponent("icon_\(size)x\(size)\(suffix).png"))
  }
}

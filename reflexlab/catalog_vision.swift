// A PNG arrives on stdin. Return recognized lines and centers relative to the viewport.
import Foundation
import Vision

struct Line: Encodable {
  let text: String
  let x: Double
  let y: Double
  let confidence: Float
}

@main
struct ReadViewport {
  static func main() {
    do {
      try recognize()
    } catch {
      exit(1)
    }
  }

  static func recognize() throws {
    let png = FileHandle.standardInput.readDataToEndOfFile()
    guard !png.isEmpty, png.count <= 16_777_216 else { exit(2) }
    let request = VNRecognizeTextRequest()
    request.recognitionLanguages = ["en-US"]
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    try VNImageRequestHandler(data: png, options: [:]).perform([request])
    let lines = (request.results ?? []).compactMap { item -> Line? in
      guard let candidate = item.topCandidates(1).first, candidate.confidence >= 0.6 else {
        return nil
      }
      let box = item.boundingBox
      return Line(
        text: candidate.string, x: box.midX, y: 1.0 - box.midY, confidence: candidate.confidence)
    }
    FileHandle.standardOutput.write(try JSONEncoder().encode(lines))
  }
}

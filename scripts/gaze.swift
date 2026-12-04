// Head pose per frame with Apple's Vision framework (on-device).
//   swift scripts/gaze.swift <dir-of-jpgs>   -> prints CSV: file,pitch_deg,yaw_deg,eye_open,pupil_down
// pitch > 0 = head tilted down (e.g. reading a laptop). pupil_down: pupil position inside the eye
// (0 = top, 1 = bottom); looking down at a screen pushes it up toward 0.6+.
import Foundation
import Vision

let dir = CommandLine.arguments[1]
let files = try FileManager.default.contentsOfDirectory(atPath: dir).filter { $0.hasSuffix(".jpg") }.sorted()
print("file,pitch,yaw,eye_open,pupil_down")
for f in files {
    let url = URL(fileURLWithPath: dir).appendingPathComponent(f)
    let handler = VNImageRequestHandler(url: url, options: [:])
    let rects = VNDetectFaceRectanglesRequest()
    rects.revision = VNDetectFaceRectanglesRequestRevision3   // revision 3 reports pitch/yaw/roll
    try? handler.perform([rects])
    guard let box = (rects.results ?? []).max(by: { $0.boundingBox.width < $1.boundingBox.width }) else {
        print("\(f),,,,"); continue
    }
    let req = VNDetectFaceLandmarksRequest()
    req.inputFaceObservations = [box]
    try? handler.perform([req])
    let face = (req.results ?? []).first ?? box
    let deg = 180.0 / Double.pi
    let pitch = (box.pitch?.doubleValue ?? .nan) * deg
    let yaw = (box.yaw?.doubleValue ?? .nan) * deg
    var open = Double.nan, pdown = Double.nan
    if let lm = face.landmarks, let le = lm.leftEye, let re = lm.rightEye,
       let lp = lm.leftPupil, let rp = lm.rightPupil {
        func span(_ r: VNFaceLandmarkRegion2D) -> (Double, Double, Double) {
            let ys = r.normalizedPoints.map { Double($0.y) }
            let xs = r.normalizedPoints.map { Double($0.x) }
            return (ys.min()!, ys.max()!, (xs.max()! - xs.min()!))
        }
        let (l0, l1, lw) = span(le), (r0, r1, rw) = span(re)
        open = ((l1 - l0) / lw + (r1 - r0) / rw) / 2
        let lpy = Double(lp.normalizedPoints[0].y), rpy = Double(rp.normalizedPoints[0].y)
        // Vision y grows upward; convert to 0 = top of eye, 1 = bottom
        pdown = ((l1 - lpy) / max(1e-6, l1 - l0) + (r1 - rpy) / max(1e-6, r1 - r0)) / 2
    }
    print(String(format: "%@,%.1f,%.1f,%.3f,%.3f", f, pitch, yaw, open, pdown))
}

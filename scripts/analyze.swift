import CoreGraphics
// macOS: swift analyze.swift cover.png [--region x,y,w,h] [--logo x,y,w,h] > reference.json
// Only geometric and color statistics leave this process. No OCR text or photo is saved.
import Foundation
import ImageIO

func log(_ message: String) { FileHandle.standardError.write(Data((message + "\n").utf8)) }
func fail(_ message: String) -> Never {
    log(message)
    exit(1)
}
var argv = Array(CommandLine.arguments.dropFirst())
let studying = argv.first == "--study"
if studying { argv.removeFirst() }
guard let source = argv.first, argv.count % 2 == 1 else {
    fail("用法 swift analyze.swift [--study] cover.png [--region x,y,w,h] [--logo x,y,w,h] [--platform bili]")
}
var options = [String: String]()
for i in stride(from: 1, to: argv.count, by: 2) {
    guard ["--platform", "--region", "--logo"].contains(argv[i]) else { fail("未知参数 \(argv[i])") }
    options[argv[i]] = argv[i + 1]
}
let url = URL(fileURLWithPath: source)
guard let src = CGImageSourceCreateWithURL(url as CFURL, nil),
    let props = CGImageSourceCopyPropertiesAtIndex(src, 0, nil) as? [CFString: Any],
    let width = props[kCGImagePropertyPixelWidth] as? Int, let height = props[kCGImagePropertyPixelHeight] as? Int
else { fail("参考图无法读取") }
let rotated = (props[kCGImagePropertyOrientation] as? Int ?? 1) >= 5
let W = rotated ? height : width
let H = rotated ? width : height
let size = ["square": [1500, 1500], "bili": [1280, 720], "channels": [1280, 1600], "wechat": [900, 383]]
func mismatch(_ id: String) -> Double {
    let s = size[id]!
    return abs(log(Double(W) / Double(H) * Double(s[1]) / Double(s[0])))
}
let key = options["--platform"] ?? size.keys.min(by: { mismatch($0) < mismatch($1) })!
guard let output = size[key] else { fail("未知平台 \(key)") }
if mismatch(key) > 0.1 { log("参考图比例与 \(key) 差异较大，请复核文字区与适配比例。") }
func region(_ label: String) -> CGRect? {
    guard let value = options[label] else { return nil }
    let parts = value.components(separatedBy: ",")
    let p = parts.compactMap(Int.init)
    guard parts.count == 4, p.count == 4, p[0] >= 0, p[1] >= 0, p[2] > 0, p[3] > 0, p[0] <= W - p[2], p[1] <= H - p[3]
    else { fail("\(label) 应为原图左上起算的 x,y,宽,高，且不能越界") }
    return CGRect(x: p[0], y: p[1], width: p[2], height: p[3])
}
let settings: [CFString: Any] = [
    kCGImageSourceCreateThumbnailFromImageAlways: true,
    kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceThumbnailMaxPixelSize: min(960, max(W, H)),
]
guard let image = CGImageSourceCreateThumbnailAtIndex(src, 0, settings as CFDictionary) else { fail("参考图解码失败") }
let w = image.width
let h = image.height
guard min(w, h) >= 64,
    let ctx = CGContext(
        data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 4 * w,
        space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)
else { fail("请提供清晰、完整的封面图") }
func shrink(_ r: CGRect) -> CGRect {
    r.applying(CGAffineTransform(scaleX: CGFloat(w) / CGFloat(W), y: CGFloat(h) / CGFloat(H))).integral
}
let frame = CGRect(x: 0, y: 0, width: w, height: h)
let manual = region("--region").map(shrink)
let mark = region("--logo").map(shrink)
let area = (manual ?? frame).intersection(frame)
guard area.width >= 20, area.height >= 12 else { fail("参考文字区域过小") }
let x1 = Int(area.minX)
let x2 = Int(area.maxX)
let y1 = Int(area.minY)
let y2 = Int(area.maxY)
ctx.setFillColor(gray: 1, alpha: 1)
ctx.fill(frame)
ctx.draw(image, in: frame)
let bytes = ctx.data!.assumingMemoryBound(to: UInt8.self)
struct RGB {
    let r: Int, g: Int, b: Int
    var luminance: Int { (r * 30 + g * 59 + b * 11) / 100 }
    var spread: Int { max(r, g, b) - min(r, g, b) }
    var bin: Int { ((r >> 4) << 8) + ((g >> 4) << 4) + (b >> 4) }
    var hex: String { String(format: "#%02X%02X%02X", r, g, b) }
    func difference(_ other: RGB) -> Int { max(abs(r - other.r), abs(g - other.g), abs(b - other.b)) }
}
struct Bin {
    var n = 0, r = 0, g = 0, b = 0
    mutating func add(_ c: RGB) {
        n += 1
        r += c.r
        g += c.g
        b += c.b
    }
    var mean: RGB { RGB(r: r / n, g: g / n, b: b / n) }
}
func pixel(_ i: Int) -> RGB {
    RGB(r: Int(bytes[i * 4]), g: Int(bytes[i * 4 + 1]), b: Int(bytes[i * 4 + 2]))
}
func popular(_ hist: [Int: Bin]) -> [Bin] {
    hist.sorted { a, b in a.value.n == b.value.n ? a.key < b.key : a.value.n > b.value.n }.map { $0.value }
}
// The median of the outer border is less sensitive to a large white headline than the global mode.
var border = [Int: Bin]()
var hist = [Int: Bin]()
for y in y1..<y2 {
    for x in x1..<x2 {
        if mark?.contains(CGPoint(x: x, y: y)) == true { continue }
        let p = pixel(y * w + x)
        hist[p.bin, default: Bin()].add(p)
        if min(x - x1, x2 - x, y - y1, y2 - y) < max(3, min(x2 - x1, y2 - y1) / 15) {
            border[p.bin, default: Bin()].add(p)
        }
    }
}
guard let bg = popular(border).first?.mean ?? popular(hist).first?.mean else { fail("参考图中无可分析区域") }
let lightInk = bg.luminance < 134
func contrast(_ c: RGB) -> Bool {
    let diff = (c.luminance - bg.luminance) * (lightInk ? 1 : -1)
    return diff > max(80, Int(Double(lightInk ? 255 - bg.luminance : bg.luminance) * 0.75))
        || (c.spread > 115 && c.difference(bg) > 160 && diff > 56)
}
let candidates = popular(hist).map { $0.mean }.filter(contrast)
var swatches = [RGB]()
for c in candidates where swatches.count < 5 && !swatches.contains(where: { $0.difference(c) < 48 }) {
    swatches.append(c)
}
guard !swatches.isEmpty else { fail("没有可辨识的对比色，请指定 --region 或改用另一张往期封面") }
var ink = [Bool](repeating: false, count: w * h)
for y in y1..<y2 {
    for x in x1..<x2 {
        if mark?.contains(CGPoint(x: x, y: y)) == true { continue }
        let i = y * w + x
        let c = pixel(i)
        ink[i] = contrast(c) && swatches.contains(where: { $0.difference(c) < 37 })
    }
}
// Dense alternating strokes distinguish a headline from a single flat colored area.
func spans(_ indices: [Int], gap: Int) -> [Range<Int>] {
    guard var a = indices.first else { return [] }
    var b = a
    var result = [Range<Int>]()
    for n in indices.dropFirst() {
        if n - b > gap + 1 {
            result.append(a..<b + 1)
            a = n
        }
        b = n
    }
    result.append(a..<b + 1)
    return result
}
func scan(_ span: Range<Int>) -> [CGRect] {
    var counts = [Int]()
    for y in y1..<y2 {
        var edges = 0
        for x in span.dropFirst() where ink[y * w + x] != ink[y * w + x - 1] { edges += 1 }
        counts.append(edges)
    }
    let high = counts.sorted()[counts.count * 93 / 100]
    let minEdges = max(6, min(high * 32 / 100, span.count / 35), span.count / 85)
    let rows = counts.indices.filter { counts[$0] >= minEdges }.map { $0 + y1 }
    var bands = [CGRect]()
    for yr in spans(rows, gap: max(1, h / 280)) where yr.count >= max(5, h / 55) && yr.count < h * 2 / 5 {
        var columns = [Int]()
        for x in span {
            var count = 0
            for y in yr where ink[y * w + x] { count += 1 }
            if count >= max(2, yr.count / 9) { columns.append(x) }
        }
        for xr in spans(columns, gap: max(6, min(yr.count * 2 / 3, w / 20)))
        where xr.count >= max(yr.count * 2, (x2 - x1) / 7) {
            let density = Double(yr.reduce(0) { $0 + counts[$1 - y1] }) / Double(xr.count * yr.count)
            var filled = 0
            for y in yr { for x in xr where ink[y * w + x] { filled += 1 } }
            let coverage = Double(filled) / Double(xr.count * yr.count)
            if density > 0.026 && coverage > 0.13 && coverage < 0.82 {
                bands.append(CGRect(x: xr.lowerBound, y: yr.lowerBound, width: xr.count, height: yr.count))
            }
        }
    }
    return bands
}
func score(_ rows: [CGRect]) -> CGFloat {
    var total: CGFloat = 0
    for r in rows {
        let count = rows.filter {
            abs($0.minX - r.minX) < CGFloat(w) * 0.04 || abs($0.midX - r.midX) < CGFloat(w) * 0.04
        }.count
        total += r.width * min(r.height, CGFloat(h) * 0.18) * CGFloat(min(4, count))
    }
    return total
}
var bands = scan(x1..<x2)
if manual == nil && w > h {
    for span in [0..<(w * 57 / 100), (w * 43 / 100)..<w] {
        let candidate = scan(span)
        if score(candidate) > score(bands) * 1.08 { bands = candidate }
    }
}
// Score lines by nearby typographic structure, rather than the area of a single graphic.
func related(_ a: CGRect, _ b: CGRect) -> Bool {
    let gap = max(a.minY - b.maxY, b.minY - a.maxY)
    let overlap = min(a.maxX, b.maxX) - max(a.minX, b.minX)
    let alignment = min(abs(a.minX - b.minX), abs(a.midX - b.midX), abs(a.maxX - b.maxX))
    return gap >= 0 && gap < max(a.height, b.height) * 0.78 && overlap > min(a.width, b.width) * 0.5
        && alignment < CGFloat(w) * 0.095 && min(a.height, b.height) >= max(a.height, b.height) * 0.36
}
func affinity(_ row: CGRect) -> CGFloat {
    let count = bands.filter { related($0, row) }.count
    let size = min(row.height, CGFloat(h) * 0.14) * row.width
    let busy = row.height > CGFloat(h) * 0.22 && bands.count > 1
    var strong = 0
    var total = 0
    for y in Int(row.minY)..<Int(row.maxY) {
        for x in Int(row.minX)..<Int(row.maxX) where ink[y * w + x] {
            total += 1
            if abs(pixel(y * w + x).luminance - bg.luminance) > 114 { strong += 1 }
        }
    }
    let factor = CGFloat(strong) / CGFloat(max(1, total))
    return size * CGFloat(1 + count * 3) * (busy ? 0.12 : 1) * (0.06 + factor)
}
guard let dominant = bands.max(by: { affinity($0) < affinity($1) }) else {
    fail("无法可靠定位标题。请缩小 --region 至文字块，或人工读取样式，勿沿用旧标题。")
}
var main = [dominant]
for _ in 0..<5 {
    let more = bands.filter { row in
        !main.contains(row) && row.height < dominant.height * 2.0 && row.height >= dominant.height * 0.34
            && main.contains(where: { related($0, row) })
    }
    if more.isEmpty { break }
    main += more
}
let headRows = main.filter { $0.height >= dominant.height * 0.65 || $0.midY > dominant.midY }
let detected = headRows.reduce(dominant) { $0.union($1) }
// A small off-axis masthead may sit beside the logo instead of above the main text.
let top = main.filter {
    $0.height < dominant.height * 0.65 && $0.midY < dominant.midY && abs($0.minX - detected.minX) < CGFloat(w) * 0.055
}
let block = top.reduce(detected) { $0.union($1) }
let text = manual ?? block.insetBy(dx: -CGFloat(w) * 0.012, dy: -CGFloat(h) * 0.018).intersection(frame)
let center = abs(text.midX - frame.midX) < CGFloat(w) * 0.07
let align = center ? "center" : (text.midX < frame.midX ? "left" : "right")
// Mean stroke width from ink area and perimeter, normalized by line height.
var headline = [Int: Bin]()
var caption = [Int: Bin]()
var density = [Double]()
for line in main {
    let small = line.height < dominant.height * 0.65 && line.midY < dominant.midY
    var count = 0
    var edges = 0
    for y in Int(line.minY)..<Int(line.maxY) {
        for x in Int(line.minX)..<Int(line.maxX) {
            let i = y * w + x
            guard ink[i] else { continue }
            let c = pixel(i)
            if small { caption[c.bin, default: Bin()].add(c) } else { headline[c.bin, default: Bin()].add(c) }
            count += 1
            if x == 0 || !ink[i - 1] { edges += 1 }
            if x == w - 1 || !ink[i + 1] { edges += 1 }
            if y == 0 || !ink[i - w] { edges += 1 }
            if y == h - 1 || !ink[i + w] { edges += 1 }
        }
    }
    if !small && edges > 0 { density.append(2 * Double(count) / Double(edges) / Double(line.height)) }
}
let colors = popular(headline)
guard let primary = colors.first?.mean, !density.isEmpty else { fail("标题像素不足，请换图") }
let title =
    primary.spread > 65
    ? (colors.first(where: { $0.n > colors[0].n / 6 && $0.mean.spread < 38 })?.mean ?? primary) : primary
let ratio = density.sorted()[density.count / 2]
let face = ratio > 0.077 ? "PingFangSC-Semibold" : ratio > 0.048 ? "PingFangSC-Medium" : "PingFangSC-Regular"
var palette = ["background": bg.hex, "title": title.hex]
if let accent = colors.first(where: {
    $0.n > max(12, colors[0].n / 32) && $0.mean.difference(title) > 78 && $0.mean.spread > 65
}) {
    palette["keyword"] = accent.mean.hex
}
// When the lead uses the same ink, do not import an unrelated color from the underlying preset.
palette["subtitle"] = popular(caption).first?.mean.hex ?? title.hex
func pixels(_ r: CGRect) -> [Int] {
    let sx = CGFloat(output[0]) / CGFloat(w)
    let sy = CGFloat(output[1]) / CGFloat(h)
    let left = Int((r.minX * sx).rounded())
    let top = Int((r.minY * sy).rounded())
    return [
        left, top, min(output[0], Int((r.maxX * sx).rounded())) - left,
        min(output[1], Int((r.maxY * sy).rounded())) - top,
    ]
}
if studying {
    let candidates = (manual != nil ? bands : main).sorted { $0.minY < $1.minY }
    // Side-by-side fragments are part of one line, not distinct levels.
    var lines: [CGRect] = []
    for band in candidates {
        if let last = lines.last, band.minY < last.maxY {
            lines[lines.count - 1] = last.union(band)
        } else {
            lines.append(band)
        }
    }
    let measures = lines.map { rect -> [String: Any] in
        var rowInk = [Int: Bin]()
        for y in Int(rect.minY)..<Int(rect.maxY) {
            for x in Int(rect.minX)..<Int(rect.maxX) where ink[y * w + x] {
                let c = pixel(y * w + x)
                rowInk[c.bin, default: Bin()].add(c)
            }
        }
        return ["box": pixels(rect), "ink": popular(rowInk).first?.mean.hex ?? title.hex]
    }
    let heights = lines.map { $0.height }.sorted()
    let scale = (heights.last ?? 1) / (heights[(heights.count - 1) / 2])
    let info: [String: Any] = [
        "platform": key, "rows": measures, "palette": palette,
        "largestToLowerMedian": (scale * 100).rounded() / 100,
        "region": pixels(text), "widthFraction": (100 * text.width / CGFloat(w)).rounded() / 100,
        "verticalCenter": (100 * text.midY / CGFloat(h)).rounded() / 100,
    ]
    do {
        FileHandle.standardOutput.write(
            try JSONSerialization.data(withJSONObject: info, options: [.sortedKeys]) + Data([10]))
    } catch { fail(error.localizedDescription) }
    exit(0)
}
var layout: [String: Any] = ["textBox": pixels(text), "align": align]
if let logo = mark { layout["logoBox"] = pixels(logo) }
let result: [String: Any] = [
    "version": 2, "colors": palette, "fonts": ["title": face, "keyword": face], "layouts": [key: layout],
]
log(
    "\(key) 标题区域 \(pixels(text))，\(main.count) 条候选文字行，估计笔画占行高 \(Int((ratio*100).rounded()))%，近似字重 \(face)。请对照样图核对，不能据此确认原字体。"
)
do {
    let data = try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys, .prettyPrinted])
    FileHandle.standardOutput.write(data + Data([10]))
} catch { fail(error.localizedDescription) }

// macOS: swift export.swift job.json output-directory
import Foundation
import CoreGraphics
import ImageIO

struct Platform {
    let id: String, label: String
    let width: Int, height: Int
    let slot: [Int] // Logo bounding box in output pixels, top-left origin.
}
let formats = [
    Platform(id:"square", label:"小宇宙", width:1500, height:1500, slot:[630,48,240,240]),
    Platform(id:"bili", label:"B站", width:1280, height:720, slot:[32,26,154,154]),
    Platform(id:"channels", label:"微信视频号", width:1280, height:1600, slot:[514,40,252,252]),
    Platform(id:"wechat", label:"微信公众号", width:900, height:383, slot:[22,15,86,86])
]
struct Photo: Decodable {
    let file: String
    let box: [Int]
}
struct Art: Decodable {
    let file: String
    let box: [Int]?
    let omitLogo: Bool?
    let photos: [Photo]?
}
struct Job: Decodable {
    let prefix: String
    let logo: String?
    let covers: [String:Art]
    let single: Bool?
}
func fail(_ reason: String) -> Never {
    FileHandle.standardError.write(Data(("导出失败 " + reason + "\n").utf8))
    exit(1)
}
let args = CommandLine.arguments
guard args.count == 3 else { fail("swift export.swift job.json output-directory") }
let config = URL(fileURLWithPath: args[1]).standardizedFileURL
let dest = URL(fileURLWithPath: args[2], isDirectory:true).standardizedFileURL
let job: Job
do { job = try JSONDecoder().decode(Job.self, from:Data(contentsOf:config)) }
catch { fail("检查配置文件 \(error)") }
let prefix = job.prefix
guard !prefix.trimmingCharacters(in:.whitespacesAndNewlines).isEmpty,
      !prefix.contains("/"), !prefix.contains(":"), !prefix.contains("\\"),
      !prefix.contains(where: { $0.isNewline }) else { fail("请提供简短、安全的文件名前缀") }
let keys = Set(job.covers.keys), ids = Set(formats.map { $0.id })
guard keys == ids || (job.single == true && keys.count == 1 && keys.isSubset(of:ids)) else {
    fail("需要 square、bili、channels、wechat 四张底稿。单张修订请指定 single 为 true 并只传一个平台。")
}
func resolve(_ path: String) -> URL {
    URL(fileURLWithPath:(path as NSString).expandingTildeInPath,
        relativeTo:config.deletingLastPathComponent()).standardizedFileURL
}
func readImage(_ url: URL) -> CGImage {
    guard let src = CGImageSourceCreateWithURL(url as CFURL, nil),
          let image = CGImageSourceCreateImageAtIndex(src,0,nil) else {
        fail("无法解码 \(url.lastPathComponent)，请使用可读取的 PNG、JPEG 或 WebP 原图")
    }
    let props = CGImageSourceCopyPropertiesAtIndex(src,0,nil) as? [CFString:Any]
    if (props?[kCGImagePropertyOrientation] as? Int ?? 1) == 1 { return image }
    let opts: [CFString:Any] = [kCGImageSourceCreateThumbnailFromImageAlways:true,
        kCGImageSourceCreateThumbnailWithTransform:true,
        kCGImageSourceThumbnailMaxPixelSize:max(image.width,image.height)]
    guard let rotated = CGImageSourceCreateThumbnailAtIndex(src,0,opts as CFDictionary)
        else { fail("无法校正图片方向 \(url.lastPathComponent)") }
    return rotated
}
let rgb = CGColorSpace(name:CGColorSpace.sRGB)!
func canvas(_ w:Int, _ h:Int) -> CGContext {
    guard let ctx = CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,
        space:rgb,bitmapInfo:CGImageAlphaInfo.noneSkipLast.rawValue) else { fail("无法创建画布") }
    ctx.interpolationQuality = .high
    ctx.setFillColor(red:1,green:1,blue:1,alpha:1)
    ctx.fill(CGRect(x:0,y:0,width:w,height:h))
    return ctx
}
func placement(_ image: CGImage, _ box: [Int], _ f: Platform, _ label: String = "Logo") -> CGRect {
    guard box.count == 4, box[0] >= 0, box[1] >= 0, box[2] > 0, box[3] > 0,
          box[0] <= f.width-box[2], box[1] <= f.height-box[3] else { fail("\(f.label) \(label) 框越界") }
    let scale = min(CGFloat(box[2])/CGFloat(image.width),CGFloat(box[3])/CGFloat(image.height))
    let w = max(1,Int((CGFloat(image.width)*scale).rounded()))
    let h = max(1,Int((CGFloat(image.height)*scale).rounded()))
    let x = box[0]+(box[2]-w)/2, y = box[1]+(box[3]-h)/2
    print("\(f.label) \(label) 左上角 (\(x),\(y))，\(w)×\(h)")
    return CGRect(x:x,y:f.height-y-h,width:w,height:h)
}
func png(_ image:CGImage) -> Data {
    let data = NSMutableData()
    guard let sink = CGImageDestinationCreateWithData(data,"public.png" as CFString,1,nil)
        else { fail("无法创建 PNG") }
    CGImageDestinationAddImage(sink,image,nil)
    guard CGImageDestinationFinalize(sink) else { fail("无法编码 PNG") }
    return data as Data
}
let logo = job.logo.map { readImage(resolve($0)) }
var outputs = [(URL,Data,Platform)]()
for f in formats {
    guard let task = job.covers[f.id] else { continue }
    let file = dest.appendingPathComponent("\(prefix)_\(f.label)_\(f.width)x\(f.height).png")
    guard !FileManager.default.fileExists(atPath:file.path) else { fail("文件已存在，请改用新版本目录 \(file.lastPathComponent)") }
    let base = readImage(resolve(task.file))
    let w = CGFloat(f.width), h = CGFloat(f.height)
    let xScale = w/CGFloat(base.width), yScale = h/CGFloat(base.height)
    let scale = max(xScale,yScale)
    guard scale/min(xScale,yScale) <= 1.03 else { fail("\(f.label) 底稿比例偏差超过 3%，请先重排或扩图") }
    let bw = CGFloat(base.width)*scale, bh = CGFloat(base.height)*scale
    let ctx = canvas(f.width,f.height)
    ctx.draw(base,in:CGRect(x:(w-bw)/2,y:(h-bh)/2,width:bw,height:bh))
    // Preserve the full source frame or cutout, independent of the background crop.
    for (i,photo) in (task.photos ?? []).enumerated() {
        let layer = readImage(resolve(photo.file))
        let rect = placement(layer,photo.box,f,"人物图层 \(i+1)")
        ctx.draw(layer,in:rect)
    }
    if task.omitLogo != true {
        guard let mark = logo else { fail("缺少 Logo 原图") }
        let rect = placement(mark,task.box ?? f.slot,f)
        let before = Data(bytes:ctx.data!,count:ctx.bytesPerRow*f.height)
        ctx.draw(mark,in:rect)
        let after = Data(bytes:ctx.data!,count:ctx.bytesPerRow*f.height)
        guard after != before else { fail("\(f.label) Logo 未产生可见变化，请核对透明度或重复标识") }
    }
    guard let image = ctx.makeImage() else { fail("画布导出失败") }
    outputs.append((file,png(image),f))
}
do {
    try FileManager.default.createDirectory(at:dest,withIntermediateDirectories:true)
    for (file,data,f) in outputs {
        try data.write(to:file,options:.withoutOverwriting)
        let check = readImage(file)
        guard check.width == f.width, check.height == f.height,
              check.colorSpace?.model == .rgb, try Data(contentsOf:file) == data else {
            fail("请检查导出的图片 \(file.lastPathComponent)")
        }
        print("已核对 \(file.path)")
    }
} catch { fail(error.localizedDescription) }

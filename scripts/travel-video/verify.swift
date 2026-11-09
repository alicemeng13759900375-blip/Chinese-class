import Foundation
import AVFoundation
import AppKit
let root=URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true)
let asset=AVURLAsset(url:root.appendingPathComponent("travel-alone.mp4"))
print("DURATION",CMTimeGetSeconds(asset.duration))
for track in asset.tracks {
 let format=track.formatDescriptions.first as! CMFormatDescription
 let type=CMFormatDescriptionGetMediaSubType(format)
 let chars=[24,16,8,0].map{String(UnicodeScalar(Int((type>>$0)&255))!)}.joined()
 print("TRACK",track.mediaType.rawValue,chars,"SIZE",track.naturalSize,"FPS",track.nominalFrameRate)
}
let gen=AVAssetImageGenerator(asset:asset);gen.requestedTimeToleranceBefore = .zero;gen.requestedTimeToleranceAfter = .zero
func bytes(_ image:CGImage)->[UInt8]{
 var data=[UInt8](repeating:0,count:1280*720*4)
 data.withUnsafeMutableBytes {p in
  let c=CGContext(data:p.baseAddress,width:1280,height:720,bitsPerComponent:8,bytesPerRow:1280*4,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
  c.draw(image,in:CGRect(x:0,y:0,width:1280,height:720))
 }
 return data
}
let a=try gen.copyCGImage(at:CMTime(seconds:10,preferredTimescale:600),actualTime:nil)
let b=try gen.copyCGImage(at:CMTime(seconds:10.25,preferredTimescale:600),actualTime:nil)
let aa=bytes(a),bb=bytes(b)
var changed=0
for y in 200..<500{for x in 280..<510{let i=(y*1280+x)*4;if abs(Int(aa[i])-Int(bb[i]))+abs(Int(aa[i+1])-Int(bb[i+1]))+abs(Int(aa[i+2])-Int(bb[i+2]))>20{changed+=1}}}
print("CHARACTER_ROI_CHANGED_PIXELS",changed)
for sec in [2.0,10.0,23.0,56.0] {
 let cg=try gen.copyCGImage(at:CMTime(seconds:sec,preferredTimescale:600),actualTime:nil)
 let rep=NSBitmapImageRep(cgImage:cg);try rep.representation(using:.png,properties:[:])!.write(to:root.appendingPathComponent("verified-\(Int(sec)).png"))
}

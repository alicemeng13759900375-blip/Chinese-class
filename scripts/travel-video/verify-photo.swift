import AppKit
import AVFoundation
import CryptoKit
let root=URL(fileURLWithPath:CommandLine.arguments[1]),original=URL(fileURLWithPath:CommandLine.arguments[2])
func audioHash(_ url:URL)throws->(String,Int){
 let asset=AVURLAsset(url:url);let reader=try AVAssetReader(asset:asset)
 let track=asset.tracks(withMediaType:.audio)[0]
 let output=AVAssetReaderTrackOutput(track:track,outputSettings:nil);reader.add(output);reader.startReading()
 var hash=SHA256(),count=0
 while let sample=output.copyNextSampleBuffer(){if let block=CMSampleBufferGetDataBuffer(sample){
  let length=CMBlockBufferGetDataLength(block);var bytes=[UInt8](repeating:0,count:length)
  CMBlockBufferCopyDataBytes(block,atOffset:0,dataLength:length,destination:&bytes);hash.update(data:Data(bytes));count+=1
 }}
 guard reader.status == .completed else{fatalError("Audio extraction failed")}
 return (hash.finalize().map{String(format:"%02x",$0)}.joined(),count)
}
let oldHash=try audioHash(original),newHash=try audioHash(root.appendingPathComponent("travel-alone.mp4"))
print("AUDIO_PACKET_IDENTITY",oldHash == newHash,"PACKETS",newHash.1,"SHA256",newHash.0)
precondition(oldHash == newHash)
func imageBytes(_ path:URL)->[UInt8]{
 let img=NSBitmapImageRep(data:try! Data(contentsOf:path))!.cgImage!
 var bytes=[UInt8](repeating:0,count:1280*720*4)
 bytes.withUnsafeMutableBytes{p in let c=CGContext(data:p.baseAddress,width:1280,height:720,bitsPerComponent:8,bytesPerRow:1280*4,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!;c.draw(img,in:CGRect(x:0,y:0,width:1280,height:720))}
 return bytes
}
for sec in [2,10,23,56] {
 let new=imageBytes(root.appendingPathComponent("photo-preview-\(sec).png"))
 let old=imageBytes(root.appendingPathComponent("original-stills/photo-preview-\(sec).png"))
 var total=0,outside=0
 for y in 0..<720{for x in 0..<1280{let i=(y*1280+x)*4
  if new[i..<i+4] != old[i..<i+4]{total+=1;if !(x>=130 && x<=1190 && y>=190 && y<=500){outside+=1}}
 }}
 print("FRAME",sec,"CHANGED_PIXELS",total,"OUTSIDE_HEAD_BOUNDS",outside);precondition(outside == 0)
}

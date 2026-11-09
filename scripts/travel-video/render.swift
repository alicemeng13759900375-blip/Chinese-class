import Foundation
import AppKit
import AVFoundation
import CoreVideo

struct Clip:Decodable {let speaker:String;let text:String;let file:String;let start:Double;let duration:Double;var envelope:[Double]?}
struct Timeline:Decodable {let title:String;let duration:Double;let clips:[Clip]}
let base=URL(fileURLWithPath:CommandLine.arguments[1],isDirectory:true)
let timeline=try JSONDecoder().decode(Timeline.self,from:Data(contentsOf:base.appendingPathComponent("timeline.json")))
let W=1280,H=720,fps=24
// Optional local photo heads. Original vector rendering is retained when unset.
let photoDir=ProcessInfo.processInfo.environment["TRAVEL_PHOTO_HEADS"]
func photoHead(_ role:String)->CGImage? {
 guard let dir=photoDir else{return nil}
 return NSBitmapImageRep(data:try! Data(contentsOf:URL(fileURLWithPath:dir).appendingPathComponent(role+"-head.png")))!.cgImage
}
let motherHead=photoHead("mother"),daughterHead=photoHead("daughter")
func col(_ h:UInt32,_ a:CGFloat=1)->CGColor {CGColor(red:CGFloat((h>>16)&255)/255,green:CGFloat((h>>8)&255)/255,blue:CGFloat(h&255)/255,alpha:a)}
func rounded(_ c:CGContext,_ r:CGRect,_ radius:CGFloat,_ fill:UInt32){c.setFillColor(col(fill));c.addPath(CGPath(roundedRect:r,cornerWidth:radius,cornerHeight:radius,transform:nil));c.fillPath()}
func ellipse(_ c:CGContext,_ x:CGFloat,_ y:CGFloat,_ w:CGFloat,_ h:CGFloat,_ fill:UInt32){c.setFillColor(col(fill));c.fillEllipse(in:CGRect(x:x,y:y,width:w,height:h))}
func line(_ c:CGContext,_ points:[CGPoint],_ color:UInt32,_ width:CGFloat){c.setStrokeColor(col(color));c.setLineWidth(width);c.setLineCap(.round);c.beginPath();c.addLines(between:points);c.strokePath()}
func path(_ c:CGContext,_ pts:[CGPoint],_ fill:UInt32){c.setFillColor(col(fill));c.beginPath();c.addLines(between:pts);c.closePath();c.fillPath()}
func text(_ string:String,_ r:CGRect,_ size:CGFloat,_ color:UInt32,_ bold:Bool=false,_ align:NSTextAlignment = .left){
 let style=NSMutableParagraphStyle();style.alignment=align;style.lineSpacing=5
 let font=NSFont(name:bold ? "PingFangSC-Semibold":"PingFangSC-Regular",size:size) ?? NSFont.systemFont(ofSize:size)
 (string as NSString).draw(in:r,withAttributes:[.font:font,.foregroundColor:NSColor(cgColor:col(color))!,.paragraphStyle:style])
}
func room(_ c:CGContext,_ t:Double){
 rounded(c,CGRect(x:-500,y:-500,width:2280,height:1720),0,0xF6EFDF)
 rounded(c,CGRect(x:-500,y:490,width:2280,height:730),0,0xDFCFB4)
 for y in stride(from:510,to:720,by:42){line(c,[CGPoint(x:0,y:y),CGPoint(x:1280,y:y)],0xD3C09F,1)}
 // Afternoon window and curtains.
 rounded(c,CGRect(x:760,y:80,width:360,height:308),18,0xD2B995)
 rounded(c,CGRect(x:773,y:92,width:334,height:281),10,0xD6E8E4)
 ellipse(c,990,122,67,67,0xFBE9AF)
 for i in 0..<3 {let x=CGFloat(780+i*95)+CGFloat(sin(t*0.12+Double(i))*3);ellipse(c,x,300,140,98,0xB3CBB8)}
 line(c,[CGPoint(x:938,y:94),CGPoint(x:938,y:372)],0xF8F1E2,10)
 line(c,[CGPoint(x:776,y:232),CGPoint(x:1105,y:232)],0xF8F1E2,9)
 rounded(c,CGRect(x:733,y:64,width:46,height:342),15,0xD6B697)
 rounded(c,CGRect(x:1100,y:64,width:48,height:342),15,0xD6B697)
 // Framed landscape.
 rounded(c,CGRect(x:115,y:106,width:244,height:182),7,0xBB9470)
 rounded(c,CGRect(x:126,y:117,width:222,height:160),2,0xECE4D0)
 ellipse(c,270,133,40,40,0xDEC177)
 path(c,[CGPoint(x:130,y:254),CGPoint(x:220,y:157),CGPoint(x:299,y:257)],0xA3B6A1)
 path(c,[CGPoint(x:210,y:257),CGPoint(x:298,y:186),CGPoint(x:345,y:257)],0x789684)
 // Floor lamp and plant.
 line(c,[CGPoint(x:605,y:200),CGPoint(x:605,y:493)],0x9D8063,7)
 path(c,[CGPoint(x:551,y:208),CGPoint(x:574,y:133),CGPoint(x:636,y:133),CGPoint(x:659,y:208)],0xEACF9D)
 ellipse(c,567,485,77,13,0xAC9276)
 rounded(c,CGRect(x:74,y:419,width:67,height:82),9,0xC78D6D)
 for i in 0..<7 {let a=Double(i)*0.85;let x=108+cos(a)*40;let y=362+sin(a)*36;line(c,[CGPoint(x:108,y:433),CGPoint(x:x,y:y)],0x748E65,3);ellipse(c,x-15,y-22,33,55, i%2==0 ? 0x8BA279:0x657F62)}
 // Sofa and visible seat cushions.
 rounded(c,CGRect(x:200,y:342,width:330,height:199),38,0xCEAA8A)
 rounded(c,CGRect(x:219,y:357,width:292,height:117),28,0xDDBFA1)
 rounded(c,CGRect(x:188,y:444,width:354,height:97),22,0xC79E7D)
 rounded(c,CGRect(x:758,y:349,width:298,height:190),36,0x93ABA1)
 rounded(c,CGRect(x:777,y:364,width:259,height:108),28,0xACC0B3)
 rounded(c,CGRect(x:745,y:450,width:322,height:90),22,0x819D91)
 // Student's travel bag.
 rounded(c,CGRect(x:1091,y:414,width:95,height:127),20,0xC89C61)
 line(c,[CGPoint(x:1114,y:417),CGPoint(x:1114,y:393),CGPoint(x:1159,y:393),CGPoint(x:1159,y:417)],0x8C6D42,8)
 rounded(c,CGRect(x:1108,y:465,width:62,height:41),8,0xB38A53)
}
func person(_ c:CGContext,_ mother:Bool,_ t:Double,_ speaking:Bool,_ energy:Double){
 let x:CGFloat=mother ? 370:906
 let breath=CGFloat(sin(t*1.7+(mother ? 0:1.3))*1.8)
 let y:CGFloat=mother ? 293:288
 let skin:UInt32=mother ? 0xDFAE8D:0xEDC1A0
 let hair:UInt32=mother ? 0x403630:0x302F2B
 let cloth:UInt32=mother ? 0xAB6D56:0x547F76
 let headTilt=CGFloat((speaking ? sin(t*2.0)*0.018:sin(t*0.6)*0.009))
 c.saveGState();c.translateBy(x:x,y:y+breath)
 // Consistent seated legs and shoes.
 line(c,[CGPoint(x:-35,y:204),CGPoint(x:-31,y:275),CGPoint(x:-53,y:307)],mother ? 0x817165:0x5D7180,37)
 line(c,[CGPoint(x:32,y:204),CGPoint(x:45,y:274),CGPoint(x:65,y:309)],mother ? 0x817165:0x5D7180,37)
 rounded(c,CGRect(x:-83,y:296,width:57,height:22),10,mother ? 0x665144:0xEFE9DA)
 rounded(c,CGRect(x:38,y:299,width:62,height:22),10,mother ? 0x665144:0xEFE9DA)
 // Back hair, shoulders and torso.
 if !mother && daughterHead == nil{rounded(c,CGRect(x:-67,y:-61,width:135,height:180),42,hair)}
 rounded(c,CGRect(x:-70,y:62,width:140,height:151),38,cloth)
 path(c,[CGPoint(x:-31,y:67),CGPoint(x:0,y:107),CGPoint(x:31,y:67)],0xF5E9D5)
 rounded(c,CGRect(x:-18,y:43,width:36,height:42),12,skin)
 // Listening hand rests; speaking hand gestures gently toward partner.
 let gesture=CGFloat(speaking ? (sin(t*2.6)*0.5+0.5):0)
 let direction:CGFloat=mother ? 1:-1
 let shoulder=CGPoint(x:direction*58,y:88),elbow=CGPoint(x:direction*(83+gesture*8),y:144-gesture*24),hand=CGPoint(x:direction*(54+gesture*59),y:180-gesture*73)
 line(c,[shoulder,elbow,hand],cloth,26)
 ellipse(c,hand.x-13,hand.y-9,31,19,skin)
 let resting:CGFloat=mother ? -1:1
 line(c,[CGPoint(x:resting*57,y:92),CGPoint(x:resting*72,y:157),CGPoint(x:resting*30,y:191)],cloth,26)
 ellipse(c,resting*30-13,181,31,19,skin)
 if !mother { // a small planning notebook on daughter's lap
  rounded(c,CGRect(x:-41,y:177,width:78,height:43),4,0xECE3C7)
  line(c,[CGPoint(x:-25,y:191),CGPoint(x:23,y:191)],0xB7B79D,2)
  line(c,[CGPoint(x:-25,y:202),CGPoint(x:10,y:202)],0xB7B79D,2)
 }
 c.saveGState();c.rotate(by:headTilt)
 if let head=mother ? motherHead:daughterHead {
  // Chin aligned to the original neck; native photo proportions, no face morphing.
  let scale:CGFloat=mother ? 0.46:0.235
  let cropX:CGFloat=mother ? 542:445, cropY:CGFloat=mother ? 423:105
  let chinX:CGFloat=mother ? 660:807, chinY:CGFloat=mother ? 730:703
  let r=CGRect(x:(cropX-chinX)*scale,y:66+(cropY-chinY)*scale,width:CGFloat(head.width)*scale,height:CGFloat(head.height)*scale)
  c.saveGState();c.interpolationQuality = .high
  c.translateBy(x:r.minX,y:r.maxY);c.scaleBy(x:1,y:-1)
  c.draw(head,in:CGRect(x:0,y:0,width:r.width,height:r.height));c.restoreGState()
 }else{
 // Face and ears; mother has short swept hair, daughter long hair.
 ellipse(c,-57,-52,113,121,hair)
 ellipse(c,-54,-20,18,30,skin);ellipse(c,37,-20,18,30,skin)
 ellipse(c,-48,-53,96,121,skin)
 if mother{
  path(c,[CGPoint(x:-52,y:-5),CGPoint(x:-55,y:-49),CGPoint(x:-35,y:-71),CGPoint(x:4,y:-75),CGPoint(x:40,y:-54),CGPoint(x:51,y:-21),CGPoint(x:12,y:-44),CGPoint(x:-17,y:-31)],hair)
  line(c,[CGPoint(x:-34,y:13),CGPoint(x:-28,y:16)],0xBC856B,1.5)
  line(c,[CGPoint(x:28,y:16),CGPoint(x:34,y:13)],0xBC856B,1.5)
 }else{
  path(c,[CGPoint(x:-53,y:0),CGPoint(x:-57,y:-52),CGPoint(x:-33,y:-73),CGPoint(x:14,y:-75),CGPoint(x:46,y:-50),CGPoint(x:52,y:-13),CGPoint(x:13,y:-49),CGPoint(x:-17,y:-37)],hair)
 }
 // Eyebrows and blinks.
 let blink=(t+(mother ? 0.7:2.1)).truncatingRemainder(dividingBy:4.1)<0.14
 let eyeH:CGFloat=blink ? 1.4:7
 let gaze:CGFloat=mother ? 3:-3
 ellipse(c,-26+gaze,0,7,eyeH,0x3E3530);ellipse(c,17+gaze,0,7,eyeH,0x3E3530)
 line(c,[CGPoint(x:-29,y:-11),CGPoint(x:-17,y:mother ? -14:-11)],hair,2.5)
 line(c,[CGPoint(x:15,y:mother ? -14:-11),CGPoint(x:27,y:-11)],hair,2.5)
 line(c,[CGPoint(x:0,y:8),CGPoint(x:-2,y:20),CGPoint(x:3,y:22)],0xC28D71,1.8)
 ellipse(c,-36,20,15,7,0xDFA58C);ellipse(c,23,20,15,7,0xDFA58C)
 let open=CGFloat(speaking ? min(1,energy*2.5):0)
 if open>0.12{ellipse(c,-10,33,20,3+open*12,0x8B5145);if open>0.5{ellipse(c,-6,38,12,3,0xD99E91)}}else{line(c,[CGPoint(x:-9,y:36),CGPoint(x:0,y:38),CGPoint(x:9,y:36)],0x985F50,2)}
 }
 c.restoreGState();c.restoreGState()
}
func render(_ c:CGContext,_ t:Double){
 c.saveGState();c.translateBy(x:0,y:CGFloat(H));c.scaleBy(x:1,y:-1)
 NSGraphicsContext.saveGraphicsState();NSGraphicsContext.current=NSGraphicsContext(cgContext:c,flipped:true)
 let active=timeline.clips.first(where:{t >= $0.start && t < $0.start+$0.duration})
 let idx=timeline.clips.lastIndex(where:{t >= $0.start})
 var zoom:CGFloat=1,focus:CGFloat=640
 if let i=idx,i>=2,t<52 {
  let p=min(1,(t-timeline.clips[i].start)/0.7)
  zoom=1+CGFloat(p)*0.10;focus=timeline.clips[i].speaker=="mother" ? 480:800
 }
 c.saveGState();c.translateBy(x:640,y:342);c.scaleBy(x:zoom,y:zoom);c.translateBy(x:-focus,y:-342)
 room(c,t)
 var energy=0.0
 if let clip=active {let local=t-clip.start;if let env=clip.envelope,!env.isEmpty{energy=env[min(env.count-1,Int(local*20))]}else{energy=abs(sin(local*14))*0.4+0.1}}
 person(c,true,t,active?.speaker=="mother",energy);person(c,false,t,active?.speaker=="daughter",energy)
 // Coffee table, mugs and a folded route map.
 ellipse(c,473,530,326,69,0xB69A78)
 rounded(c,CGRect(x:489,y:542,width:292,height:23),8,0xAD8A65)
 line(c,[CGPoint(x:519,y:561),CGPoint(x:506,y:615)],0x987351,10)
 line(c,[CGPoint(x:752,y:561),CGPoint(x:766,y:615)],0x987351,10)
 rounded(c,CGRect(x:585,y:535,width:112,height:30),3,0xEAE8D6)
 line(c,[CGPoint(x:598,y:555),CGPoint(x:620,y:542),CGPoint(x:650,y:557),CGPoint(x:681,y:542)],0x96AC9B,2)
 rounded(c,CGRect(x:535,y:517,width:26,height:29),5,0xEDE0C9)
 rounded(c,CGRect(x:718,y:520,width:25,height:26),5,0xD1DBCB)
 // Role labels are story metadata, not real identities.
 if t<52 {rounded(c,CGRect(x:292,y:169,width:157,height:36),18,0xF7F0E3)
 text("妈妈 · 48岁",CGRect(x:300,y:173,width:141,height:30),20,0x785B49,false,.center)
 rounded(c,CGRect(x:824,y:163,width:171,height:36),18,0xF7F0E3)
 text("女儿 · 大学生 · 21岁",CGRect(x:827,y:169,width:165,height:30),15,0x4E6D63,false,.center)}
 c.restoreGState()
 rounded(c,CGRect(x:35,y:24,width:312,height:46),23,0xF9F4E9)
 text("家庭调解室  /  情境 01",CGRect(x:55,y:35,width:274,height:30),21,0x536D5C,true)
 text("虚构家庭案例 · 二维动画示范",CGRect(x:867,y:34,width:375,height:32),19,0x7B806F,false,.right)
 if t<3 {
  rounded(c,CGRect(x:320,y:598,width:640,height:110),18,0xF8F3E6)
  text(timeline.title,CGRect(x:331,y:605,width:618,height:56),40,0x3B5E4D,true,.center)
  text("独立的愿望，安全的担心",CGRect(x:331,y:663,width:618,height:35),22,0x88755D,false,.center)
 }
 if let clip=active {
  rounded(c,CGRect(x:52,y:601,width:1176,height:96),15,0xFFFDF5)
  let role=clip.speaker=="mother" ? "妈妈":"女儿"
  text(role,CGRect(x:75,y:614,width:72,height:33),23,clip.speaker=="mother" ? 0x9F6850:0x4D796F,true)
  text(clip.text,CGRect(x:160,y:613,width:1043,height:76),29,0x37443A)
 }else if t>=52 {
  rounded(c,CGRect(x:290,y:88,width:700,height:137),20,0xF8F3E6)
  text("分歧还没有解决",CGRect(x:315,y:103,width:650,height:54),36,0x3B5E4D,true,.center)
  text("怎样同时回应独立的愿望和安全的担心？",CGRect(x:311,y:163,width:658,height:38),26,0x827157,false,.center)
  rounded(c,CGRect(x:91,y:610,width:1098,height:74),12,0xFFFDF5)
  text("请你们开始调解：理解双方，提出具体建议并说明理由。",CGRect(x:112,y:628,width:1054,height:40),27,0x4E6553,false,.center)
 }else if t>=timeline.clips.last!.start+timeline.clips.last!.duration {
  rounded(c,CGRect(x:230,y:610,width:820,height:74),12,0xFFFDF5)
  text("两个人都在思考，但还没有达成一致……",CGRect(x:251,y:627,width:778,height:40),28,0x4E6553,false,.center)
 }
 c.setFillColor(col(0x79957A));c.fill(CGRect(x:0,y:715,width:1280*min(1,t/timeline.duration),height:5))
 NSGraphicsContext.restoreGraphicsState();c.restoreGState()
}
if ProcessInfo.processInfo.environment["TRAVEL_STILLS_ONLY"] == "1" {
 for sec in [2.0,10.0,23.0,56.0] {
  let c=CGContext(data:nil,width:W,height:H,bitsPerComponent:8,bytesPerRow:W*4,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
  render(c,sec);let rep=NSBitmapImageRep(cgImage:c.makeImage()!)
  try rep.representation(using:.png,properties:[:])!.write(to:base.appendingPathComponent("photo-preview-\(Int(sec)).png"))
 }
 exit(0)
}
let silentURL=base.appendingPathComponent("silent.mp4")
try? FileManager.default.removeItem(at:silentURL)
let writer=try AVAssetWriter(outputURL:silentURL,fileType:.mp4)
let input=AVAssetWriterInput(mediaType:.video,outputSettings:[AVVideoCodecKey:AVVideoCodecType.h264,AVVideoWidthKey:W,AVVideoHeightKey:H,AVVideoCompressionPropertiesKey:[AVVideoAverageBitRateKey:2500000,AVVideoExpectedSourceFrameRateKey:fps,AVVideoMaxKeyFrameIntervalKey:fps*2]])
input.expectsMediaDataInRealTime=false
let adaptor=AVAssetWriterInputPixelBufferAdaptor(assetWriterInput:input,sourcePixelBufferAttributes:[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_32ARGB,kCVPixelBufferWidthKey as String:W,kCVPixelBufferHeightKey as String:H,kCVPixelBufferCGImageCompatibilityKey as String:true,kCVPixelBufferCGBitmapContextCompatibilityKey as String:true])
writer.add(input)
guard writer.startWriting() else {fatalError("Video start failed: \(String(describing:writer.error))")}
writer.startSession(atSourceTime:.zero)
let count=Int(timeline.duration*Double(fps))
for frame in 0..<count {
 while !input.isReadyForMoreMediaData {if writer.status == .failed {fatalError("Encoding: \(String(describing:writer.error))")};Thread.sleep(forTimeInterval:0.003)}
 autoreleasepool {
  var buffer:CVPixelBuffer?;CVPixelBufferPoolCreatePixelBuffer(nil,adaptor.pixelBufferPool!,&buffer)
  let pb=buffer!;CVPixelBufferLockBaseAddress(pb,[])
  let ctx=CGContext(data:CVPixelBufferGetBaseAddress(pb),width:W,height:H,bitsPerComponent:8,bytesPerRow:CVPixelBufferGetBytesPerRow(pb),space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.noneSkipFirst.rawValue)!
  render(ctx,Double(frame)/Double(fps))
  if [48,250,360,520,744,1000,1344].contains(frame),let cg=ctx.makeImage(){let rep=NSBitmapImageRep(cgImage:cg);try? rep.representation(using:.png,properties:[:])!.write(to:base.appendingPathComponent("frame-\(frame).png"))}
  CVPixelBufferUnlockBaseAddress(pb,[])
  if !adaptor.append(pb,withPresentationTime:CMTime(value:Int64(frame),timescale:Int32(fps))){fatalError("Frame failed: \(String(describing:writer.error))")}
 }
 if frame%240==0{print("Rendered \(frame)/\(count)");fflush(stdout)}
}
input.markAsFinished();let done=DispatchSemaphore(value:0);writer.finishWriting{done.signal()};done.wait()
guard writer.status == .completed else {fatalError("Video failed \(String(describing:writer.error))")}
let comp=AVMutableComposition();let video=comp.addMutableTrack(withMediaType:.video,preferredTrackID:kCMPersistentTrackID_Invalid)!
let raw=AVURLAsset(url:silentURL)
try video.insertTimeRange(CMTimeRange(start:.zero,duration:CMTime(seconds:timeline.duration,preferredTimescale:600)),of:raw.tracks(withMediaType:.video)[0],at:.zero)
let audio=comp.addMutableTrack(withMediaType:.audio,preferredTrackID:kCMPersistentTrackID_Invalid)!
let sourceAudio=ProcessInfo.processInfo.environment["TRAVEL_SOURCE_VIDEO"]
if let source=sourceAudio {
 let asset=AVURLAsset(url:URL(fileURLWithPath:source))
 try audio.insertTimeRange(CMTimeRange(start:.zero,duration:CMTime(seconds:timeline.duration,preferredTimescale:600)),of:asset.tracks(withMediaType:.audio)[0],at:.zero)
}else{
for clip in timeline.clips {
 let asset=AVURLAsset(url:URL(fileURLWithPath:clip.file));let track=asset.tracks(withMediaType:.audio)[0]
 try audio.insertTimeRange(CMTimeRange(start:.zero,duration:CMTime(seconds:clip.duration,preferredTimescale:44100)),of:track,at:CMTime(seconds:clip.start,preferredTimescale:44100))
}
}
let output=base.appendingPathComponent("travel-alone.mp4");try? FileManager.default.removeItem(at:output)
let exporter=AVAssetExportSession(asset:comp,presetName:sourceAudio == nil ? AVAssetExportPresetHighestQuality:AVAssetExportPresetPassthrough)!
exporter.outputURL=output;exporter.outputFileType = .mp4;exporter.shouldOptimizeForNetworkUse=true
let exported=DispatchSemaphore(value:0);exporter.exportAsynchronously{exported.signal()};exported.wait()
guard exporter.status == .completed else{fatalError("Mux/export failed: \(String(describing:exporter.error))")}
print("Completed: \(output.path)")

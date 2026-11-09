import AppKit
import Foundation
import Vision
import CoreImage
let root=URL(fileURLWithPath:CommandLine.arguments[1])
let out=URL(fileURLWithPath:CommandLine.arguments[2])
func make(_ role:String,_ bounds:CGRect,_ points: (CGMutablePath)->Void)throws{
 let url=root.appendingPathComponent(role+".jpg")
 let rep=NSBitmapImageRep(data:try Data(contentsOf:url))!;let image=rep.cgImage!
 let w=Int(bounds.width),h=Int(bounds.height)
 let c=CGContext(data:nil,width:w,height:h,bitsPerComponent:8,bytesPerRow:w*4,space:CGColorSpaceCreateDeviceRGB(),bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
 c.translateBy(x:0,y:CGFloat(h));c.scaleBy(x:1,y:-1);c.translateBy(x:-bounds.minX,y:-bounds.minY)
 let p=CGMutablePath();points(p);p.closeSubpath();c.addPath(p);c.clip()
 c.translateBy(x:0,y:CGFloat(image.height));c.scaleBy(x:1,y:-1)
 let request=VNGeneratePersonSegmentationRequest();request.usesCPUOnly=true;request.qualityLevel = .accurate;request.outputPixelFormat=kCVPixelFormatType_OneComponent8
 try VNImageRequestHandler(cgImage:image,options:[:]).perform([request])
 if let buffer=request.results?.first?.pixelBuffer {
  let ci=CIImage(cvPixelBuffer:buffer);let mask=CIContext().createCGImage(ci,from:ci.extent)!
  c.clip(to:CGRect(x:0,y:0,width:image.width,height:image.height),mask:mask)
 }
 c.draw(image,in:CGRect(x:0,y:0,width:image.width,height:image.height))
 // Remove shirt pixels accidentally enclosed by long hair contours, below the jaw only.
 let pixels=c.data!.assumingMemoryBound(to:UInt8.self)
 for y in 0..<h {for x in 0..<w {
  let i=y*c.bytesPerRow+x*4;let r=Double(pixels[i]),g=Double(pixels[i+1]),b=Double(pixels[i+2])
  let originalY=Double(y)+bounds.minY
  let cloth:Bool
  if role == "mother" {cloth=originalY>735 && r>155 && g>115 && b<r*0.74 && g>b*1.25}
  else {cloth=originalY>705 && r>140 && g>140 && b>120}
  if cloth {pixels[i]=0;pixels[i+1]=0;pixels[i+2]=0;pixels[i+3]=0}
 }}
 let result=NSBitmapImageRep(cgImage:c.makeImage()!);try result.representation(using:.png,properties:[:])!.write(to:out.appendingPathComponent(role+"-head.png"))
}
func pt(_ x:Double,_ y:Double)->CGPoint{CGPoint(x:x,y:y)}
try make("daughter",CGRect(x:445,y:105,width:560,height:1000)){p in
 p.move(to:pt(650,153))
 p.addCurve(to:pt(820,125),control1:pt(690,131),control2:pt(756,119))
 p.addCurve(to:pt(978,252),control1:pt(936,113),control2:pt(983,179))
 p.addCurve(to:pt(985,441),control1:pt(1000,307),control2:pt(990,388))
 p.addCurve(to:pt(945,594),control1:pt(979,513),control2:pt(971,553))
 p.addCurve(to:pt(817,703),control1:pt(914,651),control2:pt(858,700))
 p.addCurve(to:pt(748,695),control1:pt(790,707),control2:pt(770,700))
 p.addCurve(to:pt(721,819),control1:pt(713,741),control2:pt(716,779))
 p.addCurve(to:pt(739,912),control1:pt(742,859),control2:pt(744,887))
 p.addCurve(to:pt(684,1080),control1:pt(748,981),control2:pt(728,1040))
 p.addCurve(to:pt(562,1020),control1:pt(650,1080),control2:pt(587,1050))
 p.addCurve(to:pt(473,875),control1:pt(523,999),control2:pt(495,944))
 p.addCurve(to:pt(450,799),control1:pt(462,850),control2:pt(450,821))
 p.addCurve(to:pt(485,656),control1:pt(452,743),control2:pt(469,697))
 p.addCurve(to:pt(538,493),control1:pt(510,600),control2:pt(532,557))
 p.addLine(to:pt(515,488));p.addLine(to:pt(510,455));p.addLine(to:pt(486,443));p.addLine(to:pt(481,422));p.addLine(to:pt(460,408));p.addLine(to:pt(464,369));p.addLine(to:pt(458,352));p.addLine(to:pt(480,318));p.addLine(to:pt(471,285));p.addLine(to:pt(493,302));p.addLine(to:pt(522,279));p.addLine(to:pt(556,280));p.addLine(to:pt(575,264));p.addLine(to:pt(594,294));p.addLine(to:pt(603,266));p.addLine(to:pt(611,281))
 p.addCurve(to:pt(650,153),control1:pt(627,223),control2:pt(614,183))
}
try make("mother",CGRect(x:542,y:423,width:310,height:520)){p in
 p.move(to:pt(600,475));p.addLine(to:pt(609,436))
 p.addCurve(to:pt(678,433),control1:pt(630,422),control2:pt(664,428))
 p.addLine(to:pt(701,447));p.addCurve(to:pt(782,466),control1:pt(719,437),control2:pt(767,449))
 p.addLine(to:pt(790,502))
 p.addCurve(to:pt(805,617),control1:pt(796,539),control2:pt(800,579))
 p.addCurve(to:pt(829,731),control1:pt(813,661),control2:pt(817,702))
 p.addCurve(to:pt(827,853),control1:pt(835,769),control2:pt(839,824))
 p.addCurve(to:pt(800,832),control1:pt(820,865),control2:pt(810,850))
 p.addCurve(to:pt(715,919),control1:pt(767,820),control2:pt(748,897))
 p.addCurve(to:pt(669,896),control1:pt(692,932),control2:pt(677,914))
 p.addCurve(to:pt(643,845),control1:pt(646,890),control2:pt(650,870))
 p.addCurve(to:pt(649,780),control1:pt(640,823),control2:pt(650,791))
 p.addLine(to:pt(675,727))
 p.addCurve(to:pt(593,717),control1:pt(643,743),control2:pt(610,734))
 p.addCurve(to:pt(550,690),control1:pt(566,729),control2:pt(546,708))
 p.addCurve(to:pt(550,633),control1:pt(545,670),control2:pt(544,650))
 p.addCurve(to:pt(557,573),control1:pt(553,611),control2:pt(550,591))
 p.addCurve(to:pt(600,475),control1:pt(570,522),control2:pt(578,498))
}

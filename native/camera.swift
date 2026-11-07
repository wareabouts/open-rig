// Native camera bridge: length-prefixed JSON metadata + raw luma frames.
// The Python service owns process lifetime and the camera lease.
import AVFoundation
import Foundation
let args=CommandLine.arguments
let devices=AVCaptureDevice.devices(for:.video)
if args.count==2 && args[1]=="list" {
 let rows=devices.map { d -> [String:Any] in
  let modes=d.formats.map { f -> [String:Any] in let size=CMVideoFormatDescriptionGetDimensions(f.formatDescription);return ["width":size.width,"height":size.height,"max_fps":f.videoSupportedFrameRateRanges.map{$0.maxFrameRate}.max() ?? 0] }
  return ["id":d.uniqueID,"label":d.localizedName,"model":d.modelID,"modes":modes]
 }
 FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject:rows));exit(0)
}
guard args.count==5,let width=Int32(args[2]),let height=Int32(args[3]),let fps=Double(args[4]),let camera=devices.first(where:{$0.uniqueID==args[1]}) else {fatalError("Choose an available camera and mode.")}
if AVCaptureDevice.authorizationStatus(for:.video) == .notDetermined {
 let gate=DispatchSemaphore(value:0);AVCaptureDevice.requestAccess(for:.video){_ in gate.signal()};gate.wait()
}
guard AVCaptureDevice.authorizationStatus(for:.video) == .authorized else {fatalError("Camera permission denied. Allow camera access for Python/terminal in macOS Settings, then retry.")}
let session=AVCaptureSession()
guard let format=camera.formats.filter({let d=CMVideoFormatDescriptionGetDimensions($0.formatDescription);return d.width==width && d.height==height && $0.videoSupportedFrameRateRanges.contains(where:{$0.maxFrameRate>=fps-0.1 && $0.minFrameRate<=fps+0.1})}).max(by:{($0.videoSupportedFrameRateRanges.map{$0.maxFrameRate}.max() ?? 0)<($1.videoSupportedFrameRateRanges.map{$0.maxFrameRate}.max() ?? 0)}) else {fatalError("Requested resolution/FPS unavailable. Choose a lower mode.")}
let rate=format.videoSupportedFrameRateRanges.first(where:{$0.maxFrameRate>=fps-0.1 && $0.minFrameRate<=fps+0.1})!
let duration=abs(rate.maxFrameRate-fps)<0.1 ? rate.minFrameDuration : CMTime(seconds:1/fps,preferredTimescale:1000000000)
session.beginConfiguration();session.addInput(try AVCaptureDeviceInput(device:camera))
let output=AVCaptureVideoDataOutput();output.alwaysDiscardsLateVideoFrames=true
output.videoSettings=[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange]
session.addOutput(output);session.commitConfiguration()
class Receiver:NSObject,AVCaptureVideoDataOutputSampleBufferDelegate {
 var sequence=0;var drops=0
 func captureOutput(_ output:AVCaptureOutput,didDrop buffer:CMSampleBuffer,from connection:AVCaptureConnection){drops+=1}
 func captureOutput(_ output:AVCaptureOutput,didOutput buffer:CMSampleBuffer,from connection:AVCaptureConnection){
  guard let pixel=CMSampleBufferGetImageBuffer(buffer) else{return}
  CVPixelBufferLockBaseAddress(pixel,.readOnly);defer{CVPixelBufferUnlockBaseAddress(pixel,.readOnly)}
  guard let base=CVPixelBufferGetBaseAddressOfPlane(pixel,0) else{return}
  let stride=CVPixelBufferGetBytesPerRowOfPlane(pixel,0),w=CVPixelBufferGetWidthOfPlane(pixel,0),h=CVPixelBufferGetHeightOfPlane(pixel,0)
  sequence+=1
  let meta:[String:Any]=["sequence":sequence,"pts":CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(buffer)),"capture_epoch_ms":(Date().timeIntervalSince1970 - CMTimeGetSeconds(CMClockGetTime(CMClockGetHostTimeClock())) + CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(buffer)))*1000,"width":w,"height":h,"stride":stride,"drops":drops]
  let header=try! JSONSerialization.data(withJSONObject:meta);var length=UInt32(header.count).littleEndian
  let out=FileHandle.standardOutput
  withUnsafeBytes(of:&length){out.write(Data($0))};out.write(header);out.write(Data(bytes:base,count:stride*h))
 }
}
let receiver=Receiver(),queue=DispatchQueue(label:"native-frames")
output.setSampleBufferDelegate(receiver,queue:queue);session.startRunning()
try camera.lockForConfiguration();camera.activeFormat=format;camera.activeVideoMinFrameDuration=duration;camera.activeVideoMaxFrameDuration=duration;camera.unlockForConfiguration()
while true {Thread.sleep(forTimeInterval:1)}

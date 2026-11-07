import AVFoundation
import CoreMedia
import Foundation
let args=CommandLine.arguments
let fps=Double(args.count>1 ? args[1] : "60")!
let mode=args.count>2 ? args[2] : "unchanged"
let width=Int32(args.count>3 ? args[3] : "1280")!
let height=Int32(args.count>4 ? args[4] : "720")!
let cameraName=args.count>5 ? args[5] : "Full HD webcam"
let session=AVCaptureSession()
guard let camera=AVCaptureDevice.devices(for:.video).first(where:{$0.localizedName.contains(cameraName)}) else {fatalError("USB webcam not found")}
print("authorization=\(AVCaptureDevice.authorizationStatus(for:.video).rawValue)")
if AVCaptureDevice.authorizationStatus(for:.video) == .notDetermined {
 let gate=DispatchSemaphore(value:0);AVCaptureDevice.requestAccess(for:.video){ok in print("permission=\(ok)");gate.signal()};gate.wait()
}
let originalExposure=camera.exposureMode
let formats=camera.formats.filter {f in let d=CMVideoFormatDescriptionGetDimensions(f.formatDescription);return d.width==width && d.height==height && f.videoSupportedFrameRateRanges.contains(where:{$0.maxFrameRate>=fps-0.1})}
guard let format=formats.first else {fatalError("No requested format")}
session.beginConfiguration()
let input=try AVCaptureDeviceInput(device:camera);session.addInput(input)
let output=AVCaptureVideoDataOutput();output.alwaysDiscardsLateVideoFrames=true
output.videoSettings=[kCVPixelBufferPixelFormatTypeKey as String:kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange]
session.addOutput(output)
try camera.lockForConfiguration();camera.activeFormat=format
let rate=format.videoSupportedFrameRateRanges.min(by:{abs($0.maxFrameRate-fps)<abs($1.maxFrameRate-fps)})!
if mode != "format-only" {camera.activeVideoMinFrameDuration=rate.minFrameDuration;camera.activeVideoMaxFrameDuration=rate.minFrameDuration}
print("camera=\(camera.localizedName), fps=\(fps), mode=\(mode), format=\(format)")
print("lockedExposureSupported=\(camera.isExposureModeSupported(.locked)), autoExposureSupported=\(camera.isExposureModeSupported(.continuousAutoExposure))")
camera.unlockForConfiguration();session.commitConfiguration()
class Receiver:NSObject,AVCaptureVideoDataOutputSampleBufferDelegate {
 var stamps=[Double]();var walls=[Double]();var dropped=0;var hashes=[UInt64]()
 func captureOutput(_ output:AVCaptureOutput,didOutput buffer:CMSampleBuffer,from connection:AVCaptureConnection){
  if let pixel=CMSampleBufferGetImageBuffer(buffer) {
   CVPixelBufferLockBaseAddress(pixel,.readOnly)
   if let base=CVPixelBufferGetBaseAddressOfPlane(pixel,0) {
    let stride=CVPixelBufferGetBytesPerRowOfPlane(pixel,0),w=CVPixelBufferGetWidthOfPlane(pixel,0),h=CVPixelBufferGetHeightOfPlane(pixel,0)
    let p=base.assumingMemoryBound(to:UInt8.self);var hash:UInt64=1469598103934665603
    for y in Swift.stride(from:0,to:h,by:max(1,h/90)){for x in Swift.stride(from:0,to:w,by:max(1,w/160)){hash=(hash ^ UInt64(p[y*stride+x])) &* 1099511628211}}
    hashes.append(hash)
   }
   CVPixelBufferUnlockBaseAddress(pixel,.readOnly)
  }
  stamps.append(CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(buffer)));walls.append(ProcessInfo.processInfo.systemUptime)
 }
 func captureOutput(_ output:AVCaptureOutput,didDrop buffer:CMSampleBuffer,from connection:AVCaptureConnection){dropped+=1}
}
let receiver=Receiver(),queue=DispatchQueue(label:"camera-fps")
output.setSampleBufferDelegate(receiver,queue:queue)
session.startRunning();
try camera.lockForConfiguration();camera.activeFormat=format;if mode != "format-only" {camera.activeVideoMinFrameDuration=rate.minFrameDuration;camera.activeVideoMaxFrameDuration=rate.minFrameDuration};if mode=="continuous" && camera.isExposureModeSupported(.continuousAutoExposure){camera.exposureMode = .continuousAutoExposure};camera.unlockForConfiguration();
func uvc(_ arguments:[String]) {
 let process=Process();process.executableURL=URL(fileURLWithPath:"/tmp/gimbal-uvc-util");process.arguments=["-V","0x0bda:0x5187"]+arguments
 try! process.run();process.waitUntilExit()
}
if mode.hasPrefix("uvc") {
 let value=String(mode.dropFirst(3))
 uvc(["-s","auto-exposure-mode=1","-s","auto-exposure-priority=0","-s","exposure-time-abs="+value,"-g","auto-exposure-mode","-g","auto-exposure-priority","-g","exposure-time-abs"])
}
print("effects portrait=\(camera.isPortraitEffectActive) studio=\(camera.isStudioLightActive) background=\(camera.isBackgroundReplacementActive) exposureMode=\(camera.exposureMode.rawValue)")
print("afterStart configured=\(CMTimeGetSeconds(camera.activeVideoMinFrameDuration))")
Thread.sleep(forTimeInterval:8);if mode.hasPrefix("uvc"){uvc(["-g","exposure-time-abs"])};session.stopRunning();queue.sync{}
let ts=Array(receiver.stamps.dropFirst(30)),ws=Array(receiver.walls.dropFirst(30))
if ts.count>2 {print("RESULT frames=\(ts.count), ptsFPS=\(Double(ts.count-1)/(ts.last!-ts.first!)), wallFPS=\(Double(ws.count-1)/(ws.last!-ws.first!)), dropped=\(receiver.dropped), configuredMin=\(CMTimeGetSeconds(camera.activeVideoMinFrameDuration)), configuredMax=\(CMTimeGetSeconds(camera.activeVideoMaxFrameDuration))")}
else {print("RESULT insufficient frames=\(receiver.stamps.count)")}
try camera.lockForConfiguration();if camera.isExposureModeSupported(originalExposure){camera.exposureMode=originalExposure};camera.unlockForConfiguration()

let hs=Array(receiver.hashes.dropFirst(30));let changed=zip(hs,hs.dropFirst()).filter{$0 != $1}.count
if ws.count>2 {print("IMAGE changedFPS=\(Double(changed)/(ws.last!-ws.first!)), consecutiveChanges=\(changed), samples=\(hs.count)")}

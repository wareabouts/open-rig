// Bounded diagnostic bridge: length-prefixed JSON metadata + raw luma frames.
import AVFoundation
import Foundation
let session=AVCaptureSession()
guard let camera=AVCaptureDevice.devices(for:.video).first(where:{$0.localizedName.contains("Logitech StreamCam")}) else {fatalError("StreamCam not found")}
guard let format=camera.formats.first(where:{let d=CMVideoFormatDescriptionGetDimensions($0.formatDescription);return d.width==1920 && d.height==1080 && $0.videoSupportedFrameRateRanges.contains(where:{$0.maxFrameRate>59.9})}) else {fatalError("1080p60 unavailable")}
let rate=format.videoSupportedFrameRateRanges.max(by:{$0.maxFrameRate<$1.maxFrameRate})!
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
  let meta:[String:Any]=["sequence":sequence,"pts":CMTimeGetSeconds(CMSampleBufferGetPresentationTimeStamp(buffer)),"width":w,"height":h,"stride":stride,"drops":drops]
  let header=try! JSONSerialization.data(withJSONObject:meta);var length=UInt32(header.count).littleEndian
  let out=FileHandle.standardOutput
  withUnsafeBytes(of:&length){out.write(Data($0))};out.write(header);out.write(Data(bytes:base,count:stride*h))
 }
}
let receiver=Receiver(),queue=DispatchQueue(label:"native-frames")
output.setSampleBufferDelegate(receiver,queue:queue);session.startRunning()
try camera.lockForConfiguration();camera.activeFormat=format;camera.activeVideoMinFrameDuration=rate.minFrameDuration;camera.activeVideoMaxFrameDuration=rate.minFrameDuration;camera.unlockForConfiguration()
Thread.sleep(forTimeInterval:60);session.stopRunning();queue.sync{}

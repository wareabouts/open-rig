// At most one in-flight tracking request. No backlog; skip duplicate video frames.
class FrameClock {
  constructor(video){this.video=video;this.cancel();}
  cancel(){if(this.handle!=null){if(this.native)this.video.cancelVideoFrameCallback(this.handle);else clearTimeout(this.handle);}this.handle=null;this.last=null;}
  next(callback){
    if(this.handle!=null)return;
    this.native=typeof this.video.requestVideoFrameCallback==='function';
    const tick=(_,meta)=>{
      this.handle=null;
      const mediaTime=meta?.mediaTime??this.video.currentTime;
      if(mediaTime===this.last){this.next(callback);return;}
      this.last=mediaTime;
      callback({media_time:mediaTime,presented_frames:meta?.presentedFrames??null,clock:this.native?'video-frame callback':'video-time fallback'});
    };
    this.handle=this.native?this.video.requestVideoFrameCallback(tick):setTimeout(tick,8);
  }
}

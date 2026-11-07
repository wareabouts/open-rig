const $=id=>document.getElementById(id);
async function list(){const ds=(await navigator.mediaDevices.enumerateDevices()).filter(d=>d.kind==='videoinput');$('camera').replaceChildren(...ds.map(d=>new Option(d.label||d.deviceId,d.deviceId)));const sc=ds.find(d=>d.label.includes('StreamCam'));if(sc)$('camera').value=sc.deviceId;}
$('list').onclick=list;list();
$('run').onclick=async()=>{
 $('run').disabled=true;let stream;
 try{
 const [w,h]=$('size').value.split('x').map(Number);
 stream=await navigator.mediaDevices.getUserMedia({video:{...($('camera').value?{deviceId:{exact:$('camera').value}}:{}),width:{exact:w},height:{exact:h},frameRate:{ideal:60}},audio:false});
 const track=stream.getVideoTracks()[0],settings=track.getSettings(),video=$('video');video.srcObject=stream;await video.play();
 const canvas=document.createElement('canvas');canvas.width=160;canvas.height=90;const ctx=canvas.getContext('2d',{willReadFrequently:true});
 let count=0,changes=0,lastHash=null,first=null,lastTime=null,firstPresented=0,mediaTimes=new Set();
 $('result').textContent='Measuring eight seconds…';
 await new Promise(resolve=>{function tick(now,m){if(first===null){first=now;firstPresented=m.presentedFrames;}count++;mediaTimes.add(m.mediaTime);ctx.drawImage(video,0,0,160,90);const bytes=ctx.getImageData(0,0,160,90).data;let hash=2166136261;for(let i=0;i<bytes.length;i+=4)hash=Math.imul(hash^bytes[i],16777619);if(lastHash!==null && hash!==lastHash)changes++;lastHash=hash;lastTime=now;if(now-first>=8000){const seconds=(now-first)/1000;const fps=(count-1)/seconds;$('result').textContent=JSON.stringify({verdict:fps>=55?'PASS >=55 delivered fps':'FAIL <55 delivered fps',settings,callbackFPS:fps,presentedFPS:(m.presentedFrames-firstPresented)/seconds,uniqueTimestampFPS:(mediaTimes.size-1)/seconds,changedImageFPS:changes/seconds,seconds,visibility:document.visibilityState},null,2);resolve();}else video.requestVideoFrameCallback(tick);}video.requestVideoFrameCallback(tick);});
 }catch(e){$('result').textContent=`${e.name}: ${e.message}. Close other previews and retry.`;}finally{stream?.getTracks().forEach(t=>t.stop());$('run').disabled=false;}
};

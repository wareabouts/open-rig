let usbBound=null,usbBusy=false;
function usbCamera(){return nativeActive || cameraStream?.getVideoTracks()[0];}
function usbControls(){
 const track=usbCamera(),same=track && track===usbBound;
 $('usbRead').disabled=!online||usbBusy||!track||experimentRunning;
 $('usbApply').disabled=$('usbRestore').disabled=!online||usbBusy||!same||experimentRunning;
 $('usbMs').disabled=$('usbMode').disabled=!online||usbBusy||!same;
}
async function usbRequest(action){
 const track=usbCamera();if(!track||usbBusy)return;
 usbBusy=true;usbControls();$('usbStatus').textContent='Reading/writing selected camera…';
 try{
  const r=await fetch('/api/camera/exposure/'+action,{method:'POST',headers:{'Content-Type':'application/json','X-Control-Token':token},body:JSON.stringify({camera_label:track.label,mode:$('usbMode').value,milliseconds:Number($('usbMs').value)})});
  const data=await r.json();if(!r.ok)throw Error(data.error);
  if(track!==usbCamera())throw Error('Camera changed. Read settings again for the active camera.');
  usbBound=track;$('usbMode').value=data.values['auto-exposure-mode']===1?'manual':'auto';
  $('usbMs').value=data.values['exposure-time-abs']/10;$('usbMs').min=data.minimum_ms;$('usbMs').max=data.maximum_ms;$('usbMs').step=data.step_ms;
  $('usbRange').textContent=`Supported range ${data.minimum_ms}–${data.maximum_ms} ms; step ${data.step_ms} ms. Try 8.3 ms (about 1/120 s) for motion.`;
  $('usbStatus').textContent=`${track.label}: ${$('usbMode').value} · shutter setting ${$('usbMs').value} ms · frame-rate priority ${data.values['auto-exposure-priority']}. Read back from USB. In auto mode, the shutter setting may not reflect live exposure.`;
 }catch(e){$('usbStatus').textContent=e.message;}
 finally{usbBusy=false;usbControls();}
}
$('usbRead').onclick=()=>usbRequest('read');$('usbApply').onclick=()=>usbRequest('apply');$('usbRestore').onclick=()=>usbRequest('restore');
setInterval(usbControls,300);

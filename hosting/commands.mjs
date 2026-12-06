// One command session per port. Only explicit Live gestures may start motion.
function integer(n){
  if(!Number.isSafeInteger(n)||Math.abs(n)>0xffffffff)throw Error('Invalid control value. Release and retry.');
  return n;
}
export class Commands{
  constructor(rig,live){this.rig=rig;this.live=live;this.counter=0;this.holds={};}
  stop(manual=false){
    this.holds={};
    if((this.rig.fresh || (manual && this.rig.canSendStop)) && !this.rig.updating && (manual||!this.rig.board.teach_active))return this.rig.send('STOP');
    if(manual)throw Error('Couldn’t deliver Stop. Press the button on the rig or disconnect motor power.');
  }
  async request(path,b){
    const rig=this.rig, board=rig.board;
    if(path==='/api/action'){
      if(b.action==='stop')return this.stop(true);
      if(b.action==='heartbeat'){
        if(this.live()&&rig.fresh&&!rig.updating)return rig.send('HEARTBEAT');
        return;
      }
      if(b.action==='pan_left'||b.action==='pan_right'){
        if(!this.live()||!board?.head_pan_test||rig.updating)throw Error('Select Live base with firmware v43 or later to test the head.');
        if(board.battery_valid!==false||board.armed||board.moving||board.releasing||Object.keys(this.holds).length)throw Error('This pan test requires USB power, battery off and idle wheels.');
        if(!rig.fresh||!board.gimbal_status_fresh||board.gimbal!=='connected'||board.gimbal_moving||board.gimbal_stopping||board.menu_open||board.teach_active||board.stop_button_pressed)throw Error('Return to the rig home screen, connect the gimbal, and wait for fresh idle feedback.');
        return rig.send(b.action==='pan_left'?'PAN_LEFT':'PAN_RIGHT');
      }
      if(b.action==='connect_gimbal')return rig.send('CONNECT');
      if(b.action==='disconnect_gimbal')return rig.send('DISCONNECT');
      throw Error('Unsupported rig action.');
    }
    const base=path==='/api/base';
    if(!base&&path!=='/api/joystick')throw Error('Unsupported USB command.');
    const h=this.holds[path];
    if(b.kind==='stop'){
      if(base)return this.stop(true);
      delete this.holds[path];return rig.send('JSTOP');
    }
    if(b.kind==='end'){
      if(!h||h.gesture!==b.gesture)return;
      delete this.holds[path];
      const smooth=b.smooth&&this.live()&&rig.fresh;
      if(!rig.fresh)return rig.send(base?'STOP':'JSTOP');
      return rig.send(base?(smooth?'BRELEASE ':'BEND ')+h.id:smooth?'JEND '+h.id:'JSTOP');
    }
    // Keep the input gesture through one short missed report. Nothing is
    // queued or renewed. Only a later, newly sampled input may be transmitted.
    const existingHead=!base&&b.kind==='update'&&h&&b.gesture===h.gesture;
    const betweenReports=existingHead&&!rig.fresh&&rig.continueHead?.(h);
    if(existingHead&&!rig.fresh&&!betweenReports&&rig.canWaitForHeadReport?.(h))return;
    if(!base&&b.kind==='start'&&rig.startHead&&!rig.fresh&&!rig.updating&&!board.menu_open&&!board.teach_active)
      throw Object.assign(Error('Waiting for fresh gimbal feedback. Release to cancel.'),{code:'held_input_needs_report'});
    if((!rig.fresh&&!betweenReports)||rig.updating||board.menu_open||board.teach_active)
      throw Error('Return to the rig home screen and check the rig connection before driving.');
    if(base&&b.kind==='configure'){
      this.holds={};
      return rig.send('STOP\nBCONFIG '+[b.left,b.right,b.confirmed].map(x=>x===true?1:0).join(' '));
    }
    if(!this.live())throw Error('Select Live base, close USB setup and release the controls before driving.');
    if(base&&(!board.armed||!board.battery_valid))throw Error('Base unavailable. Unplug USB before turning on the rig, then select your rig under OpenRig.');
    if(b.kind==='start'){
      if(!b.gesture||h||(base&&b.arm_id!==board.arm_id))throw Error('Control state changed. Release and try again.');
      const mode=['drive','left','right'].indexOf(b.mode)+1;
      if(base&&!mode)throw Error('Unknown wheel mode.');
      const id=integer(this.counter=Math.max(this.counter,board.hold_id)+1);
      const args=base?[b.arm_id,id,mode,...(b.speed?[b.start_ms,b.release_ms,b.speed]:[])]:[id,b.acceleration_ms,b.deceleration_ms,b.max_speed];
      const line=(base?'BSTART ':'JSTART ')+args.map(integer).join(' ');
      const hold={gesture:b.gesture,id:base?b.arm_id+' '+id:id,arm:board.arm_id,seq:0};
      this.holds[path]=hold;
      try{
        if(!base&&rig.startHead&&b.initial_pan!==undefined&&b.initial_tilt!==undefined){
          const pan=integer(b.initial_pan),tilt=integer(b.initial_tilt);
          if(!board.gimbal_status_fresh||board.gimbal!=='connected'||board.stop_button_pressed||!Number.isFinite(b.max_speed)||Math.hypot(pan,tilt)>b.max_speed)
            throw Error('Gimbal unavailable or input outside the selected speed. Release and retry.');
          hold.seq=1;hold.issuedAt=Date.now();
          return await rig.startHead(line,'J '+id+' 1 '+pan+' '+tilt);
        }
        return await rig.send(line);
      }
      catch(e){if(this.holds[path]===hold)delete this.holds[path];throw e;}
    }
    if(b.kind!=='update'||!h||h.gesture!==b.gesture||b.sequence<=h.seq||(base&&h.arm!==board.arm_id))
      throw Error('Control expired. Release and press again.');
    h.seq=integer(b.sequence);
    const line=(base?'B ':'J ')+h.id+' '+[h.seq,...(base?[b.left,b.right]:[b.pan,b.tilt])].map(integer).join(' ');
    const result=!base&&rig.stageHeadUpdate?rig.stageHeadUpdate(line,h):rig.send(line);
    h.issuedAt=Date.now();return result;
  }
}

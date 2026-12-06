import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const source=await readFile(new URL('../usb_web/connections.js',import.meta.url),'utf8');
const {connectionStatus}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
test('connection receipt follows verified state, stale feedback and error recovery',()=>{
 assert.match(connectionStatus({usb:'connecting'}),/Waiting/);
 assert.match(connectionStatus({usb:'connected',transport:'wifi',board_age:.2,board:{rig_id:'abc'}}),/Connected.*Wi-Fi/);
 assert.match(connectionStatus({usb:'connected',transport:'wifi',board_age:4,board:{rig_id:'abc'}}),/stale/i);
 assert.match(connectionStatus({usb:'error',error:'Wi-Fi connection lost. Reconnect.'}),/Wi-Fi connection lost/);
 assert.match(connectionStatus({usb:'disconnected'}),/Disconnected/);
});

test('Wi-Fi setup waits for a fresh board acknowledgement before claiming the new join',async()=>{
 const {wifiSetupStatus}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'));
 const state={usb:'connected',transport:'usb',board_age:.1,board:{rig_id:'abc',boot_id:110,wifi_attempt:1,wifi_connected:true,wifi_ip:'192.168.1.23'}};
 const attempt={id:'abc',boot:110,previous:1,started:0};
 assert.match(wifiSetupStatus(state,attempt,500).message,/waiting.*accept/i);
 assert.match(wifiSetupStatus(state,attempt,10000).message,/retry/i);
 state.board.wifi_attempt=2;
 state.board.wifi_connected=false;
 state.board.wifi_setup='joining';
 state.board.wifi_reason=201;
 assert.match(wifiSetupStatus(state,attempt,10000).message,/2.4 GHz/);
 state.board.wifi_connected=true;
 state.board.wifi_ip='192.168.1.35';
 assert.match(wifiSetupStatus(state,attempt,15000).message,/joined.*192.168.1.35/i);
 state.board_age=7;
 assert.doesNotMatch(wifiSetupStatus(state,attempt,15000).message,/joined/i);
});

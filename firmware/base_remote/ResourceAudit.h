#pragma once
#include <atomic>
#include <esp_heap_caps.h>
#include <esp_timer.h>
#include <freertos/FreeRTOS.h>
#include <freertos/task.h>
#include "StatusJson.h"
// The failure hook can run in allocator/ISR context. Never allocate, log, or query the heap here.
namespace ResourceAudit {
static std::atomic<uint32_t> failures{0},size{0},caps{0};
static bool hooked=false;
inline void failed(size_t requested,uint32_t capabilities,const char*){
 size.store(uint32_t(requested),std::memory_order_relaxed);
 caps.store(capabilities,std::memory_order_relaxed);
 failures.fetch_add(1,std::memory_order_relaxed);
}
inline void begin(){hooked=heap_caps_register_failed_alloc_callback(failed)==ESP_OK;}
inline void append(StatusJson& j){
 j.number("alloc_fails",hooked?int32_t(failures.load()):-1);
 j.pair("alloc_size_caps",size.load(),caps.load());
 // This installed SDK measures task run time with esp_timer, in microseconds.
 // Sample the two idle task counters outside the motor ISR and skip stack walking.
 static uint32_t prev[2]={},at=0;static int idle[2]={-1,-1};uint32_t now=uint32_t(esp_timer_get_time());
 if(!at||uint32_t(now-at)>=2000000){
  for(int i=0;i<2;i++){
   TaskStatus_t task={};vTaskGetInfo(xTaskGetIdleTaskHandleForCore(i),&task,pdFALSE,eInvalid);
   uint32_t cur=task.ulRunTimeCounter,span=uint32_t(now-at);
   if(at&&span){uint64_t percent=uint64_t(uint32_t(cur-prev[i]))*100/span;idle[i]=percent>100?100:int(percent);}
   prev[i]=cur;
  }at=now;
 }
 j.pair("cpu_idle_pct",idle[0],idle[1]);
}
}

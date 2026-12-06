#pragma once
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
// Timestamp belongs to the BLE notification, independent of the USB send time.
// Duplicate angles at distinct times are valuable evidence that the head settled.
struct HeadAngleHistory {
 static constexpr size_t capacity=16,tailBytes=342;
 struct Sample{uint32_t at;int16_t pan;};
 Sample samples[capacity]{};uint8_t next=0,count=0;
 void record(uint32_t at,int16_t pan){samples[next]={at,pan};next=(next+1)%capacity;if(count<capacity)++count;}
 // Append in place after the existing closing brace. No heap and no partial JSON.
 size_t append(char* report,size_t n,size_t size)const{
  if(!n||report[n-1]!='}'||size-n<tailBytes)return n;
  size_t p=n-1;p+=snprintf(report+p,size-p,",\"head_samples\":[");
  for(unsigned i=0;i<count;++i){const auto& s=samples[(next+capacity-count+i)%capacity];
   p+=snprintf(report+p,size-p,"%s[%lu,%d]",i?",":"",(unsigned long)s.at,int(s.pan));}
  report[p++]=']';report[p++]='}';report[p]=0;return p;
 }
};

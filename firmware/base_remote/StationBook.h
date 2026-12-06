#pragma once
#include <string.h>
#include <stdint.h>

// Most recently provisioned or selected first. One NVS record also keeps
// the rig pairing key consistent across interrupted provisioning.
struct StationBook {
 struct Entry {char name[33],pass[64];};
 uint8_t count=0;
 char key[65]={};
 Entry entries[4]={};
 bool valid()const{
  if(!count||count>4||key[64])return false;
  for(unsigned i=0;i<count;i++)
   if(!entries[i].name[0]||entries[i].name[32]||entries[i].pass[63])return false;
  return true;
 }
 void use(unsigned i){
  if(i>=count)return;
  Entry e=entries[i];
  while(i){entries[i]=entries[i-1];--i;}
  entries[0]=e;
 }
 bool add(const char* name,const char* pass,const char* pairing){
  if(!*name||strlen(name)>32||strlen(pass)>63||strlen(pairing)>64)return false;
  unsigned i=0;while(i<count&&strcmp(name,entries[i].name))++i;
  if(i==count){if(count<4)++count;else --i;}
  entries[i]={};strcpy(entries[i].name,name);strcpy(entries[i].pass,pass);
  strcpy(key,pairing);use(i);return true;
 }
};

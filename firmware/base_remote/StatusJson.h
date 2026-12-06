#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
// Bounded JSON writer: no heap allocations, failed writes never produce a report.
class StatusJson {
 char* data;size_t capacity,length=0;bool ok=true,first=true;
 void raw(const char* s){size_t n=strlen(s);if(!ok||length+n>=capacity){ok=false;return;}memcpy(data+length,s,n);length+=n;data[length]=0;}
 void quoted(const char* s){if(!s){ok=false;return;}raw("\"");for(;*s;s++){char one[2]={*s,0};if(*s=='"'||*s=='\\')raw("\\");if((unsigned char)*s<32){char code[7];snprintf(code,sizeof(code),"\\u%04x",(unsigned char)*s);raw(code);}else raw(one);}raw("\"");}
 void key(const char* k){if(!first)raw(",");first=false;quoted(k);raw(":");}
public:
 StatusJson(char* output,size_t size):data(output),capacity(size){raw("{");}
 void text(const char* k,const char* v){key(k);quoted(v);}
 void boolean(const char* k,bool v){key(k);raw(v?"true":"false");}
 void number(const char* k,int64_t v){char b[32];snprintf(b,sizeof(b),"%lld",(long long)v);key(k);raw(b);}
 void decimal(const char* k,double v,unsigned digits=3){char b[48];snprintf(b,sizeof(b),"%.*f",int(digits),v);key(k);raw(b);}
 void null(const char* k){key(k);raw("null");}
 void pair(const char* k,int64_t a,int64_t b){char s[64];snprintf(s,sizeof(s),"[%lld,%lld]",(long long)a,(long long)b);key(k);raw(s);}
 void angles(const char* k,double a,double b,double c){char s[96];snprintf(s,sizeof(s),"[%.1f,%.1f,%.1f]",a,b,c);key(k);raw(s);}
 size_t size()const{return length;}
 size_t remaining()const{return ok?capacity-length:0;}
 template<size_t N>void uints(const char* k,const uint32_t (&v)[N]){key(k);raw("[");for(size_t i=0;i<N;i++){if(i)raw(",");char b[12];snprintf(b,sizeof(b),"%lu",(unsigned long)v[i]);raw(b);}raw("]");}
 bool finish(){raw("}");return ok;}
};

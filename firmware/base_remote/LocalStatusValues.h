#pragma once
#include <ctype.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

// StatusJson emits a flat object with literal ASCII names and JSON scalar or
// numeric array values. Preserve the values byte-for-byte, including escapes.
inline bool localValues(const char* p,char* out,size_t capacity,uint64_t& layout){
 if(*p++!='{'||capacity<3)return false;
 size_t used=0;out[used++]='[';layout=14695981039346656037ULL;
 while(*p=='"'){
  ++p;
  while(isalnum((unsigned char)*p)||*p=='_'){layout=(layout^uint8_t(*p++))*1099511628211ULL;}
  if(*p++!='"'||*p++!=':')return false;
  layout*=1099511628211ULL; // zero separator
  const char* start=p;bool quoted=false;unsigned depth=0;
  while(*p){
   char c=*p;
   if(quoted){if(c=='\\'){if(!p[1])return false;++p;}else if(c=='"')quoted=false;}
   else if(c=='"')quoted=true;
   else if(c=='[')++depth;
   else if(c==']'){if(!depth)return false;--depth;}
   else if(!depth&&(c==','||c=='}'))break;
   ++p;
  }
  size_t n=p-start;if(!n||used+n+2>capacity||quoted||depth)return false;
  memcpy(out+used,start,n);used+=n;
  if(*p=='}'&&!p[1]){out[used++]=']';out[used]=0;return true;}
  if(*p++!=',')return false;
  out[used++]=',';
 }
 return false;
}

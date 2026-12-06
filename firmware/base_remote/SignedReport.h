#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
// Construct in the existing output buffer. Never publish a partial or unsigned frame.
template<class Sign> size_t finishSignedReport(char* out,size_t capacity,int n,Sign sign){
 if(capacity<68)return 0;
 if(n<0||size_t(n)>capacity-67)return 0;
 char digest[65];
 if(!sign(out,size_t(n),digest))return 0;
 out[n]='|';for(size_t i=0;i<64;i++)out[n+1+i]=digest[i];out[n+65]='\n';out[n+66]=0;
 return size_t(n)+66;
}

template<class Sign> size_t makeSignedReport(char* out,size_t capacity,uint32_t sequence,const char* json,Sign sign){
 return finishSignedReport(out,capacity,snprintf(out,capacity,"%lu|%s",(unsigned long)sequence,json),sign);
}

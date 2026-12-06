#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <math.h>

// Raw encoder labels are preserved. For steering, the Oct 28 direction
// survey measured pitch against attitude tilt and roll against the tilt joint.
struct Aim {bool valid; int pan,tilt,roll,pitch;}; // tenths of a degree
namespace TeachHead {
inline int delta(int to,int from){
 int d=(to-from)%3600;
 return d>1800?d-3600:d< -1800?d+3600:d;
}
inline int travel(Aim a,Aim b){
 if(!a.valid||!b.valid)return 0;
 return int(fmaxf(abs(delta(b.pan,a.pan)),fmaxf(abs(delta(b.tilt,a.tilt)),abs(b.pitch-a.pitch))));
}
struct Goal {float pan,pitch,bank;};
inline Goal target(Aim a,Aim b,float phase){
 float u=phase*phase*(3-2*phase);
 return {a.pan+delta(b.pan,a.pan)*u,a.pitch+(b.pitch-a.pitch)*u,a.tilt+delta(b.tilt,a.tilt)*u};
}
struct Output {int pan,pitch,bank,error;};
inline Output follow(Goal g,Aim measured){
 int x=delta(lroundf(g.pan),measured.pan),y=lroundf(g.pitch)-measured.pitch,z=delta(lroundf(g.bank),measured.tilt);
 auto rate=[](int e){return abs(e)<=5?0:int(fminf(50,fmaxf(-50,e*2)));};
 return {-rate(x),rate(y),rate(z),int(fmaxf(abs(x),fmaxf(abs(y),abs(z))))};
}
}

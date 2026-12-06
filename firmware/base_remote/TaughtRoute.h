#pragma once
#include <stdint.h>
#include <math.h>
#include <stdlib.h>

// Wheel-space geometry and timing. The recorder appends relative positions,
// then freezes the path before either direction of playback samples it.
class TaughtRoute {
public:
 struct Target { float position[2], velocity[2]; unsigned key; float phase; };
 struct Point {int32_t wheel[2];float distance;};
 static constexpr unsigned capacity=8;

 void reset(){
  size=1;wheelTravel=0;
  points[0]={{0,0},0};
  minimumSeconds=0;
 }
 unsigned count()const{return size;}
 float seconds()const{return minimumSeconds;}
 const Point& end()const{return points[size-1];}

 const char* append(int64_t left,int64_t right,bool force,float headDistance=0){
  if(llabs(left)>65536||llabs(right)>65536)return "Route too long";
  const Point& previous=end();
  float delta=fmaxf(fabsf(float(left-previous.wheel[0])),fabsf(float(right-previous.wheel[1])));
  if(delta<(force?4:32)&&headDistance<=0)return nullptr;
  if(size==capacity)return "Route full; teach less";
  wheelTravel+=delta;
  float distance=previous.distance+fmaxf(delta,headDistance);
  if(wheelTravel>65536)return "Route too long";
  points[size++]={{int32_t(left),int32_t(right)},distance};
  return nullptr;
 }

 Target sample(bool reverse,float fraction,uint32_t totalMs,float resume)const{
  float routeTime=minimumSeconds*(reverse?1-fraction:fraction);
  unsigned segment=1;while(segment+1<nodes&&times[segment]<routeTime)segment++;
  float span=times[segment]-times[segment-1],t=fmaxf(0,fminf(span,routeTime-times[segment-1]));
  float acceleration=(speeds[segment]-speeds[segment-1])/span;
  float distance=grid[segment-1]+speeds[segment-1]*t+.5f*acceleration*t*t;
  float speed=(speeds[segment-1]+acceleration*t)*minimumSeconds*1000.f/totalMs*resume;
  if(reverse)speed=-speed;if(fraction>=1)speed=0;
  Target sample{};
  sample.key=(segment-1)/subdivisions;
  const auto k=sample.key;
  sample.phase=fmaxf(0,fminf(1,(distance-points[k].distance)/(points[k+1].distance-points[k].distance)));
  for(unsigned wheel=0;wheel<2;wheel++){
   float tangent=0;
   sample.position[wheel]=position(distance,wheel,&tangent);
   sample.velocity[wheel]=tangent*speed;
  }
  return sample;
 }
private:
 unsigned size=0;float wheelTravel=0;
 Point points[capacity];
 static constexpr unsigned subdivisions=16, limit=(capacity-1)*subdivisions+1;
 unsigned nodes=0;
 float times[limit]={},speeds[limit]={},grid[limit]={},minimumSeconds=0;
 // Monotone cubic wheel interpolation avoids overshoot and joins with continuous
 // wheel velocity. A wheel reversal has zero tangent, not a stop for both wheels.
 float slope(unsigned i,unsigned w)const{
  if(i==0)return float(points[1].wheel[w]-points[0].wheel[w])/(points[1].distance-points[0].distance);
  if(i+1==size)return float(points[i].wheel[w]-points[i-1].wheel[w])/(points[i].distance-points[i-1].distance);
  float a=float(points[i].wheel[w]-points[i-1].wheel[w])/(points[i].distance-points[i-1].distance);
  float b=float(points[i+1].wheel[w]-points[i].wheel[w])/(points[i+1].distance-points[i].distance);
  return a*b<=0?0:2*a*b/(a+b);
 }
 float position(float distance,unsigned w,float* tangent=nullptr)const{
  unsigned i=1;while(i+1<size&&points[i].distance<distance)i++;
  const auto& a=points[i-1];const auto& b=points[i];float h=b.distance-a.distance;
  float t=fmaxf(0,fminf(1,(distance-a.distance)/h)),t2=t*t,t3=t2*t;
  float m0=slope(i-1,w),m1=slope(i,w);
  if(tangent)*tangent=((6*t2-6*t)*a.wheel[w]+(3*t2-4*t+1)*h*m0+(-6*t2+6*t)*b.wheel[w]+(3*t2-2*t)*h*m1)/h;
  return (2*t3-3*t2+1)*a.wheel[w]+(t3-2*t2+t)*h*m0+(-2*t3+3*t2)*b.wheel[w]+(t3-t2)*h*m1;
 }
public:
 void prepare(unsigned smoothing){
  if(size<2)return;
  // Only the timing grid is subdivided. Geometry always interpolates the
  // original keyframes, with continuous wheel velocities in both directions.
  nodes=(size-1)*subdivisions+1;
  const float budget=smoothing==0?1200:smoothing==1?1000:750;
  // Local speed limits: a tight turn slows that section, not the whole path.
  // Reserve half the wheel acceleration budget for tangent acceleration and
  // half for changing curvature. Cubic derivative extrema are analytic.
  float maxSlope=1;
  for(unsigned i=0;i<nodes;i++)speeds[i]=1800;
  for(unsigned i=1;i<size;i++){
   float first=0,second=0;
   for(unsigned w=0;w<2;w++){
    float h=points[i].distance-points[i-1].distance,d=float(points[i].wheel[w]-points[i-1].wheel[w])/h;
    float a=slope(i-1,w),b=slope(i,w),A=3*(a+b-2*d),B=6*d-4*a-2*b;
    first=fmaxf(first,fmaxf(fabsf(a),fabsf(b)));
    if(fabsf(A)>1e-6f){float t=-B/(2*A);if(t>0&&t<1)first=fmaxf(first,fabsf(A*t*t+B*t+a));}
    second=fmaxf(second,fmaxf(fabsf(B/h),fabsf((2*A+B)/h)));
   }
   maxSlope=fmaxf(maxSlope,first);
   float cap=fminf(1800/fmaxf(1,first),second>1e-6f?sqrtf(budget/second):1800);
   for(unsigned j=0;j<=subdivisions;j++){
    unsigned k=(i-1)*subdivisions+j;
    grid[k]=points[i-1].distance+(points[i].distance-points[i-1].distance)*j/subdivisions;
    speeds[k]=fminf(speeds[k],cap);
   }
  }
  float accel=budget/maxSlope;speeds[0]=speeds[nodes-1]=0;
  for(unsigned i=1;i<nodes;i++)speeds[i]=fminf(speeds[i],sqrtf(speeds[i-1]*speeds[i-1]+2*accel*(grid[i]-grid[i-1])));
  for(unsigned i=nodes-1;i>0;i--)speeds[i-1]=fminf(speeds[i-1],sqrtf(speeds[i]*speeds[i]+2*accel*(grid[i]-grid[i-1])));
  times[0]=0;for(unsigned i=1;i<nodes;i++)times[i]=times[i-1]+2*(grid[i]-grid[i-1])/(speeds[i-1]+speeds[i]);
  minimumSeconds=times[nodes-1];

 }
};

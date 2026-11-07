"""Conservative pan braking envelope for the validated raw 5–50 servo.

At raw50, measured coast was 0.40–0.48 degrees at about3 degrees/s.
The model reserves 120ms command/measurement latency plus deceleration at
15 degrees/s²: 0.66 degrees at3 degrees/s. This is a planning margin, not
an identified motor acceleration. Do not extrapolate it to faster commands.
"""
import math

class PanBraking:
    latency=.12
    deceleration=15.
    degrees_per_raw=.06
    reserve=.10

    @classmethod
    def distance(cls, rate):
        v=abs(rate)
        return cls.latency*v+v*v/(2*cls.deceleration)

    @classmethod
    def limit(cls, remaining):
        distance=max(0,abs(remaining)-cls.reserve)
        a=cls.deceleration
        v=math.sqrt((a*cls.latency)**2+2*a*distance)-a*cls.latency
        return v/cls.degrees_per_raw

    @classmethod
    def constrain(cls, command, remaining, rate):
        # Positive pan command decreases the encoder angle.
        approaching=rate*remaining>0
        stop_distance=cls.distance(rate)
        if approaching and abs(remaining)<=stop_distance+cls.reserve:
            return 0.,stop_distance,True
        if command*remaining<0:
            limited=math.copysign(min(abs(command),cls.limit(remaining)),command)
            return limited,stop_distance,abs(limited)<abs(command)
        return command,stop_distance,False

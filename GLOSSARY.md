# Open Rig

Open Rig plans and rehearses moves for a wheeled camera tripod and its gimbal.

## Language

**Scene origin**:
The position and forward direction from which a simulated shot is described. Set Home places the shot's first pose at this origin.
_Avoid_: Physical reference, measured home

**Physical reference**:
A known relationship between the rig's measured wheel and joint readings and its actual position and orientation. Rebooting, lifting or slipping can invalidate it.
_Avoid_: Scene origin

**Planned pose**:
The base position and orientation, plus gimbal aim, requested by an authored shot.
_Avoid_: Measured pose

**Measured pose**:
An estimate of the rig's actual position and orientation derived from calibrated, fresh feedback with a valid physical reference.
_Avoid_: Commanded pose, planned pose

**Aim target**:
A point in the scene toward which the camera is intended to look.
_Avoid_: Tracked subject

**Tracked subject**:
A selected region of the camera image whose image position is followed over time. Its image position alone does not establish distance or a world-space aim target.
_Avoid_: Aim target, recognized person

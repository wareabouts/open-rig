"""Project accepted marker poses into image pixels for observation overlays."""
import cv2
import numpy as np


def add_orientation_overlay(result, calibration, cube):
    # Recognition outlines remain useful even when the pose is rejected.
    result['overlay_axes'] = []
    result['cube_overlay'] = None
    if not result.get('valid'):
        return result
    r = np.asarray(result['rvec'], dtype=float)
    t = np.asarray(result['translation_mm'], dtype=float)
    rotation = np.asarray(result['rotation'], dtype=float)
    k = np.asarray(calibration['matrix'], dtype=float)
    d = np.asarray(calibration['distortion'], dtype=float)
    if cube:
        half = float(cube.doc['spec']['size']) / 2
        faces = []
        for mid, face in cube.faces.items():
            center = face['center']
            right, down = face['basis'][:, 0], face['basis'][:, 1]
            points = np.array([center + half*(x*right+y*down) for x,y in [(-1,-1),(1,-1),(1,1),(-1,1)]])
            camera_points = points @ rotation.T + t
            if np.min(camera_points[:,2]) <= 0:
                return result
            pixels = cv2.projectPoints(points,r,t,k,d)[0].reshape(-1,2)
            faces.append(dict(id=int(mid), name=face['name'], pixels=pixels.tolist(),
                depth=float(camera_points[:,2].mean()),
                front=bool((rotation@face['normal'])@(rotation@center+t)<0)))
        axes = np.vstack([np.zeros(3),np.eye(3)*half*1.6])
        if np.min((axes@rotation.T+t)[:,2]) > 0:
            projected = cv2.projectPoints(axes,r,t,k,d)[0].reshape(-1,2)
            result['cube_overlay'] = dict(faces=sorted(faces,key=lambda f:-f['depth']),
                axes=projected.tolist(), position_mm=t.tolist())
    ids = result.get('visible_ids', [0])
    for mid in ids:
        if cube:
            face = cube.faces[mid]
            center = face['center']
            right, down = face['basis'][:, 0], face['basis'][:, 1]
            normal = face['normal']
            length = cube.doc['spec']['marker_size'] * .4
        else:
            center = np.zeros(3)
            right, down, normal = np.array([1,0,0]), np.array([0,1,0]), np.array([0,0,-1])
            length = 20.
        points = np.array([center, center+right*length, center+down*length, center+normal*length])
        if np.min((points @ rotation.T + t)[:, 2]) <= 0:
            continue
        projected = cv2.projectPoints(points, r, t, k, d)[0].reshape(-1, 2)
        if np.isfinite(projected).all():
            result['overlay_axes'].append(dict(id=int(mid), pixels=projected.tolist(), normal_camera=(rotation@normal).tolist()))
    return result

#!/usr/bin/env python3
"""Head pose per frame with MediaPipe Face Mesh: the cross-platform twin of gaze.swift (Mac only).

  python3 scripts/gaze.py work/<clip>/gaze > work/<clip>/gaze.csv

Writes the same CSV as gaze.swift: file,pitch,yaw,eye_open,pupil_down. pitch is calibrated to Apple
Vision's scale, so the house rule is the same on both: pitch >= 20 means looking down at the laptop.
(Calibrated on the Spiteri edit's frames; see CALIB below. On a Mac, gaze.swift is still the reference.)

Needs: pip install "mediapipe==0.10.21" opencv-python-headless   (0.10.30+ dropped the face mesh API)
"""
import os
import sys

import cv2
import numpy as np
import mediapipe as mp

# Head pitch from Face Mesh 3D landmarks, mapped onto Apple Vision's scale:
#   a1 = tilt of the forehead(10)->chin(152) axis in depth, a4 = pitch of the face-surface normal
#   (forehead 10, cheeks 234/454). Fitted on the Spiteri footage; on frames it wasn't trained on it agrees
#   with gaze.swift 96% of the time when the head is clearly up or down (87% overall, misses sit on the 20 deg line).
CALIB = (0.3642, 0.6568, -24.6506)


def head_pose(lm, w, h):
    P = lambda i: np.array([lm[i].x * w, lm[i].y * h, lm[i].z * w])
    a1 = np.degrees(np.arctan2(P(152)[2] - P(10)[2], P(152)[1] - P(10)[1]))
    n = np.cross(P(234) - P(10), P(454) - P(10))
    n /= np.linalg.norm(n)
    a4 = np.degrees(np.arcsin(n[1]))
    pitch = CALIB[0] * a1 + CALIB[1] * a4 + CALIB[2]
    yaw = np.degrees(np.arcsin(-n[0]))
    return pitch, yaw


def eye_metrics(lm):
    def ratio(top, bot, a, b):
        v = abs(lm[top].y - lm[bot].y)
        hz = abs(lm[a].x - lm[b].x) + 1e-6
        return v / hz
    open_ = (ratio(159, 145, 33, 133) + ratio(386, 374, 263, 362)) / 2
    # iris centre (refined landmarks 468 / 473) relative to the eye's vertical span: 0 top, 1 bottom
    def pd(top, bot, iris):
        return (lm[iris].y - lm[top].y) / max(1e-6, lm[bot].y - lm[top].y)
    pdown = (pd(159, 145, 468) + pd(386, 374, 473)) / 2 if len(lm) > 473 else float("nan")
    return open_, pdown


def main():
    d = sys.argv[1]
    files = sorted(f for f in os.listdir(d) if f.endswith(".jpg"))
    print("file,pitch,yaw,eye_open,pupil_down")
    with mp.solutions.face_mesh.FaceMesh(static_image_mode=True, max_num_faces=1, refine_landmarks=True,
                                         min_detection_confidence=0.5) as fm:
        for f in files:
            img = cv2.imread(os.path.join(d, f))
            if img is None:
                print("%s,,,," % f); continue
            h, w = img.shape[:2]
            res = fm.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            if not res.multi_face_landmarks:
                print("%s,,,," % f); continue
            lm = res.multi_face_landmarks[0].landmark
            pitch, yaw = head_pose(lm, w, h)
            if pitch is None:
                print("%s,,,," % f); continue
            eo, pdn = eye_metrics(lm)
            print("%s,%.1f,%.1f,%.3f,%.3f" % (f, pitch, yaw, eo, pdn))


if __name__ == "__main__":
    main()

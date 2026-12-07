"""gestures_csi_rotation.py (turn L + R = one class) with the window +1..+6 s.
Output: results/sensing/additional_analyses/gesture_window_6s_turn_merged/wyniki_klasy.csv"""
import os
import paths
import gestures_csi as G
G.L = 6
import gestures_csi_rotation as R  # noqa: F401  (patches G: merged turn class)
G.OUT = os.path.join(paths.REPO, "results", "sensing", "additional_analyses", "gesture_window_6s_turn_merged")
os.makedirs(G.OUT, exist_ok=True)
G.main()

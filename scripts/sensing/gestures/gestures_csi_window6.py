"""gestures_csi.py with the gesture window +1..+6 s (L = 6) instead of
+1..+5 s (L = 5), the window used by all classifiers in the thesis. Output: results/sensing/additional_analyses/gesture_window_6s/."""
import os
import paths
import gestures_csi as G

G.L = 6
G.OUT = os.path.join(paths.REPO, "results", "sensing", "additional_analyses", "gesture_window_6s")
os.makedirs(G.OUT, exist_ok=True)
G.main()

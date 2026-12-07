"""auc_rotation.py (turn vs walk) with the gesture window +1..+6 s.
Output: results/sensing/additional_analyses/turn_vs_walk_window_6s/."""
import os
import paths
import gestures_csi as GC
GC.L = 6
import auc_rotation as R
R.OUT = os.path.join(paths.REPO, "results", "sensing", "additional_analyses", "turn_vs_walk_window_6s")
R.main()

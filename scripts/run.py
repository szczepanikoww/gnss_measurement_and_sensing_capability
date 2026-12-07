"""Launcher for the analysis scripts.

The scripts are grouped in subfolders (common/, measurement_accuracy/, sensing/gestures/, ...) but import each
other by module name, as they did when they were written. This launcher puts every subfolder of scripts/ on the
import path and then runs the requested script as __main__, with the given arguments.

Usage:
    python scripts/run.py <script> [arguments]

<script> is a file name with or without .py (e.g. gestures_csi or gestures_csi.py), looked up in all subfolders,
or a path to a script. Example:
    python scripts/run.py reference_cross_day
    python scripts/run.py aggregate_sensing_results
"""
import os
import runpy
import sys

CODE = os.path.dirname(os.path.abspath(__file__))


def folders():
    out = []
    for d, sub, _ in os.walk(CODE):
        sub[:] = sorted(s for s in sub if s != "__pycache__")
        out.append(d)
    return out


def find(name):
    if os.path.isfile(name):
        return os.path.abspath(name)
    if not name.endswith(".py"):
        name += ".py"
    hits = [os.path.join(d, name) for d in folders() if os.path.isfile(os.path.join(d, name))]
    if not hits:
        sys.exit(f"run.py: no script named {name} in {CODE}")
    if len(hits) > 1:
        sys.exit(f"run.py: {name} is ambiguous: " + ", ".join(hits))
    return hits[0]


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return
    path = find(sys.argv[1])
    sys.path[:0] = [os.path.dirname(path)] + [d for d in folders() if d != os.path.dirname(path)]
    sys.argv = [path] + sys.argv[2:]
    runpy.run_path(path, run_name="__main__")


if __name__ == "__main__":
    main()

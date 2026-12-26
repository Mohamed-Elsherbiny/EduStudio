"""Runs only inside the disposable worker. Receives no credentials or expected results."""

import contextlib
import json
import os
import sys

import numpy as np

source, probe = json.load(sys.stdin)
namespace = {"np": np}
with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
    exec(source, namespace)
    exec(probe, namespace)
    outputs = [np.asarray(a, dtype=float).tolist() for a in namespace["outputs"]]
print(json.dumps(outputs, allow_nan=False))

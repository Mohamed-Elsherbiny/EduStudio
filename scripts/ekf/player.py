"""Self-contained synthetic activities for the imported exercises."""

import sys
from pathlib import Path

import numpy as np
import streamlit as st

from course_kit.ui.catalog import Course, run_catalog


def radius_for_activity(saved):
    """Use only a valid estimate for the active synthetic dataset."""
    if isinstance(saved, dict) and saved.get("dataset") == "synthetic":
        value = saved.get("value")
        if type(value) in (float, int) and 0 < value <= sys.float_info.max:
            return float(value), "Session 3"
    return 0.3, "Example"


def activity(name):
    t = np.linspace(0, 10, 101)
    if name == "A01":
        h = st.slider("Altitude (m)", 10, 1000, 300)
        d = 100 * t - 500
        st.line_chart({"Horizontal distance (m)": abs(d), "Slant range (m)": np.hypot(d, h)})
    elif name == "A02":
        steer = np.deg2rad(st.slider("Steering (degrees)", -35, 35, 10))
        theta = 2 * t * np.tan(steer) / 2.5
        st.scatter_chart(
            {"East": np.cumsum(np.cos(theta) * 0.2), "North": np.cumsum(np.sin(theta) * 0.2)}, x="East", y="North"
        )
    elif name == "A03":
        noise = st.slider("Noise standard deviation", 0.0, 1.0, 0.1)
        p = (1 + np.sin(t)) ** 2
        y = 0.3 * p + np.random.default_rng(42).normal(0, noise, len(t))
        estimate = np.cumsum(y * p) / np.cumsum(p * p)
        st.line_chart({"Running radius (m)": estimate})
        st.metric("Estimated radius", f"{estimate[-1]:.3f} m")
        if st.button("Use this estimate in circular motion"):
            st.session_state["s3_r_hat"] = dict(value=float(estimate[-1]), source="LS", dataset="synthetic")
            st.success("Radius saved for the next activity in this session.")
    else:
        saved = st.session_state.get("s3_r_hat", {})
        radius, source = radius_for_activity(saved)
        st.caption(f"Radius {radius:.3f} m · {source}")
        omega = 1 + np.sin(t)
        st.line_chart({"Normal acceleration": radius * omega**2, "Tangential acceleration": radius * np.cos(t)})


run_catalog([Course(Path(__file__).parent, activity)], title="Sensor fusion and estimation")

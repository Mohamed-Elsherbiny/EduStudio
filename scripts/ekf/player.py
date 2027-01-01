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


def radar_track(altitude, q_scale, variance):
    """Reference flight with fixed measurement noise so tuning changes only the filter."""
    transition = np.eye(3)
    transition[0, 1] = 0.1
    truth = 100.0 + 9.0 * np.arange(120)
    samples = np.hypot(truth, altitude) + np.random.default_rng(42).normal(0, 5, len(truth))
    state = np.array([0.0, 80.0, altitude - 40.0])
    covariance = 500 * np.eye(3)
    process = q_scale * np.diag([1.0, 1.0, 0.1])
    history = []
    for sample in samples:
        prior = transition @ state
        predicted = transition @ covariance @ transition.T + process
        distance = np.hypot(prior[0], prior[2])
        jacobian = np.array([prior[0], 0, prior[2]]) / max(distance, 1e-9)
        residual = sample - distance
        spread = jacobian @ predicted @ jacobian + variance
        gain = predicted @ jacobian / spread
        state = prior + gain * residual
        correction = np.eye(3) - np.outer(gain, jacobian)
        covariance = correction @ predicted @ correction.T + variance * np.outer(gain, gain)
        history.append((state, covariance, residual**2 / spread, jacobian))
    states, covariances, nis, gradients = map(np.array, zip(*history, strict=True))
    return truth, states, covariances, nis, gradients


def activity(name):
    t = np.linspace(0, 10, 101)
    if name == "A01":
        h = st.slider("Altitude (m)", 10, 1000, 300)
        d = 100 * t - 500
        st.line_chart({"Horizontal distance (m)": abs(d), "Slant range (m)": np.hypot(d, h)})
        st.subheader("Track a departing aircraft")
        st.caption("Separate flight. Actual range noise stays at 5 m standard deviation.")
        altitude = st.slider("Flight altitude (m)", 100, 1500, 1000)
        q = st.slider("Process covariance multiplier (Q)", 0.0, 5.0, 1.0, 0.1)
        r = st.slider("Assumed range variance (R, m²)", 1, 100, 25)
        truth, states, cov, nis, gradients = radar_track(altitude, q, r)
        error = states[:, 0] - truth
        band = 2 * np.sqrt(cov[:, 0, 0])
        if states[-1, 0] < 0:
            st.warning("The estimate ended on the wrong side. Range alone cannot distinguish left from right.")
        st.metric("Horizontal RMSE", f"{np.sqrt(np.mean(error**2)):.2f} m")
        st.line_chart({"True position (m)": truth, "Estimated position (m)": states[:, 0]})
        st.line_chart({"Error (m)": error, "+2σ": band, "−2σ": -band})
        st.line_chart({"Range sensitivity to position": gradients[:, 0], "Sensitivity to altitude": gradients[:, 2]})
        st.line_chart({"Normalized innovation squared": nis})
        st.caption("Each step is 0.1 s. Lower R and compare the error with the uncertainty band. What happens to NIS?")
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

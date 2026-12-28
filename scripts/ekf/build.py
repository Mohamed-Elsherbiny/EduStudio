"""Generate a private staging course from reviewed local EKF source files."""

import argparse
import ast
import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from course_kit.exercises import check
from course_kit.lesson_builder import SCENE, create
from course_kit.registry import load_part
from course_kit.validate import validate_course

SESSIONS = [
    (
        "radar_ekf",
        "",
        "Radar tracking",
        "Does radar slant range vary linearly with horizontal position at fixed nonzero altitude?",
        "No",
        "Yes",
        "The measurement is the hypotenuse. The Jacobian projects position uncertainty onto the radar line of sight.",
    ),
    (
        "robot_ekf",
        "ROBOT_",
        "Robot localization",
        "Which residual must be wrapped at the angle boundary?",
        "Bearing",
        "Range",
        "Bearings near opposite sides of the wrap can be close. Wrap their difference before applying the innovation.",
    ),
    (
        "radius_ls_rls",
        "RADIUS_",
        "Estimating the radius",
        "What is the regressor for radius using normal acceleration?",
        "Angular rate squared",
        "Angular rate",
        "Normal acceleration equals radius times angular rate squared. A constant can absorb sensor bias.",
    ),
    (
        "circular_kf",
        "CIRC_",
        "Circular motion and fusion",
        "Which sensor directly measures angular rate?",
        "Gyroscope",
        "Accelerometer",
        "Rate comes from the gyro. Use radius to model both accelerometer axes.",
    ),
]
# Each probe returns a list of numeric arrays or scalars. No student source is imported here.
PROBES = [
    [
        ("radar_step1", "Initialize the radar filter", "list(setup_radar_ekf(t))"),
        ("radar_step2", "Predict range and linearize", "[hx(x), HJacobian_at(x)]"),
        (
            "radar_step3",
            "Correct the predicted state",
            "list(ekf_step(x,I,4.,I,I*t,np.eye(1),lambda v:np.hypot(v[0],v[2]),"
            "lambda v:np.array([[v[0],0.,v[2]]])/np.hypot(v[0],v[2])))",
        ),
    ],
    [
        ("robot_step1", "Propagate the bicycle model", "[f(x,u,t,2.),jacobian_F(x,u,t,2.)]"),
        ("robot_step2", "Observe a landmark", "[h(x,lm),jacobian_H(x,lm)]"),
        (
            "robot_step3",
            "Fuse multiple landmarks",
            "list(ekf_robot_step(x,I,u,np.array([[2.,.1],[3.,-.3]]),[lm,lm+1],t,2.,I*t,np.eye(2),"
            "lambda a,b,c,d:a,lambda *args:I,lambda a,b:a[:2]-b,lambda a,b:I[:2],lambda a:(a+np.pi)%(2*np.pi)-np.pi))",
        ),
    ],
    [
        ("s3_ls", "Estimate a scalar radius", "[ls_scalar(p,y)]"),
        ("s3_lsb", "Fit radius and bias", "[ls_with_bias(p,y)]"),
        ("s3_rls", "Update a recursive estimate", "list(rls_step(x,I,p,2.,1.-t/10))"),
    ],
    [
        ("s4_FQ", "Build transition and noise matrices", "[make_F(t),make_Q(t,.5)]"),
        (
            "s4_kf",
            "Predict and correct",
            "list(kf_predict(x,I,I,I*t))+list(kf_update(x,I,y[:1],p[:1],I[:1],np.eye(1)))",
        ),
        ("s4_gyro", "Model the gyroscope", "[h_gyro(x),H_gyro(x)]"),
        ("s4_acc", "Model the accelerometer", "[h_acc(x,t),H_acc(x,t)]"),
        ("s4_fused", "Fuse angular rate and acceleration", "[h_fused(x,t),H_fused(x,t),R_fused(t,.3)]"),
    ],
]
SETUP = """import numpy as np
x=np.array([1.+t,2.,.3])
I=np.eye(3)
u=np.array([2.,.2])
lm=np.array([4.,5.])
p=np.array([1.,2.,3.])
y=p*t+.15
"""


def test_source(expression):
    return """def test_numerical_response():
    for t,expected in CASES:
        exec_scope=dict(globals(),t=t)
        exec(SETUP,exec_scope)
        actual=eval(EXPR,exec_scope)
        assert len(actual)==len(expected), 'Check the number of outputs'
        for a,b in zip(actual,expected):
            assert np.shape(a)==np.shape(b), 'Check output dimensions'
            np.testing.assert_allclose(a,b,rtol=1e-5,atol=1e-7)
""".replace("SETUP", repr(SETUP)).replace("EXPR", repr(expression))


def exercise(values, key, probe):
    ident, title, expr = probe
    sol = "import numpy as np\n" + values[key + "SOLUTION"]
    starter = "import numpy as np\n" + values[key + "STARTER"]
    cases = []
    private = []
    for t in (0.1, 0.25, 0.37, 0.63):
        env = {"t": t}
        exec(sol + "\n" + SETUP, env)
        expected = [env["np"].asarray(a).tolist() for a in eval(expr, env)]
        if t < 0.3:
            cases.append((t, expected))
        else:
            private.append({"probe": f"t={t}\n" + SETUP + "\noutputs=" + expr, "expected": expected})
    tests = "CASES=" + repr(cases) + "\n" + test_source(expr)
    ex = dict(
        id=ident,
        title=title,
        prompt="Complete the functions in the editor. Keep their signatures and return shapes.",
        starter=starter,
        solution=sol,
        tests=tests,
        packages=["numpy"],
    )
    return ex, dict(version=hashlib.sha256(json.dumps(ex, sort_keys=True).encode()).hexdigest(), cases=private)


def _publish(root, dest, plans, payload):
    """Keep the instructor plan separate and roll it back if publication fails."""
    identity = None
    try:
        with plans.open("x", encoding="utf-8") as stream:
            identity = os.fstat(stream.fileno())
            stream.write(payload)
        if dest.exists() or dest.is_symlink():
            raise FileExistsError(dest)
        root.rename(dest)
    except (OSError, UnicodeError) as error:
        if identity is not None:
            try:
                if os.path.samestat(identity, plans.lstat()):
                    plans.unlink()
            except FileNotFoundError:
                pass
        raise OSError("Could not publish the course. Check permissions and retry in a fresh folder.") from error


def build(source, parent):
    # Check the literal registry before executing reviewed instructor solutions.
    if __package__:
        from .inventory import audit
    else:
        from inventory import audit

    report = audit(source)
    if report["errors"]:
        raise ValueError("Reference inventory differs: " + "; ".join(report["errors"]))
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / "estimation"
    plans = parent / "grading-plan.json"
    if dest.exists() or plans.exists():
        raise ValueError("Choose a fresh output directory.")
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        scene = []
        grades = {}
        for i, (module, prefix, title, q, answer, wrong, why) in enumerate(SESSIONS, 1):
            values = {}
            for node in ast.parse((source / "core" / f"{module}.py").read_text(encoding="utf-8")).body:
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            values[target.id] = node.value.value
            draft = dict(
                title=title,
                goal=why,
                question=q,
                answer=answer,
                alternative=wrong,
                feedback=why,
                cues=[dict(text=q, pause=2), dict(text=why, pause=3)],
            )
            folder = create(draft, Path(tmp))
            if i == 1:
                root = folder
                course = json.loads((root / "content/course.json").read_text())
                course.update(course_id="estimation-lab", title="Sensor fusion and estimation")
                lesson = json.loads((root / "content/part01/lesson.json").read_text())
                lesson.update(
                    title=course["title"], short_title="Estimation", chapters=[], activities={}, learning_outcomes=[]
                )
                lesson["knowledge_check"]["questions"] = []
                course["parts"]["part01"] = course["title"]
            base = folder / "content/part01"
            part = root / "content/part01"
            template = json.loads((base / "lesson.json").read_text())
            ch = template["chapters"][0]
            cid = f"S{i:02}"
            aid = f"A{i:02}"
            ch.update(id=cid, activity_id=aid, scene_class=f"Session{i}", exercises=[])
            for j, probe in enumerate(PROBES[i - 1], 1):
                ex, plan = exercise(values, f"{prefix}STEP{j}_", probe)
                ch["exercises"].append(ex)
                grades[f"part01/{cid}/code/{ex['id']}"] = plan
            lesson["chapters"].append(ch)
            lesson["activities"][aid] = template["activities"]["A01"]
            lesson["learning_outcomes"].append(why)
            lesson["knowledge_check"]["questions"].append(ch["reflection"])
            for sub in ("storyboards", "narration"):
                (part / sub / f"{cid}.json").write_text(
                    (base / sub / "S01.json").read_text().replace('"S01"', f'"{cid}"')
                )
            scene.append(f'class Session{i}(GuidedLesson):\n    chapter_id = "{cid}"\n')
        (root / "content/course.json").write_text(json.dumps(course))
        (part / "lesson.json").write_text(json.dumps(lesson))
        (root / "animations/part01.py").write_text(SCENE + "\n" + "\n".join(scene))
        shutil.copy(Path(__file__).with_name("player.py"), root / "streamlit_app.py")
        (root / "requirements.txt").write_text(
            "manim-course-kit[classroom] @ git+https://github.com/Mohamed-Elsherbiny/manim-course-kit.git@v2.0.1\n"
        )
        errors = list(validate_course(root))
        for chapter in load_part("part01", root).chapters:
            for result in check(root, chapter):
                errors.extend(result.problems())
        if errors:
            raise ValueError(errors)
        _publish(root, dest, plans, json.dumps(dict(course=course["course_id"], items=grades), allow_nan=False))
        print(f"Validated {len(grades)} starter/solution pairs in {dest}. Keep the grading plan private.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Use only reviewed instructor material. Executes starter and solution literals."
    )
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.source.resolve(), args.output.resolve())

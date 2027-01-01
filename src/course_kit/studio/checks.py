"""Arithmetic checks for generated lessons. They find some wrong answers and never prove one right."""

import ast
import math
import operator
import re

NUMBER = r"\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?"
RUN = r"(?:sqrt|[\d.+\-*/^() ])"
OPERATIONS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def _value(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_value(node.operand)
    if isinstance(node, ast.BinOp):
        left, right = _value(node.left), _value(node.right)
        if type(node.op) in OPERATIONS:
            return OPERATIONS[type(node.op)](left, right)
        if isinstance(node.op, ast.Pow) and abs(left) <= 1e6 and abs(right) <= 8:
            return float(left**right)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "sqrt"
        and len(node.args) == 1
    ):
        return math.sqrt(_value(node.args[0]))
    raise ValueError


def _evaluate(text):
    """The value of plain arithmetic, or None for anything else."""
    text = re.sub(r"(?<=[\d)])\s*(?=\(|sqrt)", "*", text.strip().rstrip(". ")).replace("^", "**")
    if not text or len(text) > 200:
        return None
    try:
        value = _value(ast.parse(text, mode="eval").body)
        return value if math.isfinite(value) else None
    except (ValueError, SyntaxError, ArithmeticError, TypeError, RecursionError):
        return None


def _close(value, shown):
    """Whether ``shown`` (as written) is ``value`` after ordinary rounding."""
    number = float(shown.replace(",", ""))
    decimals = len(shown.partition(".")[2])
    return abs(value - number) <= max(0.51 * 10**-decimals if decimals else 0.01, math.ulp(value) * 4)


def wrong_sums(text):
    """Written calculations such as ``12 + 0.5 * 4 = 13`` whose two sides differ."""
    text = text.translate(str.maketrans({"×": "*", "·": "*", "÷": "/", "−": "-", "–": "-", "√": "sqrt"}))
    sides, found = text.split("="), []
    for left, right in zip(sides, sides[1:], strict=False):
        run = re.search(RUN + r"+$", left)
        shown = re.match(rf"\s*(-?(?:{NUMBER}))(?![\d,]*[A-Za-z^(])(?!\s*[*/+^(-]\s*[\w(])", right)
        if not run or not shown:
            continue
        before, expression = left[: run.start()], run[0].strip()
        # "x + 4 = 10" and "P1 + 2 = 5" are not claims about the numbers alone.
        if re.search(r"[\w,%)]$", before) and not run[0].startswith(" ") or re.match(r"[+*/^)-]", expression):
            continue
        value = _evaluate(expression)
        if value is not None and re.search(r"[+\-*/^]|sqrt", expression) and not _close(value, shown[1]):
            found.append(f"{expression} = {shown[1]} should be {value:.4g}")
    return found


def doubts(lesson):
    """Reasons to check a written lesson, in words a teacher can act on."""
    texts = [*lesson["scenes"], lesson["question"], lesson["answer"], lesson["feedback"]]
    found = [f"Calculation: {claim}." for text in texts for claim in wrong_sums(text)]
    answer, explained = (re.findall(NUMBER, lesson[key]) for key in ("answer", "feedback"))
    if answer and explained:
        values = [float(n.replace(",", "")) for n in explained]
        if not any(_close(value, shown) for shown in answer for value in values):
            found.append(f"The explanation never arrives at the answer “{lesson['answer']}”.")
    return list(dict.fromkeys(found))

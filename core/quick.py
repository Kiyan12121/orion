"""Quick answers (8.34): sums, percentages, unit conversions, coin, dice and the prize wheel. Worked out on this PC, instantly."""
import ast
import operator
import random
import re

from .tools import CTX, tool

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Pow: operator.pow,
        ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}
# everything in a family is a multiple of the first unit
_UNITS = {
    "length": {"m": 1, "metre": 1, "meter": 1, "km": 1000, "kilometre": 1000, "kilometer": 1000, "cm": .01, "centimetre": .01, "mm": .001, "mile": 1609.344,
               "mi": 1609.344, "yard": .9144, "yd": .9144, "foot": .3048, "feet": .3048, "ft": .3048, "inch": .0254, "inche": .0254, "in": .0254},
    "weight": {"g": 1, "gram": 1, "kg": 1000, "kilo": 1000, "kilogram": 1000, "mg": .001, "tonne": 1e6, "lb": 453.59237, "pound": 453.59237,
               "oz": 28.349523125, "ounce": 28.349523125, "stone": 6350.29318, "st": 6350.29318},
    "volume": {"l": 1, "litre": 1, "liter": 1, "ml": .001, "pint": .56826125, "gallon": 4.54609, "cup": .25, "tbsp": .015, "tsp": .005},
    "speed": {"mph": 1, "km/h": .621371192, "kmh": .621371192, "kph": .621371192, "m/s": 2.236936292, "knot": 1.150779448},
    "time": {"second": 1, "sec": 1, "s": 1, "minute": 60, "min": 60, "hour": 3600, "hr": 3600, "h": 3600, "day": 86400, "week": 604800, "year": 31557600},
    "data": {"mb": 1, "gb": 1000, "tb": 1e6, "kb": .001}}
_TEMP = {"c": "c", "celsius": "c", "f": "f", "fahrenheit": "f", "k": "k", "kelvin": "k"}


def _ev(n):
    if isinstance(n, ast.Expression):
        return _ev(n.body)
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        return n.value
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_ev(n.operand))
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        a, b = _ev(n.left), _ev(n.right)
        if isinstance(n.op, ast.Pow) and (abs(b) > 64 or abs(a) > 1e6):
            raise ValueError("too big")
        return _OPS[type(n.op)](a, b)
    raise ValueError("not a sum")


def _fmt(v):
    if isinstance(v, complex) or v != v or abs(v) == float("inf"):
        raise ValueError("no answer")
    v = round(v, 6) if abs(v) >= .001 else float(f"{v:.4g}")
    return f"{int(v):,}" if v == int(v) else f"{v:,.6f}".rstrip("0") if abs(v) >= .001 else f"{v:.10f}".rstrip("0")


def _unit(u):
    u = u.lower().strip().lstrip("°")
    for x in (u, u.rstrip("s")):
        for fam, t in _UNITS.items():
            if x in t:
                return fam, t[x]
    return None, None


def calc(text):
    """The answer as text, or None if it isn't a sum or a conversion."""
    t = str(text or "").strip().lower().rstrip("?=. ")
    t = re.sub(r"^(?:what'?s|what is|whats|calculate|calc|work out|convert|how much is)\s+", "", t)
    try:
        m = re.match(r"^(-?[\d.,]+)\s*°?\s*([a-z/°]+)\s+(?:in|to|into|as)\s+°?([a-z/°]+)$", t)
        if m:
            v = float(m[1].replace(",", ""))
            a, b = _TEMP.get(m[2]), _TEMP.get(m[3])
            if a and b:
                c = v if a == "c" else (v - 32) / 1.8 if a == "f" else v - 273.15
                return f"{_fmt(round(c if b == 'c' else c * 1.8 + 32 if b == 'f' else c + 273.15, 1))}°{b.upper()}" if b != "k" else f"{_fmt(round(c + 273.15, 2))} K"
            (fa, x), (fb, y) = _unit(m[2]), _unit(m[3])
            return f"{_fmt(round(v * x / y, 4))} {m[3]}" if fa and fa == fb else None
        if not re.search(r"\d", t) or not re.search(r"[-+*/x×÷^%]|\bof\b", t[1:]):
            return None
        pounds = "£" in t
        t = re.sub(r"[£,]", "", t).replace("×", "*").replace("÷", "/").replace("^", "**")
        t = re.sub(r"(?<=[\d)\s])x(?=[\s\d(])", "*", t)
        t = re.sub(r"([\d.]+)\s*%\s*of\s*", r"(\1/100)*", t)
        t = re.sub(r"^(.+?)\s*([+-])\s*([\d.]+)\s*%$", r"(\1)*(1\2\3/100)", t)          # 80 + 20% means 20% of the 80
        t = re.sub(r"([\d.]+)\s*%(?!\s*[\d(])", r"(\1/100)", t)
        if len(t) > 120 or not re.fullmatch(r"[\d\s.()+\-*/%]+", t):
            return None
        v = _ev(ast.parse(t.strip(), mode="eval"))
        return f"£{v:,.2f}" if pounds else _fmt(v)
    except Exception:
        return None


@tool("Work out a sum, percentage or unit conversion exactly: '15% of 80', '12*7.5', '5 km in miles', '70 kg to stone'. For money exchange rates use currency_convert.",
      {"sum": ("string", "The sum or conversion", True)})
def quick_calc(sum):
    return calc(sum) or "ERROR: I couldn't read that as a sum."


@tool("Flip a coin.")
def coin_flip():
    return random.SystemRandom().choice(["Heads.", "Tails."])


@tool("Roll dice: '2d6', 'd20', or just a six-sided one.", {"dice": ("string", "e.g. d6, 2d6, d20", False)})
def dice_roll(dice="d6"):
    m = re.match(r"^\s*(\d*)\s*d?\s*(\d*)\s*$", str(dice or "d6").lower())
    n, s = (int(m[1] or 1), int(m[2] or 6)) if m and "d" in str(dice).lower() else (1, 6)
    n, s = max(1, min(n, 20)), max(2, min(s, 1000))
    r = [random.SystemRandom().randint(1, s) for _ in range(n)]
    return f"{r[0]}." if n == 1 else f"{' + '.join(map(str, r))} = {sum(r)}."


@tool("Spin a PRIZE WHEEL on screen and pick a winner at random: names for a giveaway, games to play, what to eat, viewer dares on stream.",
      {"options": ("string", "2 to 24 options separated by commas", True)})
def wheel_spin(options):
    from .pocket import split_items
    o = [x[:28] for x in (split_items(options) if not isinstance(options, list) else [str(i) for i in options])][:24]
    if len(o) < 2:
        return "ERROR: I need at least two options, separated by commas."
    i = random.SystemRandom().randrange(len(o))
    CTX.get("emit", lambda *a, **k: None)("wheel", options=o, win=i)
    return f"The wheel says {o[i]}."

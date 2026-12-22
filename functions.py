"""함수 무기와 기울기·넓이 계산. Pygame을 쓰지 않는다."""
import math

import config as C


# ── 숫자 다루기 ───────────────────────────
def clamp(value, low, high):
    return max(low, min(high, value))


def snap(value):
    """값을 COEF_STEP 단위로 맞춘다. (+ 0.0은 -0.0을 0.0으로 바꾼다)"""
    return round(round(value / C.COEF_STEP) * C.COEF_STEP, 2) + 0.0


def short(value):
    """유효숫자 3자리. a는 아주 작을 수도 있어서 소수 자리로 자르면 안 된다."""
    return float(f"{value:.3g}") + 0.0


def fmt(value):
    return f"{value:g}"


# ── 미분과 적분의 근사 ───────────────────────
def slope(f, x, h=C.DIFF_H):
    """중앙차분: x 양옆 두 점을 잇는 직선의 기울기로 f'(x)를 근사한다.

    f'(x) ≈ {f(x+h) - f(x-h)} / 2h
    """
    return (f(x + h) - f(x - h)) / (2 * h)


def clipped(f, x):
    """화면 밖으로 나간 그래프는 화면 위아래 끝에서 잘라서 본다."""
    return clamp(f(x), C.Y_MIN, C.Y_MAX)


def area(f, start=C.X_MIN, end=C.X_MAX, steps=C.INTEGRAL_STEPS):
    """사다리꼴 공식으로 그래프와 x축 사이의 넓이 ∫|f(x)|dx를 근사한다.

    구간을 잘게 나누면 각 조각은 사다리꼴에 가깝다.
    사다리꼴 넓이 = (윗변 + 아랫변) × 높이 ÷ 2 를 모두 더한다.
    """
    width = (end - start) / steps
    heights = [abs(clipped(f, start + i * width)) for i in range(steps + 1)]
    return sum((heights[i] + heights[i + 1]) * width / 2 for i in range(steps))


# ── 식을 (글자, 계수 이름) 조각으로 만들기 ───────────
# 계수 이름이 붙은 조각은 화면에서 색으로 강조할 수 있다.
def lead_part(value, name):
    """맨 앞 계수. 1은 생략하고 -1은 '-'만 쓴다."""
    return ({1.0: "", -1.0: "-"}.get(value, fmt(value)), name)


def plus_part(value, name):
    """'+ 3', '- 2'처럼 뒤에 붙는 상수항. 0이면 쓰지 않는다."""
    if value == 0:
        return []
    return [(" + " if value > 0 else " - ", None), (fmt(abs(value)), name)]


# ── 함수 무기 ─────────────────────────────
class Weapon:
    """모든 함수 무기의 공통 부분.

    그래프는 언제나 y축 위의 점 (0, q)에서 출발하고 좌우로는 움직이지 않는다.
    aim(x, y): 마우스로 모양 바꾸기,  shift(dy): 휠로 위아래 이동
    """
    key = name = general = ""
    start = {}

    def __init__(self, **coefs):
        self.coefs = {**self.start, **coefs}

    def copy(self):
        return type(self)(**self.coefs)

    def text(self):
        return "".join(text for text, _ in self.parts())

    def extremes(self):
        """q에서 잰 극댓값·극솟값의 높이. 위아래로 옮겨도 화면에 남겨 둘 것들"""
        return [0]

    def shift(self, dy):
        """그래프 전체를 위아래로 평행이동한다. 극점이 화면을 벗어나지 않게 멈춘다."""
        heights = [0, *self.extremes()]
        q = clamp(snap(self.coefs["q"] + dy), C.Y_MIN - min(heights), C.Y_MAX - max(heights))
        self.set_q(clamp(q, C.Y_MIN, C.Y_MAX))

    def set_q(self, q):
        self.coefs["q"] = round(q, 2) + 0.0

    def aim(self, x, y):
        x = clamp(snap(x), C.X_MIN, C.X_MAX)
        y = clamp(snap(y), C.Y_MIN, C.Y_MAX)
        self.reshape(x, y)


class Quadratic(Weapon):
    """ax² + q. 꼭짓점은 언제나 (0, q)"""
    key, name, general = "quadratic", "이차함수", "ax² + q"
    start = {"a": 0.05, "q": 0.0}
    guide = ["꼭짓점은 언제나 y축 위의 (0, q)예요.",
             "누른 점을 지나도록 a가 바뀌어요. |a|가 클수록 폭이 좁아져요.",
             "a가 음수면 위아래가 뒤집혀요."]
    aimed_x = 4.0       # 마지막으로 누른 x (표시용)

    def value(self, x):
        return self.coefs["a"] * x * x + self.coefs["q"]

    def reshape(self, x, y):
        """그래프가 (x, y)를 지나도록 a를 거꾸로 구한다: a = (y - q) / x²"""
        self.aimed_x = x = max(x, C.COEF_STEP)
        self.coefs["a"] = clamp(short((y - self.coefs["q"]) / x ** 2), -C.MAX_A, C.MAX_A)

    def marker(self):
        return self.aimed_x, self.value(self.aimed_x)

    def parts(self):
        return [lead_part(self.coefs["a"], "a"), ("x²", None), *plus_part(self.coefs["q"], "q")]


class Cubic(Weapon):
    """ax(x-k)² + q

    미분하면 a(x-k)(3x-k) 이므로 극점은 x = k/3, k 이고,
    두 극점의 한가운데인 x = 2k/3 가 변곡점이다.
    """
    key, name, general = "cubic", "삼차함수", "ax(x-k)² + q"
    start = {"a": 0.05, "k": 6.0, "q": 0.0}
    guide = ["극댓값과 극솟값이 하나씩 있는 그래프예요.",
             "누른 곳으로 변곡점이 따라가요. 휘는 방향이 바뀌는 점이에요.",
             "변곡점은 극대와 극소의 한가운데! 극점에서는 미분하면 0이에요."]

    def value(self, x):
        c = self.coefs
        return c["a"] * x * (x - c["k"]) ** 2 + c["q"]

    def extremes(self):
        """x = k/3 에서의 높이는 4ak³/27, x = k 에서의 높이는 0"""
        return [4 * self.coefs["a"] * self.coefs["k"] ** 3 / 27]

    def reshape(self, x, y):
        """변곡점 (2k/3, q + 2ak³/27)이 마우스로 가도록 k와 a를 구한다."""
        q = self.coefs["q"]
        # 극점은 변곡점보다 두 배 높이 솟으므로, 화면에 보이는 높이까지만 올린다.
        y = clamp(y, (q + C.Y_MIN) / 2, (q + C.Y_MAX) / 2)
        k = clamp(snap(1.5 * x), C.CUBIC_MIN_K, C.X_MAX)
        self.coefs["k"] = k
        self.coefs["a"] = short(27 * (y - q) / (2 * k ** 3))

    def marker(self):
        x = 2 * self.coefs["k"] / 3
        return x, self.value(x)

    def parts(self):
        c = self.coefs
        return [lead_part(c["a"], "a"), ("x(x - ", None), (fmt(c["k"]), "k"), (")²", None),
                *plus_part(c["q"], "q")]


class Quartic(Weapon):
    """a((x-h)² - s)² + c  (a > 0, W자 모양)

    (x-h)² = s 인 두 곳이 극솟값 c, 그 한가운데 x = h 가 극댓값 as² + c 이다.
    c는 그래프가 (0, q)에서 출발하도록 정해진다.
    """
    key, name, general = "quartic", "사차함수", "a((x-h)² - s)² + c"
    start = {"a": 0.0156, "h": 4.0, "s": 8.0, "q": 0.0}
    guide = ["극솟값 둘 사이에 극댓값이 하나 있는 W자 그래프예요.",
             "누른 곳으로 가운데 극댓값이 따라가요.",
             "극점이 셋! 미분하면 삼차식이라 0이 되는 곳이 세 군데예요."]

    def __init__(self, **coefs):
        super().__init__(**coefs)
        self.set_q(self.coefs["q"])

    def set_q(self, q):
        """x = 0 을 넣으면 q = a(h² - s)² + c  →  c = q - a(h² - s)²"""
        super().set_q(max(q, C.Y_MIN + 0.3))      # 아래에 극솟값이 들어갈 자리를 남긴다
        c = self.coefs
        c["c"] = round(c["q"] - c["a"] * (c["h"] ** 2 - c["s"]) ** 2, 2) + 0.0

    def value(self, x):
        c = self.coefs
        return c["a"] * ((x - c["h"]) ** 2 - c["s"]) ** 2 + c["c"]

    def extremes(self):
        c = self.coefs
        return [c["c"] - c["q"], self.value(c["h"]) - c["q"]]

    def reshape(self, x, y):
        """극댓값이 (x, y)로 가도록 h, s, a를 구한다.

        극솟값을 low로 정하면 출발점과 극댓값의 높이에서
          a·s² = y - low,   a(h² - s)² = q - low
        두 식을 나누면 (h² - s)/s = √((q - low)/(y - low)) = ratio 이고
          s = h² / (1 + ratio)
        """
        q = self.coefs["q"]
        y = clamp(y, C.Y_MIN + 0.3, C.Y_MAX - 0.05)     # 아래에 극솟값이 들어갈 자리를 남긴다
        low = max(C.Y_MIN + 0.05, min(q, y) - C.QUARTIC_DEPTH)      # 0.05는 반올림 여유
        ratio = math.sqrt((q - low) / (y - low))
        # 오른쪽 극솟값 x = h + √s 가 화면 안에 있도록 h를 제한한다.
        h = clamp(x, C.QUARTIC_MIN_H, C.X_MAX / (1 + 1 / math.sqrt(1 + ratio)))
        h = math.floor(h / C.COEF_STEP + 1e-6) * C.COEF_STEP
        c = self.coefs
        c["h"] = round(h, 2)
        c["s"] = short(c["h"] ** 2 / (1 + ratio))
        c["a"] = short((y - low) / c["s"] ** 2)
        self.set_q(q)

    def marker(self):
        return self.coefs["h"], self.value(self.coefs["h"])

    def parts(self):
        c = self.coefs
        return [lead_part(c["a"], "a"), ("((x - ", None), (fmt(c["h"]), "h"), (")² - ", None),
                (fmt(c["s"]), "s"), (")²", None), *plus_part(c["c"], "c")]


class Sine(Weapon):
    """a sin(bx) + q. b 대신 주기 T를 다룬다. b = 2π/T"""
    key, name, general = "sine", "삼각함수", "a sin(bx) + q"
    start = {"a": 1.0, "T": 4.0, "q": 0.0}
    guide = ["물결이 끝없이 되풀이되는 그래프예요.",
             "누른 곳으로 첫 봉우리가 따라가요. 높이는 진폭, 가로는 주기예요.",
             "한 번 되풀이되는 길이가 주기! b = 2π ÷ 주기예요."]

    def value(self, x):
        c = self.coefs
        return c["a"] * math.sin(2 * math.pi / c["T"] * x) + c["q"]

    def reshape(self, x, y):
        """사인은 주기의 1/4만큼 가면 봉우리에 닿는다: T = 4x, a = y - q"""
        self.coefs["T"] = clamp(round(4 * x, 2), C.MIN_PERIOD, C.MAX_PERIOD)
        self.coefs["a"] = round(y - self.coefs["q"], 2) + 0.0

    def marker(self):
        x = self.coefs["T"] / 4
        return x, self.value(x)

    def parts(self):
        c = self.coefs
        return [lead_part(c["a"], "a"), ("sin(" if c["a"] == 1 else " sin(", None), ("b", "T"),
                ("x)", None), *plus_part(c["q"], "q")]

    def note(self):
        return f"주기 {fmt(self.coefs['T'])},  b = 2π/{fmt(self.coefs['T'])}"


WEAPONS = {w.key: w for w in (Quadratic, Cubic, Quartic, Sine)}


def make_weapon(key, **coefs):
    return WEAPONS[key](**coefs)

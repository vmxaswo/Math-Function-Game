"""함수 무기와 기울기·넓이 계산. Pygame을 쓰지 않는다."""
import math

import config as C


# ── 숫자 다루기 ───────────────────────────
def clamp(value, low, high):
    return max(low, min(high, value))


def snap(value):
    """계수를 COEF_STEP 단위로 맞춘다. (+ 0.0은 -0.0을 0.0으로 바꾼다)"""
    return round(round(value / C.COEF_STEP) * C.COEF_STEP, 2) + 0.0


def fmt(value):
    return f"{snap(value):g}"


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
    text = {1.0: "", -1.0: "-"}.get(snap(value), fmt(value))
    return (text, name)


def plus_part(value, name, suffix=""):
    """'+ 3', '- 2'처럼 뒤에 붙는 항. 0이면 아예 쓰지 않는다."""
    value = snap(value)
    if value == 0:
        return []
    size = "" if suffix and abs(value) == 1 else fmt(abs(value))
    return [(" + " if value > 0 else " - ", None), (size, name), (suffix, None)]


def shift_parts(p, name, left="(", right=")"):
    """x에서 p만큼 평행이동한 모양 (x - p)."""
    if snap(p) == 0:
        return [("x" if left == "(" else f"{left}x{right}", None)]
    return [(f"{left}x - ", None), (fmt(p), name), (right, None)]


# ── 함수 무기 ─────────────────────────────
class Weapon:
    """모든 함수 무기의 공통 부분. 손잡이를 끌면 계수가 바뀐다."""
    key = name = general = ""
    limits = {}

    def __init__(self, **coefs):
        self.coefs = dict(self.start)
        self.side = 1               # 모양 손잡이가 중심의 오른쪽(1)/왼쪽(-1)
        self.set(**coefs)

    def set(self, **coefs):
        """계수를 단위에 맞추고 한도 안에 넣는다."""
        for name, value in coefs.items():
            low, high = self.limits[name]
            self.coefs[name] = clamp(snap(value), low, high)

    def copy(self):
        return type(self)(**self.coefs)

    def text(self):
        return "".join(text for text, _ in self.parts())

    def handles(self):
        """손잡이 이름 → 좌표"""
        return {"center": self.center(), "shape": self.shape_point()}

    def drag(self, handle, x, y):
        if handle == "center":
            self.move_center(x, y)
        else:
            self.reshape(x, y)


class VertexWeapon(Weapon):
    """꼭짓점 (p, q)와 폭 a로 정해지는 함수: 이차, 절댓값"""
    start = {"a": 0.5, "p": 0.0, "q": 0.0}     # 원점에서 시작한다
    limits = {"a": (-C.MAX_A, C.MAX_A), "p": (C.X_MIN, C.X_MAX), "q": (C.Y_MIN, C.Y_MAX)}

    def __init__(self, **coefs):
        self.reach = 1.5            # 폭 손잡이가 꼭짓점에서 떨어진 가로 거리
        super().__init__(**coefs)

    def base(self, u):
        """a=1, 꼭짓점이 원점일 때의 모양"""
        raise NotImplementedError

    def value(self, x):
        c = self.coefs
        return c["a"] * self.base(x - c["p"]) + c["q"]

    def center(self):
        return self.coefs["p"], self.coefs["q"]

    def move_center(self, x, y):
        self.set(p=x, q=y)

    def shape_point(self):
        """폭 손잡이는 그래프 위의 점. 화면 밖이면 꼭짓점 쪽으로 당겨 온다."""
        p = self.coefs["p"]
        side = self.side if C.X_MIN <= p + self.side * self.reach <= C.X_MAX else -self.side
        reach = self.reach
        while reach > 0.5 and not C.Y_MIN <= self.value(p + side * reach) <= C.Y_MAX:
            reach -= 0.05
        x = p + side * reach
        return x, clipped(self.value, x)

    def reshape(self, x, y):
        """그래프가 마우스 위치 (x, y)를 지나도록 a를 거꾸로 구한다.

        y = a·g(x-p) + q  →  a = (y - q) / g(x-p)
        """
        p, q = self.center()
        self.side = 1 if x >= p else -1
        self.reach = clamp(abs(x - p), 0.5, 4)
        self.set(a=(y - q) / self.base(self.reach))


class Quadratic(VertexWeapon):
    key, name, general = "quadratic", "이차함수", "a(x-p)² + q"
    guide = ["꼭짓점 (p, q)를 끌면 포물선이 통째로 움직여요.",
             "옆 손잡이를 끌면 a가 바뀌어요. |a|가 클수록 폭이 좁아져요.",
             "a가 음수면 위아래가 뒤집혀요."]

    def base(self, u):
        return u * u

    def parts(self):
        c = self.coefs
        return [lead_part(c["a"], "a"), *shift_parts(c["p"], "p"), ("²", None),
                *plus_part(c["q"], "q")]


class Absolute(VertexWeapon):
    key, name, general = "absolute", "절댓값함수", "a|x-p| + q"
    guide = ["꼭짓점 (p, q)에서 꺾이는 V자 그래프예요.",
             "a는 오른쪽 직선의 기울기! 왼쪽 직선의 기울기는 -a예요.",
             "V자로 늘어선 적에게 딱 맞아요."]

    def base(self, u):
        return abs(u)

    def parts(self):
        c = self.coefs
        return [lead_part(c["a"], "a"), *shift_parts(c["p"], "p", "|", "|"),
                *plus_part(c["q"], "q")]


class Sine(Weapon):
    """a sin(b(x-c)) + d. b 대신 주기 T를 다룬다. b = 2π/T"""
    key, name, general = "sine", "삼각함수", "a sin(b(x-c)) + d"
    start = {"a": 1.0, "T": 4.0, "c": 0.0, "d": 0.0}
    limits = {"a": (-C.MAX_AMPLITUDE, C.MAX_AMPLITUDE), "T": (C.MIN_PERIOD, C.MAX_PERIOD),
              "c": (C.X_MIN, C.X_MAX), "d": (C.Y_MIN, C.Y_MAX)}
    guide = ["물결이 끝없이 되풀이되는 그래프예요.",
             "봉우리를 위아래로 끌면 진폭 a, 좌우로 끌면 주기가 바뀌어요.",
             "한 번 되풀이되는 길이가 주기! b = 2π ÷ 주기예요."]

    def value(self, x):
        c = self.coefs
        b = 2 * math.pi / c["T"]
        return c["a"] * math.sin(b * (x - c["c"])) + c["d"]

    def center(self):
        return self.coefs["c"], self.coefs["d"]

    def move_center(self, x, y):
        self.set(c=x, d=y)

    def shape_point(self):
        """사인은 중심에서 주기의 1/4만큼 가면 봉우리에 닿는다."""
        c, quarter = self.coefs["c"], self.coefs["T"] / 4
        side = self.side if C.X_MIN <= c + self.side * quarter <= C.X_MAX else -self.side
        x = c + side * quarter
        return x, clipped(self.value, x)

    def reshape(self, x, y):
        """봉우리까지의 가로 거리 = 주기/4, 세로 거리 = 진폭"""
        c, d = self.center()
        self.side = 1 if x >= c else -1
        self.set(T=4 * abs(x - c), a=self.side * (y - d))

    def parts(self):
        c = self.coefs
        return [lead_part(c["a"], "a"), ("sin(" if c["a"] == 1 else " sin(", None), ("b", "T"),
                *shift_parts(c["c"], "c"), (")", None), *plus_part(c["d"], "d")]

    def note(self):
        return f"주기 {fmt(self.coefs['T'])},  b = 2π/{fmt(self.coefs['T'])}"


class Cubic(Weapon):
    """a(x-p)³ + m(x-p) + q"""
    key, name, general = "cubic", "삼차함수", "a(x-p)³ + m(x-p) + q"
    start = {"a": 0.4, "m": -1.9, "p": 0.0, "q": 0.0}
    limits = {"a": (-C.CUBIC_MAX_A, C.CUBIC_MAX_A), "m": (-C.CUBIC_MAX_M, C.CUBIC_MAX_M),
              "p": (C.X_MIN, C.X_MAX), "q": (C.Y_MIN, C.Y_MAX)}
    guide = ["중심 (p, q)를 기준으로 점대칭인 S자 그래프예요.",
             "봉우리를 끌면 a와 m이 함께 바뀌어요.",
             "봉우리에서는 접선의 기울기가 0! 미분하면 0이 되는 곳이에요."]

    def value(self, x):
        c = self.coefs
        u = x - c["p"]
        return c["a"] * u ** 3 + c["m"] * u + c["q"]

    def center(self):
        return self.coefs["p"], self.coefs["q"]

    def move_center(self, x, y):
        self.set(p=x, q=y)

    @staticmethod
    def peak(a, m):
        """중심에서 봉우리까지의 (가로, 세로) 거리.

        봉우리에서는 미분값이 0이다: 3a·u² + m = 0  →  u = √(-m / 3a)
        """
        u = math.sqrt(-m / (3 * a))
        return u, a * u ** 3 + m * u

    def shape_point(self):
        p, q = self.center()
        u, height = self.peak(self.coefs["a"], self.coefs["m"])
        side = self.side if C.X_MIN <= p + self.side * u <= C.X_MAX else -self.side
        # 점대칭이라 왼쪽 봉우리는 높이의 부호가 반대다.
        return p + side * u, clamp(q + side * height, C.Y_MIN, C.Y_MAX)

    def reshape(self, x, y):
        """고를 수 있는 계수 가운데 봉우리가 마우스에 가장 가까운 a, m을 고른다."""
        p, q = self.center()
        self.side = 1 if x >= p else -1
        u, height = abs(x - p), self.side * (y - q)
        sign = -1 if height >= 0 else 1     # 오른쪽이 봉우리(위)면 a < 0
        best = min(self.shape_choices(sign),
                   key=lambda am: math.dist(self.peak(*am), (u, height)))
        self.set(a=best[0], m=best[1])

    @staticmethod
    def shape_choices(sign):
        """봉우리가 생기려면 a와 m의 부호가 반대여야 한다.

        봉우리가 화면 폭의 절반보다 멀면 양쪽 다 화면 밖일 수 있어서 뺀다.
        """
        farthest = (C.X_MAX - C.X_MIN) / 2
        for i in range(1, round(C.CUBIC_MAX_A / C.COEF_STEP) + 1):
            for j in range(1, round(C.CUBIC_MAX_M / C.COEF_STEP) + 1):
                a, m = i * C.COEF_STEP, j * C.COEF_STEP
                if m <= 3 * a * farthest ** 2:
                    yield sign * a, -sign * m

    def parts(self):
        c = self.coefs
        # m(x-p)에서 p=0이면 '+ 2x'가 된다.
        return [lead_part(c["a"], "a"), *shift_parts(c["p"], "p"), ("³", None),
                *plus_part(c["m"], "m", " ")[:2], *shift_parts(c["p"], "p"),
                *plus_part(c["q"], "q")]


WEAPONS = {w.key: w for w in (Quadratic, Absolute, Sine, Cubic)}


def make_weapon(key, **coefs):
    return WEAPONS[key](**coefs)

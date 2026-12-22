"""총알이 따라가는 함수들. Pygame을 쓰지 않는다.

총구가 원점 (0, 0)이고, 계수는 a 하나뿐이다.
t = x/5 로 두어, 가로 5칸을 1로 보는 크기로 그래프를 그린다.
"""
import math
from dataclasses import dataclass
from typing import Callable

import config as C


@dataclass(frozen=True)
class Function:
    key: str
    name: str
    left: str           # 식에서 a 앞뒤에 오는 글자
    right: str
    shape: Callable     # a = 1 일 때의 y
    guide: str
    first_wall: float = math.inf    # 첫 점근선의 x (없으면 무한대)
    wall_gap: float = math.inf      # 점근선 사이의 간격

    def next_wall(self, x):
        """x보다 오른쪽에 있는 가장 가까운 점근선"""
        if self.first_wall == math.inf or x < self.first_wall:
            return self.first_wall
        return self.first_wall + self.wall_gap * (1 + (x - self.first_wall) // self.wall_gap)

    def value(self, a, x):
        return a * self.shape(x / 5)

    def slope(self, a, x, h=1e-4):
        """중앙차분으로 근사한 기울기 f'(x) ≈ {f(x+h) - f(x-h)} / 2h"""
        low = max(0, x - h)         # 총구 뒤쪽(x < 0)은 쓰지 않는다
        return (self.value(a, x + h) - self.value(a, low)) / (x + h - low)

    def parts(self, a):
        """식을 (앞, 계수, 뒤)로 나눈다. 계수만 다른 색으로 그리기 위해서다."""
        return f"y = {self.left}", f"{a:g}".replace("-", "−"), self.right.replace("-", "−")


FUNCTIONS = {f.key: f for f in (
    Function("constant", "상수함수", "", "", lambda t: 1.0,
             "a만큼 높은 곳에서 똑바로 날아가요. 기울기는 언제나 0!"),
    Function("linear", "일차함수", "", "(x/5)", lambda t: t,
             "곧은 대각선이에요. a가 클수록 가팔라요."),
    Function("quadratic", "이차함수", "", "(x/5)²", lambda t: t ** 2,
             "멀리 갈수록 점점 더 가파르게 휘어요."),
    Function("cubic", "삼차함수", "", " t(t-1)(t-2),  t = x/5", lambda t: t * (t - 1) * (t - 2),
             "한 번 솟았다 가라앉고 다시 솟아요. x = 5, 10에서 높이가 0이에요."),
    Function("quartic", "사차함수", "", " t(t-1)(t-2)(t-3),  t = x/5",
             lambda t: t * (t - 1) * (t - 2) * (t - 3),
             "세 번 휘는 그래프예요. x = 5, 10, 15에서 높이가 0이에요."),
    Function("sine", "삼각함수", "", " sin(πx/5)", lambda t: math.sin(math.pi * t),
             "위아래로 끝없이 물결쳐요. a는 진폭이에요."),
    # tan(πx/10)은 x = 5, 15, 25에서 점근선을 가진다.
    Function("tangent", "탄젠트함수", "", " tan(πx/10)", lambda t: math.tan(math.pi * t / 2),
             "x = 5로 갈수록 끝없이 솟아요. 점근선을 넘으면 반대쪽 끝에서 다시 나와요.", 5.0, 10.0),
    # 2⁰ = 1 이라서 1을 빼야 총구 (0, 0)에서 출발한다.
    Function("exponential", "지수함수", "", "(2^(x/5) - 1)", lambda t: 2 ** t - 1,
             "처음엔 완만하다가 갑자기 치솟아요."),
    # log₂1 = 0 이라서 1을 더해야 총구 (0, 0)에서 출발한다.
    Function("logarithm", "로그함수", "", " log₂(x/5 + 1)", lambda t: math.log2(t + 1),
             "처음에 빨리 오르고 갈수록 완만해져요. 지수함수와 반대예요."),
)}
ORDER = list(FUNCTIONS)


def clamp(value, low, high):
    return max(low, min(high, value))


def snap(a):
    """계수를 0.1 단위로 맞추고 한도 안에 넣는다. (+ 0.0은 -0.0을 0.0으로 바꾼다)"""
    return clamp(round(round(a / C.COEF_STEP) * C.COEF_STEP, 1), -C.COEF_LIMIT, C.COEF_LIMIT) + 0.0


def advance(function, a, x, length):
    """곡선을 따라 length만큼 나아갔을 때의 x.

    기울기가 m이면 가로 dx만큼 갈 때 곡선의 길이는 √(1 + m²)·dx 이다.
    그래서 dx = length / √(1 + m²) 로 하면 어떤 곡선에서도 총알 빠르기가 같다.
    """
    m = function.slope(a, x)
    return x + length / math.sqrt(1 + m * m)

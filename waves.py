"""웨이브 데이터. 대형은 실제 함수의 그래프 위에 적을 늘어놓아 만든다."""
import config as C
from enemies import Boss, Enemy, FunctionEnemy
from functions import make_weapon

LAST_WAVE = 10


# ── 대형 만들기: (나오는 시각, 적 목록) ──────────────
def curve(time, kind, key, offsets, **coefs):
    """함수 그래프 위에 적을 놓는다. offsets는 중심에서의 가로 거리."""
    center = {"sine": "c"}.get(key, "p")
    f = make_weapon(key, **{center: 4.0}, **coefs)
    first = min(offsets)
    return time, [Enemy(kind, C.SPAWN_X + u - first, f.value(4 + u)) for u in offsets]


def row(time, kind, y, count, gap=0.5):
    """가로 한 줄"""
    return time, [Enemy(kind, C.SPAWN_X + i * gap, y) for i in range(count)]


def func(time, coef, degree, y):
    """함수 적 하나"""
    return time, [FunctionEnemy(coef, degree, C.SPAWN_X, y)]


def spread(half, count):
    """-half ~ half를 고르게 나눈 count개의 값"""
    return [-half + 2 * half * i / (count - 1) for i in range(count)]


def parabola(time, a, q, kind="circle", half=1.5, count=7):
    return curve(time, kind, "quadratic", spread(half, count), a=a, q=q)


def vee(time, a, q, kind="circle", half=1.5, count=7):
    return curve(time, kind, "absolute", spread(half, count), a=a, q=q)


def wave(time, a, period, d=0, kind="circle", half=2.5, count=11):
    return curve(time, kind, "sine", spread(half, count), a=a, T=period, d=d)


def ess(time, a, m, q=0, kind="circle", half=2.0, count=11):
    return curve(time, kind, "cubic", spread(half, count), a=a, m=m, q=q)


# ── 웨이브별 구성 ───────────────────────────
def wave_groups(number):
    return {
        1: lambda: [row(0, "circle", 1, 5), row(7, "circle", -1, 5), row(14, "circle", 2, 6),
                    row(20, "circle", 0, 6), row(26, "circle", -2, 7)],
        2: lambda: [parabola(0, 0.8, -1), func(6, 1, 1, 0), parabola(10, -0.8, 1.5),
                    parabola(17, 1.6, -2), func(22, 2, 1, 1),
                    parabola(26, -1.4, 2, half=1.8, count=9)],
        3: lambda: [vee(0, 1, -1), func(6, 1, 2, 0.5), vee(10, -1.5, 2), vee(17, 2, -1.5, count=9),
                    func(21, 1, 2, -1), vee(26, -1, 1, half=1.8, count=9),
                    vee(32, 1.5, -1.5, half=1.8, count=9)],
        4: lambda: [parabola(0, 0.6, 0.5, half=1.8, count=9), vee(5, -1, -0.5, half=1.8, count=9),
                    parabola(10, -1.2, 2.5, half=2, count=11), func(13, 2, 1, -1.5),
                    vee(16, 1.5, -2, half=2, count=11), row(20, "circle", 1, 9, 0.42),
                    row(20, "circle", 1.75, 9, 0.42), parabola(26, 1.2, -2.5, half=2, count=11),
                    vee(29, -2, 2.5, half=2, count=11)],
        6: lambda: [wave(0, 1, 3), func(6, 1, 2, 1.5), wave(10, 1.5, 3), wave(18, -1.3, 4, 0.5),
                    func(20, 3, 1, -2), wave(26, 2, 4), func(30, 1, 2, 0), wave(35, 1.5, 3, -0.5)],
        7: lambda: [row(0, "square", 0.5, 5), parabola(4, 0.8, -1.5, "triangle", 1.8, 9),
                    func(8, 1, 3, 1.5), vee(12, 1, -1, "triangle", 1.8, 9),
                    vee(15, 1, 0, "square", count=5), wave(21, 1.5, 3, 0, "triangle"),
                    func(24, 1, 3, -1), row(27, "square", -1.5, 6),
                    parabola(32, -1.2, 2, "triangle", 1.9, 11)],
        8: lambda: [ess(0, 0.4, -1.2), ess(9, -0.4, 1.2), func(13, 1, 2, 1),
                    ess(18, 0.4, -1.6, 0.5), ess(26, -0.4, 1.5, -0.5, "triangle"),
                    func(29, 1, 3, 0), ess(33, 0.4, -1.4, 0, "triangle"), ess(38, -0.4, 1.6)],
        9: lambda: [parabola(0, 1.4, -2, half=1.8, count=9), func(3, 1, 3, 1),
                    vee(6, -1.5, 2, half=1.8, count=9), wave(12, 1.5, 3, 0, "triangle"),
                    func(15, 1, 2, -1.5), ess(19, 0.4, -1.4), row(22, "square", 0, 6),
                    func(26, 1, 3, -0.5), wave(29, 2, 4), vee(35, 2, -2, "triangle", 2, 11),
                    parabola(39, -0.8, 1, "square", 1.8, 7), ess(44, -0.4, 1.6, 0, "triangle")],
    }.get(number, lambda: [])()


# ── 보스 ────────────────────────────────
def pattern(points, key, **coefs):
    """약점 배치와 정답 예시. 정답으로 풀리는지는 테스트가 확인한다."""
    return {"points": points, "answer": (key, coefs)}


MID_PATTERNS = [
    pattern([(4, 2), (5, 0), (6, 2)], "quadratic", a=2, p=5, q=0),
    pattern([(3, 0.5), (4, 1.5), (5, 0.5)], "quadratic", a=-1, p=4, q=1.5),
    pattern([(3.5, 2), (4.5, -2), (5, -2.5), (6.5, 2)], "quadratic", a=2, p=5, q=-2.5),
]
FINAL_PATTERNS_1 = [
    pattern([(4, 0.5), (4.5, -0.5), (5, -1.5), (6, 0.5)], "absolute", a=2, p=5, q=-1.5),
    pattern([(2.5, 0.5), (3.5, 1.5), (4, 2), (5.5, 0.5)], "absolute", a=-1, p=4, q=2),
    pattern([(3.5, -0.5), (4, -1.25), (4.5, -2), (6.5, 1)], "absolute", a=1.5, p=4.5, q=-2),
]
FINAL_PATTERNS_2 = [
    pattern([(3.75, 1.5), (5.25, -1.5), (6.75, 1.5)], "sine", a=1.5, T=3, c=3, d=0),
    pattern([(3, -0.5), (4, 0.5), (5, 1.5), (6, 0.5), (7, -0.5)], "sine", a=1, T=4, c=4, d=0.5),
    pattern([(2.5, 2), (3.5, -2), (4.5, 2), (5.5, -2)], "sine", a=2, T=2, c=2, d=0),
]


def make_boss(number):
    if number == 5:
        return Boss("중간 보스", [{"hp": 160, "patterns": MID_PATTERNS}])
    if number == LAST_WAVE:
        return Boss("마지막 보스", [{"hp": 160, "patterns": FINAL_PATTERNS_1},
                               {"hp": 200, "patterns": FINAL_PATTERNS_2}])
    return None


def boss_minions(number, count):
    """보스가 count번째로 부르는 부하들"""
    if number == 5:
        choices = [row(0, "circle", -2, 5), func(0, 1, 1, 1.5), parabola(0, 0.8, 0.5, count=5)]
    else:
        choices = [wave(0, 1.5, 3, 0, "triangle"), func(0, 1, 2, -2), vee(0, 1, -1),
                   ess(0, 0.4, -1.4), func(0, 1, 3, 2)]
    return choices[count % len(choices)][1]

"""웨이브 데이터. 대형은 실제 함수의 그래프 위에 적을 늘어놓아 만든다."""
import config as C
from enemies import Boss, Enemy, FunctionEnemy
from functions import make_weapon

LAST_WAVE = 10


# ── 대형 만들기: (나오는 시각, 적 목록) ──────────────
def curve(time, kind, key, offsets, **coefs):
    """함수 그래프 위에 적을 놓는다. offsets는 중심에서의 가로 거리."""
    center = {"sine": "c"}.get(key, "p")
    f = make_weapon(key, **{center: 8.0}, **coefs)
    first = min(offsets)
    return time, [Enemy(kind, C.SPAWN_X + u - first, f.value(8 + u)) for u in offsets]


def row(time, kind, y, count, gap=0.9):
    """가로 한 줄"""
    return time, [Enemy(kind, C.SPAWN_X + i * gap, y) for i in range(count)]


def func(time, coef, degree, y):
    """함수 적 하나"""
    return time, [FunctionEnemy(coef, degree, C.SPAWN_X, y)]


def spread(half, count):
    """-half ~ half를 고르게 나눈 count개의 값"""
    return [-half + 2 * half * i / (count - 1) for i in range(count)]


def parabola(time, a, q, kind="circle", half=2.4, count=7):
    return curve(time, kind, "quadratic", spread(half, count), a=a, q=q)


def vee(time, a, q, kind="circle", half=2.4, count=7):
    return curve(time, kind, "absolute", spread(half, count), a=a, q=q)


def wave(time, a, period, d=0, kind="circle", half=4.5, count=11):
    return curve(time, kind, "sine", spread(half, count), a=a, T=period, d=d)


def ess(time, a, m, q=0, kind="circle", half=4.0, count=11):
    return curve(time, kind, "cubic", spread(half, count), a=a, m=m, q=q)


# ── 웨이브별 구성 ───────────────────────────
def wave_groups(number):
    return {
        1: lambda: [row(0, "circle", 2, 5), row(7, "circle", -2, 5), row(14, "circle", 4, 6),
                    row(20, "circle", 0, 6), row(26, "circle", -4, 7)],
        2: lambda: [parabola(0, 0.5, -2), func(6, 1, 1, 0), parabola(10, -0.5, 3),
                    parabola(17, 1.0, -4), func(22, 2, 1, 2), parabola(26, -0.8, 4, count=9)],
        3: lambda: [vee(0, 1, -2), func(6, 1, 2, 1), vee(10, -1.5, 4), vee(17, 2, -3, count=9),
                    func(21, 1, 2, -2), vee(26, -1, 2, count=9), vee(32, 1.5, -3, count=9)],
        4: lambda: [parabola(0, 0.5, 1, count=9), vee(5, -1, -1, count=9),
                    parabola(10, -0.8, 5, count=11), func(13, 2, 1, -3),
                    vee(16, 1.5, -4, count=11), row(20, "circle", 2, 9, 0.7),
                    row(20, "circle", 3.5, 9, 0.7), parabola(26, 1, -5, count=11),
                    vee(29, -2, 5, count=11)],
        6: lambda: [wave(0, 2, 6), func(6, 1, 2, 3), wave(10, 3, 6), wave(18, -2.5, 8, 1),
                    func(20, 3, 1, -4), wave(26, 4, 8), func(30, 1, 2, 0), wave(35, 3, 6, -1)],
        7: lambda: [row(0, "square", 1, 5), parabola(4, 0.5, -3, "triangle", count=9),
                    func(8, 1, 3, 3), vee(12, 1, -2, "triangle", count=9),
                    vee(15, 1, 0, "square", count=5), wave(21, 3, 6, 0, "triangle"),
                    func(24, 1, 3, -2), row(27, "square", -3, 6),
                    parabola(32, -0.8, 4, "triangle", count=11)],
        8: lambda: [ess(0, 0.1, -1.2), ess(9, -0.1, 1.2), func(13, 1, 2, 2),
                    ess(18, 0.1, -1.6, 1), ess(26, -0.1, 1.5, -1, "triangle"),
                    func(29, 1, 3, 0), ess(33, 0.1, -1.4, 0, "triangle"), ess(38, -0.1, 1.6)],
        9: lambda: [parabola(0, 1, -4, count=9), func(3, 1, 3, 2), vee(6, -1.5, 4, count=9),
                    wave(12, 3, 6, 0, "triangle"), func(15, 1, 2, -3),
                    ess(19, 0.1, -1.4), row(22, "square", 0, 6), func(26, 1, 3, -1),
                    wave(29, 4, 8), vee(35, 2, -4, "triangle", count=11),
                    parabola(39, -0.5, 2, "square", count=7), ess(44, -0.1, 1.6, 0, "triangle")],
    }.get(number, lambda: [])()


# ── 보스 ────────────────────────────────
def pattern(points, key, **coefs):
    """약점 배치와 정답 예시. 정답으로 풀리는지는 테스트가 확인한다."""
    return {"points": points, "answer": (key, coefs)}


MID_PATTERNS = [
    pattern([(8, 4), (10, 0), (12, 4)], "quadratic", a=1, p=10, q=0),
    pattern([(6, 1), (8, 3), (10, 1)], "quadratic", a=-0.5, p=8, q=3),
    pattern([(9, 3), (10, -3), (11, -5), (13, 3)], "quadratic", a=2, p=11, q=-5),
]
FINAL_PATTERNS_1 = [
    pattern([(8, 1), (9, -1), (10, -3), (12, 1)], "absolute", a=2, p=10, q=-3),
    pattern([(5, 1), (7, 3), (8, 4), (11, 1)], "absolute", a=-1, p=8, q=4),
    pattern([(7, -1), (8, -2.5), (9, -4), (13, 2)], "absolute", a=1.5, p=9, q=-4),
]
FINAL_PATTERNS_2 = [
    pattern([(7.5, 3), (10.5, -3), (13.5, 3)], "sine", a=3, T=6, c=6, d=0),
    pattern([(6, -1), (8, 1), (10, 3), (12, 1), (14, -1)], "sine", a=2, T=8, c=8, d=1),
    pattern([(5, 4), (7, -4), (9, 4), (11, -4)], "sine", a=4, T=4, c=4, d=0),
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
        choices = [row(0, "circle", -4, 5), func(0, 1, 1, 3), parabola(0, 0.5, 1, count=5)]
    else:
        choices = [wave(0, 3, 6, 0, "triangle"), func(0, 1, 2, -4), vee(0, 1, -2, count=7),
                   ess(0, 0.1, -1.4), func(0, 1, 3, 4)]
    return choices[count % len(choices)][1]

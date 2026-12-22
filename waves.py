"""웨이브 데이터. 적은 종류와 수만 정해 두고, 높이와 나오는 때는 랜덤이다."""
import random

import config as C
from enemies import Boss, Enemy, FunctionEnemy

LAST_WAVE = 10
PACK_GAP = 0.48         # 무리 안에서 이웃한 적 사이의 거리

# time: 적이 나오는 시간(초),  singles: 한 마리씩 나오는 적의 수
# packs: 3~6마리씩 뭉쳐 나오는 무리의 수,  functions: 함수 적 (계수, 차수)
WAVES = {
    1: {"time": 24, "singles": {"circle": 8}, "packs": {"circle": 3}, "functions": []},
    2: {"time": 26, "singles": {"circle": 9}, "packs": {"circle": 4},
        "functions": [(1, 1), (2, 1)]},
    3: {"time": 30, "singles": {"circle": 10}, "packs": {"circle": 5},
        "functions": [(1, 2), (1, 1), (1, 2)]},
    4: {"time": 30, "singles": {"circle": 10}, "packs": {"circle": 9}, "functions": [(2, 1)]},
    5: {"time": 36, "singles": {"circle": 10, "triangle": 5},
        "packs": {"circle": 9, "triangle": 2}, "functions": [(1, 2), (2, 1), (1, 2)]},
    6: {"time": 34, "singles": {"circle": 10, "triangle": 4},
        "packs": {"circle": 7, "triangle": 2}, "functions": [(1, 2), (3, 1), (1, 2), (1, 2)]},
    7: {"time": 36, "singles": {"triangle": 8, "square": 6},
        "packs": {"triangle": 5, "square": 2}, "functions": [(1, 3), (1, 3)]},
    8: {"time": 38, "singles": {"circle": 8, "triangle": 6, "square": 4},
        "packs": {"circle": 5, "triangle": 4, "square": 1}, "functions": [(1, 3), (1, 2), (1, 3)]},
    9: {"time": 40, "singles": {"circle": 8, "triangle": 8, "square": 5},
        "packs": {"circle": 6, "triangle": 4, "square": 2},
        "functions": [(1, 3), (1, 2), (1, 3), (1, 2)]},
    10: {"time": 48, "singles": {"circle": 10, "triangle": 10, "square": 6},
         "packs": {"circle": 8, "triangle": 6, "square": 3},
         "functions": [(1, 3), (1, 2), (1, 3), (2, 1), (1, 3)]},
}


# ── 랜덤으로 적 만들기 ────────────────────────
def random_height(rng, room):
    """위아래 끝에서 room만큼 떨어진 랜덤 높이"""
    return rng.uniform(C.Y_MIN + room, C.Y_MAX - room)


def single(kind, rng):
    radius = C.ENEMIES[kind]["radius"]
    return [Enemy(kind, C.SPAWN_X, random_height(rng, radius + 0.1))]


def pack(kind, rng):
    """3~6마리가 뭉친 무리. 3×3 칸 가운데 몇 칸을 골라 겹치지 않게 놓는다."""
    cells = [(i, j) for i in range(3) for j in range(-1, 2)]
    y = random_height(rng, PACK_GAP + C.ENEMIES[kind]["radius"] + 0.1)
    return [Enemy(kind, C.SPAWN_X + i * PACK_GAP, y + j * PACK_GAP)
            for i, j in rng.sample(cells, rng.randint(3, 6))]


def function_enemy(coef, degree, rng):
    return [FunctionEnemy(coef, degree, C.SPAWN_X, random_height(rng, C.FUNC_RADIUS + 0.1))]


def wave_groups(number, rng=random):
    """한 웨이브의 (나오는 시각, 적 목록)들"""
    plan = WAVES[number]
    groups = [single(kind, rng) for kind, n in plan["singles"].items() for _ in range(n)]
    groups += [pack(kind, rng) for kind, n in plan["packs"].items() for _ in range(n)]
    groups += [function_enemy(coef, degree, rng) for coef, degree in plan["functions"]]
    return [(rng.uniform(0, plan["time"]), group) for group in groups]


# ── 보스 (config.BOSS_ENABLED = False 로 꺼 둔 상태) ─────────
# 아래 약점은 좌우로 움직이던 옛 함수 기준이라, 다시 켜려면 새로 만들어야 한다.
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
    if not C.BOSS_ENABLED:
        return None
    if number == 5:
        return Boss("중간 보스", [{"hp": 160, "patterns": MID_PATTERNS}])
    if number == LAST_WAVE:
        return Boss("마지막 보스", [{"hp": 160, "patterns": FINAL_PATTERNS_1},
                               {"hp": 200, "patterns": FINAL_PATTERNS_2}])
    return None


def boss_minions(rng=random):
    """보스가 부르는 부하 한 무리"""
    return pack(rng.choice(["circle", "triangle"]), rng)

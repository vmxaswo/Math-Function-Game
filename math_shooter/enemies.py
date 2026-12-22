"""숫자와 기호 적. 적힌 숫자(value)가 곧 체력이다. Pygame을 쓰지 않는다."""
import math

import config as C

SYMBOLS = {"wave": "∫", "root": "√", "sum": "Σ"}


class Enemy:
    def __init__(self, kind, value, x, y, direction):
        data = C.ENEMIES[kind]
        self.kind, self.value, self.last_value = kind, value, value
        self.x, self.y = x, y
        self.direction = direction          # -1이면 왼쪽으로 간다
        self.speed, self.radius = data["speed"], data["radius"]
        self.time = 0.0
        self.base_y = y
        self.shield = self.gun = False
        self.reload = C.GUN_FIRST           # 다음 발사까지 남은 시간
        self.flash = 0.0                    # 맞았을 때 번쩍이는 시간

    def glyph(self):
        """몸이 되는 글자"""
        return str(self.last_value) if self.kind == "number" else SYMBOLS[self.kind]

    @property
    def alive(self):
        return self.value > 0

    @property
    def reach(self):
        """몸에서 총구(=)까지의 거리. 두 자리 숫자는 몸이 넓어서 총을 더 내민다."""
        return 2.2 if self.value > 9 else 1.85

    def gun_angle(self, x, y):
        """총에서 (x, y)를 바라보는 각"""
        return math.atan2(y - self.y, x - self.x)

    def blocks(self, bullet_direction, slope):
        """방패가 막는가: 앞에서 오면서, 가파르게 내려오지 않는 총알을 막는다."""
        return (self.shield and bullet_direction != self.direction
                and slope > C.SHIELD_SLOPE + 1e-6)

    def hurt(self, amount):
        self.last_value = self.value        # 터질 때 보여줄 숫자
        self.value = max(0, self.value - amount)
        if self.alive:
            self.last_value = self.value
        self.flash = 0.12

    def update(self, dt, player_x):
        """움직이고, 새로 만든 적의 목록을 돌려준다."""
        before, self.time = self.time, self.time + dt
        self.flash = max(0, self.flash - dt)
        if self.kind != "wave" and abs(player_x - self.x) > 0.5:
            self.direction = 1 if player_x > self.x else -1
        self.x += self.direction * self.speed * dt
        if self.kind == "wave":             # ∫는 사인 곡선을 그리며 난다
            self.y = self.base_y + 1.3 * math.sin(2.5 * self.time)
        elif self.kind == "root":           # √는 |sin| 모양으로 통통 튄다
            self.y = self.radius + 2.4 * abs(math.sin(3 * self.time))
        elif self.kind == "sum" and before // C.SUM_EVERY < self.time // C.SUM_EVERY:
            small = max(1, self.value // 6)
            return [Enemy("number", small, self.x + self.direction, 0.55, self.direction)]
        return []


def max_value(distance):
    """멀리 갈수록 커지는 숫자의 최댓값"""
    return C.VALUE_BASE + int(distance / C.VALUE_GROWTH)


def make_enemy(rng, distance, x, direction, shields=False):
    kinds = [k for k, d in C.ENEMIES.items() if distance >= d["from"]]
    kind = rng.choices(kinds, [C.ENEMIES[k]["weight"] for k in kinds])[0]
    top = max_value(distance)
    value = max(1, round(rng.randint(max(1, top // 2), top) * C.ENEMIES[kind]["scale"]))
    y = rng.uniform(2.0, 6.0) if kind == "wave" else C.ENEMIES[kind]["radius"]
    enemy = Enemy(kind, value, x, y, direction)
    enemy.speed *= rng.uniform(1 - C.SPEED_SPREAD, 1 + C.SPEED_SPREAD)
    if shields and kind in ("number", "sum"):
        enemy.shield = rng.random() < C.SHIELD_CHANCE
        enemy.speed *= C.SHIELD_SPEED if enemy.shield else 1
    if kind == "number" and distance >= C.GUN_FROM and not enemy.shield:
        enemy.gun = rng.random() < C.GUN_CHANCE
    return enemy

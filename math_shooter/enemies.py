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
        self.gun = self.ram = False
        self.mode, self.wait = "fly", 0.0   # 박치기: fly → aim → dash → rise → fly
        self.dash = (0.0, 0.0)              # 돌진하는 속도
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
        """몸에서 총구(=)까지의 거리. ∫n dx와 두 자리 숫자는 몸이 넓어서 총을 더 내민다."""
        if self.kind == "wave":
            return 2.4
        return 2.2 if self.value > 9 else 1.85

    def gun_angle(self, x, y):
        """총에서 (x, y)를 바라보는 각"""
        return math.atan2(y - self.y, x - self.x)

    def hurt(self, amount):
        self.last_value = self.value        # 터질 때 보여줄 숫자
        self.value = max(0, self.value - amount)
        if self.alive:
            self.last_value = self.value
        self.flash = 0.12

    def update(self, dt, player_x, player_y=0.0):
        """움직이고, 새로 만든 적의 목록을 돌려준다."""
        before, self.time = self.time, self.time + dt
        self.flash = max(0, self.flash - dt)
        if self.kind == "wave":
            self._fly(dt, player_x, player_y)
            return []
        if abs(player_x - self.x) > 0.5:
            self.direction = 1 if player_x > self.x else -1
        self.x += self.direction * self.speed * dt
        if self.kind == "root":             # √는 |sin| 모양으로 통통 튄다
            self.y = self.radius + 2.4 * abs(math.sin(3 * self.time))
        elif self.kind == "sum" and before // C.SUM_EVERY < self.time // C.SUM_EVERY:
            small = max(1, self.value // 6)
            return [Enemy("number", small, self.x + self.direction, 0.55, self.direction)]
        return []

    # ── ∫의 비행 ──
    def _fly(self, dt, player_x, player_y):
        self.wait = max(0, self.wait - dt)
        gap = player_x - self.x
        height = self.base_y + 1.3 * math.sin(2.5 * self.time)      # 사인 곡선을 그리며 난다
        if self.mode == "aim":                      # 제자리에서 멈칫하며 노려본다
            self.direction = 1 if gap > 0 else -1
            if self.wait <= 0:
                angle = self.gun_angle(player_x, player_y + 0.9)
                self.dash = C.RAM_SPEED * math.cos(angle), C.RAM_SPEED * math.sin(angle)
                self.mode, self.wait = "dash", math.dist((self.x, self.y), (player_x, player_y + 0.9)
                                                         ) / C.RAM_SPEED + 0.15
        elif self.mode == "dash":                   # 노린 자리를 향해 곧게 돌진한다
            self.x += self.dash[0] * dt
            self.y = max(self.radius, self.y + self.dash[1] * dt)
            if self.wait <= 0:
                self.mode, self.wait = "rise", C.RAM_REST
        elif self.mode == "rise":                   # 지나친 쪽으로 가며 제 높이로 돌아간다
            self.x += self.direction * self.speed * dt
            self.y += (height - self.y) * min(1, 3 * dt)
            if self.wait <= 0 and abs(height - self.y) < 0.1:
                self.mode = "fly"
        else:
            if abs(gap) > 0.5:
                self.direction = 1 if gap > 0 else -1
            if not self.gun or abs(gap) > C.WAVE_HOVER:
                self.x += self.direction * self.speed * dt
            self.y = height
            if self.ram and abs(gap) < C.RAM_RANGE:
                self.mode, self.wait = "aim", C.RAM_AIM


def max_value(distance):
    """멀리 갈수록 커지는 숫자의 최댓값"""
    return C.VALUE_BASE + int(distance / C.VALUE_GROWTH)


def make_enemy(rng, distance, x, direction):
    kinds = [k for k, d in C.ENEMIES.items() if distance >= d["from"]]
    kind = rng.choices(kinds, [C.ENEMIES[k]["weight"] for k in kinds])[0]
    top = max_value(distance)
    value = max(1, round(rng.randint(max(1, top // 2), top) * C.ENEMIES[kind]["scale"]))
    y = rng.uniform(2.0, 6.0) if kind == "wave" else C.ENEMIES[kind]["radius"]
    enemy = Enemy(kind, value, x, y, direction)
    enemy.speed *= rng.uniform(1 - C.SPEED_SPREAD, 1 + C.SPEED_SPREAD)
    if kind == "number" and distance >= C.GUN_FROM:
        enemy.gun = rng.random() < C.GUN_CHANCE
    if kind == "wave":
        enemy.gun = rng.random() < C.WAVE_GUN_CHANCE
        enemy.ram = not enemy.gun
    return enemy

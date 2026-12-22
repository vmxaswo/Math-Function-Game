"""게임 규칙: 주인공, 총알, 아이템, 적 등장. Pygame을 쓰지 않는다.

화면 효과는 events에 (종류, x, y, 글자)로 쌓아 두면 effects.py가 꺼내 그린다.
"""
import math
import random
from dataclasses import dataclass, field

import config as C
from enemies import Enemy, make_enemy
from functions import FUNCTIONS, ORDER, advance, snap


def mixes(digits):
    """앞의 두 숫자로 만들 수 있는 [(식, 값, 쓰는 숫자 개수)].

    센 것(절댓값이 큰 것)부터 나온다. 나눗셈은 나누어떨어질 때만 된다.
    값이 0이거나 세기가 같은 것이 이미 있으면 뺀다.
    """
    if not digits:
        return []
    a = digits[0]
    found = [(f"{a}", a, 1)]
    if len(digits) > 1:
        b = digits[1]
        found += [(f"{a}+{b}", a + b, 2), (f"{a}−{b}", a - b, 2), (f"{a}×{b}", a * b, 2)]
        if a % b == 0:
            found.append((f"{a}÷{b}", a // b, 2))
    result = []
    for mix in found:
        if mix[1] != 0 and abs(mix[1]) not in [abs(value) for _, value, _ in result]:
            result.append(mix)
    return sorted(result, key=lambda mix: -abs(mix[1]))


OPERATORS = {"+": "피해 증가", "-": "연사 속도 증가", "×": "총알 3개", "÷": "맞으면 갈라짐"}


@dataclass
class Controls:
    """한 프레임 동안의 입력"""
    move: int = 0           # -1 왼쪽, 1 오른쪽
    jump: bool = False
    fire: bool = False


@dataclass
class Item:
    kind: str               # "operator", "digit", "function"
    label: str
    x: float
    y: float
    life: float = math.inf  # 남은 시간


@dataclass
class Bullet:
    """원점(총구)에서 함수의 그래프를 따라가는 총알"""
    function: object
    a: float
    origin: tuple
    direction: int
    damage: int
    radius: float = C.BULLET_RADIUS
    splits: bool = False
    t: float = 0.0          # 원점에서 잰 가로 거리 (함수의 x)
    travelled: float = 0.0
    since: float = 0.0      # 점근선을 넘었다면 다시 나타난 자리의 t
    alive: bool = True
    ignore: list = field(default_factory=list)      # 이미 맞은 적

    @property
    def pos(self):
        ox, oy = self.origin
        return ox + self.direction * self.t, oy + self.function.value(self.a, self.t)

    def step(self, length):
        self.t = advance(self.function, self.a, self.t, length)
        self.travelled += length

    def cross_wall(self):
        """점근선을 넘어 그래프가 화면에 다시 나타나는 곳으로 옮긴다. 없으면 False.

        tan은 점근선 왼쪽에서 위로 끝없이 솟고, 오른쪽에서는 아래 끝에서 올라온다.
        a < 0이면 반대로 땅속으로 들어갔다가 하늘에서 내려온다.
        """
        t = self.function.next_wall(self.t)
        while t < C.WALL_SPAN:
            t += 0.02
            y = self.origin[1] + self.function.value(self.a, t)
            if 0 <= y <= C.VIEW_TOP + 1:
                self.t = self.since = t
                return True
        return False


@dataclass
class EnemyShot:
    """적의 총알. 쏜 순간의 주인공 위치를 향해 곧게 날아간다."""
    x: float
    y: float
    vx: float
    vy: float
    life: float = C.SHOT_LIFE


class World:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.time = 0.0
        self.x, self.y, self.vy = 0.0, 0.0, 0.0
        self.facing, self.on_ground, self.moving = 1, True, False
        self.hp, self.safe = C.PLAYER_HP, 0.0
        self.camera = -C.CAMERA_LEAD
        self.distance, self.kills = 0.0, 0
        self.owned = [ORDER[0]]
        self.current = ORDER[0]
        self.coefs = {key: 1.0 for key in ORDER}
        self.coefs["constant"] = 0.0
        self.digits = []
        self.mix = 0                # 숫자를 몇 번째 방법으로 끼웠는가 (0이면 안 끼움)
        self.power = {}             # 연산 기호 → 남은 시간
        self.fire_wait = 0.0
        self.shots = []             # 최근에 쏜 (시각, 함수)
        self.bullets, self.items, self.events = [], [], []
        self.enemy_shots = []
        self.wall = math.inf        # 이보다 오른쪽으로 못 간다 (튜토리얼에서 쓴다)
        self.platforms = []         # (왼쪽 x, 오른쪽 x, 높이)
        self.next_platform, self.next_operator = 14.0, 16.0
        self.next_function = C.FUNCTION_FIRST
        self.spawn_wait = 3.5
        # 빈 공간에서 숫자 1 하나로 시작한다.
        self.enemies = [Enemy("number", 1, 12.0, 0.55, -1)]
        self._extend_map()

    @property
    def lost(self):
        return self.hp <= 0

    # ── 조준 ──
    def select(self, index):
        """숫자 키로 함수를 고른다. 아직 못 얻었으면 False."""
        if ORDER[index] not in self.owned:
            return False
        self.current = ORDER[index]
        return True

    def change_coef(self, amount):
        old, new = self.coefs[self.current], snap(self.coefs[self.current] + amount)
        if self.current != "constant" and abs(new) < C.COEF_MIN:
            # a = 0 근처는 건너뛴다. 교과서에서 y = ax²에 a ≠ 0 조건이 붙는 것과 같다.
            new = -math.copysign(C.COEF_MIN, old) if abs(old) == C.COEF_MIN else math.copysign(C.COEF_MIN, old)
        self.coefs[self.current] = new

    def heat(self, key):
        """과열도: 최근 HEAT_WINDOW초 동안 이 함수로 쏜 수 / 한도. 1이면 과열"""
        if len(self.owned) < 2:         # 바꿀 함수가 없을 때는 과열도 없다
            return 0.0
        return min(1.0, sum(k == key for _, k in self.shots) / C.HEAT_LIMIT)

    @property
    def loaded(self):
        """끼운 (식, 값, 쓰는 숫자 개수). 안 끼웠으면 None"""
        return mixes(self.digits)[self.mix - 1] if self.mix else None

    def next_mix(self):
        """K: 3×4 → 3+4 → 3 → 3−4 → 빼기처럼 센 것부터 차례로 바꾼다."""
        self.mix = (self.mix + 1) % (len(mixes(self.digits)) + 1)
        return self.loaded

    def aim(self):
        """지금 쏘면 나갈 (함수, 계수)"""
        return FUNCTIONS[self.current], self.coefs[self.current]

    def power_damage(self):
        """지금 쏠 한 발의 피해. 숫자 n을 끼웠으면 (1 + |n|)배"""
        damage = C.DAMAGE + (C.PLUS_DAMAGE if "+" in self.power else 0)
        return damage * (1 + abs(self.loaded[1])) if self.loaded else damage

    def muzzle(self):
        return self.x + self.facing * C.MUZZLE_X, self.y + C.MUZZLE_Y

    # ── 시간 진행 ──
    def update(self, dt, controls):
        if self.lost:
            return
        self.time += dt
        self.safe = max(0, self.safe - dt)
        self.fire_wait = max(0, self.fire_wait - dt)
        self.shots = [s for s in self.shots if self.time - s[0] < C.HEAT_WINDOW]
        self.power = {k: t - dt for k, t in self.power.items() if t > dt}
        self._move_player(dt, controls)
        if controls.fire:
            self.fire()
        self._move_bullets(dt)
        self._move_enemies(dt)
        self._enemy_guns(dt)
        self._move_shots(dt)
        self._spawn(dt)
        self._pick_items(dt)
        self._extend_map()

    def _move_player(self, dt, controls):
        start = self.x
        if controls.move:
            self.facing = controls.move
        self.x = max(self.camera + 0.6, min(self.wall, self.x + controls.move * C.RUN_SPEED * dt))
        self.moving = self.x != start           # 화면 끝에 막혀 있으면 달리는 것이 아니다
        if controls.jump and self.on_ground:
            self.vy = C.JUMP_SPEED
            self._event("jump", self.x, self.y)
        before = self.y
        self.vy -= C.GRAVITY * dt
        self.y += self.vy * dt
        self._land(before)
        # 화면은 앞으로만 흐른다.
        self.camera = max(self.camera, self.x - C.CAMERA_LEAD)
        self.distance = max(self.distance, self.x)

    def _land(self, before):
        """내려오는 중에 땅이나 발판의 윗면을 지났으면 그 위에 선다."""
        self.on_ground = False
        floors = [0.0] + [h for left, right, h in self.platforms
                          if left - 0.2 <= self.x <= right + 0.2]
        for height in floors:
            if self.vy <= 0 and before >= height - 1e-6 and self.y <= height:
                self.y, self.vy, self.on_ground = height, 0.0, True
                return

    # ── 발사 ──
    def fire(self):
        if self.fire_wait > 0:
            return False
        function, a = self.aim()
        offsets = (-C.TIMES_SPREAD, 0, C.TIMES_SPREAD) if "×" in self.power else (0,)
        if all(self.y + C.MUZZLE_Y + function.value(a + k, 0) < 0 for k in offsets):
            self.fire_wait = 0.6                # y = a가 땅속이면 쏘지 않고, 숫자와 과열도 그대로 둔다
            self._event("under", self.x, self.y + 2.2)
            return False
        damage, radius = self.power_damage(), C.BULLET_RADIUS
        if self.loaded:             # 숫자 탄: 그래프는 그대로이고 피해만 커진다
            del self.digits[:self.loaded[2]]
            radius = C.DIGIT_BULLET_RADIUS
            self.mix = 0
        else:                       # 숫자 탄은 과열과 상관없다
            before = self.heat(self.current)
            self.shots.append((self.time, self.current))
            if before >= 1:
                damage = max(1, round(damage * C.HEAT_DAMAGE))
                radius = C.BULLET_RADIUS * 0.6
            elif self.heat(self.current) >= 1:
                self._event("overheat", self.x, self.y + 2.2)
        for offset in offsets:
            bullet = Bullet(function, a + offset, self.muzzle(), self.facing,
                            damage, radius, "÷" in self.power)
            self._check_barrel(bullet)
            if bullet.alive:
                self.bullets.append(bullet)
        self.fire_wait = C.FIRE_COOLDOWN * (C.MINUS_COOLDOWN if "-" in self.power else 1)
        self._event("strong" if radius > C.BULLET_RADIUS else "fire", *self.muzzle())
        return True

    def _move_bullets(self, dt):
        for bullet in list(self.bullets):
            left = C.BULLET_SPEED * dt
            while left > 0 and bullet.alive:
                step = min(left, C.BULLET_STEP)
                before = bullet.pos
                bullet.step(step)
                left -= step
                self._scratch(before, bullet.pos)
                self._check_bullet(bullet)
        self.bullets = [b for b in self.bullets if b.alive]
        self._remove_dead()

    def _scratch(self, before, after):
        """총알이 발판이나 땅을 지난 자리에 불꽃을 낸다. (발판은 막지 않고 통과시킨다)"""
        for left, right, height in [(-math.inf, math.inf, 0.0)] + self.platforms:
            if (before[1] - height) * (after[1] - height) < 0 and left <= after[0] <= right:
                self._event("scratch", after[0], height)

    def _check_barrel(self, bullet):
        """총이 길어서, 총구보다 가까이 붙은 적은 총신에 닿은 것으로 보고 맞힌다."""
        x, y = bullet.pos
        for back in (1.2, 0.8, 0.4):
            if bullet.alive:
                self._check_bullet(bullet, (x - bullet.direction * back, y))

    def _check_bullet(self, bullet, pos=None):
        x, y = pos or bullet.pos
        if bullet.function.next_wall(bullet.t) < math.inf:
            if y < 0 or y > C.VIEW_TOP + 1:
                bullet.alive = bullet.cross_wall()
                if bullet.alive:
                    self._event("emerge", *bullet.pos)
                return
        elif y < 0 or y > C.VIEW_TOP + 6 or bullet.travelled > C.BULLET_RANGE:
            bullet.alive = False
            return
        if bullet.t > C.WALL_SPAN:
            bullet.alive = False
            return
        for shot in self.enemy_shots:           # 적의 총알과 부딪치면 둘 다 사라진다
            if math.dist((x, y), (shot.x, shot.y)) <= bullet.radius + C.SHOT_RADIUS + 0.1:
                self.enemy_shots.remove(shot)
                bullet.alive = False
                self._event("cancel", x, y)
                return
        for enemy in self.enemies:
            if (enemy.alive and enemy not in bullet.ignore
                    and self.camera - 1 < enemy.x < self.camera + C.VIEW_W + 0.5
                    and math.dist((x, y), (enemy.x, enemy.y)) <= enemy.radius + bullet.radius):
                enemy.hurt(bullet.damage)
                self._event("hit", x, y, f"-{bullet.damage}")
                bullet.alive = False
                if bullet.splits:
                    self._split(bullet, enemy, (x, y))
                return

    def _split(self, bullet, enemy, pos):
        """÷: 맞은 자리를 새 원점으로 삼아 위아래 두 갈래로 갈라진다."""
        damage = max(1, int(bullet.damage * C.DIVIDE_DAMAGE))
        # 상수함수는 휘지 않으므로 갈라질 때는 일차함수를 쓴다.
        function = FUNCTIONS["linear"] if bullet.function.key == "constant" else bullet.function
        for a in (C.DIVIDE_COEF, -C.DIVIDE_COEF):
            self.bullets.append(Bullet(function, a, pos, bullet.direction, damage,
                                       ignore=[enemy]))

    def _remove_dead(self):
        for enemy in self.enemies:
            if not enemy.alive:
                self.kills += 1
                self._event("kill", enemy.x, enemy.y, f"{enemy.kind} {enemy.glyph()}")
                if self.rng.random() < C.DIGIT_DROP_CHANCE:
                    self.items.append(Item("digit", str(self.rng.randint(1, 9)), enemy.x, enemy.y,
                                           C.DIGIT_LIFE))
        self.enemies = [e for e in self.enemies if e.alive]

    # ── 적 ──
    def _move_enemies(self, dt):
        born = []
        nearest = {1: -math.inf, -1: -math.inf}     # 주인공의 오른쪽·왼쪽 줄에서 바로 앞 숫자까지의 거리
        for enemy in sorted(self.enemies, key=lambda e: abs(e.x - self.x)):
            before, mode = enemy.x, enemy.mode
            children = enemy.update(dt, self.x, self.y)
            if enemy.kind == "number":
                self._keep_line(enemy, before, nearest)
            if enemy.mode == "dash" != mode:
                self._event("ram", enemy.x, enemy.y)
            if len(self.enemies) + len(born) < C.MAX_ENEMIES:
                born += children
            if self._touches(enemy.x, enemy.y, enemy.radius * 0.8):
                self._hurt()
        self.enemies = [e for e in self.enemies + born
                        if self.camera - 4 < e.x < self.camera + C.VIEW_W + 6]

    def _keep_line(self, enemy, before, nearest):
        """앞 숫자에 바짝 붙으면 기다린다. 겹치면 적힌 체력을 읽을 수 없기 때문이다."""
        side = 1 if before > self.x else -1
        gap = C.QUEUE_GAP + (0.45 if enemy.value > 9 else 0)
        if abs(before - self.x) < nearest[side] + gap and abs(enemy.x - self.x) < abs(before - self.x):
            enemy.x = before
        nearest[side] = max(nearest[side], abs(enemy.x - self.x))

    def _hurt(self):
        if self.safe <= 0:
            self.hp -= 1
            self.safe = C.HURT_SAFE_TIME
            self._event("hurt", self.x, self.y + 1)

    def _enemy_guns(self, dt):
        for enemy in self.enemies:
            seen = self.camera < enemy.x < self.camera + C.VIEW_W
            if not enemy.gun or not seen or not (
                    enemy.reach + 0.7 < abs(enemy.x - self.x) < C.GUN_RANGE):
                continue
            enemy.reload -= dt
            if enemy.reload <= 0:
                enemy.reload = C.GUN_EVERY
                angle = enemy.gun_angle(self.x, self.y + 0.9)
                cos, sin = enemy.reach * math.cos(angle), enemy.reach * math.sin(angle)
                self.enemy_shots.append(EnemyShot(enemy.x + cos, enemy.y + sin,
                                                  C.SHOT_SPEED * math.cos(angle),
                                                  C.SHOT_SPEED * math.sin(angle)))
                self._event("enemy_fire", enemy.x + cos, enemy.y + sin)

    def _move_shots(self, dt):
        kept = []
        for shot in self.enemy_shots:
            shot.x += shot.vx * dt
            shot.y += shot.vy * dt
            shot.life -= dt
            if self._touches(shot.x, shot.y, C.SHOT_RADIUS):
                self._hurt()
            elif shot.life > 0 and shot.y > 0:
                kept.append(shot)
        self.enemy_shots = kept

    def _touches(self, x, y, radius):
        """원과 주인공 사각형이 닿았는가: 사각형에서 가장 가까운 점까지의 거리로 잰다."""
        near_x = max(self.x - C.PLAYER_W / 2, min(self.x + C.PLAYER_W / 2, x))
        near_y = max(self.y, min(self.y + C.PLAYER_H, y))
        return math.dist((x, y), (near_x, near_y)) <= radius

    def spawn_gap(self):
        return max(C.SPAWN_MIN, C.SPAWN_START - self.distance / C.SPAWN_FASTER)

    def _spawn(self, dt):
        self.spawn_wait -= dt
        if self.spawn_wait > 0 or len(self.enemies) >= C.MAX_ENEMIES:
            return
        self.spawn_wait = self.spawn_gap() * self.rng.uniform(0.7, 1.3)
        behind = self.distance >= C.BEHIND_FROM and self.rng.random() < C.BEHIND_CHANCE
        x = self.camera - 1.5 if behind else self.camera + C.VIEW_W + 1.5
        self.enemies.append(make_enemy(self.rng, self.distance, x, 1 if behind else -1))

    # ── 아이템 ──
    def _pick_items(self, dt):
        kept = []
        for item in self.items:
            if item.kind == "digit":            # 떨어진 숫자는 땅으로 내려온다
                floor = max([h for left, right, h in self.platforms
                             if left <= item.x <= right and h + 0.7 <= item.y + 1e-6], default=0)
                item.y = max(floor + 0.7, item.y - 5 * dt)
            item.life -= dt
            if item.life <= 0:
                continue
            if self._touches(item.x, item.y, 0.6) and self._take(item):
                continue
            if item.x < self.camera - 1:
                if item.kind == "function":     # 놓치면 앞에서 다시 나온다
                    self.next_function = self.distance + C.FUNCTION_RETRY
                continue
            kept.append(item)
        self.items = kept

    def _take(self, item):
        if item.kind == "digit":
            if len(self.digits) >= C.MAX_DIGITS:
                return False
            chosen = self.loaded
            self.digits.append(int(item.label))
            if chosen:                          # 새 숫자로 순서가 밀려도 고른 것은 그대로
                self.mix = mixes(self.digits).index(chosen) + 1
            text = f"숫자 {item.label}"
        elif item.kind == "operator":
            self.power[item.label] = C.OPERATOR_TIME
            text = f"{item.label}  {OPERATORS[item.label]}"
        else:
            key = ORDER[len(self.owned)]
            if len(self.owned) == 1:        # 바꿀 함수가 없을 때 쏜 것은 과열로 치지 않는다
                self.shots = []
            self.owned.append(key)
            self.current = key
            self.next_function = self.distance + C.FUNCTION_EVERY
            text = key
        self._event("unlock" if item.kind == "function" else "pick", item.x, item.y, text)
        return True

    # ── 끝없는 맵 ──
    def _extend_map(self):
        """화면 앞쪽에 발판과 아이템을 계속 이어 붙인다."""
        edge = self.camera + C.VIEW_W + 4
        while self.next_platform < edge:
            left, width = self.next_platform, self.rng.uniform(3.5, 6.5)
            height = self.rng.uniform(2.3, 3.0)
            self.platforms.append((left, left + width, height))
            if self.rng.random() < 0.35:
                self.platforms.append((left + 2, left + 2 + width, height + 2.7))
            self.next_platform += width + self.rng.uniform(5, 9)
        while self.next_operator < edge:
            self._place("operator", self.rng.choice(list(OPERATORS)), self.next_operator)
            self.next_operator += C.OPERATOR_EVERY * self.rng.uniform(0.8, 1.2)
        waiting = any(item.kind == "function" for item in self.items)
        if len(self.owned) < len(ORDER) and not waiting and self.next_function < edge:
            self._place("function", "f(x)", max(self.next_function, edge - 2))
        self.platforms = [p for p in self.platforms if p[1] > self.camera - 1]

    def _place(self, kind, label, x):
        """발판 위라면 발판 위에, 아니면 땅 위에 놓는다."""
        height = max([h for left, right, h in self.platforms if left <= x <= right], default=0)
        self.items.append(Item(kind, label, x, height + 0.9))

    def _event(self, kind, x, y, text=""):
        self.events.append((kind, x, y, text))

    def take_events(self):
        events, self.events = self.events, []
        return events

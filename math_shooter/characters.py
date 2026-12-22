"""주인공과 적의 움직임 그리기"""
import math
from functools import lru_cache

import pygame

import config as C
from art import Pen, bend, draw_scaled, outlined
from enemies import SYMBOLS

U = C.UNIT
STRIDE = 3.2            # 두 걸음에 나아가는 거리(칸)
STEP_FRONT, STEP_BACK = 0.45, -0.35     # 발끝이 땅에 닿는 자리와 떨어지는 자리 (몸 기준)
STANCE = (STEP_FRONT - STEP_BACK) / STRIDE      # 한 주기 중 발이 땅을 딛는 비율. 나머지는 떠 있다
FOOT = 0.13             # 발목에서 발끝까지
TURN_TIME = 0.12        # 돌아서는 데 걸리는 시간(초)
IDLE_TAP = 3.0          # 이만큼 가만히 서 있으면 발끝을 까딱인다


# 발을 떼고 다시 디딜 때까지의 자세: (시각, 발목 x, 발목 높이, 발끝 각도)
SWING = ((0.22, -0.56, 0.36, -1.5),     # 뒤로 차올리기
         (0.46, -0.14, 0.45, -1.0),     # 접은 다리가 몸 밑을 지나기
         (0.70, 0.34, 0.42, -0.2),      # 무릎을 앞으로 높이 들기
         (0.88, 0.52, 0.17, 0.3))       # 앞으로 뻗기


def stance(phase):
    """딛는 동안의 (발목 x, 높이, 발끝 각도). 발끝은 땅에 붙어 있고 뒤꿈치가 점점 들린다."""
    tilt = -1.0 * (phase / STANCE) ** 2
    toe = STEP_FRONT - STRIDE * phase           # 몸이 나아간 만큼 뒤로 밀린다
    return toe - FOOT * math.cos(tilt), -FOOT * math.sin(tilt), tilt


def foot_path(phase):
    """달릴 때 한 발의 (앞뒤, 높이, 발끝 각도). 정해 둔 자세들을 삼차 곡선으로 부드럽게 잇는다."""
    phase %= 1
    if phase < STANCE:
        return stance(phase)
    t = (phase - STANCE) / (1 - STANCE)
    keys = [(0.0, *stance(STANCE)), *SWING, (1.0, *stance(0))]
    n = next(i for i in range(len(keys) - 1) if t <= keys[i + 1][0])
    start, end = keys[n], keys[n + 1]
    gap = end[0] - start[0]
    u = (t - start[0]) / gap
    ground = -STRIDE * (1 - STANCE)             # 땅을 딛고 있을 때 발이 밀리는 빠르기

    def speed(k, axis):
        """자세 k를 지날 때의 빠르기: 앞뒤 자세를 이은 직선의 기울기"""
        if k in (0, len(keys) - 1):
            return ground if axis == 1 else 0.0
        a, b = keys[k - 1], keys[k + 1]
        return (b[axis] - a[axis]) / (b[0] - a[0])

    # 양 끝의 값과 기울기가 정해진 삼차함수
    return tuple((2 * u ** 3 - 3 * u ** 2 + 1) * start[k] + (3 * u ** 2 - 2 * u ** 3) * end[k]
                 + gap * ((u ** 3 - 2 * u ** 2 + u) * speed(n, k) + (u ** 3 - u ** 2) * speed(n + 1, k))
                 for k in (1, 2, 3))


def mix(a, b, t):
    """a에서 b로 t만큼 옮겨 간 값들"""
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def curve(a, b, c, count=6):
    """a에서 c까지, b 쪽으로 휜 이차 곡선 위의 점들"""
    return [mix(mix(a, b, i / count), mix(b, c, i / count), i / count) for i in range(count + 1)]


class Spring:
    """용수철: 목표에서 벗어난 만큼 당겨지고, 속도만큼 느려진다. 그래서 살짝 지나쳤다가 돌아온다."""

    def __init__(self, stiffness, damping):
        self.stiffness, self.damping = stiffness, damping
        self.value = self.speed = 0.0

    def update(self, dt, target=0.0):
        self.speed += (self.stiffness * (target - self.value) - self.damping * self.speed) * dt
        self.value += self.speed * dt


# 공중 자세: (앞발 x, 높이, 발끝 각도), (뒷발 x, 높이, 발끝 각도)
RISE = ((0.30, 0.44, -0.3), (-0.34, 0.02, -1.1))    # 솟을 때: 앞무릎을 들고 뒷다리는 땅을 찬 채로
TOP = ((0.34, 0.38, 0.0), (-0.20, 0.40, -0.9))      # 꼭대기: 두 다리를 접는다
FALL = ((0.26, 0.04, 0.3), (-0.16, 0.12, -0.2))     # 내려올 때: 발을 뻗어 땅을 찾는다


class PlayerArt:
    """막대 인간의 자세. 물리와 상관없는 흔들림은 모두 여기서 계산한다.

    그림만 바꾼다. 부딪치는 범위와 총알이 나가는 자리는 world가 정한 그대로다.
    """

    def __init__(self):
        self.aim = self.recoil = self.flinch = 0.0
        self.phase, self.last_x = 0.0, None     # 걸음의 주기. 달린 거리로 잰다
        self.run = self.air = 0.0           # 달리기·공중 자세가 섞인 정도 (0~1)
        self.turn = 1.0                     # 1이면 오른쪽, -1이면 왼쪽. 돌아서는 동안 그 사이를 지난다
        self.lean = Spring(240, 15)         # 몸통 기울기 (앞이 +)
        self.crouch = Spring(300, 17)       # 몸을 낮춘 정도 (늘어나면 -)
        self.head = Spring(180, 12)         # 머리는 몸통보다 늦게 따라온다
        self.was_ground, self.fall = True, 0.0
        self.scarf = None
        self.time = self.idle = 0.0
        self.snap = True                    # 다음 update에서 곧바로 보는 쪽을 향한다

    def handle(self, events):
        for kind, *_ in events:
            if kind in ("fire", "strong"):
                big = kind == "strong"
                self.recoil = 1.8 if big else 1.0
                self.lean.speed -= 5.5 if big else 1.0
                self.crouch.speed += 3.5 if big else 0.4
                self.snap, self.idle = True, 0.0        # 총알과 총구가 어긋나지 않게 바로 돌아선다
            elif kind == "jump":
                self.crouch.speed -= 5.5                # 위로 길쭉하게
            elif kind == "hurt":
                self.flinch = 1.0
                self.lean.speed -= 6.0
                self.crouch.speed += 3.0

    def update(self, dt, world):
        self.time += dt
        ease = min(1, 14 * dt)
        running = world.moving and world.on_ground
        self.run += (running - self.run) * ease
        self.air += ((not world.on_ground) - self.air) * min(1, 22 * dt)
        self.idle = 0.0 if world.moving or not world.on_ground else self.idle + dt
        # 왼쪽으로 가도 걸음은 앞으로 나아가므로 거리의 절댓값을 더한다.
        if world.on_ground and self.last_x is not None:
            self.phase += abs(world.x - self.last_x) / STRIDE
        self.last_x = world.x
        self.recoil *= math.exp(-13 * dt)
        self.flinch *= math.exp(-7 * dt)
        landed = world.on_ground and not self.was_ground
        if landed:
            self.crouch.speed += min(9.5, -self.fall * 0.62)
        self.was_ground, self.fall = world.on_ground, world.vy
        way = 2 * dt / TURN_TIME
        self.turn += max(-way, min(way, world.facing - self.turn))
        if self.snap:
            self.turn, self.snap = float(world.facing), False
        self.lean.update(dt, 0.20 if running else 0.13 if world.moving else 0.0)
        self.crouch.update(dt)
        self.crouch.value = max(-0.25, min(0.34, self.crouch.value))
        self.head.update(dt, self.lean.value)
        # 총구는 그래프가 출발하는 방향(원점에서의 기울기)을 가리킨다.
        function, a = world.aim()
        target = max(-0.42, min(0.42, math.atan(function.slope(a, 0.05))))
        self.aim += (target - self.aim) * ease
        self.move_scarf(dt, world)
        return landed

    # ── 자세 (몸 기준 칸 좌표, 앞이 +x) ──
    def bounce(self):
        """달릴 때 몸이 오르내린 정도.

        발을 딛는 가운데서 가장 낮고, 두 발이 뜬 가운데서 가장 높다. 한 주기에 두 번이라 4π이다.
        """
        return -0.05 * self.run * math.cos(4 * math.pi * (self.phase - STANCE / 2))

    def body(self, world):
        """(엉덩이, 허리, 목, 머리)의 위치"""
        bounce = self.bounce()
        still = (1 - self.run) * (1 - self.air)
        breath = 0.016 * still * math.sin(self.time * 2.4)
        low, lean = 1 - self.crouch.value, self.lean.value
        hip = (-0.45 * self.crouch.value + 0.025 * still * math.sin(self.time * 1.2),
               (0.72 + 0.07 * self.run) * low + bounce)
        neck = (0.02 + lean * 0.9 - 0.10 * self.flinch, hip[1] + 0.50 * (0.4 + 0.6 * low) + breath)
        # 허리는 기울기가 바뀔 때 반대쪽으로 휜다.
        waist = ((hip[0] + neck[0]) / 2 - 0.05 - 0.020 * self.lean.speed + 0.10 * self.flinch,
                 (hip[1] + neck[1]) / 2)
        head = (neck[0] + 0.05 + 0.5 * (self.head.value - lean) - 0.12 * self.flinch,
                neck[1] + 0.29 - 0.10 * abs(self.head.value - lean))
        return hip, waist, neck, head

    def foot(self, world, back):
        """한 발의 (앞뒤, 높이, 발끝 각도). 서기·달리기·공중 자세를 섞는다."""
        stand = (-0.19, 0.0, 0.0) if back else (0.17, 0.0, 0.0)
        if not back and self.idle > IDLE_TAP and self.idle % 2.4 < 1.2:
            stand = (0.17, 0.0, 0.45 * abs(math.sin(self.idle * 2 * math.pi / 0.6)))
        ground = mix(stand, foot_path(self.phase + 0.5 * back), self.run)
        up = max(-1, min(1, world.vy / C.JUMP_SPEED))
        air = mix(TOP[back], RISE[back], up) if up > 0 else mix(TOP[back], FALL[back], min(1, -1.8 * up))
        return mix(ground, air, self.air)

    def width(self):
        """위에서 봤을 때 θ만큼 돈 몸이 옆으로 보이는 비율 cos θ (오른쪽 1 → 정면 0 → 왼쪽 -1)"""
        return math.cos(math.pi * (1 - self.turn) / 2)

    def gun(self):
        """총구의 (x, y)와 총이 향하는 각. 총은 수평으로 든 채 몸과 함께 돈다."""
        angle = self.aim if self.turn > 0 else math.pi - self.aim
        return (C.MUZZLE_X * self.width(), C.MUZZLE_Y), angle

    def neck(self, world):
        x, y = self.body(world)[2]
        return world.x + self.width() * x, world.y + y

    def move_scarf(self, dt, world):
        """목도리는 점들이 앞 점에 끌려가는 사슬이다."""
        neck = self.neck(world)
        if self.scarf is None or abs(self.scarf[0][0] - neck[0]) > 3:
            self.scarf = [list(neck) for _ in range(9)]
        self.scarf[0] = list(neck)
        for i in range(1, len(self.scarf)):
            point, front = self.scarf[i], self.scarf[i - 1]
            point[0] -= world.facing * dt * (2.2 + 0.4 * math.sin(self.time * 9 + i))
            point[1] += dt * (-1.3 + 1.8 * math.sin(self.time * 11 - i * 0.9))
            dx, dy = point[0] - front[0], point[1] - front[1]
            gap = math.hypot(dx, dy) or 1
            point[0], point[1] = front[0] + dx / gap * 0.13, front[1] + dy / gap * 0.13

    # ── 그리기 ──
    def draw(self, surface, world, view):
        if world.safe and self.flinch < 0.3 and int(world.safe * 16) % 2:
            return                              # 맞은 자세를 보여준 다음에 깜빡인다
        pen = Pen((210, 190), (105, 145))
        wide = math.copysign(max(0.12, abs(self.width())), self.turn)

        def px(p):                              # 몸 기준 칸 좌표 → 그림 좌표
            return wide * p[0] * U, -p[1] * U

        hip, waist, neck, head = self.body(world)
        if self.scarf is None:                  # 막 시작해서 아직 한 번도 움직이지 않았다
            self.move_scarf(0, world)
        self.draw_leg(pen, px, hip, self.foot(world, 1))
        # 달릴 때는 끝으로 갈수록 크게 물결친다.
        wave = [0.022 * self.run * i * math.sin(self.time * 17 - i * 1.1) for i in range(len(self.scarf))]
        pen.line([((x - world.x) * U, -(y - world.y + up) * U)
                  for (x, y), up in zip(self.scarf, wave)], 9, C.WHITE, 2)
        pen.line([px(p) for p in curve(hip, waist, neck)], 8, C.WHITE)
        self.draw_leg(pen, px, hip, self.foot(world, 0))
        pen.dot(px(head), 11.5, C.WHITE)
        pen.line([px((neck[0] - 0.07, neck[1] + 0.03)), px((neck[0] + 0.09, neck[1] + 0.03))], 5, C.BLACK)
        muzzle, angle = self.gun()
        muzzle = muzzle[0], muzzle[1] + self.bounce()       # 들고 뛰는 총도 몸과 함께 오르내린다
        self.draw_arms(pen, (wide * neck[0], neck[1] - 0.08), muzzle, angle)
        pen.stamp(surface, view(world.x, world.y))
        rise = 0.10 * self.recoil * (1 if self.turn > 0 else -1)        # 반동으로 총구가 들린다
        draw_function_gun(surface, view(world.x + muzzle[0], world.y + muzzle[1]),
                          angle + rise, 31, 8 * self.recoil, abs(self.width()))

    def draw_leg(self, pen, px, hip, foot):
        x, y, tilt = foot
        knee = bend(hip, (x, y), 0.42, 0.43, 1)
        pen.line([px(hip), px(knee), px((x, y))], 7, C.WHITE)
        pen.line([px((x, y)), px((x + FOOT * math.cos(tilt), max(0, y + FOOT * math.sin(tilt))))], 6, C.WHITE)

    def draw_arms(self, pen, shoulder, muzzle, angle):
        """두 손으로 총의 뒤쪽을 받친다."""
        side = 1 if self.turn > 0 else -1
        cos, sin = math.cos(angle) * abs(self.width()), math.sin(angle)
        for back in (1.02, 1.32):
            back += 0.16 * self.recoil
            grip = (muzzle[0] - back * cos + 0.2 * side * sin, muzzle[1] - back * sin - 0.2 * side * cos)
            elbow = bend(shoulder, grip, 0.42, 0.42, -side)
            pen.line([(x * U, -y * U) for x, y in (shoulder, elbow, grip)], 6, C.WHITE)


def draw_function_gun(surface, muzzle, angle, size, kick=0.0, wide=1.0):
    """f(x)= 모양의 총. =가 총구이고, 거기서 나가는 총알이 곧 함수의 값이다.

    muzzle은 총구의 화면 좌표, angle은 총이 향하는 각, wide는 돌아서는 동안 짧아 보이는 비율이다.
    왼쪽을 볼 때는 글자가 뒤집히지 않도록 =를 왼쪽에 둔 "=f(x)"를 쓴다.
    """
    left = math.cos(angle) < 0
    image = outlined("=f(x)" if left else "f(x)=", "math", size, C.WHITE, 1, 2)
    back = image.get_width() * wide / 2 + kick
    center = muzzle[0] - back * math.cos(angle), muzzle[1] + back * math.sin(angle)
    draw_scaled(surface, image, center, wide, angle=math.degrees(angle) - (180 if left else 0))


# ── 적 ────────────────────────────────
def glyph_size(kind, value):
    return {"number": 66 + min(26, value // 2), "wave": 88, "root": 70, "sum": 118}[kind]


def body_image(enemy):
    """적의 몸. 팔다리 없이, 체력이 들어 있는 수식 그 자체다."""
    return expression(enemy.kind, enemy.value if enemy.alive else enemy.last_value, enemy.flash > 0)


@lru_cache(maxsize=400)
def expression(kind, value, flash):
    """숫자 n, 적분 ∫n dx, 제곱근 √n, 합 Σ(k=1부터 n까지)의 그림. 맞은 순간에는 흑백이 뒤집힌다."""
    color, text = C.BLACK if flash else C.WHITE, str(value)

    def part(letters, size, weight=1):
        return outlined(letters, "math", size, color, weight)

    main = part(text if kind == "number" else SYMBOLS[kind], glyph_size(kind, value))
    if kind == "number":
        return main
    w, h = main.get_size()
    if kind == "wave":
        number, dx = part(text, 46), part("dx", 34)
        pieces = [(main, 0, 0), (number, w - 4, h / 2 - number.get_height() / 2),
                  (dx, w + number.get_width() - 6, h / 2 - number.get_height() / 2 + 8)]
    elif kind == "sum":
        top, bottom = part(text, 34), part("k=1", 28)
        pieces = [(main, 0, top.get_height() - 4), (top, w / 2 - top.get_width() / 2, 0),
                  (bottom, w / 2 - bottom.get_width() / 2, top.get_height() + h - 8)]
    else:
        number = part(text, 46)
        pieces = [(main, 0, 4), (number, w - 5, h - number.get_height() + 2)]
    width = max(x + image.get_width() for image, x, _ in pieces)
    height = max(y + image.get_height() for image, _, y in pieces)
    left = min(x for _, x, _ in pieces)
    result = pygame.Surface((int(width - left) + 6, int(height) + 1), pygame.SRCALPHA)
    if kind == "root":                          # 근호의 지붕
        bar = pygame.Rect(w - 10, 6, width - w + 12, 4)
        pygame.draw.rect(result, C.BLACK if not flash else C.WHITE, bar.inflate(4, 6))
    for image, x, y in pieces:
        result.blit(image, (x - left, y))
    if kind == "root":
        pygame.draw.rect(result, color, bar)
    return result


def draw_enemies(surface, enemies, view, world):
    """총을 먼저, 몸을 나중에, 가까운 적을 맨 위에 그린다. 그래야 적힌 체력이 가려지지 않는다."""
    far_first = sorted(enemies, key=lambda e: -abs(e.x - world.x))
    for enemy in far_first:
        if enemy.gun:
            draw_enemy_gun(surface, enemy, view, world)
    for enemy in far_first:
        {"number": draw_number, "wave": draw_wave, "root": draw_root,
         "sum": draw_sum}[enemy.kind](surface, enemy, view)


def draw_enemy_gun(surface, enemy, view, world):
    """나를 겨누는 f(x)=. 쏘기 직전에는 = 앞으로 고리가 좁혀 든다."""
    angle = enemy.gun_angle(world.x, world.y + 0.9)
    muzzle = view(enemy.x + enemy.reach * math.cos(angle), enemy.y + enemy.reach * math.sin(angle))
    draw_function_gun(surface, muzzle, angle, 28)
    if enemy.reload < C.GUN_WARN:
        left = enemy.reload / C.GUN_WARN
        pygame.draw.circle(surface, C.WHITE, muzzle, 8 + 22 * left, 3)


def hit_squash(enemy):
    """맞은 순간 납작해졌다가 돌아온다."""
    return 0.28 * enemy.flash / 0.12


def draw_number(surface, enemy, view):
    """숫자는 땅에 살짝 뜬 채 나아가는 쪽으로 기울어 미끄러진다."""
    image, squash = body_image(enemy), hit_squash(enemy)
    phase = enemy.time * 3.2
    x, y = view(enemy.x, enemy.y - enemy.radius + 0.14 + 0.07 * math.sin(phase))
    lean = -enemy.direction * (9 if enemy.speed else 0)
    draw_scaled(surface, image, (x, y - image.get_height() * (1 - squash) / 2),
                1 + squash, 1 - squash, lean + 3 * math.cos(phase))


def draw_wave(surface, enemy, view):
    """∫n dx는 사인 곡선을 타고 난다. 사인을 미분한 코사인만큼 몸을 튼다.

    박치기 직전에는 뒤로 젖히며 떨고, 돌진할 때는 나아가는 쪽으로 길쭉해진다.
    """
    x, y, squash = enemy.x, enemy.y, hit_squash(enemy)
    angle = 14 * enemy.direction * math.cos(2.5 * enemy.time)
    if enemy.mode == "aim":
        pull = 1 - enemy.wait / C.RAM_AIM                   # 0 → 1
        x += -0.5 * enemy.direction * pull + 0.07 * math.sin(enemy.time * 70)
        squash, angle = squash - 0.16 * pull, 16 * enemy.direction * pull
    elif enemy.mode == "dash":
        dx, dy = enemy.dash
        angle = max(-40, min(40, math.degrees(math.atan2(dy, abs(dx))))) * (1 if dx > 0 else -1)
        squash += 0.2
        for side in (-0.55, 0.0, 0.55):                     # 지나온 쪽에 남는 속도선
            nx, ny = -dy / C.RAM_SPEED * side, dx / C.RAM_SPEED * side
            ends = [view(x + nx - dx * t, y + ny - dy * t) for t in (0.10, 0.22 - 0.05 * abs(side))]
            pygame.draw.line(surface, C.WHITE, *ends, 4)
    draw_scaled(surface, body_image(enemy), view(x, y), 1 + squash, 1 - squash, angle)


def draw_root(surface, enemy, view):
    """√n은 통통 튄다. 땅에 닿을 때 납작해진다."""
    height = enemy.y - enemy.radius
    squash = max(0, 0.34 - height) * 0.9 + hit_squash(enemy)
    image = body_image(enemy)
    x, y = view(enemy.x, height)
    draw_scaled(surface, image, (x, y - image.get_height() * (1 - squash) / 2), 1 + squash, 1 - squash,
                8 * math.cos(3 * enemy.time) * (1 if height > 0.3 else 0))


def draw_sum(surface, enemy, view):
    """거대한 Σ. 떠서 다가오다가, 숫자를 낳기 직전에 몸을 움츠렸다가 뱉는다."""
    left = 1 - enemy.time % C.SUM_EVERY / C.SUM_EVERY
    charge = max(0, 0.18 - left) * 1.1 - max(0, left - 0.93) * 3
    squash = charge + hit_squash(enemy) * 0.5
    image = body_image(enemy)
    x, y = view(enemy.x, 0.12 + 0.08 * math.sin(enemy.time * 1.8))
    draw_scaled(surface, image, (x, y - image.get_height() * (1 - squash) / 2),
                1 + squash, 1 - squash, 2 * math.sin(enemy.time * 1.3))

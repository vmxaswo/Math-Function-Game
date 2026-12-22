"""주인공과 적의 움직임 그리기"""
import math

import pygame

import config as C
from art import Pen, bend, draw_scaled, outlined, render

U = C.UNIT
STRIDE = 2.7            # 두 걸음에 나아가는 거리(칸)


def foot_path(phase, reach, lift):
    """한 발의 위치 (앞뒤, 높이). 땅을 딛는 동안은 몸이 나아간 만큼 뒤로 밀려 미끄러지지 않는다."""
    phase %= 1
    if phase < 0.5:                             # 딛기
        return reach * (1 - 4 * phase), 0.0
    t = (phase - 0.5) * 2                       # 들어서 앞으로
    return reach * (-1 + 2 * t), lift * math.sin(math.pi * t)


class PlayerArt:
    """막대 인간의 자세. 물리와 상관없는 흔들림은 모두 여기서 계산한다."""

    def __init__(self):
        self.lean = self.recoil = self.squash = self.aim = 0.0
        self.was_ground, self.fall = True, 0.0
        self.scarf = None
        self.time = 0.0

    def handle(self, events):
        for kind, *_ in events:
            if kind in ("fire", "strong"):
                self.recoil = 1.6 if kind == "strong" else 1.0
            elif kind == "jump":
                self.squash = -0.22             # 위로 길쭉하게

    def update(self, dt, world):
        self.time += dt
        ease = min(1, 14 * dt)
        self.lean += ((0.17 if world.moving else 0.0) - self.lean) * ease
        self.recoil *= math.exp(-13 * dt)
        self.squash *= math.exp(-9 * dt)
        landed = world.on_ground and not self.was_ground
        if landed:
            self.squash = min(0.3, -self.fall / 60)
        self.was_ground, self.fall = world.on_ground, world.vy
        # 총구는 그래프가 출발하는 방향(원점에서의 기울기)을 가리킨다.
        function, a = world.aim()
        target = max(-0.42, min(0.42, math.atan(function.slope(a, 0.05))))
        self.aim += (target - self.aim) * ease
        self.move_scarf(dt, world)
        return landed

    def neck(self, world):
        height = 1.22 * (1 - self.squash) + 0.02 * math.sin(self.time * 2.4)
        return (world.x + world.facing * (0.02 + self.lean * 0.6), world.y + height)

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

    def draw(self, surface, world, view):
        if world.safe and int(world.safe * 16) % 2:
            return
        face = world.facing
        pen = Pen((190, 170), (95, 130))
        foot = view(world.x, world.y)

        def px(x, y):                           # 몸 기준 칸 좌표 → 그림 좌표
            return face * x * U, -y * U

        low = 1 - self.squash
        hip = (0.0, 0.70 * low)
        neck = (0.02 + self.lean * 0.6, 1.2 * low)
        breath = 0.0 if world.moving else 0.015 * math.sin(self.time * 2.4)
        self.draw_leg(pen, px, world, hip, 0.5)
        if self.scarf is None:                  # 막 시작해서 아직 한 번도 움직이지 않았다
            self.move_scarf(0, world)
        scarf = [((x - world.x) * U, -(y - world.y) * U) for x, y in self.scarf]
        pen.line(scarf, 9, C.WHITE, 3)
        pen.line([px(*hip), px(neck[0], neck[1] + breath)], 8, C.WHITE)
        self.draw_leg(pen, px, world, hip, 0.0)
        pen.dot(px(neck[0] + 0.05, neck[1] + 0.29 + breath), 11.5, C.WHITE)
        pen.line([px(neck[0] - 0.07, neck[1] + 0.03), px(neck[0] + 0.09, neck[1] + 0.03)], 5, C.BLACK)
        self.draw_gun(pen, px, neck)
        pen.stamp(surface, foot)

    def draw_leg(self, pen, px, world, hip, offset):
        if not world.on_ground:                 # 공중: 올라갈 때는 접고 내려올 때는 편다
            up = max(-1, min(1, world.vy / C.JUMP_SPEED))
            step = (0.32, 0.30 + 0.12 * up) if offset else (-0.30, 0.02 + 0.22 * max(0, up))
        elif world.moving:
            step = foot_path(world.x * world.facing / STRIDE + offset, STRIDE / 4, 0.42)
        else:
            step = (0.17, 0.0) if offset else (-0.17, 0.0)
        knee = bend(hip, step, 0.40, 0.42, 1)
        pen.line([px(*hip), px(*knee), px(*step)], 7, C.WHITE)
        pen.line([px(*step), px(step[0] + 0.12, step[1])], 6, C.WHITE)

    def draw_gun(self, pen, px, neck):
        cos, sin = math.cos(self.aim), math.sin(self.aim)
        kick = 0.16 * self.recoil

        def on_gun(back, up=0.0):               # 총구에서 뒤로 back, 위로 up 떨어진 곳
            back += kick
            return (C.MUZZLE_X - back * cos - up * sin, C.MUZZLE_Y - back * sin + up * cos)

        shoulder = (neck[0], neck[1] - 0.08)
        for grip in (on_gun(0.22, -0.05), on_gun(0.50, -0.08)):
            elbow = bend(shoulder, grip, 0.30, 0.32, -1)
            pen.line([px(*shoulder), px(*elbow), px(*grip)], 6, C.WHITE)
        pen.line([px(*on_gun(0.0)), px(*on_gun(0.62))], 6, C.WHITE)
        pen.line([px(*on_gun(0.24)), px(*on_gun(0.60))], 10, C.WHITE)
        pen.line([px(*on_gun(0.52, -0.02)), px(*on_gun(0.58, -0.20))], 6, C.WHITE)


# ── 적 ────────────────────────────────
def glyph_size(kind, value):
    return {"number": 66 + min(26, value // 2), "wave": 88, "root": 70, "sum": 118}[kind]


def body_image(enemy):
    """맞은 순간에는 흑백이 뒤집혀 속이 빈 글자가 된다."""
    color = C.BLACK if enemy.flash else C.WHITE
    return outlined(enemy.glyph(), "math", glyph_size(enemy.kind, enemy.last_value), color, 1)


def draw_enemy(surface, enemy, view, world):
    {"number": draw_number, "wave": draw_wave, "root": draw_root,
     "sum": draw_sum}[enemy.kind](surface, enemy, view)
    if enemy.shield:
        draw_shield(surface, enemy, view)
    if enemy.gun:
        draw_enemy_gun(surface, enemy, view, world)


def draw_enemy_gun(surface, enemy, view, world):
    """나를 겨누는 총. 쏘기 직전에는 총구로 고리가 좁혀 든다."""
    angle = enemy.gun_angle(world.x, world.y + 0.9)
    cos, sin = math.cos(angle), math.sin(angle)

    def at(ahead, up=0.0):
        ahead += enemy.reach - 1
        return (ahead * cos - up * sin) * U, -(ahead * sin + up * cos) * U

    down = -0.2 if cos > 0 else 0.2             # 손잡이는 언제나 아래쪽
    pen = Pen((170, 170), (85, 85))
    pen.line([at(0.45), at(0.98)], 6, C.WHITE)
    pen.line([at(0.45), at(0.75)], 10, C.WHITE)
    pen.line([at(0.55), at(0.50, down)], 6, C.WHITE)
    pen.stamp(surface, view(enemy.x, enemy.y))
    if enemy.reload < C.GUN_WARN:
        left = enemy.reload / C.GUN_WARN
        pygame.draw.circle(surface, C.WHITE, view(enemy.x + enemy.reach * cos, enemy.y + enemy.reach * sin), 8 + 22 * left, 3)


def draw_shield(surface, enemy, view):
    """몸 앞을 가리는 여는 괄호 모양의 방패. 위쪽이 비어 있어 가파르게 내려오는 총알에 약하다."""
    big = enemy.radius / 0.55
    front = enemy.x + enemy.direction * (enemy.radius + (0.42 if enemy.value > 9 and enemy.kind == "number" else 0.2))
    bob = 0.04 * math.sin(enemy.x * 5)
    points = [(enemy.direction * (0.12 - 0.30 * (i / 8) ** 2) * big * U, -(0.86 + 0.76 * i / 8) * big * U)
              for i in range(-8, 9)]
    pen = Pen((60, 170), (30, 160))
    pen.line(points, 9, C.WHITE)
    pen.stamp(surface, view(front, bob))


def hit_squash(enemy):
    """맞은 순간 납작해졌다가 돌아온다."""
    return 0.28 * enemy.flash / 0.12


def draw_legs(surface, enemy, view, hip, spread, stride, width):
    """발이 미끄러지지 않게 나아간 거리로 걸음을 정한다."""
    r = int(enemy.radius * U)
    pen = Pen((4 * r, 3 * r), (2 * r, 2 * r))
    for side, offset in ((-1, 0.0), (1, 0.5)):
        ahead, lift = foot_path(enemy.x * enemy.direction / stride + offset, stride / 4, hip * 0.55)
        start = (side * spread * U, -hip * U)
        foot = ((side * spread + ahead * enemy.direction) * U, -lift * U)
        bone = hip * U * 0.62
        knee = bend(start, foot, bone, bone, -enemy.direction)
        pen.line([start, knee, foot, (foot[0] + enemy.direction * width * 1.4, foot[1])], width, C.WHITE)
    pen.stamp(surface, view(enemy.x, enemy.y - enemy.radius + 0.05))


def draw_number(surface, enemy, view):
    """숫자에 다리가 달려 뒤뚱뒤뚱 걷는다."""
    step = enemy.x * enemy.direction / 1.3 * 2 * math.pi
    hop, squash = 0.05 * abs(math.sin(step)), hit_squash(enemy)
    image = body_image(enemy)
    draw_legs(surface, enemy, view, 0.42, 0.13, 1.3, 5)
    x, y = view(enemy.x, enemy.y - enemy.radius + 0.36 + hop)
    height = image.get_height() * (1 - squash)
    draw_scaled(surface, image, (x, y - height / 2), 1 + squash, 1 - squash,
                -enemy.direction * 5 + 5 * math.sin(step))


def draw_wave(surface, enemy, view):
    """∫는 나아가는 방향으로 몸을 기울이며, 지나온 사인 곡선을 꼬리로 남긴다."""
    image = body_image(enemy)
    for i in range(5, 26, 4):                   # 조금 전의 위치를 식으로 다시 계산한다
        ends = [view(enemy.x - enemy.direction * enemy.speed * back,
                     enemy.base_y + 1.3 * math.sin(2.5 * (enemy.time - back)))
                for back in (i * 0.035, (i + 2) * 0.035)]
        pygame.draw.line(surface, C.WHITE, *ends, 3 if i < 14 else 2)
    squash = hit_squash(enemy)
    draw_scaled(surface, image, view(enemy.x, enemy.y), 1 + squash, 1 - squash,
                wave_tilt(enemy, enemy.time))
    x, y = view(enemy.x, enemy.y)
    label = outlined(str(enemy.value), "math", 28)
    surface.blit(label, label.get_rect(midleft=(x + 34, y - 34)))   # 적분의 위끝 자리


def wave_tilt(enemy, t):
    """사인을 미분하면 코사인. 그 기울기만큼 몸을 튼다."""
    return -enemy.direction * 18 + 26 * enemy.direction * math.cos(2.5 * t)


def draw_root(surface, enemy, view):
    """√는 체력을 근호 안에 품고 통통 튄다. 땅에 닿을 때 납작해진다."""
    height = enemy.y - enemy.radius
    squash = max(0, 0.34 - height) * 0.9 + hit_squash(enemy)
    root, number = body_image(enemy), outlined(str(enemy.value), "math", 46, C.WHITE, 1)
    w, h = root.get_width() + number.get_width() + 2, root.get_height() + 4
    image = pygame.Surface((w, h), pygame.SRCALPHA)
    image.blit(root, (0, 4))
    bar = pygame.Rect(root.get_width() - 7, 6, number.get_width() + 8, 4)
    pygame.draw.rect(image, C.BLACK, bar.inflate(4, 6))
    pygame.draw.rect(image, C.WHITE, bar)
    image.blit(number, (root.get_width() - 2, h - number.get_height() - 2))
    x, y = view(enemy.x, enemy.y - enemy.radius)
    draw_scaled(surface, image, (x, y - h * (1 - squash) / 2), 1 + squash, 1 - squash,
                8 * math.cos(3 * enemy.time) * (1 if height > 0.3 else 0))


def draw_sum(surface, enemy, view):
    """거대한 Σ. 숫자를 낳기 직전에 몸을 움츠렸다가 뱉는다."""
    left = 1 - enemy.time % C.SUM_EVERY / C.SUM_EVERY
    charge = max(0, 0.18 - left) * 1.1 - max(0, left - 0.93) * 3
    squash = charge + hit_squash(enemy) * 0.5
    step = enemy.x * enemy.direction / 1.4 * 2 * math.pi
    image = body_image(enemy)
    draw_legs(surface, enemy, view, 0.5, 0.42, 1.4, 9)
    x, y = view(enemy.x, 0.46 + 0.05 * abs(math.sin(step)))
    draw_scaled(surface, image, (x, y - image.get_height() * (1 - squash) / 2),
                1 + squash, 1 - squash, 2.5 * math.sin(step))
    label = outlined(str(enemy.value), "math", 32)
    surface.blit(label, label.get_rect(midbottom=(x, y - image.get_height() - 8)))

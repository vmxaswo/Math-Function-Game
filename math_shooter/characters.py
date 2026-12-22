"""주인공과 적의 움직임 그리기"""
import math
from functools import lru_cache

import pygame

import config as C
from art import Pen, bend, draw_scaled, outlined
from enemies import SYMBOLS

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
        self.draw_arms(pen, px, neck)
        pen.stamp(surface, foot)
        angle = self.aim if face > 0 else math.pi - self.aim
        draw_function_gun(surface, view(world.x + face * C.MUZZLE_X, world.y + C.MUZZLE_Y),
                          angle, 31, 8 * self.recoil)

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

    def draw_arms(self, pen, px, neck):
        """두 손으로 총의 뒤쪽을 받친다."""
        cos, sin = math.cos(self.aim), math.sin(self.aim)
        shoulder = (neck[0], neck[1] - 0.08)
        for back in (1.02, 1.32):
            back += 0.16 * self.recoil
            grip = (C.MUZZLE_X - back * cos + 0.2 * sin, C.MUZZLE_Y - back * sin - 0.2 * cos)
            elbow = bend(shoulder, grip, 0.42, 0.42, -1)
            pen.line([px(*shoulder), px(*elbow), px(*grip)], 6, C.WHITE)


def draw_function_gun(surface, muzzle, angle, size, kick=0.0):
    """f(x)= 모양의 총. =가 총구이고, 거기서 나가는 총알이 곧 함수의 값이다.

    muzzle은 총구의 화면 좌표, angle은 총이 향하는 각이다.
    왼쪽을 볼 때는 글자가 뒤집히지 않도록 =를 왼쪽에 둔 "=f(x)"를 쓴다.
    """
    left = math.cos(angle) < 0
    image = outlined("=f(x)" if left else "f(x)=", "math", size, C.WHITE, 1, 2)
    back = image.get_width() / 2 + kick
    center = muzzle[0] - back * math.cos(angle), muzzle[1] + back * math.sin(angle)
    draw_scaled(surface, image, center, angle=math.degrees(angle) - (180 if left else 0))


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


def draw_enemy(surface, enemy, view, world):
    {"number": draw_number, "wave": draw_wave, "root": draw_root,
     "sum": draw_sum}[enemy.kind](surface, enemy, view)
    if enemy.shield:
        draw_shield(surface, enemy, view)
    if enemy.gun:
        draw_enemy_gun(surface, enemy, view, world)


def draw_enemy_gun(surface, enemy, view, world):
    """나를 겨누는 f(x)=. 쏘기 직전에는 = 앞으로 고리가 좁혀 든다."""
    angle = enemy.gun_angle(world.x, world.y + 0.9)
    muzzle = view(enemy.x + enemy.reach * math.cos(angle), enemy.y + enemy.reach * math.sin(angle))
    draw_function_gun(surface, muzzle, angle, 28)
    if enemy.reload < C.GUN_WARN:
        left = enemy.reload / C.GUN_WARN
        pygame.draw.circle(surface, C.WHITE, muzzle, 8 + 22 * left, 3)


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


def draw_number(surface, enemy, view):
    """숫자는 땅에 살짝 뜬 채 나아가는 쪽으로 기울어 미끄러진다."""
    image, squash = body_image(enemy), hit_squash(enemy)
    phase = enemy.time * 3.2
    x, y = view(enemy.x, enemy.y - enemy.radius + 0.14 + 0.07 * math.sin(phase))
    lean = -enemy.direction * (9 if enemy.speed else 0)
    draw_scaled(surface, image, (x, y - image.get_height() * (1 - squash) / 2),
                1 + squash, 1 - squash, lean + 3 * math.cos(phase))


def draw_wave(surface, enemy, view):
    """∫n dx는 사인 곡선을 타고 난다. 사인을 미분한 코사인만큼 몸을 튼다."""
    squash = hit_squash(enemy)
    draw_scaled(surface, body_image(enemy), view(enemy.x, enemy.y), 1 + squash, 1 - squash,
                14 * enemy.direction * math.cos(2.5 * enemy.time))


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

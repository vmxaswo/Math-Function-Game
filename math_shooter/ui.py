"""게임 화면, 상태 표시, 시작·결과 화면"""
import math
import random

import pygame

import config as C
from art import draw_text, ease_out, render
from characters import draw_enemy
from functions import FUNCTIONS, ORDER, advance


class View:
    """세계 좌표 → 화면 픽셀"""

    def __init__(self, camera, shake=0):
        self.camera = camera
        self.dx = random.uniform(-shake, shake)
        self.dy = random.uniform(-shake, shake)

    def __call__(self, x, y):
        return ((x - self.camera) * C.UNIT + self.dx, C.GROUND_Y - y * C.UNIT + self.dy)


# ── 게임 화면 ─────────────────────────────
def draw_world(surface, world, effects, backdrop, player, level=None, dead=False):
    view = View(world.camera, effects.shake)
    backdrop.draw(surface, world.camera, world.time, level or len(world.owned))
    draw_platforms(surface, world, view)
    if level is None and not dead:
        draw_path(surface, world, view)
    for item in world.items:
        draw_item(surface, item, view, world.time)
    for enemy in world.enemies:
        draw_enemy(surface, enemy, view)
    for bullet in world.bullets:
        draw_bullet(surface, bullet, view)
    if not dead:
        player.draw(surface, world, view)
    draw_ground(surface, world, view)
    effects.draw(surface, view)


def draw_ground(surface, world, view):
    """땅은 수직선(數直線)이다. 눈금의 숫자가 달린 거리와 같다."""
    _, y = view(0, 0)
    pygame.draw.rect(surface, C.BLACK, (0, y + 2, C.SCREEN_W, C.SCREEN_H))
    pygame.draw.rect(surface, C.WHITE, (0, y, C.SCREEN_W, 4))
    for n in range(math.floor(world.camera), math.ceil(world.camera + C.VIEW_W) + 1):
        x, _ = view(n, 0)
        big = n % 5 == 0
        pygame.draw.line(surface, C.WHITE if big else C.GRAY, (x, y), (x, y + (15 if big else 8)), 2)
        if big:
            draw_text(surface, str(n).replace("-", "−"), (x, y + 17), "math", 17, C.GRAY, "midtop")


def draw_platforms(surface, world, view):
    """제도용 단면처럼 아래에 빗금을 친 발판"""
    for left, right, height in world.platforms:
        (x1, y), (x2, _) = view(left, height), view(right, height)
        pygame.draw.rect(surface, C.WHITE, (x1, y, x2 - x1, 4))
        for i in range(int((x2 - x1) / 13)):
            x = x1 + 13 * i + 13
            pygame.draw.aaline(surface, C.GRAY, (x, y + 4), (x - 11, y + 15))


def draw_path(surface, world, view):
    """총알이 날아갈 길. 점선이 앞으로 흘러간다."""
    function, a = world.aim()
    ox, oy = world.muzzle()
    color = C.ACCENT if world.loaded else C.ACCENT_DIM
    x = advance(function, a, 0.0, 0.25 + world.time * 3 % 0.55)
    for _ in range(46):
        end = advance(function, a, x, 0.24)
        y1, y2 = oy + function.value(a, x), oy + function.value(a, end)
        if y1 < 0 or y2 < 0:
            break
        pygame.draw.line(surface, color, view(ox + world.facing * x, y1),
                         view(ox + world.facing * end, y2), 4 if world.loaded else 2)
        x = advance(function, a, x, 0.55)


def draw_bullet(surface, bullet, view):
    """지나온 그래프를 따라 꼬리가 가늘어진다. 꼬리의 위치도 함수로 바로 구한다."""
    ox, oy = bullet.origin
    m = bullet.function.slope(bullet.a, bullet.t)
    back = 0.085 / math.sqrt(1 + m * m)
    radius = bullet.radius * C.UNIT
    for i in range(19, -1, -1):
        t = bullet.t - back * i
        if t >= 0:
            pos = view(ox + bullet.direction * t, oy + bullet.function.value(bullet.a, t))
            pygame.draw.circle(surface, C.ACCENT, pos, max(1, radius * (1 - i / 20)))
    pygame.draw.circle(surface, C.WHITE, view(*bullet.pos), radius * 0.6)


def draw_item(surface, item, view, time):
    if item.life < 3 and int(item.life * 8) % 2:
        return
    x, y = view(item.x, item.y + 0.1 * math.sin(3 * time + item.x))
    if item.kind == "function":                 # 점선 원이 도는 f(x)
        for i in range(12):
            angle = time * 1.2 + math.pi * i / 6
            ends = [(x + 40 * math.cos(t), y + 40 * math.sin(t)) for t in (angle, angle + 0.28)]
            pygame.draw.line(surface, C.ACCENT, *ends, 4)
        draw_text(surface, "f(x)", (x, y - 2), "math", 32, C.ACCENT, "center")
        return
    # 아이템은 바닥에 닿는 짧은 그림자선으로 떠 있는 느낌을 준다.
    pygame.draw.line(surface, C.ACCENT_DIM, (x - 12, y + 30), (x + 12, y + 30), 2)
    label = item.label.replace("-", "−")
    image = render(label, "math", 46, C.ACCENT, 1)
    surface.blit(image, image.get_rect(center=(x, y)))


# ── 상태 표시 ─────────────────────────────
def draw_hud(surface, world, effects):
    draw_formula(surface, world)
    draw_tally(surface, world.hp, 34, 28)
    draw_text(surface, f"{int(world.distance)}", (1246, 10), "math", 58, anchor="topright")
    draw_text(surface, f"{world.kills} 처치", (1246, 76), "body", 17, C.GRAY, "topright")
    for i, (label, left) in enumerate(world.power.items()):
        x = 36 + i * 46
        image = render(label.replace("-", "−"), "math", 36, C.ACCENT, 1)
        surface.blit(image, image.get_rect(center=(x + 14, 104)))
        pygame.draw.rect(surface, C.ACCENT, (x, 124, 30 * left / C.OPERATOR_TIME, 3))
    draw_function_row(surface, world)
    draw_held_digits(surface, world)
    if effects.banner_time:
        draw_banner(surface, effects)


def draw_formula(surface, world):
    """계수 a만 노랗게. 숫자를 끼우면 더 크게 보인다."""
    function, a = world.aim()
    before, number, after = function.parts(a)
    images = [render(before, "math", 44), render(number, "math", 56 if world.loaded else 44, C.ACCENT),
              render(after, "math", 44)]
    x = 640 - sum(i.get_width() for i in images) / 2
    for image in images:
        surface.blit(image, (x, 44 - image.get_height() / 2))
        x += image.get_width()


def draw_tally(surface, hp, x, y):
    """체력은 빗금으로 센다. 넷을 긋고 다섯째는 가로질러 긋는다."""
    for i in range(C.PLAYER_HP):
        color = C.WHITE if i < hp else C.DARK
        if i % 5 < 4:
            left = x + i * 13
            pygame.draw.line(surface, color, (left + 2, y), (left, y + 40), 5)
        else:
            left = x + (i - 4) * 13
            pygame.draw.line(surface, color, (left - 9, y + 32), (left + 50, y + 8), 5)


def draw_function_row(surface, world):
    """함수마다 이름 대신 그래프 모양을 작게 그린다. 못 얻은 것은 점으로만 표시한다."""
    for i, key in enumerate(ORDER):
        x, y = 34 + i * 82, 686
        if key not in world.owned:
            pygame.draw.circle(surface, C.DARK, (x + 24, y), 3)
            continue
        selected = key == world.current
        color = C.ACCENT if selected else C.GRAY
        draw_text(surface, str(i + 1), (x - 2, y - 24), "math", 16, color, "topright")
        values = [FUNCTIONS[key].shape(3 * k / 24) for k in range(25)]
        low, high = min(values + [0]), max(values + [0])
        size = (high - low) or 1
        points = [(x + 4 + 1.9 * k, y + 14 - 28 * (v - low) / size) for k, v in enumerate(values)]
        pygame.draw.lines(surface, color, False, points, 4 if selected else 2)
        if selected:
            pygame.draw.rect(surface, C.ACCENT, (x + 2, y + 24, 48, 3))


def draw_held_digits(surface, world):
    if not world.digits:
        return
    x = 1246
    for i in range(len(world.digits) - 1, -1, -1):
        first = i == 0
        color = C.ACCENT if first else C.GRAY
        rect = draw_text(surface, str(world.digits[i]), (x, 708), "math", 46 if first else 32, color,
                         "bottomright")
        x = rect.left - 12
    draw_text(surface, "K", (x, 700), "body", 17, C.BLACK if world.loaded else C.GRAY, "bottomright")
    if world.loaded:
        pygame.draw.rect(surface, C.ACCENT, (x - 17, 678, 22, 25))
        draw_text(surface, "K", (x, 702), "body", 17, C.BLACK, "bottomright")


def draw_banner(surface, effects):
    """새 함수를 얻으면 왼쪽에서 이름이 밀고 들어온다."""
    function, left = effects.banner, effects.banner_time
    slide = ease_out((4.0 - left) / 0.35) - ease_out((0.3 - left) / 0.3)
    x = -760 + 820 * slide
    pygame.draw.rect(surface, C.ACCENT, (x - 24, 176, 8, 146))
    title = draw_text(surface, function.name, (x, 164), "title", 92)
    before, _, after = function.parts(1)
    draw_text(surface, f"{before}a{after}", (title.right + 26, 206), "math", 40, C.ACCENT)
    draw_text(surface, function.guide, (x + 4, 288), "body", 22, C.GRAY)


# ── 시작 화면과 결과 화면 ──────────────────────
KEYS = [("A D", "이동"), ("SPACE", "점프"), ("J", "발사"), ("W S", "계수 조절"),
        ("1~8", "함수"), ("K", "숫자 끼우기"), ("P", "멈춤")]


def draw_title(surface, time, best):
    draw_text(surface, "수직선 위의", (72, 72), "title", 74)
    draw_text(surface, "총잡이", (66, 140), "title", 168)
    if time % 1.1 < 0.75:
        draw_text(surface, "ENTER", (76, 330), "title", 34, C.ACCENT)
    if best:
        draw_text(surface, f"최고 기록  {best}", (1210, 84), "body", 20, C.GRAY, "topright")
    x = 74
    for key, text in KEYS:
        rect = draw_text(surface, key, (x, 672), "title", 20)
        rect = draw_text(surface, text, (rect.right + 9, 670), "body", 17, C.GRAY)
        x = rect.right + 30


def draw_result(surface, world, time, best, is_new):
    shade = pygame.Surface(surface.get_size())
    shade.set_alpha(int(215 * ease_out(time / 0.4)))
    surface.blit(shade, (0, 0))
    count = int(world.distance * ease_out(time / 0.9))      # 숫자가 차오른다
    rect = draw_text(surface, str(count), (70, 60), "math", 250)
    draw_text(surface, "새 기록" if is_new else f"최고 {best}", (rect.right + 24, 240), "title", 40,
              C.ACCENT if is_new else C.GRAY)
    rows = [("처치", world.kills), ("얻은 함수", f"{len(world.owned)} / {len(ORDER)}"),
            ("버틴 시간", f"{int(world.time) // 60}:{int(world.time) % 60:02}")]
    for i, (name, value) in enumerate(rows):
        shown = ease_out((time - 0.35 - 0.12 * i) / 0.3)
        y = 390 + i * 52
        pygame.draw.line(surface, C.DARK, (78, y + 42), (78 + 400 * shown, y + 42))
        draw_text(surface, name, (78, y + 6), "body", 21, C.GRAY, alpha=255 * shown)
        draw_text(surface, str(value), (478, y), "math", 31, anchor="topright", alpha=255 * shown)
    if time > 0.8 and time % 1.1 < 0.75:
        draw_text(surface, "ENTER  다시", (76, 600), "title", 30, C.ACCENT)


def draw_pause(surface):
    shade = pygame.Surface(surface.get_size())
    shade.set_alpha(150)
    surface.blit(shade, (0, 0))
    draw_text(surface, "멈춤", (72, 280), "title", 130)

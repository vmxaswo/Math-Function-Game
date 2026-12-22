"""게임 화면, 상태 표시, 시작·결과 화면"""
import math
import random

import pygame

import config as C
from art import draw_label, draw_text, ease_out, outlined, render
from characters import draw_enemy
from functions import FUNCTIONS, ORDER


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
    for item in world.items:
        draw_item(surface, item, view, world.time)
    for enemy in world.enemies:
        draw_enemy(surface, enemy, view, world)
    if level is None and not dead and not world.shields_broken:
        draw_shield_help(surface, world, view)
    for bullet in world.bullets:
        draw_bullet(surface, bullet, view)
    for shot in world.enemy_shots:              # 적의 총알은 꼬리 없는 고리
        pygame.draw.circle(surface, C.BLACK, view(shot.x, shot.y), 13)
        pygame.draw.circle(surface, C.WHITE, view(shot.x, shot.y), 10, 4)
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
        pygame.draw.line(surface, C.WHITE, (x, y), (x, y + (15 if big else 7)), 3 if big else 1)
        if big:
            draw_text(surface, str(n).replace("-", "−"), (x, y + 17), "math", 17, anchor="midtop")


def draw_platforms(surface, world, view):
    """제도용 단면처럼 아래에 빗금을 친 발판"""
    for left, right, height in world.platforms:
        (x1, y), (x2, _) = view(left, height), view(right, height)
        pygame.draw.rect(surface, C.BLACK, (x1 - 3, y - 3, x2 - x1 + 6, 20))
        pygame.draw.rect(surface, C.WHITE, (x1, y, x2 - x1, 4))
        for i in range(int((x2 - x1) / 13)):
            x = x1 + 13 * i + 13
            pygame.draw.aaline(surface, C.WHITE, (x, y + 4), (x - 11, y + 15))


def draw_shield_help(surface, world, view):
    """처음으로 방패를 깰 때까지 가장 가까운 방패 적 위에 방법을 적어 준다."""
    shields = [e for e in world.enemies if e.shield and world.camera < e.x < world.camera + C.VIEW_W]
    if shields:
        enemy = min(shields, key=lambda e: abs(e.x - world.x))
        x, y = view(enemy.x, enemy.y + enemy.radius + 1.9)
        image = outlined("기울기 −0.5 이하로 내리꽂기", "body", 20)
        surface.blit(image, image.get_rect(center=(max(130, min(C.SCREEN_W - 130, x)), y)))


def draw_bullet(surface, bullet, view):
    """지나온 그래프를 따라 꼬리가 가늘어진다. 꼬리의 위치도 함수로 바로 구한다."""
    ox, oy = bullet.origin
    m = bullet.function.slope(bullet.a, bullet.t)
    back = 0.085 / math.sqrt(1 + m * m)
    radius = bullet.radius * C.UNIT
    for i in range(19, -1, -1):
        t = bullet.t - back * i
        if t >= bullet.since:
            pos = view(ox + bullet.direction * t, oy + bullet.function.value(bullet.a, t))
            pygame.draw.circle(surface, C.WHITE, pos, max(1, radius * (1 - i / 20)))
    if radius > 10:                 # 숫자 탄은 속이 빈 큰 고리
        pygame.draw.circle(surface, C.BLACK, view(*bullet.pos), radius * 0.55)


def draw_item(surface, item, view, time):
    if item.life < 3 and int(item.life * 8) % 2:
        return
    x, y = view(item.x, item.y + 0.1 * math.sin(3 * time + item.x))
    # 적은 흰 글자, 아이템은 흰 바탕에 검은 글자로 구분한다.
    if item.kind == "function":
        for i in range(12):                     # 점선 원이 도는 f(x)
            angle = time * 1.2 + math.pi * i / 6
            ends = [(x + 45 * math.cos(t), y + 45 * math.sin(t)) for t in (angle, angle + 0.28)]
            pygame.draw.line(surface, C.WHITE, *ends, 4)
        pygame.draw.circle(surface, C.WHITE, (x, y), 34)
        draw_text(surface, "f(x)", (x, y - 2), "math", 30, C.BLACK, "center")
        return
    box = pygame.Rect(0, 0, 38, 38)
    box.center = (x, y)
    pygame.draw.rect(surface, C.BLACK, box.inflate(6, 6))
    pygame.draw.rect(surface, C.WHITE, box)
    image = render(item.label.replace("-", "−"), "math", 38, C.BLACK, 1)
    surface.blit(image, image.get_rect(center=box.center))


# ── 상태 표시 ─────────────────────────────
def draw_hud(surface, world, effects):
    draw_formula(surface, world)
    draw_tally(surface, world.hp, 34, 28)
    number = outlined(f"{int(world.distance)}", "math", 58)
    surface.blit(number, number.get_rect(topright=(1249, 16)))
    kills = outlined(f"{world.kills} 처치", "body", 17)
    surface.blit(kills, kills.get_rect(topright=(1249, 78)))
    for i, (label, left) in enumerate(world.power.items()):
        box = pygame.Rect(32 + i * 46, 88, 34, 34)
        pygame.draw.rect(surface, C.WHITE, box)
        image = render(label.replace("-", "−"), "math", 34, C.BLACK, 1)
        surface.blit(image, image.get_rect(center=box.center))
        pygame.draw.rect(surface, C.WHITE, (box.x, 127, 34 * left / C.OPERATOR_TIME, 4))
    draw_function_row(surface, world)
    draw_held_digits(surface, world)
    if effects.banner_time:
        draw_banner(surface, effects)


def draw_formula(surface, world):
    """계수 a만 흑백을 뒤집어 보여준다."""
    function, a = world.aim()
    before, number, after = function.parts(a)
    left, right = render(before, "math", 44), render(after, "math", 44)
    middle = render(number, "math", 44, C.BLACK)
    width = left.get_width() + middle.get_width() + right.get_width() + 34
    x = 640 - width / 2
    pygame.draw.rect(surface, C.BLACK, (x - 14, 12, width + 28, 64))    # 배경 점을 가린다
    surface.blit(left, (x, 44 - left.get_height() / 2))
    box = pygame.Rect(0, 0, middle.get_width() + 18, 48)
    box.midleft = (x + left.get_width() + 6, 44)
    pygame.draw.rect(surface, C.WHITE, box)
    surface.blit(middle, middle.get_rect(center=box.center))
    surface.blit(right, (box.right + 8, 44 - right.get_height() / 2))


def draw_tally(surface, hp, x, y):
    """체력은 빗금으로 센다. 넷을 긋고 다섯째는 가로질러 긋는다. 잃은 것은 실선만 남는다."""
    pygame.draw.rect(surface, C.BLACK, (x - 14, y - 6, 72, 52))
    for i in range(C.PLAYER_HP):
        width = 5 if i < hp else 1
        if i % 5 < 4:
            left = x + i * 13
            pygame.draw.line(surface, C.WHITE, (left + 2, y), (left, y + 40), width)
        else:
            left = x + (i - 4) * 13
            pygame.draw.line(surface, C.WHITE, (left - 9, y + 32), (left + 50, y + 8), width)


def icon_lines(function):
    """작은 그래프의 점들. 점근선이 있으면 거기서 끊어 여러 줄로 나눈다."""
    lines, walls = [[]], function.first_wall < math.inf
    for k in range(47):
        x = 15 * k / 46
        value = function.value(1, x) if x != function.next_wall(x - 1e-6) else math.inf
        if walls and abs(value) > 2.2:
            lines.append([])
        else:
            lines[-1].append((k, value))
    values = [v for line in lines for _, v in line] + [0]
    low, size = min(values), (max(values) - min(values)) or 1
    return [[(k, 14 - 28 * (v - low) / size) for k, v in line] for line in lines if len(line) > 1]


def draw_function_row(surface, world):
    """함수마다 이름 대신 그래프 모양을 작게 그린다. 못 얻은 것은 점으로만 표시한다."""
    for i, key in enumerate(ORDER):
        x, y = 34 + i * 82, 684
        if key not in world.owned:
            pygame.draw.circle(surface, C.WHITE, (x + 26, y), 2)
            continue
        selected = key == world.current
        if selected:
            pygame.draw.rect(surface, C.WHITE, (x - 14, y - 24, 74, 48))
        color = C.BLACK if selected else C.WHITE
        draw_text(surface, str(i + 1), (x - 1, y - 23), "math", 16, color, "topright")
        for points in icon_lines(FUNCTIONS[key]):
            pygame.draw.lines(surface, color, False, [(x + 5 + px, y + py) for px, py in points],
                              4 if selected else 2)
        heat = world.heat(key)
        if heat >= 1:                           # 과열: 깜빡이는 ×표
            if world.time % 0.5 < 0.35:
                for dy in (-17, 17):
                    pygame.draw.line(surface, color, (x + 4, y - dy), (x + 52, y + dy), 5)
        if heat > 0:                            # 과열도 막대
            pygame.draw.rect(surface, C.WHITE, (x - 14, y + 26, 74 * heat, 5))


def draw_held_digits(surface, world):
    """앞의 두 숫자가 조합할 숫자다. 끼우면 흰 바탕에 계산식과 피해를 보여준다."""
    if not world.digits:
        return
    used = world.loaded[2] if world.loaded else 0
    x = 1246
    for i in range(len(world.digits) - 1, used - 1, -1):
        size = 44 if i < 2 and not used else 30     # 지금 조합할 수 있는 숫자는 크게
        x = draw_text(surface, str(world.digits[i]), (x, 709), "math", size, anchor="bottomright").left - 12
    if world.loaded:
        text, value, _ = world.loaded
        if used > 1:
            text += f" = {value}".replace("-", "−")
        box = draw_label(surface, text, (x, 712), "math", 44, "bottomright", (9, -4))
        x = box.left - 12
    key = draw_text(surface, "K", (x, 700), "title", 20, anchor="bottomright")
    if world.loaded:
        draw_text(surface, f"피해 {world.power_damage()}", (key.left - 14, 701), "body", 20, anchor="bottomright")


def draw_banner(surface, effects):
    """새 함수를 얻으면 왼쪽에서 이름이 밀고 들어온다."""
    function, left = effects.banner, effects.banner_time
    slide = ease_out((4.0 - left) / 0.35) - ease_out((0.3 - left) / 0.3)
    x = -760 + 760 * slide
    pygame.draw.rect(surface, C.WHITE, (x, 160, 720, 146))
    draw_text(surface, function.name, (x + 60, 164), "title", 92, C.BLACK)
    before, _, after = function.parts(1)
    draw_text(surface, function.guide, (x + 64, 264), "body", 20, C.BLACK)
    formula = outlined(f"{before}a{after}", "math", 40)
    pygame.draw.rect(surface, C.BLACK, (x, 306, formula.get_width() + 84, 66))
    surface.blit(formula, (x + 60, 318))


# ── 시작 화면과 결과 화면 ──────────────────────
KEYS = [("A D", "이동"), ("SPACE", "점프"), ("J", "발사"), ("W S", "계수 조절"),
        ("1~9", "함수"), ("K", "숫자 조합"), ("P", "멈춤"), ("T", "튜토리얼")]


def draw_tutorial(surface, tutorial, steps):
    """위쪽 가운데에 지금 할 일 하나만 크게 보여준다."""
    step, done = tutorial.step, tutorial.wait > 0
    title = render(step.text, "title", 46)
    key = render(step.keys, "title", 34)
    x = 640 - (title.get_width() + key.get_width() + 46) / 2
    y = 142
    if done:                                    # 해내면 흰 띠로 뒤집힌다
        pygame.draw.rect(surface, C.WHITE, (0, y - 38, C.SCREEN_W, 76))
        draw_text(surface, step.text, (640, y), "title", 46, C.BLACK, "center")
    else:
        pygame.draw.rect(surface, C.BLACK, (0, y - 38, C.SCREEN_W, 112))
        box = draw_label(surface, step.keys, (x, y), "title", 34, "midleft", (12, 3))
        surface.blit(title, title.get_rect(midleft=(box.right + 22, y)))
        draw_text(surface, step.hint, (640, y + 52), "body", 21, anchor="center")
    for i in range(steps):                      # 진행 칸
        box = pygame.Rect(640 - steps * 13 + i * 26, 92, 20, 6)
        pygame.draw.rect(surface, C.WHITE, box, 0 if i < tutorial.index + done else 1)
    draw_text(surface, "ENTER  건너뛰기", (1246, 238), "body", 17, anchor="midright")


def draw_title(surface, time, best):
    for text, pos, size in (("수직선 위의", (72, 72), 74), ("총잡이", (66, 140), 168)):
        surface.blit(outlined(text, "title", size, edge=8), (pos[0] - 8, pos[1] - 8))
    if time % 1.1 < 0.75:
        draw_label(surface, "ENTER", (76, 336), "title", 34, pad=(14, 4))
    if best:
        image = outlined(f"최고 기록  {best}", "body", 20)
        surface.blit(image, image.get_rect(topright=(1210, 84)))
    x = 74
    for key, text in KEYS:
        rect = draw_label(surface, key, (x, 671), "title", 19, pad=(7, 2))
        rect = draw_text(surface, text, (rect.right + 8, 670), "body", 17)
        x = rect.right + 24


def draw_result(surface, world, time, best, is_new):
    """검은 막이 위에서 내려온 뒤 숫자가 차오른다."""
    curtain = int(C.GROUND_Y * ease_out(time / 0.45))
    pygame.draw.rect(surface, C.BLACK, (0, 0, C.SCREEN_W, curtain))
    if time < 0.35:
        return
    time -= 0.35
    count = int(world.distance * ease_out(time / 0.9))
    rect = draw_text(surface, str(count), (70, 60), "math", 250)
    if is_new:
        draw_label(surface, "새 기록", (rect.right + 28, 236), "title", 40, pad=(14, 4))
    else:
        draw_text(surface, f"최고 {best}", (rect.right + 24, 240), "title", 40)
    minutes, seconds = divmod(int(world.time), 60)
    rows = [("처치", world.kills), ("얻은 함수", f"{len(world.owned)} / {len(ORDER)}"),
            ("버틴 시간", f"{minutes}:{seconds:02}")]
    for i, (name, value) in enumerate(rows):
        shown = ease_out((time - 0.2 - 0.12 * i) / 0.3)
        y = 372 + i * 52
        pygame.draw.line(surface, C.WHITE, (78, y + 42), (78 + 400 * shown, y + 42))
        if shown > 0.5:
            draw_text(surface, name, (78, y + 6), "body", 21)
            draw_text(surface, str(value), (478, y), "math", 31, anchor="topright")
    if time > 0.6 and time % 1.1 < 0.75:
        draw_label(surface, "ENTER  다시", (76, 550), "title", 28, pad=(14, 4))


def draw_pause(surface):
    pygame.draw.rect(surface, C.WHITE, (0, 270, C.SCREEN_W, 170))
    draw_text(surface, "멈춤", (72, 280), "title", 130, C.BLACK)

"""그리기, 배경 연출, 효과음. 게임 규칙은 여기서 정하지 않는다."""
import math
import random
from array import array
from functools import lru_cache

import pygame

import config as C
from functions import FUNCTIONS, ORDER, advance
from world import OPERATORS

SYMBOLS = {"wave": "∫", "root": "√", "sum": "Σ"}
POWERS = {"²": "2", "³": "3", "₂": "2"}


# ── 글자 ────────────────────────────────
@lru_cache(maxsize=None)
def get_font(size, bold=False):
    path = pygame.font.match_font(C.FONT_NAMES, bold=bold)
    if path is None:
        print("한글 글꼴을 찾지 못했습니다. 맑은 고딕이나 나눔고딕을 설치해 주세요.")
    return pygame.font.Font(path, size)


@lru_cache(maxsize=1500)
def render(text, size, color, bold=False):
    """글자 그림. 위아래 첨자는 작게 그려 높이를 맞춘다."""
    font, small = get_font(size, bold), get_font(max(10, int(size * 0.62)), bold)
    if not any(ch in POWERS for ch in text):
        return font.render(text, True, color)
    images = [(small.render(POWERS[ch], True, color), ch == "₂") if ch in POWERS
              else (font.render(ch, True, color), False) for ch in text]
    result = pygame.Surface((sum(i.get_width() for i, _ in images), font.get_height()),
                            pygame.SRCALPHA)
    x = 0
    for image, low in images:
        result.blit(image, (x, font.get_height() - image.get_height() if low else 0))
        x += image.get_width()
    return result


def draw_text(surface, text, pos, size=20, color=C.BLACK, bold=False, anchor="topleft"):
    image = render(text, size, color, bold)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


# ── 효과음 (파일 없이 사인파로 만든다) ──────────────
class Sounds:
    RATE = 22050

    def __init__(self):
        self.sounds = {}
        if not pygame.mixer.get_init():
            return
        self.sounds = {
            "fire": self.make(620, 330, 0.07, 0.15), "strong": self.make(260, 70, 0.3, 0.5, 0.3),
            "hit": self.make(300, 210, 0.05, 0.18), "kill": self.make(500, 950, 0.12, 0.28),
            "hurt": self.make(200, 80, 0.3, 0.5), "pick": self.make(700, 1200, 0.14, 0.28),
            "unlock": self.make(400, 1600, 0.5, 0.35), "jump": self.make(300, 520, 0.09, 0.14),
        }

    def make(self, start, end, seconds, volume, noise=0.0):
        count, phase, samples = int(self.RATE * seconds), 0.0, array("h")
        for i in range(count):
            t = i / count
            phase += 2 * math.pi * (start + (end - start) * t) / self.RATE
            wave = (1 - noise) * math.sin(phase) + noise * random.uniform(-1, 1)
            samples.append(int(32000 * volume * wave * (1 - t)))
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def play(self, kind):
        if kind in self.sounds:
            self.sounds[kind].play()


# ── 배경: 함수를 얻을수록 흰 공간이 채워진다 ─────────────
class Backdrop:
    """1단계는 텅 빈 흰 공간. 함수를 하나 얻을 때마다 연출이 하나씩 늘어난다."""

    def __init__(self):
        rng = random.Random(7)
        self.digits = [(rng.uniform(0, 1600), rng.uniform(40, 480), str(rng.randint(0, 9)),
                        rng.randint(24, 80)) for _ in range(22)]
        words = ["a² + b² = c²", "x = (-b ± √D) / 2a", "sin²θ + cos²θ = 1", "(a+b)² = a²+2ab+b²",
                 "log ab = log a + log b", "1 + 2 + … + n = n(n+1)/2"]
        self.words = [(i * 420 + rng.uniform(0, 120), rng.uniform(60, 420), w)
                      for i, w in enumerate(words)]

    def draw(self, surface, camera, time, level):
        layers = [self.draw_dots, self.draw_grid, self.draw_digits, self.draw_words,
                  self.draw_circle, self.draw_polygons, self.draw_curves]
        surface.fill(C.WHITE)
        for layer in layers[:level - 1]:
            layer(surface, camera, time)

    def draw_dots(self, surface, camera, time):
        shift = camera * C.UNIT * 0.5 % 96
        for x in range(-1, 15):
            for y in range(7):
                pygame.draw.circle(surface, (205, 209, 217), (x * 96 - shift + 96, y * 96 + 34), 2)

    def draw_grid(self, surface, camera, time):
        shift = camera * C.UNIT * 0.5 % 96
        for x in range(-1, 15):
            px = x * 96 - shift + 96
            pygame.draw.line(surface, C.LIGHT, (px, 0), (px, C.GROUND_Y))
        for y in range(7):
            pygame.draw.line(surface, C.LIGHT, (0, y * 96 + 34), (C.SCREEN_W, y * 96 + 34))

    def draw_digits(self, surface, camera, time):
        for x, y, text, size in self.digits:
            px = (x - camera * C.UNIT * size / 200) % 1600 - 160
            bob = 10 * math.sin(time + x)
            draw_text(surface, text, (px, y + bob), size, (222, 225, 232), True)

    def draw_words(self, surface, camera, time):
        for x, y, text in self.words:
            px = (x - camera * C.UNIT * 0.3) % 2520 - 600
            draw_text(surface, text, (px, y), 30, (196, 203, 216), True)

    def draw_circle(self, surface, camera, time):
        """단위원 위를 도는 점의 높이가 사인 곡선을 그린다."""
        cx, cy, r = 980, 210, 90
        color = (178, 214, 210)
        pygame.draw.circle(surface, color, (cx, cy), r, 2)
        points = [(cx + r + i * 3, cy - r * math.sin(time * 1.5 - i * 0.05)) for i in range(66)]
        end = (cx + r * math.cos(time * 1.5), cy - r * math.sin(time * 1.5))
        pygame.draw.line(surface, color, (cx, cy), end, 2)
        pygame.draw.line(surface, color, end, points[0], 1)
        pygame.draw.lines(surface, color, False, points, 3)

    def draw_polygons(self, surface, camera, time):
        colors = [(250, 214, 226), (214, 226, 252), (253, 230, 200)]
        for i in range(6):
            x = (i * 290 - camera * C.UNIT * 0.4) % 1740 - 200
            y, sides, r = 120 + 70 * (i % 4), 3 + i, 46
            angles = [time * 0.4 + 2 * math.pi * k / sides for k in range(sides)]
            pygame.draw.polygon(surface, colors[i % 3],
                                [(x + r * math.cos(t), y + r * math.sin(t)) for t in angles], 5)

    def draw_curves(self, surface, camera, time):
        """아래쪽을 채우는 알록달록한 물결"""
        for i, color in enumerate([(191, 219, 254), (221, 214, 254), (251, 207, 232)]):
            points = [(x, 470 + 34 * i + 40 * math.sin(x / (110 + 30 * i) + time * (0.7 + 0.3 * i)
                                                      + camera * 0.2)) for x in range(0, 1300, 16)]
            pygame.draw.lines(surface, color, False, points, 6)


# ── 튀는 조각과 떠오르는 글자 ────────────────────
class Effects:
    def __init__(self, sounds):
        self.sounds = sounds
        self.clear()

    def clear(self):
        self.particles, self.texts = [], []
        self.shake = self.red = self.banner_time = self.ring = 0.0
        self.banner, self.ring_pos = ("", ""), (0, 0)

    def handle(self, events, color):
        for kind, x, y, text in events:
            if kind == "hit":
                self.burst(x, y, color, 4)
                self.texts.append([text, x, y + 0.6, 20, color, 0.5])
            elif kind == "kill":
                self.burst(x, y, C.BLACK, 16)
                self.shake = max(self.shake, 4)
            elif kind == "strong":
                self.shake = 9
            elif kind == "hurt":
                self.red, self.shake = 1.0, 12
            elif kind == "pick":
                self.texts.append([text, x, y + 0.8, 24, C.DIGIT, 1.1])
            elif kind == "unlock":
                function = FUNCTIONS[text]
                self.banner = (f"{function.name}  {function.general()}", function.guide)
                self.banner_time, self.ring, self.ring_pos = 4.5, 0.01, (x, y)
                self.burst(x, y, C.FUNCTION_COLORS[text], 50)
        for kind in {event[0] for event in events}:
            self.sounds.play(kind)

    def burst(self, x, y, color, count):
        for _ in range(count):
            angle, speed = random.uniform(0, 2 * math.pi), random.uniform(1, 7)
            self.particles.append([x, y, speed * math.cos(angle), speed * math.sin(angle),
                                   random.uniform(0.25, 0.6), color])

    def update(self, dt):
        self.shake = max(0, self.shake - 30 * dt)
        self.red = max(0, self.red - 2 * dt)
        self.banner_time = max(0, self.banner_time - dt)
        if self.ring:
            self.ring = self.ring + dt if self.ring < 1.2 else 0
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        for t in self.texts:
            t[2] += 1.2 * dt
            t[5] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]
        self.texts = [t for t in self.texts if t[5] > 0]

    def draw(self, surface, view):
        if self.ring:           # 함수를 얻으면 원이 퍼져 나간다
            pygame.draw.circle(surface, C.FUNCTION_COLORS["linear"], view(*self.ring_pos),
                               self.ring * 1100, max(1, int(14 * (1.2 - self.ring))))
        for x, y, _, _, life, color in self.particles:
            pygame.draw.circle(surface, color, view(x, y), 2 + 6 * life)
        for text, x, y, size, color, _ in self.texts:
            draw_text(surface, text, view(x, y), size, color, True, "center")


# ── 게임 화면 ─────────────────────────────
class View:
    """세계 좌표 → 화면 픽셀"""

    def __init__(self, camera, shake):
        self.camera = camera
        self.dx = random.uniform(-shake, shake)
        self.dy = random.uniform(-shake, shake)

    def __call__(self, x, y):
        return ((x - self.camera) * C.UNIT + self.dx, C.GROUND_Y - y * C.UNIT + self.dy)


def draw_world(surface, world, effects, backdrop):
    view = View(world.camera, effects.shake)
    backdrop.draw(surface, world.camera, world.time, len(world.owned))
    draw_ground(surface, world, view)
    draw_path(surface, world, view)
    for item in world.items:
        draw_item(surface, item, view, world.time)
    for enemy in world.enemies:
        draw_enemy(surface, enemy, view)
    for bullet in world.bullets:
        color = C.FUNCTION_COLORS[bullet.function.key]
        strong = bullet.radius > C.BULLET_RADIUS
        pygame.draw.circle(surface, C.DIGIT if strong else color, view(*bullet.pos),
                           bullet.radius * C.UNIT)
    draw_player(surface, world, view)
    effects.draw(surface, view)
    if effects.red:
        shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        shade.fill((*C.DANGER, int(90 * effects.red)))
        surface.blit(shade, (0, 0))
    draw_hud(surface, world)
    if effects.banner_time:
        draw_text(surface, "새 함수!  " + effects.banner[0], (640, 190), 40, bold=True, anchor="center")
        draw_text(surface, effects.banner[1], (640, 236), 22, C.GRAY, anchor="center")


def draw_ground(surface, world, view):
    _, y = view(0, 0)
    pygame.draw.line(surface, C.BLACK, (0, y), (C.SCREEN_W, y), 4)
    # 땅은 수직선(數直線)이다. 눈금의 숫자가 달린 거리와 같다.
    for n in range(math.floor(world.camera), math.ceil(world.camera + C.VIEW_W) + 1):
        x, _ = view(n, 0)
        big = n % 5 == 0
        pygame.draw.line(surface, C.BLACK, (x, y), (x, y + (14 if big else 7)), 2)
        if big:
            draw_text(surface, str(n), (x, y + 16), 16, C.GRAY, anchor="midtop")
    for left, right, height in world.platforms:
        (x1, py), (x2, _) = view(left, height), view(right, height)
        pygame.draw.line(surface, C.BLACK, (x1, py), (x2, py), 6)


def draw_path(surface, world, view):
    """총알이 날아갈 길을 점선으로 미리 보여준다."""
    function, a = world.aim()
    ox, oy = world.muzzle()
    color = C.DIGIT if world.loaded else C.FUNCTION_COLORS[function.key]
    x = 0.0
    for _ in range(60):
        y = oy + function.value(a, x)
        if y < 0:
            break
        pygame.draw.circle(surface, color, view(ox + world.facing * x, y), 3)
        x = advance(function, a, x, 0.4)


def draw_item(surface, item, view, time):
    if item.life < 3 and int(item.life * 8) % 2:
        return                          # 사라지기 직전에는 깜빡인다
    x, y = view(item.x, item.y + 0.08 * math.sin(4 * time + item.x))
    if item.kind == "function":
        pygame.draw.circle(surface, C.WHITE, (x, y), 34 + 3 * math.sin(6 * time))
        pygame.draw.circle(surface, C.FUNCTION_COLORS["cubic"], (x, y), 34 + 3 * math.sin(6 * time), 4)
        draw_text(surface, item.label, (x, y), 24, C.FUNCTION_COLORS["cubic"], True, "center")
        return
    color = C.DIGIT if item.kind == "digit" else C.SCARF
    box = pygame.Rect(0, 0, 42, 42)
    box.center = (x, y)
    pygame.draw.rect(surface, C.WHITE, box, border_radius=9)
    pygame.draw.rect(surface, color, box, 3, border_radius=9)
    draw_text(surface, item.label, (x, y), 28, color, True, "center")


def draw_enemy(surface, enemy, view):
    """숫자 적은 숫자에 팔다리가 달렸고, 기호 적은 아래에 남은 숫자를 적는다."""
    x, y = view(enemy.x, enemy.y)
    r = enemy.radius * C.UNIT
    color = C.DANGER if enemy.flash else C.BLACK
    if enemy.kind != "wave":
        swing = 8 * math.sin(9 * enemy.time)
        for side in (-1, 1):
            pygame.draw.line(surface, color, (x + side * r * 0.35, y + r * 0.55),
                             (x + side * r * 0.35 + side * swing, y + r), 4)
    if enemy.kind == "number":
        draw_text(surface, str(enemy.value), (x, y - 4), 46, color, True, "center")
        for side in (-0.12, 0.2):       # 가는 쪽을 보는 눈
            eye = (x + enemy.direction * r * (0.4 + side), y - r - 4)
            pygame.draw.circle(surface, color, eye, 4)
        return
    size = {"wave": 52, "root": 54, "sum": 84}[enemy.kind]
    draw_text(surface, SYMBOLS[enemy.kind], (x, y - 6), size, color, True, "center")
    draw_text(surface, str(enemy.value), (x, y - r - 18), 24, C.DANGER, True, "center")


def draw_player(surface, world, view):
    """둥근 머리에 파란 목도리를 두른 막대 인간. 팔다리는 사인으로 흔든다."""
    if world.safe and int(world.safe * 14) % 2:
        return                          # 무적 시간에는 깜빡인다
    x, y = view(world.x, world.y)
    face = world.facing
    swing = math.sin(world.time * 14) * 0.7 if world.moving else 0.25
    if not world.on_ground:
        swing = 0.9
    hip, neck = (x, y - 32), (x + 2 * face, y - 60)
    for side in (1, -1):
        angle = side * swing
        knee = (hip[0] + 17 * math.sin(angle), hip[1] + 17 * math.cos(angle))
        foot = (knee[0] + 16 * math.sin(angle * 0.6 - 0.25 * face), min(y, knee[1] + 16))
        pygame.draw.lines(surface, C.BLACK, False, [hip, knee, foot], 6)
    pygame.draw.line(surface, C.BLACK, hip, neck, 7)
    pygame.draw.circle(surface, C.BLACK, (x + 3 * face, y - 71), 12)
    tail = [(neck[0] - face * i * 7, neck[1] + 3 * math.sin(world.time * 10 - i) + i) for i in range(5)]
    pygame.draw.lines(surface, C.SCARF, False, tail, 6)
    mx, my = view(*world.muzzle())
    pygame.draw.line(surface, C.BLACK, (neck[0], neck[1] + 6), (mx - face * 16, my + 4), 5)
    pygame.draw.line(surface, C.BLACK, (mx - face * 22, my), (mx, my), 8)
    pygame.draw.line(surface, C.BLACK, (mx - face * 18, my), (mx - face * 20, my + 10), 6)


def draw_hud(surface, world):
    function, a = world.aim()
    color = C.DIGIT if world.loaded else C.FUNCTION_COLORS[function.key]
    draw_text(surface, function.text(a), (640, 14), 42, color, True, "midtop")
    draw_text(surface, f"{int(world.distance)}칸", (1256, 14), 36, bold=True, anchor="topright")
    draw_text(surface, f"처치 {world.kills}", (1256, 60), 20, C.GRAY, anchor="topright")
    for i in range(C.PLAYER_HP):        # 체력은 선분 한 칸씩
        rect = (24 + i * 34, 24, 28, 14)
        pygame.draw.rect(surface, C.DANGER if i < world.hp else C.LIGHT, rect, border_radius=4)
    draw_digits(surface, world)
    for i, (label, left) in enumerate(world.power.items()):
        y = 112 + i * 34
        draw_text(surface, label, (24, y), 26, C.SCARF, True)
        draw_text(surface, OPERATORS[label], (54, y + 4), 18, C.GRAY)
        pygame.draw.rect(surface, C.SCARF, (190, y + 13, 80 * left / C.OPERATOR_TIME, 8), border_radius=4)
    draw_function_bar(surface, world)


def draw_digits(surface, world):
    for i in range(C.MAX_DIGITS):
        box = pygame.Rect(24 + i * 38, 54, 32, 36)
        has = i < len(world.digits)
        ready = i == 0 and world.loaded
        pygame.draw.rect(surface, C.DIGIT if ready else C.WHITE, box, border_radius=6)
        pygame.draw.rect(surface, C.DIGIT if has else C.LIGHT, box, 2, border_radius=6)
        if has:
            draw_text(surface, str(world.digits[i]), box.center, 24,
                      C.WHITE if ready else C.DIGIT, True, "center")
    if world.digits:
        text = "K: 빼기" if world.loaded else "K: 끼우기"
        draw_text(surface, text, (24 + C.MAX_DIGITS * 38 + 6, 62), 16, C.GRAY)


def draw_function_bar(surface, world):
    for i, key in enumerate(ORDER):
        rect = pygame.Rect(24 + i * 155, 668, 147, 40)
        owned, selected = key in world.owned, key == world.current
        color = C.FUNCTION_COLORS[key]
        pygame.draw.rect(surface, C.WHITE if owned else C.LIGHT, rect, border_radius=8)
        pygame.draw.rect(surface, color if selected else C.LIGHT, rect, 4 if selected else 2, 8)
        draw_text(surface, f"{i + 1}  {FUNCTIONS[key].name if owned else '?'}", rect.center, 18,
                  C.BLACK if owned else C.GRAY, selected, "center")


# ── 시작 화면과 결과 화면 ──────────────────────
KEYS = [("A  D", "움직이기"), ("Space", "점프"), ("J", "발사 (누르고 있으면 연사)"),
        ("W  S", "계수 a 올리기 / 내리기"), ("1 ~ 8", "함수 고르기"),
        ("K", "주운 숫자를 식에 끼우기 (강한 한 발)"), ("P", "잠깐 멈추기")]


def draw_title(surface, best):
    surface.fill(C.WHITE)
    draw_text(surface, "1", (640, 110), 110, bold=True, anchor="center")
    draw_text(surface, "수직선 위의 총잡이", (640, 210), 54, bold=True, anchor="center")
    draw_text(surface, "총구가 원점! 총알은 함수의 그래프를 따라 날아갑니다", (640, 262), 22, C.GRAY,
              anchor="center")
    for i, (key, text) in enumerate(KEYS):
        y = 316 + i * 38
        draw_text(surface, key, (520, y), 24, C.SCARF, True, "topright")
        draw_text(surface, text, (560, y), 24)
    draw_text(surface, "Enter를 눌러 시작", (640, 640), 28, bold=True, anchor="center")
    if best:
        draw_text(surface, f"최고 기록 {best}칸", (640, 684), 20, C.GRAY, anchor="center")


def draw_result(surface, world, best, is_new):
    shade = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    shade.fill((255, 255, 255, 215))
    surface.blit(shade, (0, 0))
    draw_text(surface, f"{int(world.distance)}칸", (640, 210), 96, bold=True, anchor="center")
    draw_text(surface, "새 기록!" if is_new else f"최고 기록 {best}칸", (640, 290), 28,
              C.DANGER if is_new else C.GRAY, True, "center")
    draw_text(surface, f"처치 {world.kills}   ·   얻은 함수 {len(world.owned)}/{len(ORDER)}"
              f"   ·   버틴 시간 {int(world.time)}초", (640, 370), 26, anchor="center")
    draw_text(surface, "Enter를 눌러 다시 하기", (640, 480), 28, bold=True, anchor="center")

"""그리기, 효과음, 마우스 입력. 게임 규칙은 여기서 정하지 않는다."""
import math
import random
import re
from array import array
from functools import lru_cache

import pygame

import config as C
from functions import WEAPONS, clipped
from rewards import UPGRADES

PLOT = pygame.Rect(C.PLOT_LEFT, C.PLOT_TOP, (C.X_MAX - C.X_MIN) * C.UNIT,
                   (C.Y_MAX - C.Y_MIN) * C.UNIT)
PANEL_X = PLOT.right + 30
PANEL_W = C.SCREEN_W - PANEL_X - 24


# ── 좌표 변환 ─────────────────────────────
def to_screen(x, y):
    """수학 좌표 → 화면 픽셀. 화면은 아래로 갈수록 y가 커지므로 뒤집는다."""
    return PLOT.left + (x - C.X_MIN) * C.UNIT, PLOT.top + (C.Y_MAX - y) * C.UNIT


def to_math(px, py):
    return (px - PLOT.left) / C.UNIT + C.X_MIN, C.Y_MAX - (py - PLOT.top) / C.UNIT


# ── 글자 ────────────────────────────────
POWERS = {"²": "2", "³": "3"}


@lru_cache(maxsize=None)
def get_font(size, bold=False):
    """한글 글꼴을 차례로 찾고, 하나도 없으면 기본 글꼴을 쓴다."""
    path = pygame.font.match_font(C.FONT_NAMES, bold=bold)
    if path is None:
        print("한글 글꼴을 찾지 못했습니다. 맑은 고딕이나 나눔고딕을 설치해 주세요.")
    return pygame.font.Font(path, size)


@lru_cache(maxsize=800)
def render(text, size, color, bold=False):
    """글자 그림. 글꼴의 ², ³은 너무 작아서 숫자를 작게 그려 위로 올린다."""
    pieces = [piece for piece in re.split("([²³])", text) if piece]
    font = get_font(size, bold)
    if not any(piece in POWERS for piece in pieces):
        return font.render(text, True, color)
    small = get_font(max(11, int(size * 0.66)), bold)
    images = [small.render(POWERS[p], True, color) if p in POWERS else
              font.render(p, True, color) for p in pieces]
    result = pygame.Surface((sum(i.get_width() for i in images), font.get_height()),
                            pygame.SRCALPHA)
    x = 0
    for image in images:
        result.blit(image, (x, 0))
        x += image.get_width()
    return result


def draw_text(surface, text, pos, size=20, color=C.BLACK, bold=False, anchor="topleft"):
    image = render(text, size, color, bold)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


# ── 마우스로 그래프 끌기 ───────────────────────
class GraphInput:
    """손잡이를 누르고, 끌고, 놓는 동작. 전투와 연습 화면이 함께 쓴다."""

    def __init__(self, weapon):
        self.use(weapon)

    def use(self, weapon):
        self.weapon = weapon
        self.handle = None          # 잡고 있는 손잡이 이름
        self.before = dict(weapon.coefs)

    def press(self, pos):
        """가장 가까운 손잡이를 잡는다."""
        def gap(name):
            return math.dist(to_screen(*handles[name]), pos)
        handles = self.weapon.handles()
        nearest = min(handles, key=gap)
        if gap(nearest) > C.GRAB_RADIUS:
            return False
        px, py = to_screen(*handles[nearest])
        self.handle, self.start = nearest, pos
        self.offset = (px - pos[0], py - pos[1])    # 잡는 순간 튀지 않게
        self.moved = False
        self.before = dict(self.weapon.coefs)
        return True

    def move(self, pos):
        if not self.handle:
            return
        self.moved = self.moved or math.dist(pos, self.start) > C.CLICK_SLOP
        if self.moved:
            self.weapon.drag(self.handle, *to_math(pos[0] + self.offset[0],
                                                   pos[1] + self.offset[1]))

    def release(self):
        """손잡이를 잡고 있다가 놓았으면 True (= 발사)"""
        held, self.handle = self.handle, None
        return held is not None

    def changed(self):
        """잡기 전과 달라진 계수 이름들"""
        return {k for k, v in self.weapon.coefs.items() if v != self.before[k]}


# ── 효과음 (파일 없이 직접 만든다) ─────────────────
class Sounds:
    RATE = 22050

    def __init__(self):
        self.sounds = {}
        if not pygame.mixer.get_init():     # 소리 장치가 없어도 게임은 된다
            return
        self.sounds = {
            "fire": self.make(700, 260, 0.12, 0.25),
            "hit": self.make(320, 200, 0.07, 0.25),
            "kill": self.make(520, 980, 0.12, 0.3),
            "multi": self.make(500, 1500, 0.28, 0.4),
            "degree": self.make(900, 600, 0.18, 0.3),
            "area": self.make(150, 600, 0.75, 0.3),
            "explode": self.make(180, 40, 0.5, 0.6, noise=0.6),
            "boss_full": self.make(240, 60, 0.4, 0.6, noise=0.3),
            "leak": self.make(200, 90, 0.3, 0.5),
        }

    def make(self, start, end, seconds, volume, noise=0.0):
        """진동수가 start에서 end로 변하는 사인파. 소리도 삼각함수다!"""
        count, phase, samples = int(self.RATE * seconds), 0.0, array("h")
        for i in range(count):
            t = i / count
            phase += 2 * math.pi * (start + (end - start) * t) / self.RATE
            wave = (1 - noise) * math.sin(phase) + noise * random.uniform(-1, 1)
            samples.append(int(32000 * volume * wave * (1 - t)))
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def play(self, name):
        if name in self.sounds:
            self.sounds[name].play()


# ── 화면 효과 ─────────────────────────────
class Effects:
    """전투에서 넘어온 사건을 번쩍임, 조각, 떠오르는 글자로 바꾼다."""

    def __init__(self, sounds):
        self.sounds = sounds
        self.clear()

    def clear(self):
        self.particles, self.texts = [], []
        self.flash = self.shake = self.red = 0.0
        self.flash_curve, self.flash_color = [], C.BLACK

    def fire(self, weapon, skill):
        self.flash = 1.0
        self.flash_curve = curve_runs(weapon.value)
        self.flash_color = skill_color(skill) or C.GRAPH_COLORS[weapon.key]

    def handle(self, event, weapon):
        color = C.GRAPH_COLORS[weapon.key]
        pos = (event.x, event.y)
        if event.kind == "fire":
            self.fire(weapon, event.text)
        elif event.kind == "kill":
            self.burst(pos, color, 14)
        elif event.kind in ("hit", "weak"):
            self.burst(pos, C.WEAK if event.kind == "weak" else color, 5)
        elif event.kind == "push" and event.text:
            self.float_text(event.text, pos, 18, C.GRAY)
        elif event.kind == "degree":
            self.float_text(event.text, pos, 26, C.DERIVATIVE if event.value < 0 else C.WEAK, 1.6)
        elif event.kind == "multi":
            self.float_text(event.text, (4, 1.6), min(64, 34 + 3 * int(event.value)), color, 1.1)
            self.shake = max(self.shake, min(12, 2 * event.value))
        elif event.kind == "area":
            self.float_text(event.text, (4, 2.6), 46, C.INTEGRAL, 2.2)
        elif event.kind == "explode":
            self.shake = 12
        elif event.kind in ("boss_full", "boss_part"):
            big = event.kind == "boss_full"
            self.float_text(event.text, pos, 44 if big else 22, C.WEAK)
            if big:
                self.float_text("모든 약점 관통!", (4, 2.3), 48, C.WEAK, 1.3)
                self.shake = 12
        elif event.kind == "phase":
            self.float_text(event.text, (4, 0), 44, C.WEAK, 2.0)
        elif event.kind == "boss_dead":
            self.burst(pos, C.WEAK, 90)
        elif event.kind == "leak":
            self.float_text(event.text, (0.3, event.y), 34, C.WEAK)
            self.red, self.shake = 1.0, 8

    def handle_all(self, events, weapon):
        for event in events:
            self.handle(event, weapon)
        for kind in {event.kind for event in events}:   # 같은 소리는 한 번만
            self.sounds.play(kind)

    def burst(self, pos, color, count):
        for _ in range(count):
            angle, speed = random.uniform(0, 2 * math.pi), random.uniform(0.8, 3.5)
            self.particles.append([*pos, speed * math.cos(angle), speed * math.sin(angle),
                                   random.uniform(0.3, 0.65), color])

    def float_text(self, text, pos, size, color, life=0.9):
        self.texts.append([text, *pos, size, color, life])

    def update(self, dt):
        self.flash = max(0, self.flash - dt * 3.5)
        self.red = max(0, self.red - dt * 2.5)
        self.shake = max(0, self.shake - dt * 30)
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        for t in self.texts:
            t[2] += 0.25 * dt
            t[5] -= dt
        self.particles = [p for p in self.particles if p[4] > 0]
        self.texts = [t for t in self.texts if t[5] > 0]

    def offset(self):
        return tuple(random.uniform(-self.shake, self.shake) for _ in range(2))

    def draw(self, surface, margin):
        if self.flash:
            layer = pygame.Surface(PLOT.size, pygame.SRCALPHA)
            width = int((2 * margin * C.UNIT + 14) * self.flash) + 2
            for run in self.flash_curve:
                local = [(x - PLOT.left, y - PLOT.top) for x, y in run]
                thick_curve(layer, (*self.flash_color, int(150 * self.flash)), local, width)
                thick_curve(layer, (255, 255, 255, int(255 * self.flash)), local, width // 3)
            surface.blit(layer, PLOT)
        for x, y, _, _, life, color in self.particles:
            pygame.draw.circle(surface, color, to_screen(x, y), 2 + 7 * life)
        if self.red:
            shade = pygame.Surface((90, PLOT.height), pygame.SRCALPHA)
            shade.fill((*C.WEAK, int(110 * self.red)))
            surface.blit(shade, PLOT.topleft)

    def draw_texts(self, surface):
        for text, x, y, size, color, _ in self.texts:
            px, py = to_screen(x, y)
            image = render(text, size, color, True)
            rect = image.get_rect(center=(px, py - 34)).clamp(PLOT)
            pad = pygame.Surface(rect.inflate(12, 2).size, pygame.SRCALPHA)
            pad.fill((255, 255, 255, 190))
            surface.blit(pad, rect.inflate(12, 2))
            surface.blit(image, rect)


def skill_color(skill):
    return {"derivative": C.DERIVATIVE, "integral": C.INTEGRAL}.get(skill)


# ── 좌표평면과 그래프 ────────────────────────
def draw_plane(surface):
    pygame.draw.rect(surface, C.WHITE, PLOT)
    for i in range(1, 2 * (C.X_MAX - C.X_MIN), 2):      # 0.5칸마다 더 연한 보조선
        px, _ = to_screen(C.X_MIN + i / 2, 0)
        pygame.draw.line(surface, C.LIGHT, (px, PLOT.top), (px, PLOT.bottom))
    for i in range(1, 2 * (C.Y_MAX - C.Y_MIN), 2):
        _, py = to_screen(0, C.Y_MIN + i / 2)
        pygame.draw.line(surface, C.LIGHT, (PLOT.left, py), (PLOT.right, py))
    for x in range(C.X_MIN, C.X_MAX + 1):
        px, _ = to_screen(x, 0)
        pygame.draw.line(surface, C.GRID, (px, PLOT.top), (px, PLOT.bottom))
        if x:
            draw_text(surface, str(x), (px, to_screen(0, 0)[1] + 4), 14, C.GRAY, anchor="midtop")
    for y in range(C.Y_MIN, C.Y_MAX + 1):
        _, py = to_screen(0, y)
        pygame.draw.line(surface, C.GRID, (PLOT.left, py), (PLOT.right, py))
        draw_text(surface, str(y), (PLOT.left - 9, py), 14, C.GRAY, anchor="midright")
    _, axis = to_screen(0, 0)
    pygame.draw.line(surface, C.BLACK, (PLOT.left, axis), (PLOT.right, axis), 2)
    pygame.draw.line(surface, C.BLACK, PLOT.topleft, PLOT.bottomleft, 5)
    draw_text(surface, "x", (PLOT.right + 6, axis), 18, anchor="midleft")
    draw_text(surface, "y", (PLOT.left, PLOT.top - 2), 18, anchor="midbottom")


def curve_runs(f):
    """그래프를 화면에 보이는 토막들로 나눈다."""
    runs, run = [], []
    for px in range(PLOT.left, PLOT.right + 1, 2):
        x, _ = to_math(px, 0)
        y = f(x)
        if C.Y_MIN - 1 <= y <= C.Y_MAX + 1:
            run.append((px, to_screen(x, y)[1]))
        elif run:
            runs.append(run)
            run = []
    if run:
        runs.append(run)
    return [r for r in runs if len(r) > 1]


def thick_curve(surface, color, points, width):
    """굵은 선은 원을 촘촘히 찍어야 가파른 곳에서도 굵기가 고르다."""
    radius = max(1, width / 2)
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        steps = max(1, int(math.dist((x1, y1), (x2, y2)) / max(1, radius / 2)))
        for i in range(steps):
            t = i / steps
            pygame.draw.circle(surface, color, (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t), radius)


def draw_graph(surface, weapon, color, margin=C.HIT_MARGIN):
    width = 5 + (margin - C.HIT_MARGIN) * C.UNIT
    for run in curve_runs(weapon.value):
        thick_curve(surface, color, run, width)


def draw_handles(surface, weapon, color, held=None):
    for name, point in weapon.handles().items():
        pos = to_screen(*point)
        radius = C.HANDLE_RADIUS + (4 if held == name else 0)
        pygame.draw.circle(surface, C.WHITE, pos, radius + 2)
        pygame.draw.circle(surface, color, pos, radius, 0 if name == "center" else 5)


def draw_area(surface, weapon, progress=1.0, alpha=60):
    """그래프와 x축 사이를 왼쪽부터 progress만큼 칠한다."""
    layer = pygame.Surface(PLOT.size, pygame.SRCALPHA)
    axis = to_screen(0, 0)[1] - PLOT.top
    for px in range(0, int(PLOT.width * progress), 3):
        height = clipped(weapon.value, px / C.UNIT) * C.UNIT
        pygame.draw.rect(layer, (*C.INTEGRAL, alpha),
                         (px, axis - max(0, height), 3, abs(height)))
    surface.blit(layer, PLOT)


# ── 적과 보스 ─────────────────────────────
def draw_enemy(surface, enemy):
    x, y = to_screen(enemy.x, enemy.y)
    r = enemy.radius * C.UNIT
    if enemy.is_function:
        label = render(enemy.text(), 22, C.BLACK, True)
        box = pygame.Rect(0, 0, max(2 * r, label.get_width() + 16), 2 * r - 6)
        box.center = (x, y)
        pygame.draw.rect(surface, C.WHITE, box, border_radius=12)
        pygame.draw.rect(surface, C.BLACK, box, 3, border_radius=12)
        surface.blit(label, label.get_rect(center=box.center))
        return
    if enemy.kind == "circle":
        pygame.draw.circle(surface, C.ENEMY_FILL, (x, y), r)
        pygame.draw.circle(surface, C.ENEMY_LINE, (x, y), r, 3)
    else:
        if enemy.kind == "triangle":        # 왼쪽을 보는 삼각형
            shape = [(x - r, y), (x + r * 0.8, y - r), (x + r * 0.8, y + r)]
        else:
            shape = [(x - r, y - r), (x + r, y - r), (x + r, y + r), (x - r, y + r)]
        pygame.draw.polygon(surface, C.ENEMY_FILL, shape)
        pygame.draw.polygon(surface, C.ENEMY_LINE, shape, 3)
    if enemy.hp < enemy.max_hp:
        draw_bar(surface, (x - r, y - r - 9, 2 * r, 5), enemy.hp / enemy.max_hp, C.ENEMY_LINE)


def draw_boss(surface, boss, time):
    xs, ys = zip(*(to_screen(*p) for p in boss.points))
    body = pygame.Rect(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)).inflate(110, 90)
    pygame.draw.rect(surface, (236, 238, 242), body, border_radius=60)
    pygame.draw.rect(surface, C.ENEMY_LINE, body, 4, border_radius=60)
    pulse = 2 * math.sin(time * 6)
    for point in boss.points:
        pos = to_screen(*point)
        pygame.draw.circle(surface, C.WHITE, pos, C.WEAK_RADIUS * C.UNIT + 6 + pulse)
        pygame.draw.circle(surface, C.WEAK, pos, C.WEAK_RADIUS * C.UNIT + 1 + pulse)


def draw_boss_bar(surface, boss):
    x, y, w = PLOT.centerx - 260, PLOT.bottom - 34, 520
    draw_bar(surface, (x, y, w, 16), boss.hp / boss.max_hp, C.WEAK)
    draw_text(surface, f"{boss.name}  {boss.hp:g}/{boss.max_hp}", (x, y - 4), 18,
              bold=True, anchor="bottomleft")


# ── 식과 오른쪽 상태판 ───────────────────────
def draw_bar(surface, rect, ratio, color):
    rect = pygame.Rect(rect)
    pygame.draw.rect(surface, C.GRID, rect, border_radius=4)
    fill = rect.copy()
    fill.width = int(rect.width * max(0, min(1, ratio)))
    if fill.width:
        pygame.draw.rect(surface, color, fill, border_radius=4)


def draw_formula(surface, weapon, changed=()):
    """현재 식. 바뀐 계수는 색과 밑줄로 강조한다."""
    pieces = [("y = ", None), *weapon.parts()]
    images = [render(text, 48, C.CHANGED if name in changed else C.BLACK, True)
              for text, name in pieces]
    x = PLOT.centerx - sum(image.get_width() for image in images) / 2
    for image, (text, name) in zip(images, pieces):
        surface.blit(image, (x, 12))
        if text and name in changed:
            pygame.draw.line(surface, C.CHANGED, (x, 72), (x + image.get_width(), 72), 4)
        x += image.get_width()
    if hasattr(weapon, "note"):
        draw_text(surface, weapon.note(), (PLOT.centerx, 76), 18, C.GRAY, anchor="midtop")


def draw_panel(surface, battle, weapon):
    x, w, stats = PANEL_X, PANEL_W, battle.stats
    draw_text(surface, f"웨이브 {battle.wave} / 10", (x, 22), 30, bold=True)
    draw_text(surface, f"방어선 체력  {battle.hp}/{C.BASE_HP}", (x, 78), 18)
    draw_bar(surface, (x, 104, w, 14), battle.hp / C.BASE_HP, C.BLACK)
    draw_text(surface, "발사 준비", (x, 128), 18)
    draw_bar(surface, (x, 154, w, 8), 1 - battle.shot_wait / C.SHOT_COOLDOWN, C.GRAY)
    draw_text(surface, "함수 (숫자 키)", (x, 184), 18, C.GRAY)
    for i, key in enumerate(WEAPONS):
        draw_weapon_slot(surface, (x, 212 + i * 58, w, 50), i + 1, WEAPONS[key],
                         key in stats.weapons, key == weapon.key)
    draw_text(surface, "스킬 (쏘기 전에 먼저 고르기)", (x, 462), 18, C.GRAY)
    wait = battle.derivative_wait
    draw_skill_slot(surface, (x, 490, w, 74), "Q  미분", "derivative", battle,
                    f"{wait:.1f}초" if wait else "준비됨", 1 - wait / stats.derivative_cooldown)
    draw_skill_slot(surface, (x, 574, w, 74), "W  적분", "integral", battle,
                    f"{battle.gauge:g}/{stats.gauge_need}", battle.gauge / stats.gauge_need)
    hint = {"derivative": "미분 장전! 함수 적을 노리세요", "integral": "적분 장전! 색칠된 곳이 폭발해요"}
    draw_text(surface, hint.get(battle.skill, "손잡이를 끌고 놓으면 발사!"), (x, 668), 18,
              skill_color(battle.skill) or C.GRAY, bold=True)


def draw_weapon_slot(surface, rect, number, weapon, owned, selected):
    rect = pygame.Rect(rect)
    color = C.GRAPH_COLORS[weapon.key]
    pygame.draw.rect(surface, C.WHITE if owned else C.LIGHT, rect, border_radius=8)
    pygame.draw.rect(surface, color if selected else C.GRID, rect, 4 if selected else 2, 8)
    ink = C.BLACK if owned else (175, 179, 186)
    draw_text(surface, f"{number}  {weapon.name if owned else '잠김'}", (rect.x + 14, rect.y + 4),
              18, ink, bold=True)
    if owned:
        draw_text(surface, weapon.general, (rect.x + 36, rect.y + 27), 15, C.GRAY)


def draw_skill_slot(surface, rect, title, skill, battle, status, ratio):
    rect = pygame.Rect(rect)
    owned, color = skill in battle.stats.skills, skill_color(skill)
    selected = battle.skill == skill
    pygame.draw.rect(surface, C.WHITE if owned else C.LIGHT, rect, border_radius=8)
    pygame.draw.rect(surface, color if selected else C.GRID, rect, 4 if selected else 2, 8)
    draw_text(surface, title if owned else "잠김", (rect.x + 14, rect.y + 10), 20,
              C.BLACK if owned else (175, 179, 186), bold=True)
    if owned:
        draw_text(surface, status, (rect.right - 14, rect.y + 12), 17, C.GRAY, anchor="topright")
        draw_bar(surface, (rect.x + 14, rect.y + 48, rect.width - 28, 10), ratio, color)


def draw_battle(surface, battle, control, effects, changed):
    """전투 화면 전체"""
    weapon = control.weapon
    surface.fill(C.WHITE)
    draw_plane(surface)
    surface.set_clip(PLOT)
    if battle.boss and battle.boss.alive:
        draw_boss(surface, battle.boss, battle.time)
    if battle.explosion:
        done = 1 - battle.explosion["left"] / C.INTEGRAL_FILL_TIME
        draw_area(surface, battle.explosion["weapon"], done, 130)
    elif battle.skill == "integral":
        draw_area(surface, weapon)
    color = skill_color(battle.skill) or C.GRAPH_COLORS[weapon.key]
    draw_graph(surface, weapon, color, battle.stats.margin)
    for enemy in battle.enemies:
        draw_enemy(surface, enemy)
    effects.draw(surface, battle.stats.margin)
    if battle.boss and battle.boss.alive:
        draw_boss_bar(surface, battle.boss)
    effects.draw_texts(surface)
    surface.set_clip(None)
    shake_plot(surface, effects)
    # 적에게 가려지거나 y축에서 반쪽만 보이지 않게 마지막에 그린다.
    draw_handles(surface, weapon, color, control.handle)
    draw_formula(surface, weapon, changed)
    draw_panel(surface, battle, weapon)


def shake_plot(surface, effects):
    if effects.shake:
        picture = surface.subsurface(PLOT).copy()
        dx, dy = effects.offset()
        surface.set_clip(PLOT)
        surface.blit(picture, (PLOT.left + dx, PLOT.top + dy))
        surface.set_clip(None)


# ── 그 밖의 화면 ───────────────────────────
NEXT_BUTTON = pygame.Rect(PANEL_X, 660, PANEL_W, 64)
CENTER_BUTTON = pygame.Rect(C.SCREEN_W // 2 - 150, 660, 300, 64)


def draw_button(surface, rect, text):
    pygame.draw.rect(surface, C.BLACK, rect, border_radius=10)
    draw_text(surface, text, rect.center, 24, C.WHITE, True, "center")


def draw_title(surface, nickname):
    surface.fill(C.WHITE)
    cx = C.SCREEN_W // 2
    for x in range(0, C.SCREEN_W, 54):
        pygame.draw.line(surface, C.LIGHT, (x, 0), (x, C.SCREEN_H))
    for y in range(0, C.SCREEN_H, 54):
        pygame.draw.line(surface, C.LIGHT, (0, y), (C.SCREEN_W, y))
    points = [(x, 120 + (x - cx) ** 2 / 900) for x in range(cx - 520, cx + 521, 2)]
    thick_curve(surface, C.GRAPH_COLORS["quadratic"], points, 6)
    draw_text(surface, "그래프 방어선", (cx, 250), 72, bold=True, anchor="center")
    draw_text(surface, "함수 그래프를 끌어 조준하고, 놓아서 쏘고, y축을 지키세요!", (cx, 330), 24,
              C.GRAY, anchor="center")
    draw_text(surface, "별명 (실명은 쓰지 마세요)", (cx, 440), 20, C.GRAY, anchor="center")
    box = pygame.Rect(cx - 180, 460, 360, 56)
    pygame.draw.rect(surface, C.WHITE, box, border_radius=8)
    pygame.draw.rect(surface, C.BLACK, box, 2, border_radius=8)
    if nickname:
        draw_text(surface, nickname, box.center, 26, anchor="center")
    else:
        draw_text(surface, C.DEFAULT_NICKNAME, box.center, 26, (190, 193, 200), anchor="center")
    draw_button(surface, CENTER_BUTTON, "시작")


def draw_learn(surface, control, effects, changed):
    """새 함수 설명과 직접 끌어 보는 화면"""
    weapon = control.weapon
    surface.fill(C.WHITE)
    draw_plane(surface)
    surface.set_clip(PLOT)
    color = C.GRAPH_COLORS[weapon.key]
    draw_graph(surface, weapon, color)
    effects.draw(surface, C.HIT_MARGIN)
    surface.set_clip(None)
    draw_handles(surface, weapon, color, control.handle)
    draw_formula(surface, weapon, changed)
    draw_text(surface, "새 함수!", (PANEL_X, 30), 22, C.GRAY)
    draw_text(surface, weapon.name, (PANEL_X, 58), 38, bold=True)
    draw_text(surface, f"y = {weapon.general}", (PANEL_X, 118), 22, C.GRAPH_COLORS[weapon.key], True)
    y = 180
    for line in weapon.guide:
        y = draw_wrapped(surface, line, PANEL_X, y, PANEL_W) + 16
    draw_wrapped(surface, "지금 손잡이를 직접 끌어 보세요!", PANEL_X, y + 10, PANEL_W, C.CHANGED)
    draw_button(surface, NEXT_BUTTON, "전투 시작")


def draw_wrapped(surface, text, x, y, width, color=C.BLACK, size=20):
    """폭에 맞춰 단어 단위로 줄을 바꾸고, 다음 줄의 y를 돌려준다."""
    line = ""
    for word in text.split(" "):
        trial = f"{line} {word}".strip()
        if line and get_font(size).size(trial)[0] > width:
            draw_text(surface, line, (x, y), size, color)
            line, y = word, y + size + 9
        else:
            line = trial
    draw_text(surface, line, (x, y), size, color)
    return y + size + 9


def draw_card(surface, title, lines, color):
    """스킬 설명 화면"""
    surface.fill(C.WHITE)
    cx = C.SCREEN_W // 2
    draw_text(surface, "새 스킬!", (cx, 170), 26, C.GRAY, anchor="center")
    draw_text(surface, title, (cx, 235), 56, color, True, "center")
    for i, line in enumerate(lines):
        draw_text(surface, line, (cx, 350 + i * 58), 26, anchor="center")
    draw_button(surface, CENTER_BUTTON, "다음 웨이브")


def upgrade_rects():
    return [pygame.Rect(110 + i * 360, 270, 340, 260) for i in range(3)]


def draw_upgrades(surface, choices, mouse):
    surface.fill(C.WHITE)
    draw_text(surface, "강화를 하나 고르세요", (C.SCREEN_W // 2, 150), 46, bold=True, anchor="center")
    for i, (rect, key) in enumerate(zip(upgrade_rects(), choices)):
        title, text = UPGRADES[key][:2]
        hover = rect.collidepoint(mouse)
        pygame.draw.rect(surface, C.LIGHT if hover else C.WHITE, rect, border_radius=14)
        pygame.draw.rect(surface, C.BLACK if hover else C.GRAY, rect, 4 if hover else 2, 14)
        draw_text(surface, str(i + 1), (rect.x + 20, rect.y + 16), 22, C.GRAY)
        draw_text(surface, title, (rect.centerx, rect.y + 80), 32, bold=True, anchor="center")
        draw_wrapped(surface, text, rect.x + 28, rect.y + 135, rect.width - 56)


def draw_result(surface, won, wave, log, saved):
    surface.fill(C.WHITE)
    title = "승리! y축을 지켜냈다" if won else f"웨이브 {wave}에서 방어선이 무너졌다"
    draw_text(surface, title, (C.SCREEN_W // 2, 80), 46, bold=True, anchor="center")
    draw_text(surface, "플레이 분석", (C.SCREEN_W // 2, 140), 24, C.GRAY, anchor="center")
    draw_text(surface, "함수별 사용 횟수와 명중률", (110, 190), 22, bold=True)
    most = max(1, *log.shots.values())
    for i, (key, weapon) in enumerate(WEAPONS.items()):
        y = 240 + i * 88
        shots = log.shots[key]
        rate = f"명중률 {log.accuracy(key):.0f}%" if shots else "명중률 -"
        draw_text(surface, weapon.name, (110, y), 22)
        draw_text(surface, f"{shots}회 · {rate}", (590, y), 20, C.GRAY, anchor="topright")
        draw_bar(surface, (110, y + 36, 480, 16), shots / most, C.GRAPH_COLORS[key])
    for i, (name, value) in enumerate(log.summary()):
        y = 200 + i * 80
        draw_text(surface, name, (700, y), 20, C.GRAY)
        draw_text(surface, value, (700, y + 26), 30, bold=True)
    message = f"기록 저장: {C.RECORD_FILE}" if saved else "기록 파일을 저장하지 못했어요 (엑셀에서 열려 있나요?)"
    draw_text(surface, message, (C.SCREEN_W // 2, 630), 18, C.GRAY, anchor="center")
    draw_button(surface, CENTER_BUTTON, "처음으로")

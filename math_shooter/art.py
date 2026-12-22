"""글꼴, 글자 그림, 관절 계산 같은 그리기 도구"""
import math
import random
from functools import lru_cache
from pathlib import Path

import pygame

import config as C

FONT_DIR = Path(__file__).resolve().parent / "fonts"
FONTS = {"math": "GFSDidot-Regular.ttf", "title": "BlackHanSans-Regular.ttf",
         "body": "IBMPlexSansKR-Medium.ttf"}


# ── 글자 ────────────────────────────────
@lru_cache(maxsize=None)
def get_font(name, size):
    return pygame.font.Font(str(FONT_DIR / FONTS[name]), size)


@lru_cache(maxsize=1200)
def render(text, name, size, color=C.WHITE, weight=0):
    """글자 그림. weight만큼 조금씩 밀어 겹쳐 찍어 굵게 만든다."""
    image = get_font(name, size).render(text, True, color)
    if not weight:
        return image
    result = pygame.Surface((image.get_width() + 2 * weight, image.get_height() + 2 * weight),
                            pygame.SRCALPHA)
    for dx in range(2 * weight + 1):
        for dy in range(2 * weight + 1):
            result.blit(image, (dx, dy))
    return result.subsurface(result.get_bounding_rect()).copy()


def draw_text(surface, text, pos, name="body", size=20, color=C.WHITE, anchor="topleft", alpha=255):
    image = render(text, name, size, color)
    rect = image.get_rect(**{anchor: pos})
    if alpha < 255:
        image = image.copy()
        image.set_alpha(max(0, int(alpha)))
    surface.blit(image, rect)
    return rect


def draw_scaled(surface, image, center, sx=1.0, sy=1.0, angle=0.0, alpha=255):
    """늘이고 찌그러뜨리고 돌려서 그린다."""
    if sx != 1 or sy != 1:
        size = (max(1, int(image.get_width() * sx)), max(1, int(image.get_height() * sy)))
        image = pygame.transform.smoothscale(image, size)
    if angle:
        image = pygame.transform.rotozoom(image, angle, 1)
    if alpha < 255:                     # 투명도는 돌린 뒤에 줘야 사라지지 않는다
        image = image.copy()
        image.set_alpha(alpha)
    surface.blit(image, image.get_rect(center=center))


@lru_cache(maxsize=300)
def shatter(text, size, color):
    """글자 그림을 삼각형 조각으로 자른다. (조각 그림, 중심에서의 위치) 목록"""
    image = render(text, "math", size, color, 1)
    w, h = image.get_size()
    rng = random.Random(text)
    columns, rows = max(2, round(w / 22)), max(2, round(h / 22))
    # 격자점을 조금씩 흔들어 조각 모양이 제각각이 되게 한다.
    grid = {(i, j): (w * i / columns + (rng.uniform(-6, 6) if 0 < i < columns else 0),
                     h * j / rows + (rng.uniform(-6, 6) if 0 < j < rows else 0))
            for i in range(columns + 1) for j in range(rows + 1)}
    pieces = []
    for i in range(columns):
        for j in range(rows):
            a, b, c, d = grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]
            for corners in ((a, b, c), (a, c, d)):
                mask = pygame.Surface((w, h), pygame.SRCALPHA)
                pygame.draw.polygon(mask, (255, 255, 255, 255), corners)
                mask.blit(image, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                box = mask.get_bounding_rect()
                if box.w * box.h > 12:
                    pieces.append((mask.subsurface(box).copy(),
                                   (box.centerx - w / 2, box.centery - h / 2)))
    return pieces


# ── 관절 ────────────────────────────────
def bend(start, end, upper, lower, way):
    """두 뼈로 이어진 팔다리의 관절 위치를 코사인 법칙으로 구한다.

    세 변의 길이를 알면 각을 알 수 있다: cos A = (b² + c² - a²) / 2bc
    way가 1이냐 -1이냐에 따라 앞이나 뒤로 굽는다.
    """
    dx, dy = end[0] - start[0], end[1] - start[1]
    gap = max(0.001, min(math.hypot(dx, dy), upper + lower - 0.001))
    cos = (upper ** 2 + gap ** 2 - lower ** 2) / (2 * upper * gap)
    angle = math.atan2(dy, dx) + way * math.acos(max(-1, min(1, cos)))
    return start[0] + upper * math.cos(angle), start[1] + upper * math.sin(angle)


class Pen:
    """3배 크기로 그린 뒤 줄여서 매끈한 선을 얻는다. 좌표는 기준점에서 잰 픽셀."""
    SCALE = 3

    def __init__(self, size, origin):
        self.size, self.origin = size, origin
        self.surface = pygame.Surface((size[0] * 3, size[1] * 3), pygame.SRCALPHA)

    def at(self, p):
        return (p[0] + self.origin[0]) * self.SCALE, (p[1] + self.origin[1]) * self.SCALE

    def dot(self, p, radius, color):
        pygame.draw.circle(self.surface, color, self.at(p), radius * self.SCALE)

    def line(self, points, width, color, end_width=None):
        """끝이 둥근 굵은 선. end_width를 주면 끝으로 갈수록 가늘어진다."""
        end_width = width if end_width is None else end_width
        count = max(1, len(points) - 1)
        for i, (a, b) in enumerate(zip(points, points[1:])):
            wa = width + (end_width - width) * i / count
            wb = width + (end_width - width) * (i + 1) / count
            length = math.dist(a, b)
            self.dot(a, wa / 2, color)
            self.dot(b, wb / 2, color)
            if length > 0.01:
                nx, ny = -(b[1] - a[1]) / length / 2, (b[0] - a[0]) / length / 2
                shape = [(a[0] + nx * wa, a[1] + ny * wa), (b[0] + nx * wb, b[1] + ny * wb),
                         (b[0] - nx * wb, b[1] - ny * wb), (a[0] - nx * wa, a[1] - ny * wa)]
                pygame.draw.polygon(self.surface, color, [self.at(p) for p in shape])

    def stamp(self, surface, pos):
        image = pygame.transform.smoothscale(self.surface, self.size)
        surface.blit(image, (pos[0] - self.origin[0], pos[1] - self.origin[1]))


def ease_out(t):
    """빠르게 나와서 천천히 멈추는 움직임"""
    return 1 - (1 - max(0, min(1, t))) ** 3


# ── 화면 전체 효과 ───────────────────────────
class Lens:
    """빛 번짐, 가장자리 어둠, 필름 입자"""

    def __init__(self):
        size = (C.SCREEN_W, C.SCREEN_H)
        self.big = pygame.Surface(size)
        small = pygame.Surface((64, 36))
        for x in range(64):
            for y in range(36):
                far = math.hypot((x - 31.5) / 32, (y - 17.5) / 18)
                small.set_at((x, y), (int(255 * max(0, min(1, 1.28 - 0.42 * far ** 2))),) * 3)
        self.dark = pygame.transform.smoothscale(small, size)
        self.grains = [self.make_grain(seed) for seed in range(4)]
        self.frame = 0

    @staticmethod
    def make_grain(seed):
        noise = random.Random(seed).randbytes(640 * 360)
        # 밝기 0~7의 아주 약한 잡음
        gray = bytes(v for b in noise for v in (b // 32,) * 3)
        image = pygame.image.frombuffer(gray, (640, 360), "RGB")
        # convert: 화면과 같은 형식으로 바꿔 두면 겹쳐 그리기가 훨씬 빠르다.
        return pygame.transform.scale(image, (C.SCREEN_W, C.SCREEN_H)).convert()

    def darken(self, surface):
        """가장자리를 어둡게. 상태 표시를 그리기 전에 불러야 글자가 흐려지지 않는다."""
        surface.blit(self.dark, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    def glow(self, surface):
        if C.BLOOM:
            half = pygame.transform.smoothscale(surface, (320, 180))
            tiny = pygame.transform.smoothscale(half, (80, 45))
            tiny.fill((C.BLOOM,) * 3, special_flags=pygame.BLEND_RGB_MULT)
            pygame.transform.smoothscale(tiny, (C.SCREEN_W, C.SCREEN_H), self.big)
            surface.blit(self.big, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        if C.GRAIN:
            self.frame += 1
            surface.blit(self.grains[self.frame // 3 % 4], (0, 0), special_flags=pygame.BLEND_RGB_ADD)

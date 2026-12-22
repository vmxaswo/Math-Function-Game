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


@lru_cache(maxsize=1200)
def outlined(text, name, size, color=C.WHITE, weight=0, edge=3):
    """반대색 테두리를 두른 글자. 배경의 점이나 다른 흰 물체와 겹쳐도 또렷하다."""
    front = render(text, name, size, color, weight)
    w, h = front.get_size()
    result = pygame.Surface((w + 2 * edge, h + 2 * edge), pygame.SRCALPHA)
    back = render(text, name, size, C.BLACK if color == C.WHITE else C.WHITE, weight)
    for i in range(16):
        angle = math.pi * i / 8
        result.blit(back, (edge + edge * math.cos(angle), edge + edge * math.sin(angle)))
    result.blit(front, (edge, edge))
    # 투명한 픽셀에 숨은 색이 남으면 돌릴 때 회색 실선이 생긴다. 테두리 색으로 통일한다.
    shape = pygame.mask.from_surface(result, 0)
    clean = pygame.Surface(result.get_size(), pygame.SRCALPHA)
    clean.fill((*(C.BLACK if color == C.WHITE else C.WHITE), 0))
    shape.to_surface(clean, setsurface=result, unsetcolor=None)
    result = clean
    return result


def draw_text(surface, text, pos, name="body", size=20, color=C.WHITE, anchor="topleft"):
    image = render(text, name, size, color)
    rect = image.get_rect(**{anchor: pos})
    surface.blit(image, rect)
    return rect


def draw_label(surface, text, pos, name="body", size=20, anchor="topleft", pad=(8, 1)):
    """흰 네모에 검은 글자. 고른 것이나 눌러야 할 것을 눈에 띄게 한다."""
    image = render(text, name, size, C.BLACK)
    box = image.get_rect().inflate(2 * pad[0], 2 * pad[1])
    setattr(box, anchor, pos)
    pygame.draw.rect(surface, C.WHITE, box)
    surface.blit(image, image.get_rect(center=box.center))
    return box


def draw_scaled(surface, image, center, sx=1.0, sy=1.0, angle=0.0):
    """늘이고 찌그러뜨리고 돌려서 그린다."""
    if sx != 1 or sy != 1:
        size = (max(1, int(image.get_width() * sx)), max(1, int(image.get_height() * sy)))
        image = pygame.transform.smoothscale(image, size)
    if angle:
        image = pygame.transform.rotozoom(image, angle, 1)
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
    """3배 크기로 그린 뒤 줄여서 매끈한 선을 얻는다. 좌표는 기준점에서 잰 픽셀.

    먼저 검은 테두리를 모두 그리고 그 위에 본래 색을 그려, 배경과 섞이지 않게 한다.
    """
    SCALE, EDGE = 3, 3

    def __init__(self, size, origin):
        self.size, self.origin = size, origin
        self.strokes = []

    def dot(self, p, radius, color):
        self.strokes.append(([p], radius * 2, radius * 2, color))

    def line(self, points, width, color, end_width=None):
        """끝이 둥근 굵은 선. end_width를 주면 끝으로 갈수록 가늘어진다."""
        self.strokes.append((points, width, width if end_width is None else end_width, color))

    def stamp(self, surface, pos):
        big = pygame.Surface((self.size[0] * self.SCALE, self.size[1] * self.SCALE), pygame.SRCALPHA)
        for points, start, end, _ in self.strokes:
            self._draw(big, points, start + 2 * self.EDGE, end + 2 * self.EDGE, C.BLACK)
        for points, start, end, color in self.strokes:
            self._draw(big, points, start, end, color)
        image = pygame.transform.smoothscale(big, self.size)
        surface.blit(image, (pos[0] - self.origin[0], pos[1] - self.origin[1]))

    def _draw(self, big, points, start, end, color):
        k, (ox, oy) = self.SCALE, self.origin
        points = [((x + ox) * k, (y + oy) * k) for x, y in points]
        count = max(1, len(points) - 1)
        widths = [k * (start + (end - start) * i / count) for i in range(len(points))]
        for p, w in zip(points, widths):
            pygame.draw.circle(big, color, p, w / 2)
        for a, b, wa, wb in zip(points, points[1:], widths, widths[1:]):
            length = math.dist(a, b)
            if length > 0.01:
                nx, ny = -(b[1] - a[1]) / length / 2, (b[0] - a[0]) / length / 2
                pygame.draw.polygon(big, color, [
                    (a[0] + nx * wa, a[1] + ny * wa), (b[0] + nx * wb, b[1] + ny * wb),
                    (b[0] - nx * wb, b[1] - ny * wb), (a[0] - nx * wa, a[1] - ny * wa)])


def ease_out(t):
    """빠르게 나와서 천천히 멈추는 움직임"""
    return 1 - (1 - max(0, min(1, t))) ** 3


# ── 회색을 흰 점과 검은 점으로 바꾸기 ────────────────
class Dither:
    """어두운 회색 그림을 '드문드문 찍힌 흰 점'으로 바꾼다. (순서 디더링)

    4×4 칸마다 서로 다른 기준값을 두고, 밝기가 기준보다 크면 흰 점, 아니면 검은 점을 찍는다.
    그래서 밝기가 곧 흰 점의 비율이 된다.
    """
    ORDER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
    BRIGHTEST = 120             # 배경에서 쓰는 가장 밝은 값

    def __init__(self):
        self.size = (C.SCREEN_W // 2, C.SCREEN_H // 2)
        self.small = pygame.Surface(self.size)
        self.limits = pygame.Surface(self.size)
        for x in range(self.size[0]):
            for y in range(self.size[1]):
                limit = int((self.ORDER[y % 4][x % 4] + 0.5) / 16 * self.BRIGHTEST)
                self.limits.set_at((x, y), (limit,) * 3)

    def apply(self, surface):
        pygame.transform.scale(surface, self.size, self.small)
        # 기준값을 빼면 어두운 곳은 0이 되고, 남은 값을 거듭 두 배 하면 모두 255가 된다.
        self.small.blit(self.limits, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
        for _ in range(8):
            self.small.blit(self.small.copy(), (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        pygame.transform.scale(self.small, (C.SCREEN_W, C.SCREEN_H), surface)

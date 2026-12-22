"""배경 연출. 함수를 얻을 때마다 검은 공간에 한 겹씩 쌓인다. 회색으로 그린 뒤 흰 점과 검은 점으로 바꾼다."""
import math
import random

import pygame

import config as C
from art import Dither, render


def gray(level):
    """마지막에 흰 점의 밀도로 바뀔 밝기"""
    return (level, level, level)


class Backdrop:
    def __init__(self):
        self.dither = Dither()
        rng = random.Random(11)
        self.numerals = [(i * 520 + rng.uniform(0, 140), rng.uniform(20, 260), digit, size) for i, (digit, size)
                         in enumerate((("3", 300), ("8", 380), ("2", 260), ("5", 420), ("7", 300)))]
        self.words = [(i * 900 + rng.uniform(0, 200), rng.uniform(110, 330), word) for i, word in
                      enumerate(["a² + b² = c²", "x = (−b ± √D) / 2a", "sin²θ + cos²θ = 1",
                                 "log ab = log a + log b", "1 + 2 + 3 + … + n = n(n + 1) / 2"])]

    def draw(self, surface, camera, time, level):
        surface.fill(C.BLACK)
        # 뒤에 있는 것부터 그린다. (필요한 단계, 그리는 함수)
        for need, layer in ((8, self.rays), (3, self.big_numerals), (5, self.unit_circle),
                            (6, self.solids), (4, self.formulas), (7, self.waves)):
            if level >= need:
                layer(surface, camera * C.UNIT, time)
        if level > 1:
            self.dither.apply(surface)
            self.grid_dots(surface, camera * C.UNIT)

    def grid_dots(self, surface, shift):
        """모눈의 교차점"""
        for i in range(12):
            for j in range(5):
                surface.fill(C.WHITE, ((i * 128 - shift * 0.35) % 1536 - 64, 60 + j * 128, 3, 3))

    def big_numerals(self, surface, shift, time):
        for x, y, text, size in self.numerals:
            px = (x - shift * size / 2200) % 2600 - 400
            surface.blit(render(text, "math", size, gray(20)), (px, y + 8 * math.sin(time * 0.4 + x)))

    def formulas(self, surface, shift, time):
        for x, y, text in self.words:
            image = render(text, "math", 68, gray(62), 1)
            surface.blit(image, ((x - shift * 0.25) % 4700 - 1100, y))

    def unit_circle(self, surface, shift, time):
        """단위원을 도는 점의 높이가 사인 곡선이 된다."""
        cx, cy, r = 300, 300, 210
        angle = time * 0.9
        end = (cx + r * math.cos(angle), cy - r * math.sin(angle))
        points = [(cx + r + i * 8, cy - r * math.sin(angle - i * 0.05)) for i in range(100)]
        pygame.draw.circle(surface, gray(38), (cx, cy), r, 2)
        pygame.draw.aaline(surface, gray(60), (cx, cy), end)
        pygame.draw.aaline(surface, gray(34), end, points[0])
        pygame.draw.lines(surface, gray(42), False, points, 2)
        pygame.draw.circle(surface, gray(96), end, 5)

    def solids(self, surface, shift, time):
        """회전하는 정육면체와 정팔면체의 뼈대. 3차원 좌표를 돌린 뒤 평면에 비춘다."""
        cube = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        octa = [(1.5, 0, 0), (-1.5, 0, 0), (0, 1.5, 0), (0, -1.5, 0), (0, 0, 1.5), (0, 0, -1.5)]
        for i, (shape, edge) in enumerate(((cube, 2.01), (octa, 2.13), (cube, 2.01))):
            cx = (i * 640 + 900 - shift * 0.18) % 1920 - 300
            self.wireframe(surface, shape, edge, cx, 170 + 90 * i, 74, time * 0.5 + i)

    @staticmethod
    def wireframe(surface, shape, edge, cx, cy, size, angle):
        cos, sin = math.cos(angle), math.sin(angle)
        cos2, sin2 = math.cos(angle * 0.7), math.sin(angle * 0.7)
        flat = []
        for x, y, z in shape:
            x, z = x * cos - z * sin, x * sin + z * cos
            y, z = y * cos2 - z * sin2, y * sin2 + z * cos2
            scale = size * 4 / (4 + z)                  # 멀수록 작게
            flat.append((cx + x * scale, cy + y * scale))
        for i in range(len(shape)):
            for j in range(i):
                if math.dist(shape[i], shape[j]) < edge:
                    pygame.draw.aaline(surface, gray(66), flat[i], flat[j])

    def waves(self, surface, shift, time):
        """지평선의 산맥은 사인 여러 개를 더한 곡선이다."""
        for depth, (height, level, speed) in enumerate(((150, 0, 0.12), (100, 5, 0.22), (55, 5, 0.38))):
            points = [(0, C.GROUND_Y)]
            for px in range(0, C.SCREEN_W + 21, 20):
                x = (px + shift * speed) / 100 + depth * 7
                y = math.sin(x * 0.9) + 0.6 * math.sin(x * 1.7 + 1) + 0.35 * math.sin(x * 3.9 + time * 0.5)
                points.append((px, C.GROUND_Y - height - 26 * y))
            points.append((C.SCREEN_W, C.GROUND_Y))
            pygame.draw.polygon(surface, gray(level), points)
            pygame.draw.lines(surface, gray(70), False, points[1:-1], 2)

    def rays(self, surface, shift, time):
        """소실점에서 퍼지는 선"""
        for i in range(36):
            angle = 2 * math.pi * i / 36 + time * 0.05
            near = 90 + 60 * math.sin(time * 1.3 + i * 2.4)
            pygame.draw.aaline(surface, gray(34), (640 + near * math.cos(angle), 300 + near * math.sin(angle)),
                               (640 + 900 * math.cos(angle), 300 + 900 * math.sin(angle)))

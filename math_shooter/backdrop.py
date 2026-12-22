"""배경 연출. 함수를 얻을 때마다 검은 공간에 그림이 하나씩 늘어난다.

달릴 때 어지럽지 않도록 가는 선으로만 그리고, 모든 그림이 같은 속도로 천천히 흐른다.
"""
import math

import pygame

import config as C
from art import outlined

SPEED = 0.08            # 땅이 움직이는 속도에 대한 비율
LENGTH = 3000           # 이만큼 지나면 같은 그림이 다시 나온다


class Backdrop:
    def draw(self, surface, camera, time, level):
        surface.fill(C.BLACK)
        shift = camera * C.UNIT * SPEED

        def place(x):
            """그림의 자리 → 화면의 x좌표. 왼쪽으로 나가면 오른쪽 끝에서 다시 들어온다."""
            return (x - shift) % LENGTH - 700

        # (필요한 단계, 그리는 함수). 그림끼리 겹치지 않게 자리를 나눠 두었다.
        for need, picture in ((2, self.dots), (3, self.parabolas), (4, self.formulas),
                              (5, self.unit_circle), (6, self.solids), (7, self.tangent), (8, self.horizon),
                              (9, self.spiral)):
            if level >= need:
                picture(surface, place, time)

    def dots(self, surface, place, time):
        """모눈의 교차점"""
        for i in range(20):
            for y in (130, 280, 430):
                surface.fill(C.WHITE, (place(i * 150), y, 2, 2))

    def parabolas(self, surface, place, time):
        """y = ax²에서 a만 바꾼 포물선들. 배경에 큰 숫자를 두면 적과 헷갈린다."""
        for x in (800, 2295):
            for a in (0.6, 1, 2, 5):
                wide = math.sqrt(2.2 / a)
                points = [(place(x) + 75 * wide * i / 16, 400 - 100 * a * (wide * i / 16) ** 2)
                          for i in range(-16, 17)]
                pygame.draw.aalines(surface, C.WHITE, False, points)

    def formulas(self, surface, place, time):
        for x, y, text in ((960, 150, "a² + b² = c²"), (2440, 150, "sin²θ + cos²θ = 1")):
            surface.blit(outlined(text, "math", 44, C.BLACK, edge=1), (place(x), y))

    def unit_circle(self, surface, place, time):
        """단위원을 도는 점의 높이가 사인 곡선이 된다."""
        cx, cy, r = place(1450), 290, 100
        angle = time * 0.7
        end = (cx + r * math.cos(angle), cy - r * math.sin(angle))
        wave = [(cx + r + 30 + i * 5, cy - r * math.sin(angle - i * 0.06)) for i in range(60)]
        circle = [(cx + r * math.cos(i * math.pi / 40), cy + r * math.sin(i * math.pi / 40))
                  for i in range(80)]
        pygame.draw.aalines(surface, C.WHITE, True, circle)
        pygame.draw.aalines(surface, C.WHITE, False, wave)
        pygame.draw.aaline(surface, C.WHITE, (cx, cy), end)
        pygame.draw.circle(surface, C.WHITE, end, 4)

    def tangent(self, surface, place, time):
        """원에 세운 접선. 반지름을 늘여 만나는 높이가 tan θ 이다."""
        cx, cy, r = place(1450), 290, 100
        height = r * math.tan(time * 0.7)
        if abs(height) < 1.7 * r:               # 점근선 근처에서는 화면 밖으로 나간다
            top = (cx + r, cy - height)
            pygame.draw.aaline(surface, C.WHITE, (cx, cy), top)
            pygame.draw.line(surface, C.WHITE, (cx + r, cy), top, 3)

    def solids(self, surface, place, time):
        """천천히 도는 정육면체. 3차원 좌표를 돌린 뒤 평면에 비춘다."""
        cube = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        cos, sin = math.cos(time * 0.3), math.sin(time * 0.3)
        cx, flat = place(2060), []
        for x, y, z in cube:
            x, z = x * cos - z * sin, x * sin + z * cos
            y, z = y * 0.9 - z * 0.43, y * 0.43 + z * 0.9       # 살짝 내려다본다
            scale = 60 * 5 / (5 + z)                            # 멀수록 작게
            flat.append((cx + x * scale, 290 + y * scale))
        for i in range(8):
            for j in range(i):
                if math.dist(cube[i], cube[j]) < 2.01:          # 길이가 2인 것만 모서리
                    pygame.draw.aaline(surface, C.WHITE, flat[i], flat[j])

    def horizon(self, surface, place, time):
        """멀리 보이는 산. 주기가 LENGTH의 약수인 사인을 더해 이음매가 없다."""
        points = []
        for px in range(0, C.SCREEN_W + 21, 20):
            angle = 2 * math.pi * (px - place(0)) / LENGTH
            y = 22 * math.sin(3 * angle) + 13 * math.sin(7 * angle + 1) + 6 * math.sin(16 * angle)
            points.append((px, C.GROUND_Y - 110 - y))
        pygame.draw.aalines(surface, C.WHITE, False, points)

    def spiral(self, surface, place, time):
        """로그 나선 r = e^(0.18θ). 지수와 로그를 모두 얻으면 나타난다."""
        cx = place(400)
        points = [(cx + r * math.cos(t), 290 + r * math.sin(t))
                  for t, r in ((i / 8, 2.6 * math.exp(0.18 * i / 8)) for i in range(166))]
        pygame.draw.aalines(surface, C.WHITE, False, points)

"""처치 조각, 불꽃, 흔들림, 순간 멈춤, 효과음"""
import math
import random
from array import array

import pygame

import config as C
from art import ease_out, outlined, shatter
from characters import glyph_size
from functions import FUNCTIONS


class Sounds:
    """파일 없이 사인파로 만든 효과음"""
    RATE = 22050

    def __init__(self):
        self.sounds = {}
        if not pygame.mixer.get_init():
            return
        self.sounds = {
            "fire": self.make(620, 330, 0.07, 0.15), "strong": self.make(260, 70, 0.3, 0.5, 0.3),
            "hit": self.make(300, 210, 0.05, 0.18), "kill": self.make(420, 90, 0.16, 0.34, 0.35),
            "hurt": self.make(200, 60, 0.4, 0.55, 0.2), "pick": self.make(700, 1200, 0.14, 0.28),
            "block": self.make(1500, 1100, 0.06, 0.2, 0.2), "break": self.make(900, 120, 0.25, 0.45, 0.5),
            "enemy_fire": self.make(240, 420, 0.12, 0.22, 0.15), "cancel": self.make(1100, 1500, 0.06, 0.22),
            "overheat": self.make(500, 90, 0.35, 0.4, 0.4),
            "unlock": self.make(200, 1600, 0.6, 0.35), "success": self.make(520, 1040, 0.25, 0.3), "jump": self.make(300, 520, 0.09, 0.14),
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


class Shard:
    """날아가는 글자 조각"""

    def __init__(self, image, x, y, push):
        self.image, self.x, self.y = image, x, y
        self.vx, self.vy = push
        self.angle, self.spin = 0.0, random.uniform(-700, 700)
        self.life = random.uniform(0.6, 1.2)

    def update(self, dt):
        self.vy -= 24 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.spin * dt
        self.life -= dt
        if self.y < 0.08 and self.vy < 0:           # 땅에 튕긴다
            self.y, self.vy = 0.08, -self.vy * 0.35
            self.vx *= 0.6
            self.spin *= 0.5


class Effects:
    def __init__(self, sounds):
        self.sounds = sounds
        self.clear()

    def clear(self):
        self.shards, self.sparks, self.texts, self.rings = [], [], [], []
        self.shake = self.stop = self.invert = self.slow = self.banner_time = 0.0
        self.muzzle = None
        self.banner = None

    # ── 사건 받기 ──
    def handle(self, events, facing):
        for kind, x, y, text in events:
            if kind in ("fire", "strong"):
                big = kind == "strong"
                self.muzzle = [x, y, facing, 0.07 if big else 0.045, 2.0 if big else 1.0]
                self.spray(x, y, 9 if big else 3, C.WHITE, 9, (facing * 6, 1))
                if big:
                    self.shake, self.stop = 10, C.STOP_STRONG
            elif kind == "hit":
                self.spray(x, y, 7, C.WHITE, 8, (-facing * 3, 2))
                self.texts.append([text.replace("-", "−"), x, y + 0.5, 0.55, 0.55])
                self.stop = max(self.stop, C.STOP_HIT)
                # 3을 빼면 1이 세 개 떨어져 나간다.
                for _ in range(min(6, int(text[1:]))):
                    push = (facing * random.uniform(1, 6), random.uniform(3, 8))
                    self.shards.append(Shard(outlined("1", "math", 26), x, y, push))
            elif kind == "kill":
                self.explode(x, y, *text.split(" "), facing)
            elif kind == "hurt":
                self.shake, self.stop, self.invert = 16, C.STOP_HURT, 0.09
                self.spray(x, y, 18, C.WHITE, 11)
            elif kind == "pick":
                self.texts.append([text, x, y + 0.7, 1.1, 1.1])
                self.rings.append([x, y, 0.0, 0.3, 1.2])
            elif kind == "unlock":
                self.banner, self.banner_time = FUNCTIONS[text], 4.0
                self.slow = 0.9
                self.rings.append([x, y, 0.0, 0.35, 26])
                self.spray(x, y, 40, C.WHITE, 16)
            elif kind == "block":               # 총알이 방패에 튕겨 나간다
                self.spray(x, y, 5, C.WHITE, 9, (-facing * 6, 4))
            elif kind == "cool":
                self.texts.append(["식었다!", x, y, 1.0, 1.0])
            elif kind == "emerge":              # 점근선 너머에서 다시 나타난 자리
                self.rings.append([x, y, 0.0, 0.2, 0.7])
            elif kind == "cancel":
                self.spray(x, y, 10, C.WHITE, 9)
                self.rings.append([x, y, 0.0, 0.18, 0.8])
            elif kind == "break":
                self.spray(x + facing * -0.6, y, 22, C.WHITE, 13, (facing * 3, 4))
                self.texts.append(["방패 깨짐", x, y + 2.0, 0.8, 0.8])
                self.shake, self.stop = max(self.shake, 7), C.STOP_STRONG
            elif kind == "overheat":
                self.texts.append(["과열! 다른 함수로", x, y, 1.4, 1.4])
            elif kind == "land":
                self.dust(x, y, 7)
            elif kind == "step":
                self.dust(x, y, 2)
        for kind in {event[0] for event in events}:
            self.sounds.play(kind)

    def explode(self, x, y, kind, glyph, facing):
        """적의 글자가 실제로 조각나며, 맞은 방향으로 날아간다."""
        size = glyph_size(kind, int(glyph) if kind == "number" else 0)
        for image, (dx, dy) in shatter(glyph, size, C.WHITE):
            px, py = dx / C.UNIT, -dy / C.UNIT
            push = (px * 7 + facing * random.uniform(1, 7), py * 7 + random.uniform(2, 8))
            self.shards.append(Shard(image, x + px, y + py, push))
        self.spray(x, y, 10, C.WHITE, 12, (facing * 4, 2))
        self.rings.append([x, y, 0.0, 0.25, 2.6 if kind == "sum" else 1.5])
        self.shake = max(self.shake, 14 if kind == "sum" else 5)
        self.stop = max(self.stop, C.STOP_STRONG if kind == "sum" else C.STOP_KILL)

    def spray(self, x, y, count, color, speed, push=(0, 0)):
        for _ in range(count):
            angle, v = random.uniform(0, 2 * math.pi), random.uniform(0.2, 1) * speed
            self.sparks.append([x, y, v * math.cos(angle) + push[0], v * math.sin(angle) + push[1],
                                random.uniform(0.12, 0.34), color, 14])

    def dust(self, x, y, count):
        for _ in range(count):
            self.sparks.append([x, y + 0.05, random.uniform(-3, 3), random.uniform(0.4, 2.2),
                                random.uniform(0.15, 0.35), C.WHITE, 5])

    # ── 시간 ──
    def game_time(self, dt):
        """순간 멈춤과 느린 화면을 반영한 게임 속 시간"""
        if self.stop > 0:
            self.stop -= dt
            return 0.0
        if self.slow > 0:
            self.slow -= dt
            return dt * 0.3
        return dt

    def update(self, dt, game_dt):
        self.shake = max(0, self.shake - 34 * dt)
        self.invert = max(0, self.invert - dt)
        self.banner_time = max(0, self.banner_time - dt)
        if self.muzzle:
            self.muzzle[3] -= dt
            if self.muzzle[3] <= 0:
                self.muzzle = None
        for shard in self.shards:
            shard.update(game_dt)
        for s in self.sparks:
            s[0] += s[2] * game_dt
            s[1] += s[3] * game_dt
            s[3] -= s[6] * game_dt
            s[4] -= game_dt
        for t in self.texts:
            t[2] += 1.6 * game_dt * t[3] / t[4]
            t[3] -= game_dt
        for r in self.rings:
            r[2] += game_dt
        self.shards = [s for s in self.shards if s.life > 0][-260:]
        self.sparks = [s for s in self.sparks if s[4] > 0]
        self.texts = [t for t in self.texts if t[3] > 0]
        self.rings = [r for r in self.rings if r[2] < r[3]]

    # ── 그리기 ──
    def draw(self, surface, view):
        for x, y, age, life, size in self.rings:
            if age > 0:
                t = age / life
                pygame.draw.circle(surface, C.WHITE, view(x, y),
                                   size * C.UNIT * ease_out(t), max(1, int(9 * (1 - t))))
        for s in self.shards:
            # 흐려지는 대신 작아지며 사라진다.
            image = pygame.transform.rotozoom(s.image, s.angle, min(1, s.life / 0.3))
            surface.blit(image, image.get_rect(center=view(s.x, s.y)))
        for x, y, vx, vy, life, color, _ in self.sparks:        # 불꽃은 날아가는 방향으로 길쭉하다
            tail = view(x - vx * 0.035, y - vy * 0.035)
            pygame.draw.line(surface, color, view(x, y), tail, 1 + int(life * 9))
        if self.muzzle:
            self.draw_muzzle(surface, view)
        for text, x, y, life, full in self.texts:
            fresh = max(0, 1 - (full - life) / 0.12)            # 튀어나오듯 커졌다가 줄어든다
            name = "math" if text[0] == "−" else "body"
            image = outlined(text, name, int((32 if name == "math" else 20) * (1 + 0.6 * fresh)))
            surface.blit(image, image.get_rect(center=view(x, y)))

    def draw_muzzle(self, surface, view):
        x, y, facing, _, size = self.muzzle
        cx, cy = view(x + facing * 0.15 * size, y)
        points = []
        for i in range(12):
            r = size * (random.uniform(17, 27) if i % 2 == 0 else 6)
            angle = math.pi * i / 6
            points.append((cx + r * math.cos(angle) * (1.5 if i == (0 if facing > 0 else 6) else 0.8),
                           cy + r * math.sin(angle) * 0.7))
        pygame.draw.polygon(surface, C.WHITE, points)

    def draw_invert(self, surface):
        """맞은 순간 흑백을 뒤집는다."""
        if self.invert:
            white = pygame.Surface(surface.get_size())
            white.fill((255, 255, 255))
            white.blit(surface, (0, 0), special_flags=pygame.BLEND_RGB_SUB)
            surface.blit(white, (0, 0))

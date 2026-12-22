"""명중 판정, 피해, 미분·적분 스킬, 전투 진행. Pygame을 쓰지 않는다.

화면 효과는 직접 그리지 않고 events에 쌓아 두면 ui.py가 꺼내 그린다.
"""
import math
from dataclasses import dataclass

import config as C
import waves
from functions import area, clipped, slope


# ── 명중 판정 ─────────────────────────────
def distance(f, x, y):
    """점 (x, y)와 그래프 사이의 거리 근삿값.

    세로 거리만 재면 가파른 곳에서 바로 옆의 적도 빗나간다.
    그래프를 접선(기울기 m)으로 보면, 점과 직선 사이의 거리 공식에서
    거리 ≈ 세로 거리 / √(1 + m²) 이 된다.
    """
    m = slope(f, x)
    return abs(f(x) - y) / math.sqrt(1 + m * m)


def is_hit(f, x, y, radius, margin):
    return distance(f, x, y) <= radius + margin


def in_area(f, x, y):
    """점이 그래프와 x축 사이에 있는가"""
    height = clipped(f, x)
    return C.X_MIN <= x <= C.X_MAX and min(0, height) <= y <= max(0, height)


@dataclass
class Event:
    """화면에 보여줄 일 한 가지"""
    kind: str
    x: float = 0
    y: float = 0
    text: str = ""
    value: float = 0


class Battle:
    """한 판의 전투 상태"""

    def __init__(self, stats, log):
        self.stats, self.log = stats, log
        self.hp = C.BASE_HP
        self.gauge = 0
        self.events = []
        self.start_wave(1)

    def start_wave(self, number):
        self.wave, self.time = number, 0
        self.groups = sorted(waves.wave_groups(number), key=lambda group: group[0])
        self.boss = waves.make_boss(number)
        self.minion_timer, self.minion_count = C.BOSS_MINION_EVERY / 2, 0
        self.enemies = []
        self.skill = None
        self.shot_wait = self.derivative_wait = 0
        self.explosion = None           # 적분이 차오르는 중이면 {"weapon", "left", "area"}

    @property
    def lost(self):
        return self.hp <= 0

    @property
    def cleared(self):
        if self.explosion or self.lost:
            return False
        if self.boss:
            return not self.boss.alive
        return not self.groups and not self.enemies

    # ── 시간 진행 ──
    def update(self, dt):
        if self.explosion:              # 넓이가 차오르는 동안 적은 멈춘다
            self.explosion["left"] -= dt
            if self.explosion["left"] <= 0:
                self._explode()
            return
        self.time += dt
        self.shot_wait = max(0, self.shot_wait - dt)
        self.derivative_wait = max(0, self.derivative_wait - dt)
        self._spawn(dt)
        for enemy in self.enemies:
            enemy.move(dt)
            if enemy.reached_line():
                self._leak(enemy)
        self.enemies = [e for e in self.enemies if not e.reached_line()]

    def _spawn(self, dt):
        while self.groups and self.groups[0][0] <= self.time:
            self.enemies += self.groups.pop(0)[1]
        if self.boss and self.boss.alive:
            self.minion_timer -= dt
            if self.minion_timer <= 0:
                self.enemies += waves.boss_minions(self.wave, self.minion_count)
                self.minion_count += 1
                self.minion_timer = C.BOSS_MINION_EVERY

    def _leak(self, enemy):
        self.hp = max(0, self.hp - enemy.damage)
        self.log.record_damage(self.wave, enemy.damage)
        self._event("leak", 0, enemy.y, f"-{enemy.damage}", enemy.damage)

    # ── 스킬 고르기 ──
    def skill_ready(self, skill):
        if skill not in self.stats.skills:
            return False
        if skill == "derivative":
            return self.derivative_wait <= 0
        return self.gauge >= self.stats.gauge_need

    def toggle_skill(self, skill):
        """같은 스킬을 다시 고르면 취소. 고르기만 해서는 아무것도 줄지 않는다."""
        if self.skill == skill:
            self.skill = None
        elif self.skill_ready(skill):
            self.skill = skill
        else:
            return False
        return True

    # ── 발사 ──
    def fire(self, weapon):
        """쏠 수 있으면 쏘고 True"""
        if self.shot_wait > 0 or self.explosion:
            return False
        self.shot_wait = C.SHOT_COOLDOWN
        skill, self.skill = self.skill, None
        self._event("fire", text=skill or "")
        if skill == "integral":
            self._start_integral(weapon.copy())
        else:
            self._shoot(weapon, skill)
        return True

    def _shoot(self, weapon, skill):
        f, margin = weapon.value, self.stats.margin
        targets = [e for e in self.enemies
                   if e.on_screen and is_hit(f, e.x, e.y, e.radius, margin)]
        if skill == "derivative":
            self.derivative_wait = self.stats.derivative_cooldown
        # 밀려나기만 한 함수 적은 게이지를 채워 주지 않는다.
        effective = sum(self._strike(e, skill) for e in targets)
        boss_hits = self._shoot_boss(f)
        self._charge(effective + (1 if boss_hits else 0))
        self._remove_dead()
        self.log.record_shot(weapon.key, len(targets) + boss_hits)

    def _strike(self, enemy, skill):
        """적 하나에 일반 공격이나 미분을 적용한다. 효과가 있었으면 True."""
        if not enemy.is_function:
            self._damage(enemy, self.stats.damage)
            return True
        if skill == "derivative":
            self._differentiate(enemy)
            return True
        if enemy.degree == 0:           # 상수가 된 함수 적은 일반 공격으로도 잡힌다
            enemy.coef *= 0
            return True
        enemy.x = min(C.X_MAX, enemy.x + C.FUNC_PUSH)
        self._event("push", enemy.x, enemy.y, "미분 필요!" if self.stats.skills else "")
        return False

    def _damage(self, enemy, amount):
        enemy.hp -= amount
        self._event("hit", enemy.x, enemy.y)

    def _differentiate(self, enemy):
        before = enemy.text()
        for _ in range(self.stats.derivative_order):
            enemy.differentiate()
        self._event("degree", enemy.x, enemy.y, f"{before} → {enemy.text()}", -1)
        enemy.differentiated = True

    def _shoot_boss(self, f):
        """한 발로 모든 약점을 지나면 큰 피해, 일부만 지나면 작은 피해"""
        if not self.boss or not self.boss.alive:
            return 0
        points = self.boss.points
        hits = [p for p in points if is_hit(f, *p, C.WEAK_RADIUS, self.stats.margin)]
        for x, y in hits:
            self._event("weak", x, y)
        if hits:
            self._hurt_boss(len(hits) == len(points))
        return len(hits)

    def _hurt_boss(self, all_hit):
        base = C.BOSS_FULL_DAMAGE if all_hit else C.BOSS_PARTIAL_DAMAGE
        amount = base * self.stats.damage / C.SHOT_DAMAGE
        x, y = self.boss.points[0]
        next_phase = self.boss.take_damage(amount, all_hit)
        self._event("boss_full" if all_hit else "boss_part", x, y, f"-{amount:g}")
        if next_phase:
            self._event("phase", text="보스의 약점이 바뀌었다!")
        if not self.boss.alive:
            self._event("boss_dead", 10, 0)
            self.enemies = []

    def _charge(self, count):
        """n명을 맞히면 4n + n(n-1). 한 발에 여러 명일수록 훨씬 많이 찬다."""
        if "integral" in self.stats.skills and count:
            gain = C.GAUGE_PER_HIT * count + C.GAUGE_MULTI_BONUS * count * (count - 1) / 2
            self.gauge = min(self.stats.gauge_need, self.gauge + gain)

    # ── 적분 ──
    def _start_integral(self, weapon):
        self.gauge = 0
        value = area(weapon.value)
        self.explosion = {"weapon": weapon, "left": C.INTEGRAL_FILL_TIME, "area": value}
        self._event("area", text=f"∫|f(x)|dx = {value:.1f}", value=value)

    def _explode(self):
        weapon, value = self.explosion["weapon"], self.explosion["area"]
        self.explosion = None
        f, margin = weapon.value, self.stats.margin

        def caught(x, y, radius):
            return in_area(f, x, y) or is_hit(f, x, y, radius, margin)

        targets = [e for e in self.enemies if e.on_screen and caught(e.x, e.y, e.radius)]
        for enemy in targets:
            if enemy.is_function:
                self._integrate(enemy)
            else:
                self._damage(enemy, self.stats.integral_damage)
        boss_hits = 0
        if self.boss and self.boss.alive:
            boss_hits = sum(caught(*p, C.WEAK_RADIUS) for p in self.boss.points)
            if boss_hits:
                self._hurt_boss(all_hit=False)
        self._event("explode", value=value)
        self._remove_dead()
        self.log.record_shot(weapon.key, len(targets) + boss_hits, value)

    def _integrate(self, enemy):
        before = enemy.text()
        if enemy.integrate():
            self.log.degree_ups += 1
            self._event("degree", enemy.x, enemy.y, f"{before} → {enemy.text()} + C", 1)

    # ── 뒷정리 ──
    def _remove_dead(self):
        dead = [e for e in self.enemies if not e.alive]
        for enemy in dead:
            self._event("kill", enemy.x, enemy.y)
            # 미분으로 상수까지 낮춘 뒤 일반 공격으로 마무리해도 미분 덕분이다.
            if enemy.is_function and enemy.differentiated:
                self.log.derivative_kills += 1
        if len(dead) >= 2:
            self._event("multi", text=f"{len(dead)}명 동시 처치!", value=len(dead))
        self.enemies = [e for e in self.enemies if e.alive]

    def _event(self, kind, x=0, y=0, text="", value=0):
        self.events.append(Event(kind, x, y, text, value))

    def take_events(self):
        events, self.events = self.events, []
        return events

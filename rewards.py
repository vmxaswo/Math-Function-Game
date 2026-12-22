"""함수·스킬 해금과 강화 선택. Pygame을 쓰지 않는다."""
import random

import config as C

# 웨이브가 끝난 뒤의 보상: (종류, 이름)
WAVE_REWARDS = {
    1: ("skill", "derivative"), 2: ("weapon", "absolute"), 3: ("skill", "integral"),
    4: ("weapon", "sine"), 5: ("upgrade", None), 6: ("upgrade", None),
    7: ("weapon", "cubic"), 8: ("upgrade", None), 9: ("upgrade", None),
    10: ("victory", None),
}

SKILL_GUIDES = {
    "derivative": ("미분 스킬 (Q)", [
        "함수 적은 식이 곧 체력! 일반 공격은 통하지 않아요.",
        "Q를 누르고 그래프를 놓으면, 닿은 함수 적이 미분돼요.",
        "x³ → 3x² → 6x → 6 → 0   차수가 하나씩 내려가다 사라져요."]),
    "integral": ("적분 스킬 (W)", [
        "적을 맞히면 게이지가 차요. 가득 차면 W를 누르고 쏘세요.",
        "그래프와 x축 사이 넓이 전체가 폭발해요.",
        "조심! 그 안의 함수 적은 적분되어 차수가 1 올라가요."]),
}


class Stats:
    """플레이어의 현재 능력치와 해금 상태"""

    def __init__(self):
        self.weapons = ["quadratic"]
        self.skills = set()
        self.damage = C.SHOT_DAMAGE
        self.integral_damage = C.INTEGRAL_DAMAGE
        self.margin = C.HIT_MARGIN
        self.gauge_need = C.GAUGE_NEED
        self.derivative_cooldown = C.DERIVATIVE_COOLDOWN
        self.derivative_order = 1       # 2가 되면 이계도함수

    def unlock(self, kind, name):
        if kind == "weapon" and name not in self.weapons:
            self.weapons.append(name)
        elif kind == "skill":
            self.skills.add(name)


# 이름 → (제목, 설명, 고를 수 있는 조건, 효과)
def _second(s): s.derivative_order = 2
def _cooldown(s): s.derivative_cooldown = max(C.MIN_DERIVATIVE_COOLDOWN, s.derivative_cooldown - C.UP_COOLDOWN)
def _gauge(s): s.gauge_need = max(C.MIN_GAUGE_NEED, s.gauge_need - C.UP_GAUGE)
def _integral(s): s.integral_damage += C.UP_INTEGRAL_DAMAGE
def _damage(s): s.damage += C.UP_DAMAGE
def _margin(s): s.margin += C.UP_MARGIN


UPGRADES = {
    "second": ("이계도함수", "미분 한 번에 차수가 2 내려간다 (x³ → 6x)",
               lambda s: s.derivative_order == 1, _second),
    "cooldown": ("빠른 미분", f"미분 대기시간 {C.UP_COOLDOWN}초 감소",
                 lambda s: s.derivative_cooldown > C.MIN_DERIVATIVE_COOLDOWN, _cooldown),
    "gauge": ("가벼운 적분", f"적분 게이지 필요량 {C.UP_GAUGE} 감소",
              lambda s: s.gauge_need > C.MIN_GAUGE_NEED, _gauge),
    "integral": ("강한 적분", f"적분 피해 {C.UP_INTEGRAL_DAMAGE} 증가", lambda s: True, _integral),
    "damage": ("강한 그래프", f"일반 공격 피해 {C.UP_DAMAGE} 증가", lambda s: True, _damage),
    "margin": ("굵은 그래프", "명중 범위 증가", lambda s: True, _margin),
}


def roll_upgrades(stats, rng=random):
    """지금 고를 수 있는 강화 가운데 무작위로 셋"""
    available = [key for key, data in UPGRADES.items() if data[2](stats)]
    return rng.sample(available, 3)


def apply_upgrade(stats, key):
    UPGRADES[key][3](stats)

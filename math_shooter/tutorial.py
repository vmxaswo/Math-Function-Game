"""튜토리얼: 하나씩 직접 해내면 다음으로 넘어간다. Pygame을 쓰지 않는다.

화면이 움직이지 않는 작은 연습장에서, 단계마다 표적을 놓아 준다.
"""
import math
import random
from dataclasses import dataclass

import config as C
from enemies import Enemy
from world import World


def target(value, x, height=0.0, shield=False, gun=False):
    """제자리에 서 있는 숫자 표적"""
    enemy = Enemy("number", value, x, height + C.ENEMIES["number"]["radius"], -1)
    enemy.speed, enemy.shield, enemy.gun = 0.0, shield, gun
    return enemy


@dataclass(frozen=True)
class Step:
    keys: str               # 화면에 보여줄 키
    text: str               # 할 일
    hint: str               # 도움말
    platforms: tuple = ()   # (왼쪽, 오른쪽, 높이)
    targets: tuple = ()     # target()에 넣을 값들
    owned: tuple = ("constant",)


STEPS = (
    Step("A D", "움직이기", "D를 눌러 오른쪽으로 가요."),
    Step("SPACE", "발판 위로 점프", "움직이면서 뛰어 발판에 올라가요.", platforms=((-6, -1, 2.4),)),
    Step("J", "쏘기", "숫자가 곧 체력이에요. 한 발에 3씩 줄어요.", targets=((6, 6),)),
    Step("W S", "계수 a 바꾸기", "a를 2쯤으로 올리면 총알이 그만큼 높이 날아가요.",
         platforms=((3.5, 7.5, 2.5),), targets=((3, 5.5, 2.5),)),
    Step("1 2", "함수 바꾸기", "너무 높아서 상수함수로는 안 닿아요. 2번 일차함수를 고르고 a를 올려요.",
         platforms=((6, 10, 6.3),), targets=((3, 8, 6.3),), owned=("constant", "linear")),
    Step("W S", "방패 넘기기", "발판에 올라가 일차함수의 a를 −3쯤으로 내려요. 기울기가 −0.5 이하로 내려꽂히면 깨져요.",
         platforms=((-3.6, -1.4, 2.4),), targets=((6, 4.15, 0, True),), owned=("constant", "linear")),
    Step("J", "총 든 적", "하얀 고리는 적의 총알이에요. 뛰어서 피하거나 쏴서 없애요.",
         targets=((9, 9, 0, False, True),), owned=("constant", "linear")),
)


class Tutorial:
    DONE_TIME = 0.9         # 성공한 뒤 다음 단계까지 쉬는 시간

    def __init__(self):
        world = self.world = World(random.Random(0))
        world.items, world.x, world.wall = [], -7.0, 0.0
        world.spawn_wait = world.next_platform = world.next_operator = world.next_function = math.inf
        self.index, self.wait, self.finished = 0, 0.0, False
        self._prepare()

    @property
    def step(self):
        return STEPS[self.index]

    def _prepare(self):
        world, step = self.world, self.step
        world.owned = list(step.owned)
        if world.current not in world.owned:
            world.current = world.owned[0]
        world.platforms = list(step.platforms)
        world.enemies = [target(*values) for values in step.targets]
        world.bullets, world.enemy_shots, world.shots = [], [], []

    def _achieved(self):
        if self.index == 0:
            return self.world.x > -2.5
        if self.index == 1:
            return self.world.on_ground and self.world.y > 1
        return not self.world.enemies

    def update(self, dt):
        """세계가 움직인 다음에 부른다. 방금 성공했으면 True."""
        world = self.world
        world.hp = C.PLAYER_HP          # 연습에서는 쓰러지지 않는다
        world.items = []
        world.shots = []                # 과열도 없다
        if self.wait > 0:
            self.wait -= dt
            if self.wait <= 0:
                if self.index + 1 == len(STEPS):
                    self.finished = True
                else:
                    self.index += 1
                    self._prepare()
        elif self._achieved():
            self.wait = self.DONE_TIME
            return True
        return False

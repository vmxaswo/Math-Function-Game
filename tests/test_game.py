"""규칙 테스트. Pygame 없이 돌아간다. 실행: python -m unittest discover tests"""
import csv
import math
import random
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as C
import logger
import rewards
import waves
from combat import Battle, in_area, is_hit
from enemies import Enemy, FunctionEnemy
from functions import WEAPONS, area, make_weapon, slope


def new_battle(*skills):
    stats = rewards.Stats()
    stats.skills.update(skills)
    battle = Battle(stats, logger.PlayLog())
    battle.groups = []
    return battle


def flat(q):
    return make_weapon("quadratic", a=0, q=q)


class FunctionTest(unittest.TestCase):
    def test_no_pygame(self):
        self.assertNotIn("pygame", sys.modules)

    def test_slope(self):
        self.assertAlmostEqual(slope(lambda x: x ** 3, 2), 12, places=4)

    def test_area(self):
        self.assertAlmostEqual(area(flat(2).value), 16)
        self.assertAlmostEqual(area(lambda x: 100), 3 * 8)       # 화면에서 잘린다
        self.assertAlmostEqual(area(lambda x: 2 * math.sin(math.pi * x / 4)), 32 / math.pi, places=2)

    def test_text(self):
        self.assertEqual(make_weapon("quadratic", a=1, p=5, q=0).text(), "(x - 5)²")
        self.assertEqual(make_weapon("absolute", a=2, p=5, q=-1.5).text(), "2|x - 5| - 1.5")
        self.assertEqual(make_weapon("cubic", a=0.1, m=-1, p=6, q=1).text(),
                         "0.1(x - 6)³ - (x - 6) + 1")
        self.assertEqual(make_weapon("cubic", a=0.1, m=-1.5, p=0, q=0).text(), "0.1x³ - 1.5x")

    def test_limits_and_snap(self):
        w = make_weapon("quadratic", a=99, p=3.14159)
        self.assertEqual((w.coefs["a"], w.coefs["p"]), (2.0, 3.15))
        self.assertEqual(make_weapon("sine", T=1).coefs["T"], C.MIN_PERIOD)

    def test_drag_follows_mouse(self):
        for key in ("quadratic", "absolute", "sine"):
            w = make_weapon(key)
            self.assertEqual(w.center(), (0, 0), key)       # 원점에서 시작
            w.drag("center", 3, 0.5)
            w.drag("shape", 4, 1.5)
            self.assertAlmostEqual(w.value(4), 1.5, places=6, msg=key)
        w = make_weapon("cubic", p=4, q=0)
        w.drag("shape", 2.8, 1.5)
        self.assertLess(math.dist(w.shape_point(), (2.8, 1.5)), 0.1)

    def test_handles_stay_on_screen_and_drag_is_stable(self):
        rng = random.Random(1)
        for key in WEAPONS:
            w = make_weapon(key)
            for _ in range(500):
                w.drag(rng.choice(["center", "shape"]), rng.uniform(-2, 10), rng.uniform(-5, 5))
                for x, y in w.handles().values():
                    self.assertTrue(C.X_MIN - 1e-6 <= x <= C.X_MAX + 1e-6 and C.Y_MIN <= y <= C.Y_MAX, (key, w.coefs))
                for value in w.coefs.values():
                    self.assertAlmostEqual(value / C.COEF_STEP, round(value / C.COEF_STEP))


class HitTest(unittest.TestCase):
    def test_steep_graph_hits_beside(self):
        f = make_weapon("absolute", a=2, p=4, q=-2).value
        self.assertTrue(is_hit(f, 5.25, 0, 0.2, 0.1))     # 세로 거리는 0.5지만 바로 옆
        self.assertFalse(is_hit(flat(0).value, 5, 0.5, 0.2, 0.1))

    def test_in_area(self):
        self.assertTrue(in_area(flat(-3).value, 5, -1))
        self.assertFalse(in_area(flat(-3).value, 5, 1))


class FunctionEnemyTest(unittest.TestCase):
    def test_differentiate(self):
        e, seen = FunctionEnemy(1, 3, 5, 0), []
        while e.alive:
            seen.append(e.text())
            e.differentiate()
        self.assertEqual(seen, ["x³", "3x²", "6x", "6"])

    def test_integrate_is_exact(self):
        e, seen = FunctionEnemy(6, 0, 5, 0), []
        while e.integrate():
            seen.append(e.text())
        self.assertEqual(seen, ["6x", "3x²", "x³"])
        e = FunctionEnemy(1, 1, 5, 0)
        e.integrate()
        self.assertEqual((e.coef, e.text()), (Fraction(1, 2), "(1/2)x²"))


class BattleTest(unittest.TestCase):
    def test_shot_kills_row_and_cooldown(self):
        b = new_battle()
        b.enemies = [Enemy("circle", x, 2) for x in (3, 5, 7)] + [Enemy("circle", 5, -3)]
        self.assertTrue(b.fire(flat(2)))
        self.assertEqual(len(b.enemies), 1)
        self.assertFalse(b.fire(flat(2)))
        b.update(C.SHOT_COOLDOWN)
        self.assertTrue(b.fire(flat(2)))

    def test_leak_and_loss(self):
        b = new_battle()
        b.hp = 1
        b.enemies = [Enemy("circle", 0.22, 0)]
        b.update(0.1)
        self.assertTrue(b.lost)

    def test_normal_shot_only_pushes_function_enemy(self):
        b = new_battle("integral")
        x_enemy, constant = FunctionEnemy(1, 1, 5, 0), FunctionEnemy(6, 0, 8, 0)
        constant.x = 7
        b.enemies = [x_enemy, constant]
        b.fire(flat(0))
        self.assertEqual(b.enemies, [x_enemy])
        self.assertGreater(x_enemy.x, 5)
        self.assertEqual(b.gauge, C.GAUGE_PER_HIT)

    def test_function_enemy_cannot_be_stalled_forever(self):
        self.assertLess(C.FUNC_PUSH / C.SHOT_COOLDOWN, min(C.FUNC_SPEED.values()))

    def test_derivative(self):
        b = new_battle("derivative")
        e = FunctionEnemy(1, 2, 5, 0)
        b.enemies = [e, Enemy("circle", 8, 0)]
        self.assertTrue(b.toggle_skill("derivative"))
        b.fire(flat(0))
        self.assertEqual((e.text(), len(b.enemies), b.skill), ("2x", 1, None))
        self.assertFalse(b.toggle_skill("derivative"))

    def test_constant_finished_by_normal_shot_counts_as_derivative_kill(self):
        b = new_battle("derivative")
        b.enemies = [FunctionEnemy(1, 1, 5, 0)]
        b.toggle_skill("derivative")
        b.fire(flat(0))
        b.shot_wait = 0
        b.fire(flat(0))
        self.assertEqual((b.enemies, b.log.derivative_kills), ([], 1))

    def test_skill_cancel_costs_nothing(self):
        b = new_battle("derivative", "integral")
        b.gauge = C.GAUGE_NEED
        for skill in ("derivative", "integral"):
            b.toggle_skill(skill)
            b.toggle_skill(skill)
        self.assertEqual((b.skill, b.gauge, b.derivative_wait), (None, C.GAUGE_NEED, 0))

    def test_second_derivative(self):
        b = new_battle("derivative")
        rewards.apply_upgrade(b.stats, "second")
        e = FunctionEnemy(1, 3, 5, 0)
        b.enemies = [e]
        b.toggle_skill("derivative")
        b.fire(flat(0))
        self.assertEqual(e.text(), "6x")

    def test_integral(self):
        b = new_battle("integral")
        b.gauge = C.GAUGE_NEED
        e = FunctionEnemy(1, 1, 5, 1)
        b.enemies = [e, Enemy("square", 7, 2), Enemy("circle", 7, -2)]
        b.toggle_skill("integral")
        b.fire(flat(2.5))
        self.assertEqual((b.gauge, len(b.enemies)), (0, 3))       # 차오른 뒤에 폭발
        b.update(C.INTEGRAL_FILL_TIME)
        self.assertEqual((e.text(), len(b.enemies)), ("(1/2)x²", 2))
        self.assertAlmostEqual(b.log.best_area, 20)

    def test_more_hits_charge_faster(self):
        gains = []
        for n in (1, 5):
            b = new_battle("integral")
            b.enemies = [Enemy("circle", 2 + i, 0) for i in range(n)]
            b.fire(flat(0))
            gains.append(b.gauge / n)
        self.assertGreater(gains[1], gains[0])


class BossTest(unittest.TestCase):
    def test_every_pattern_solvable_with_owned_weapons(self):
        for number in (5, 10):
            owned = {"quadratic"} | {name for w, (kind, name) in rewards.WAVE_REWARDS.items()
                                     if kind == "weapon" and w < number}
            for phase in waves.make_boss(number).phases:
                for p in phase["patterns"]:
                    key, coefs = p["answer"]
                    self.assertIn(key, owned)
                    weapon = make_weapon(key, **coefs)
                    self.assertEqual({k: weapon.coefs[k] for k in coefs}, coefs)  # 한도와 단위에 맞음
                    for x, y in p["points"]:
                        self.assertAlmostEqual(weapon.value(x), y, places=6)

    def test_full_and_partial_damage(self):
        b = new_battle()
        b.start_wave(5)
        full = b.boss.max_hp
        b.fire(flat(2))                                           # 약점 두 개만
        self.assertEqual(b.boss.hp, full - C.BOSS_PARTIAL_DAMAGE)
        b.shot_wait = 0
        b.fire(make_weapon("quadratic", a=2, p=5, q=0))
        self.assertEqual(b.boss.hp, full - C.BOSS_PARTIAL_DAMAGE - C.BOSS_FULL_DAMAGE)

    def test_answers_defeat_final_boss(self):
        b = new_battle()
        b.start_wave(10)
        for _ in range(20):
            if b.boss.alive:
                key, coefs = b.boss.phases[b.boss.phase]["patterns"][b.boss.pattern]["answer"]
                b.shot_wait = 0
                b.fire(make_weapon(key, **coefs))
        self.assertTrue(b.cleared)


class WaveTest(unittest.TestCase):
    def test_enemies_start_right_and_inside(self):
        for number in range(1, 11):
            for _, group in waves.wave_groups(number) + [
                    (0, waves.boss_minions(number, i)) for i in range(5)]:
                for e in group:
                    self.assertGreaterEqual(e.x, C.X_MAX)
                    self.assertLessEqual(abs(e.y) + e.radius, C.Y_MAX, (number, e.kind, e.y))


class RewardLogTest(unittest.TestCase):
    def test_second_derivative_only_once(self):
        stats = rewards.Stats()
        rewards.apply_upgrade(stats, "second")
        for seed in range(50):
            choices = rewards.roll_upgrades(stats, random.Random(seed))
            self.assertEqual(len(set(choices)), 3)
            self.assertNotIn("second", choices)

    def test_csv(self):
        log = logger.PlayLog()
        log.record_shot("sine", 3)
        log.record_shot("sine", 0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a" / "log.csv"
            for name in ("=별명", ""):
                logger.save_csv(logger.to_row(log, name, 3, False, 0), path)
            with path.open(encoding="utf-8-sig", newline="") as file:
                rows = list(csv.DictReader(file))
        self.assertEqual([r["별명"] for r in rows], ["별명", C.DEFAULT_NICKNAME])
        self.assertEqual(rows[0]["삼각함수 명중률"], "50.0")


if __name__ == "__main__":
    unittest.main()

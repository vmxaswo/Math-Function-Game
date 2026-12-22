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
from enemies import Boss, Enemy, FunctionEnemy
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
        self.assertEqual(make_weapon("quadratic", a=1, q=0).text(), "x²")
        self.assertEqual(make_weapon("quadratic", a=-0.5, q=-1.5).text(), "-0.5x² - 1.5")
        self.assertEqual(make_weapon("cubic", a=0.1, k=6, q=1).text(), "0.1x(x - 6)² + 1")
        self.assertEqual(make_weapon("sine", a=2, q=0).text(), "2 sin(bx)")

    def test_weapons(self):
        self.assertEqual(list(WEAPONS), ["quadratic", "cubic", "quartic", "sine"])

    def test_marker_follows_mouse(self):
        """이차는 누른 점, 삼차는 변곡점, 사차는 극댓값, 삼각은 첫 봉우리"""
        for key in WEAPONS:
            for x, y in ((3, 1), (4, -1), (2.5, 0.5)):
                w = make_weapon(key)
                w.aim(x, y)
                self.assertLess(math.dist(w.marker(), (x, y)), 0.06, (key, x, y, w.coefs))

    def test_cubic_marker_is_inflection(self):
        w = make_weapon("cubic")
        w.aim(3, 1)
        x, _ = w.marker()
        bend = lambda t: slope(lambda s: slope(w.value, s, 1e-3), t, 1e-3)     # 이계도함수
        self.assertAlmostEqual(bend(x), 0, places=3)
        self.assertLess(bend(x - 0.5) * bend(x + 0.5), 0)

    def test_quartic_marker_is_maximum(self):
        w = make_weapon("quartic")
        for y in (-2, 0, 2.5):
            w.aim(3, y)
            x, top = w.marker()
            self.assertGreater(top, w.value(x - 0.2))
            self.assertGreater(top, w.value(x + 0.2))

    def test_random_input_keeps_graph_fixed_and_extremes_visible(self):
        rng = random.Random(1)
        for key in WEAPONS:
            w = make_weapon(key)
            for _ in range(1500):
                before = w.coefs["q"]
                if rng.random() < 0.5:
                    w.aim(rng.uniform(-1, 9), rng.uniform(-4, 4))
                    self.assertEqual(w.coefs["q"], before)      # 마우스는 출발점을 안 옮긴다
                else:
                    shape = {k: v for k, v in w.coefs.items() if k not in "qc"}
                    w.shift(rng.uniform(-3, 3))
                    self.assertEqual({k: w.coefs[k] for k in shape}, shape)     # 휠은 모양 유지
                self.assertAlmostEqual(w.value(0), w.coefs["q"], delta=0.006)
                if key in ("cubic", "quartic"):
                    self.check_extremes(w)

    def check_extremes(self, w):
        """기울기의 부호가 바뀌는 곳을 화면 안에서 직접 세어 본다."""
        xs = [i * 0.02 for i in range(402)]
        ys = [w.value(x) for x in xs]
        turns = [i for i in range(1, 401) if (ys[i] - ys[i - 1]) * (ys[i + 1] - ys[i]) < 0
                 or (ys[i] == ys[i - 1])]
        expected = 2 if w.key == "cubic" else 3
        if w.coefs["a"]:
            self.assertGreaterEqual(len(turns), expected, w.coefs)
        for i in turns:
            self.assertTrue(C.Y_MIN - 0.03 <= ys[i] <= C.Y_MAX + 0.03, (w.coefs, xs[i], ys[i]))


class HitTest(unittest.TestCase):
    def test_steep_graph_hits_beside(self):
        f = lambda x: 2 * x - 10      # 기울기가 2인 직선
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
    """보스는 꺼 두었지만 되살릴 때를 위해 규칙은 계속 확인한다."""

    def test_boss_is_off(self):
        self.assertIsNone(waves.make_boss(5))
        self.assertIsNone(waves.make_boss(10))

    @unittest.skipUnless(C.BOSS_ENABLED, "보스를 꺼 둔 상태")
    def test_every_pattern_solvable_with_owned_weapons(self):
        for number in (5, 10):
            owned = {"quadratic"} | {name for w, (kind, name) in rewards.WAVE_REWARDS.items()
                                     if kind == "weapon" and w < number}
            for phase in waves.make_boss(number).phases:
                for p in phase["patterns"]:
                    key, coefs = p["answer"]
                    self.assertIn(key, owned)
                    for x, y in p["points"]:
                        self.assertAlmostEqual(make_weapon(key, **coefs).value(x), y, places=2)

    def test_full_and_partial_damage(self):
        b = new_battle()
        b.boss = Boss("연습", [{"hp": 100, "patterns": [{"points": [(2, 1), (4, 1), (6, -1)]},
                                                     {"points": [(3, 0)]}]}])
        b.fire(flat(1))                                           # 약점 두 개만
        self.assertEqual(b.boss.hp, 100 - C.BOSS_PARTIAL_DAMAGE)
        b.boss.pattern, b.shot_wait = 1, 0
        b.fire(flat(0))
        self.assertEqual(b.boss.hp, 100 - C.BOSS_PARTIAL_DAMAGE - C.BOSS_FULL_DAMAGE)


class WaveTest(unittest.TestCase):
    def test_random_enemies_start_right_and_inside(self):
        for number in range(1, 11):
            for seed in range(20):
                for _, group in waves.wave_groups(number, random.Random(seed)):
                    for e in group:
                        self.assertGreaterEqual(e.x, C.X_MAX)
                        self.assertLessEqual(abs(e.y) + e.radius, C.Y_MAX)

    def test_waves_differ_every_time(self):
        first, second = (waves.wave_groups(1, random.Random(seed)) for seed in (1, 2))
        self.assertNotEqual([t for t, _ in first], [t for t, _ in second])

    def test_mix_of_singles_and_packs(self):
        sizes = {len(group) for _, group in waves.wave_groups(9, random.Random(3))}
        self.assertIn(1, sizes)
        self.assertTrue(sizes - {1} and sizes <= {1, 3, 4, 5, 6})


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

    def test_old_csv_is_kept_when_columns_change(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "log.csv"
            path.write_text("별명,절댓값함수 사용\n가,1\n", encoding="utf-8-sig")
            logger.save_csv(logger.to_row(logger.PlayLog(), "나", 1, False, 0), path)
            self.assertEqual(len(list(Path(folder).iterdir())), 2)
            self.assertIn("사차함수 사용", path.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()

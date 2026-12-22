"""규칙 테스트. math_shooter 폴더에서: python -m unittest discover tests"""
import math
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as C
from enemies import Enemy, make_enemy, max_value
from functions import FUNCTIONS, ORDER, advance, snap
from world import Controls, Item, World, mixes

DT = 1 / 60


def empty_world(*powers):
    w = World(random.Random(1))
    w.enemies, w.items, w.platforms = [], [], []
    w.spawn_wait = w.next_platform = w.next_operator = w.next_function = 1e9
    w.power = {p: 5.0 for p in powers}
    return w


def run(w, seconds, controls=None):
    for _ in range(round(seconds / DT)):
        w.update(DT, controls or Controls())


class FunctionTest(unittest.TestCase):
    def test_nine_functions_leave_from_muzzle(self):
        self.assertEqual(len(ORDER), 9)
        for key in ORDER[1:]:
            self.assertAlmostEqual(FUNCTIONS[key].value(3, 0), 0, msg=key)
        self.assertEqual(FUNCTIONS["constant"].value(3, 9), 3)

    def test_bullet_speed_is_same_on_every_curve(self):
        for key in ORDER:
            f, x, length = FUNCTIONS[key], 0.0, 0.0
            for _ in range(200):
                nx = advance(f, 2, x, 0.05)
                length += math.dist((x, f.value(2, x)), (nx, f.value(2, nx)))
                x = nx
            self.assertAlmostEqual(length, 10, delta=0.15, msg=key)

    def test_snap(self):
        self.assertEqual((snap(1.26), snap(99), snap(-0.01)), (1.3, C.COEF_LIMIT, 0.0))


class GunTest(unittest.TestCase):
    def test_bullet_follows_graph_and_hits(self):
        for key in ORDER:
            w = empty_world()
            w.current, w.coefs[key] = key, 1.0
            ox, oy = w.muzzle()
            x = 4 if key == "tangent" else 7        # tan은 7에서 땅속이다
            y = oy + FUNCTIONS[key].value(1, x)
            w.enemies = [Enemy("sum", 50, ox + x, y, -1)]
            w.fire()
            run(w, 0.7)
            self.assertEqual(w.enemies[0].value, 50 - C.DAMAGE, key)

    def test_shoots_left_when_facing_left(self):
        w = empty_world()
        w.facing = -1
        w.fire()
        run(w, 0.1)
        self.assertLess(w.bullets[0].pos[0], w.x)

    def test_touching_enemy_can_be_hit(self):
        """긴 총 때문에 못 맞히는 거리가 있으면 안 된다."""
        for i in range(30):
            w = empty_world()
            w.enemies = [Enemy("number", 50, 0.7 + i * 0.1, 0.55, -1)]
            w.enemies[0].speed = 0
            w.fire()
            run(w, 0.25)
            self.assertLess(w.enemies[0].value, 50, w.enemies[0].x)

    def test_number_is_hp(self):
        w = empty_world()
        w.enemies = [Enemy("number", 5, 5, 0.9, -1)]
        w.fire()
        run(w, 0.3)
        self.assertEqual(w.enemies[0].value, 2)
        w.fire()
        run(w, 0.3)
        self.assertEqual((w.enemies, w.kills), ([], 1))

    def test_digit_is_one_strong_shot(self):
        w = empty_world()
        w.owned, w.current = ORDER[:2], "linear"
        self.assertIsNone(w.next_mix())
        w.digits = [4]
        w.coefs["linear"] = -0.5
        self.assertEqual(w.next_mix(), ("4", 4, 1))
        self.assertEqual(w.aim()[1], -0.5)          # 계수는 바뀌지 않는다
        w.fire()
        self.assertEqual(w.bullets[0].damage, C.DAMAGE * 5)
        self.assertEqual((w.digits, w.loaded, w.aim()[1]), ([], None, -0.5))

    def test_number_key_matches_label(self):
        """중간 함수가 없어도 화면에 적힌 번호로 골라진다."""
        w = empty_world()
        w.owned = ["constant", "sine"]
        self.assertFalse(w.select(1))
        self.assertTrue(w.select(ORDER.index("sine")))
        self.assertEqual(w.current, "sine")

    def test_mix_two_digits(self):
        self.assertEqual([(t, v) for t, v, _ in mixes([8, 4, 9])],
                         [("8×4", 32), ("8+4", 12), ("8", 8), ("8−4", 4), ("8÷4", 2)])
        self.assertEqual([t for t, _, _ in mixes([3, 3])], ["3×3", "3+3", "3", "3÷3"])    # 0은 뺀다
        self.assertEqual([t for t, _, _ in mixes([3, 4])], ["3×4", "3+4", "3", "3−4"])    # 안 나누어떨어짐
        self.assertEqual([t for t, _, _ in mixes([1, 1])], ["1+1", "1"])                  # 같은 세기는 한 번만
        self.assertEqual([t for t, _, _ in mixes([7])], ["7"])

    def test_first_press_is_strongest(self):
        for a in range(1, 10):
            for b in range(1, 10):
                w = empty_world()
                w.digits = [a, b]
                w.next_mix()
                self.assertEqual(w.loaded[1], max(a * b, a + b))

    def test_picking_up_digit_keeps_loaded_choice(self):
        """7을 끼워 둔 채 새 숫자를 주워도 고른 것이 몰래 바뀌지 않는다."""
        w = empty_world()
        w.digits = [7]
        w.next_mix()
        w._take(Item("digit", "5", 0, 0))
        self.assertEqual(w.loaded[0], "7")

    def test_mixed_shot_only_changes_power(self):
        w = empty_world()
        w.owned, w.current, w.digits = ORDER[:2], "linear", [3, 4, 5]
        w.coefs["linear"] = -1.5
        w.shots = [(0.0, "linear")] * C.HEAT_LIMIT
        while not w.loaded or w.loaded[0] != "3×4":
            w.next_mix()
        self.assertEqual(w.aim()[1], -1.5)
        w.fire()
        self.assertEqual((w.bullets[0].damage, w.bullets[0].a), (C.DAMAGE * 13, -1.5))
        self.assertEqual((w.digits, w.heat("linear")), ([5], 1.0))      # 과열은 그대로

    def test_tangent_comes_back_after_asymptote(self):
        for a, side in ((1.0, 1), (-1.0, -1)):
            w = empty_world()
            w.current, w.coefs["tangent"] = "tangent", a
            w.fire()
            bullet, seen = w.bullets[0], []
            for _ in range(240):
                w.update(DT, Controls())
                if bullet.alive:
                    seen.append((bullet.t, bullet.pos[1]))
            before = [y for t, y in seen if t < 5]
            after = [(t, y) for t, y in seen if 5 < t < 15]
            self.assertTrue(after, a)
            self.assertTrue(all(0 <= y <= C.VIEW_TOP + 2 for _, y in seen))
            self.assertGreater((before[-1] - before[0]) * side, 0)
            self.assertGreater((after[-1][1] - after[0][1]) * side, 0)       # 언제나 증가(a<0이면 감소)
            self.assertAlmostEqual(after[0][1], w.muzzle()[1] + bullet.function.value(a, after[0][0]))

    def test_operators(self):
        w = empty_world("+", "-", "×")
        w.fire()
        self.assertEqual([b.damage for b in w.bullets], [C.DAMAGE + C.PLUS_DAMAGE] * 3)
        self.assertAlmostEqual(w.fire_wait, C.FIRE_COOLDOWN * C.MINUS_COOLDOWN)
        w = empty_world("÷")
        w.enemies = [Enemy("sum", 50, 5, 1.1, -1)]
        w.fire()
        run(w, 0.25)
        self.assertEqual(len(w.bullets), 2)
        run(w, C.OPERATOR_TIME)
        self.assertEqual(w.power, {})


class HeatTest(unittest.TestCase):
    def shoot(self, w, times):
        for _ in range(times):
            w.fire_wait = 0
            w.fire()

    def test_same_function_overheats_and_cools(self):
        w = empty_world()
        w.owned = ["constant", "linear"]
        self.shoot(w, C.HEAT_LIMIT)
        self.assertEqual((w.heat("constant"), w.heat("linear")), (1.0, 0.0))
        self.assertEqual(w.bullets[-1].damage, C.DAMAGE)
        self.shoot(w, 1)
        self.assertEqual(w.bullets[-1].damage, 1)
        w.current = "linear"
        self.shoot(w, 1)
        self.assertEqual(w.bullets[-1].damage, C.DAMAGE)
        run(w, C.HEAT_WINDOW + 0.1)
        self.assertEqual(w.heat("constant"), 0)

    def test_no_heat_with_one_function(self):
        w = empty_world()
        self.shoot(w, C.HEAT_LIMIT * 2)
        self.assertEqual(w.bullets[-1].damage, C.DAMAGE)

    def test_coefficient_skips_zero(self):
        w = empty_world()
        w.current = "linear"
        w.change_coef(-C.COEF_STEP)
        self.assertEqual(w.coefs["linear"], -1.0)
        w.change_coef(C.COEF_STEP)
        self.assertEqual(w.coefs["linear"], 1.0)
        w.change_coef(C.COEF_STEP)
        self.assertEqual(w.coefs["linear"], 1.1)


class EnemyGunTest(unittest.TestCase):
    def armed(self, x=8):
        w = empty_world()
        enemy = Enemy("number", 9, x, 0.55, -1)
        enemy.gun, enemy.speed, enemy.reload = True, 0, 0.01
        w.enemies = [enemy]
        return w

    def test_shot_goes_where_player_was(self):
        w = self.armed()
        w.y = 3.0
        w._enemy_guns(DT + 0.01)
        shot = w.enemy_shots[0]
        self.assertAlmostEqual(math.hypot(shot.vx, shot.vy), C.SHOT_SPEED)
        self.assertAlmostEqual(shot.vy / shot.vx, (w.y + 0.9 - 0.55) / (w.x - 8))

    def test_shot_hurts(self):
        w = self.armed()
        run(w, 1.5)
        self.assertEqual((w.hp, w.enemy_shots), (C.PLAYER_HP - 1, []))

    def test_my_bullet_cancels_shot(self):
        w = self.armed(12)
        run(w, 0.1)
        w.fire()
        run(w, 1.2)
        self.assertEqual((w.hp, w.enemy_shots, w.enemies[0].value), (C.PLAYER_HP, [], 9))


class WaveAttackTest(unittest.TestCase):
    def wave(self, x=6, **what):
        w = empty_world()
        enemy = Enemy("wave", 9, x, 4.0, -1)
        for name, value in what.items():
            setattr(enemy, name, value)
        w.enemies = [enemy]
        return w, enemy

    def test_ram_hits_player_who_stands_still(self):
        w, enemy = self.wave(ram=True)
        run(w, 2)
        self.assertEqual(w.hp, C.PLAYER_HP - 1)

    def test_ram_misses_player_who_moves(self):
        w, enemy = self.wave(ram=True)
        while enemy.mode != "dash":
            w.update(DT, Controls())
        for _ in range(40):
            w.update(DT, Controls(move=-1))
        self.assertEqual(w.hp, C.PLAYER_HP)

    def test_ram_warns_first_and_returns_to_sky(self):
        w, enemy = self.wave(ram=True)
        w.safe = 99
        modes = []
        for _ in range(60 * 6):
            w.update(DT, Controls())
            modes.append(enemy.mode)
            self.assertGreaterEqual(enemy.y, enemy.radius)
        order = [m for i, m in enumerate(modes) if i == 0 or m != modes[i - 1]]
        self.assertEqual(order[:4], ["aim", "dash", "rise", "fly"])
        self.assertGreaterEqual(modes.index("dash"), round(C.RAM_AIM / DT) - 2)

    def test_armed_wave_keeps_distance_and_shoots(self):
        w, enemy = self.wave(x=12, gun=True)
        w.safe = 99
        shots = 0
        for _ in range(60 * 6):
            w.update(DT, Controls())
            shots += sum(e[0] == "enemy_fire" for e in w.take_events())
        self.assertAlmostEqual(enemy.x - w.x, C.WAVE_HOVER, delta=0.1)
        self.assertGreaterEqual(shots, 2)

    def test_every_wave_is_armed_or_rams(self):
        rng = random.Random(3)
        waves = [e for e in (make_enemy(rng, 200, 5, -1) for _ in range(300)) if e.kind == "wave"]
        self.assertTrue(all(e.gun != e.ram for e in waves))
        self.assertEqual({e.gun for e in waves}, {True, False})


class FixedBugTest(unittest.TestCase):
    def test_second_function_does_not_start_overheated(self):
        w = empty_world()
        w.owned = ORDER[:1]
        w.shots = [(0.0, "constant")] * C.HEAT_LIMIT
        w._take(Item("function", "f(x)", 0, 0))
        self.assertEqual(w.heat("constant"), 0)

    def test_underground_shot_costs_nothing(self):
        w = empty_world()
        w.current, w.coefs["constant"], w.digits, w.mix = "constant", -1.5, [5], 1
        self.assertFalse(w.fire())
        self.assertEqual((w.shots, w.digits, w.bullets), ([], [5], []))
        w.y, w.fire_wait = 3.0, 0                       # 발판 위에서는 땅 위로 지나간다
        self.assertTrue(w.fire())

    def test_split_starts_where_enemy_was_hit(self):
        w = empty_world()
        w.enemies, w.power = [Enemy("sum", 60, 1.2, 1.0, -1)], {"÷": 9}
        w.fire()
        self.assertEqual(len(w.bullets), 2)
        self.assertLess(w.bullets[0].origin[0], 1.2)

    def test_digit_lands_on_platform(self):
        w = empty_world()
        w.platforms = [(5, 10, 2.5)]
        w.items = [Item("digit", "5", 7, 4.0, 12), Item("digit", "5", 12, 4.0, 12), Item("digit", "5", 7, 1.5, 12)]
        run(w, 2)
        self.assertEqual([round(i.y, 2) for i in w.items], [3.2, 0.7, 0.7])

    def test_not_running_against_screen_edge(self):
        w = empty_world()
        for _ in range(180):
            w.update(DT, Controls(move=-1))
        self.assertFalse(w.moving)

    def test_numbers_do_not_overlap(self):
        w = empty_world()
        w.safe = 1e9
        w.enemies = [Enemy("number", v, 9 + i * 2, 0.55, -1) for i, v in enumerate((5, 12, 7, 20))]
        for i, enemy in enumerate(w.enemies):
            enemy.speed = 1.6 + 0.4 * i                 # 뒤에 있을수록 빨라서 따라잡는다
        for _ in range(60 * 3):
            w.update(DT, Controls())
            xs = sorted(e.x for e in w.enemies)
            self.assertTrue(all(b - a > 1.25 for a, b in zip(xs, xs[1:])), xs)


class AppTest(unittest.TestCase):
    """창 없이 실제 App에 키를 넣어 본다."""

    def setUp(self):
        import os
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        import main
        self.main, self.saved = main, []
        self.real = main.save
        main.save = lambda path, text: self.saved.append(text)      # 진짜 기록은 건드리지 않는다
        self.app = main.App()
        self.app.best = 10
        self.app.new_game()
        self.app.world.enemies, self.app.world.spawn_wait = [], 1e9

    def tearDown(self):
        self.main.save = self.real

    def send(self, kind, **data):
        import pygame
        self.app.handle(pygame.event.Event(getattr(pygame, kind), **data))

    def test_jump_pressed_during_hit_stop_is_kept(self):
        import pygame
        self.app.update(DT)
        self.app.world._hurt()
        self.app.update(DT)
        self.assertGreater(self.app.effects.stop, 0.1)
        self.send("KEYDOWN", key=pygame.K_SPACE)
        for _ in range(20):
            self.app.update(DT)
        self.assertGreater(self.app.world.y, 0.5)

    def test_closing_window_keeps_record(self):
        self.app.world.distance = 500.7
        self.send("QUIT")
        self.assertEqual(self.saved, ["500"])

    def test_leaving_window_pauses(self):
        self.send("WINDOWFOCUSLOST")
        self.assertTrue(self.app.paused)


class TutorialTest(unittest.TestCase):
    def test_new_player_can_be_drawn_before_first_update(self):
        """튜토리얼이 끝난 바로 그 프레임에도 새 주인공을 그려야 한다."""
        import pygame
        from characters import PlayerArt
        from ui import View
        w = World(random.Random(1))
        PlayerArt().draw(pygame.Surface((C.SCREEN_W, C.SCREEN_H)), w, View(w.camera))

    def test_can_be_finished_by_following_hints(self):
        from tutorial import STEPS, Tutorial
        t = Tutorial()
        w, seen = t.world, set()
        for frame in range(60 * 60):
            seen.add(t.index)
            on_top = w.y > 1
            c = Controls(fire=t.index >= 2 and t.wait <= 0)
            if t.index in (0, 1) and not on_top:
                c.move = 1 if w.x < -2 else 0
                c.jump = t.index != 0 and w.x > -5
            w.current = "linear" if t.index == 4 else "constant"
            goal = {3: 2.0, 4: 4.0}.get(t.index)
            if t.index == 4:                    # 표적까지의 기울기에서 a를 구한다
                goal = 5 * (6.85 - w.muzzle()[1]) / (8 - w.muzzle()[0])
            w.coefs[w.current] = snap(goal or 0) if goal else w.coefs[w.current]
            if goal is None and w.current == "constant":
                w.coefs["constant"] = 0.0
            if t.index == 5:
                while w.digits and (not w.loaded or w.loaded[1] != 12):
                    w.next_mix()
            w.update(DT, c)
            t.update(DT)
            if t.finished:
                break
        self.assertTrue(t.finished, t.index)
        self.assertEqual(seen, set(range(len(STEPS))))


class ArtTest(unittest.TestCase):
    def test_knee_keeps_bone_lengths(self):
        from art import bend
        knee = bend((0, 1), (0.3, 0.4), 0.4, 0.42, 1)
        self.assertAlmostEqual(math.dist((0, 1), knee), 0.4)
        self.assertAlmostEqual(math.dist((0.3, 0.4), knee), 0.42)

    def test_foot_does_not_slide(self):
        """딛는 동안 발이 뒤로 밀리는 거리 = 몸이 나아간 거리"""
        from characters import FOOT, STANCE, STRIDE, foot_path

        def toe(phase):
            x, y, tilt = foot_path(phase)
            return x + FOOT * math.cos(tilt), y + FOOT * math.sin(tilt)
        near, far = toe(0.02), toe(STANCE - 0.02)
        self.assertAlmostEqual(near[0] - far[0], (STANCE - 0.04) * STRIDE)
        self.assertAlmostEqual(near[1], 0)
        self.assertAlmostEqual(far[1], 0)

    def test_foot_path_has_no_jumps(self):
        from characters import foot_path
        steps = [foot_path(i / 500) for i in range(501)]
        for a, b in zip(steps, steps[1:]):
            self.assertLess(math.dist(a[:2], b[:2]), 0.05)
            self.assertGreaterEqual(b[1], -1e-9)            # 땅을 파고들지 않는다

    def test_gun_picture_matches_real_muzzle(self):
        """돌아서는 도중에 쏴도 그림의 총구와 총알이 나가는 자리가 같다."""
        from characters import PlayerArt
        w, art = empty_world(), PlayerArt()
        for facing in (1, -1):
            for _ in range(4):                  # 0.07초: 아직 돌아서는 중
                w.update(DT, Controls(move=facing))
                art.update(DT, w)
            w.fire_wait = 0
            w.fire()
            art.handle(w.take_events())
            art.update(DT, w)
            (x, y), angle = art.gun()
            self.assertAlmostEqual(w.x + x, w.muzzle()[0])
            self.assertAlmostEqual(w.y + y, w.muzzle()[1])
            self.assertGreater(math.cos(angle) * facing, 0.9)

    def test_turning_is_continuous(self):
        """돌아서는 동안 총구가 높이를 바꾸지 않고, 걸음도 끊기지 않는다."""
        from characters import PlayerArt
        w, art = empty_world(), PlayerArt()
        for _ in range(30):
            w.update(DT, Controls(move=1))
            art.update(DT, w)
        muzzles, phases = [art.gun()[0]], [art.phase]
        for _ in range(12):
            w.update(DT, Controls(move=-1))
            art.update(DT, w)
            muzzles.append(art.gun()[0])
            phases.append(art.phase)
        xs = [x for x, _ in muzzles]
        self.assertEqual({y for _, y in muzzles}, {C.MUZZLE_Y})
        self.assertEqual(xs, sorted(xs, reverse=True))
        self.assertAlmostEqual(xs[-1], -C.MUZZLE_X)
        self.assertTrue(all(0 < b - a < 0.06 for a, b in zip(phases, phases[1:])))

    def test_pose_settles(self):
        """용수철이 튀어 나가지 않고 가라앉는다. 느린 컴퓨터(0.04초)에서도 같다."""
        from characters import PlayerArt
        w, art = empty_world(), PlayerArt()
        for dt in (DT, 0.04):
            art.handle([("strong", 0, 0, ""), ("hurt", 0, 0, ""), ("jump", 0, 0, "")])
            for _ in range(round(2 / dt)):
                art.update(dt, w)
            for spring in (art.lean, art.crouch, art.head):
                self.assertLess(abs(spring.value), 0.01)


class ColorTest(unittest.TestCase):
    def test_outlined_text_keeps_its_shape(self):
        """테두리를 둘러도 글자 모양이 그대로이고, 투명한 곳에 흰색이 숨어 있지 않다."""
        import pygame
        pygame.font.init()
        from art import outlined, render
        for text, weight in (("11", 0), ("0 처치", 0), ("24", 1)):
            name = "body" if "처" in text else "math"
            plain, image = render(text, name, 58, C.WHITE, weight), outlined(text, name, 58, C.WHITE, weight)
            for x in range(plain.get_width()):
                for y in range(plain.get_height()):
                    if plain.get_at((x, y))[3] == 255:
                        self.assertEqual(image.get_at((x + 3, y + 3)), (255, 255, 255, 255))
            corner = image.get_at((0, 0))
            self.assertEqual(corner, (0, 0, 0, 0))

    def test_backdrop_is_calm(self):
        """배경은 색이 없고 대부분 검은색이며, 달려도 조금씩만 바뀐다."""
        import pygame
        pygame.font.init()
        from backdrop import Backdrop
        frames = []
        for camera in (20, 20 + C.RUN_SPEED / 60):
            surface = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
            Backdrop().draw(surface, camera, 1.0, 8)
            frames.append([surface.get_at((x, y))[:3] for x in range(0, C.SCREEN_W, 2)
                           for y in range(0, C.SCREEN_H, 2)])
        self.assertTrue(all(r == g == b for r, g, b in frames[0]))
        bright = sum(color[0] > 127 for color in frames[0]) / len(frames[0])
        changed = sum(abs(a[0] - b[0]) > 90 for a, b in zip(*frames)) / len(frames[0])
        self.assertLess(bright, 0.03)
        self.assertLess(changed, 0.01)


class WorldTest(unittest.TestCase):
    def test_starts_with_single_one(self):
        w = World(random.Random(1))
        self.assertEqual([e.value for e in w.enemies], [1])
        self.assertEqual(w.owned, ["constant"])

    def test_jump_and_land_on_platform(self):
        w = empty_world()
        w.platforms = [(-2, 2, 2.8)]
        w.update(DT, Controls(jump=True))
        run(w, 1.2)
        self.assertEqual((w.y, w.on_ground), (2.8, True))

    def test_hurt_once_then_safe(self):
        w = empty_world()
        w.enemies = [Enemy("number", 9, 0.2, 0.55, -1)]
        run(w, 0.5)
        self.assertEqual(w.hp, C.PLAYER_HP - 1)

    def test_function_item_unlocks_in_order_and_returns_if_missed(self):
        w = empty_world()
        w.items = [Item("function", "f(x)", w.x, 1)]
        w.update(DT, Controls())
        self.assertEqual((w.owned, w.current), (ORDER[:2], "linear"))
        w.items = [Item("function", "f(x)", w.camera - 2, 1)]
        w.update(DT, Controls())
        self.assertAlmostEqual(w.next_function, w.distance + C.FUNCTION_RETRY, delta=0.1)

    def test_enemy_count_is_limited(self):
        w = World(random.Random(3))
        w.hp = 10 ** 9
        w.distance = 500
        for _ in range(60 * 60):
            w.update(DT, Controls())
            self.assertLessEqual(len(w.enemies), C.MAX_ENEMIES)

    def test_dropped_digit_disappears(self):
        w = empty_world()
        w.items = [Item("digit", "3", 8, 1, C.DIGIT_LIFE)]
        run(w, C.DIGIT_LIFE + 0.1)
        self.assertEqual(w.items, [])

    def test_enemies_get_bigger(self):
        self.assertGreater(max_value(500), max_value(0))
        rng = random.Random(2)
        self.assertTrue(all(make_enemy(rng, 0, 5, -1).kind == "number" for _ in range(30)))
        self.assertEqual({make_enemy(rng, 300, 5, -1).kind for _ in range(200)}, set(C.ENEMIES))

    def test_every_item_is_reachable(self):
        """맵에 놓이는 아이템은 땅이나 발판 바로 위에 있다."""
        w = World(random.Random(5))
        w.hp = 10 ** 9
        for _ in range(3000):
            w.update(DT, Controls(move=1))
            for item in w.items:
                if item.kind != "digit" and w.camera + 1 < item.x < w.camera + C.VIEW_W:
                    floors = [0.0] + [h for l, r, h in w.platforms if l <= item.x <= r]
                    self.assertTrue(any(abs(item.y - 0.9 - h) < 1e-6 for h in floors))
        self.assertGreater(w.distance, 300)
        self.assertLess(len(w.platforms) + len(w.items), 60)       # 지나간 것은 지워진다


if __name__ == "__main__":
    unittest.main()

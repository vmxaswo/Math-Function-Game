"""실행, 키보드 입력, 화면 전환"""
from pathlib import Path

import pygame

import config as C
import ui
from art import shatter
from backdrop import Backdrop
from characters import PlayerArt
from effects import Effects, Sounds
from tutorial import STEPS, Tutorial
from world import Controls, World

HERE = Path(__file__).resolve().parent
BEST_PATH, TUTORIAL_PATH = HERE / C.BEST_FILE, HERE / C.TUTORIAL_FILE


def load_best():
    try:
        return int(BEST_PATH.read_text())
    except (OSError, ValueError):
        return 0


def save(path, text):
    try:
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
    except OSError:
        print("기록을 저장하지 못했습니다.")


def save_best(value):
    save(BEST_PATH, str(value))


class App:
    """title → (tutorial) → play → dying → result → play → ..."""

    def __init__(self):
        pygame.mixer.pre_init(Sounds.RATE, -16, 1, 512, allowedchanges=0)
        pygame.init()
        pygame.display.set_caption("수직선 위의 총잡이")
        info = pygame.display.Info()
        scale = min(1, info.current_w * 0.95 / C.SCREEN_W, info.current_h * 0.88 / C.SCREEN_H)
        self.window = pygame.display.set_mode(
            (int(C.SCREEN_W * scale), int(C.SCREEN_H * scale)), pygame.RESIZABLE)
        pygame.key.stop_text_input()        # 한글 입력 상태여도 키가 먹게 한다
        self.canvas = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        self.effects = Effects(Sounds())
        self.backdrop = Backdrop()
        for digit in range(1, 10):          # 자주 쓰는 조각을 미리 잘라 둔다
            shatter(str(digit), 66 + digit // 2, C.WHITE)
        self.best = load_best()
        self.running, self.screen, self.paused = True, "title", False
        self.tutorial = None
        self.first_time = not TUTORIAL_PATH.exists()
        self.held = set()                   # 지금 누르고 있는 키
        self.title_scene()

    def title_scene(self):
        """시작 화면 뒤에서 주인공이 끝없이 달린다."""
        self.world, self.player, self.screen_time = World(), PlayerArt(), 0.0
        self.world.enemies, self.world.items = [], []
        self.world.spawn_wait = self.world.next_operator = self.world.next_function = float("inf")
        self.world.change_coef(-2)          # 총을 살짝 내려 든 자세

    def new_game(self):
        self.world, self.player = World(), PlayerArt()
        self.effects.clear()
        self.jump_time = self.hold_time = 0.0
        self.paused, self.is_new = False, False
        self.screen_time = 0.0
        self.screen, self.tutorial = "play", None

    def start_tutorial(self):
        self.new_game()
        self.tutorial, self.screen = Tutorial(), "tutorial"
        self.world = self.tutorial.world

    def end_tutorial(self):
        """끝내거나 건너뛰면 다음부터는 저절로 나오지 않는다."""
        self.first_time = False
        save(TUTORIAL_PATH, "done")
        self.new_game()

    # ── 입력 ──
    def handle(self, event):
        if event.type == pygame.QUIT:
            if self.screen == "play":
                self.keep_best()            # 도중에 창을 닫아도 기록은 남긴다
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            self.window = pygame.display.get_surface()
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.held.clear()
            if self.screen in ("play", "tutorial"):
                self.paused = True
        elif event.type == pygame.KEYUP:
            self.held.discard(event.key)
        elif event.type == pygame.KEYDOWN:
            self.held.add(event.key)
            if self.screen == "tutorial" and event.key == pygame.K_RETURN:
                self.end_tutorial()
            elif self.screen in ("play", "tutorial"):
                self.play_key(event.key)
            elif self.screen == "title" and (event.key == pygame.K_t or
                                             event.key == pygame.K_RETURN and self.first_time):
                self.start_tutorial()
            elif event.key == pygame.K_RETURN and (
                    self.screen == "title" or self.screen == "result" and self.screen_time > 0.6):
                self.new_game()

    def play_key(self, key):
        world = self.world
        if key == pygame.K_p:
            self.paused = not self.paused
        elif self.paused:
            return
        elif key == pygame.K_SPACE:
            self.jump_time = 0.12           # 착지 직전에 눌러도 점프가 된다
        elif key == pygame.K_k:
            world.next_mix()
        elif pygame.K_1 <= key <= pygame.K_9:
            world.select(key - pygame.K_1)
        elif key in (pygame.K_w, pygame.K_s):
            world.change_coef(C.COEF_STEP if key == pygame.K_w else -C.COEF_STEP)
            self.hold_time = self.coef_rest = 0.0

    def hold_coef(self, dt):
        """W나 S를 누르고 있으면 계수가 0.1씩 빠르게 이어서 변한다."""
        way = (pygame.K_w in self.held) - (pygame.K_s in self.held)
        if not way:
            return
        self.hold_time += dt
        if self.hold_time > C.COEF_HOLD_DELAY:
            self.coef_rest += C.COEF_SPEED * dt
            while self.coef_rest >= C.COEF_STEP:
                self.world.change_coef(way * C.COEF_STEP)
                self.coef_rest -= C.COEF_STEP

    # ── 매 프레임 ──
    def update(self, dt):
        if self.paused:
            return
        self.screen_time += dt
        if self.screen == "title":
            self.world.update(dt, Controls(move=1))
            self.world.take_events()
            self.player.update(dt, self.world)
        elif self.screen in ("play", "tutorial"):
            self.update_play(dt)
        else:                               # 쓰러진 뒤에는 조각만 느리게 움직인다
            self.effects.update(dt, dt * 0.35 if self.screen == "dying" else dt)
            if self.screen == "dying" and self.screen_time > C.DEATH_TIME:
                self.screen, self.screen_time = "result", 0.0

    def update_play(self, dt):
        self.hold_coef(dt)
        game_dt = self.effects.game_time(dt)        # 순간 멈춤 중이면 0
        if game_dt:                                 # 멈춘 동안 누른 점프는 풀릴 때까지 기억한다
            self.jump_time = max(0, self.jump_time - dt)
            self.step_world(game_dt)
        self.effects.update(dt, game_dt)
        if self.tutorial and self.tutorial.finished:
            self.end_tutorial()
        if self.world.lost and self.screen == "play":
            self.finish()

    def step_world(self, dt):
        world = self.world
        controls = Controls(move=(pygame.K_d in self.held) - (pygame.K_a in self.held),
                            jump=self.jump_time > 0, fire=pygame.K_j in self.held)
        if controls.jump and world.on_ground:
            self.jump_time = 0
        steps = int(self.player.phase * 2)
        world.update(dt, controls)
        events = world.take_events()
        if self.tutorial and self.tutorial.update(dt):
            events.append(("success", world.x, world.y, ""))
        self.player.handle(events)
        if self.player.update(dt, world):
            events.append(("land", world.x, world.y, ""))
        elif world.on_ground and int(self.player.phase * 2) != steps:
            events.append(("step", world.x, world.y, ""))
        self.effects.handle(events, world.facing)

    def finish(self):
        self.screen, self.screen_time = "dying", 0.0
        for x, y in self.player.scarf[::2] + [(self.world.x, self.world.y + h / 4) for h in range(7)]:
            self.effects.spray(x, y, 7, C.WHITE, 9)
        self.effects.shake = 22
        self.keep_best()

    def keep_best(self):
        distance = int(self.world.distance)
        if distance > self.best:
            self.best, self.is_new = distance, True
            save_best(distance)

    def draw(self):
        title = self.screen == "title"
        ui.draw_world(self.canvas, self.world, self.effects, self.backdrop, self.player,
                      level=5 if title else None, dead=self.screen in ("dying", "result"))
        if title:
            ui.draw_title(self.canvas, self.screen_time, self.best)
        elif self.screen in ("play", "tutorial"):
            ui.draw_hud(self.canvas, self.world, self.effects)
            if self.tutorial:
                ui.draw_tutorial(self.canvas, self.tutorial, len(STEPS))
        elif self.screen == "result":
            ui.draw_result(self.canvas, self.world, self.screen_time, self.best, self.is_new)
        if self.paused:
            ui.draw_pause(self.canvas)
        self.effects.draw_invert(self.canvas)
        w, h = self.window.get_size()
        scale = min(w / C.SCREEN_W, h / C.SCREEN_H)
        view = pygame.Rect(0, 0, max(1, int(C.SCREEN_W * scale)), max(1, int(C.SCREEN_H * scale)))
        view.center = (w // 2, h // 2)
        self.window.fill(C.BLACK)
        same = view.size == self.canvas.get_size()
        self.window.blit(self.canvas if same else pygame.transform.smoothscale(self.canvas, view.size),
                         view)
        pygame.display.flip()

    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            dt = min(clock.tick(C.FPS) / 1000, 0.04)
            for event in pygame.event.get():
                self.handle(event)
            self.update(dt)
            self.draw()
        pygame.quit()


if __name__ == "__main__":
    App().run()

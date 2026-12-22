"""실행, 키보드 입력, 화면 전환"""
from pathlib import Path

import pygame

import config as C
import ui
from world import Controls, World

BEST_PATH = Path(__file__).resolve().parent / C.BEST_FILE


def load_best():
    try:
        return int(BEST_PATH.read_text())
    except (OSError, ValueError):
        return 0


def save_best(value):
    try:
        BEST_PATH.parent.mkdir(exist_ok=True)
        BEST_PATH.write_text(str(value))
    except OSError:
        print("최고 기록을 저장하지 못했습니다.")


class App:
    """title → play → result → play → ..."""

    def __init__(self):
        pygame.mixer.pre_init(ui.Sounds.RATE, -16, 1, 512, allowedchanges=0)
        pygame.init()
        pygame.display.set_caption("수직선 위의 총잡이")
        info = pygame.display.Info()
        scale = min(1, info.current_w * 0.95 / C.SCREEN_W, info.current_h * 0.88 / C.SCREEN_H)
        self.window = pygame.display.set_mode(
            (int(C.SCREEN_W * scale), int(C.SCREEN_H * scale)), pygame.RESIZABLE)
        pygame.key.stop_text_input()        # 한글 입력 상태여도 키가 먹게 한다
        self.canvas = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        self.effects = ui.Effects(ui.Sounds())
        self.backdrop = ui.Backdrop()
        self.best = load_best()
        self.running, self.screen, self.paused = True, "title", False
        self.held = set()                   # 지금 누르고 있는 키

    def new_game(self):
        self.world = World()
        self.effects.clear()
        self.jump_time = self.hold_time = 0.0
        self.paused, self.is_new = False, False
        self.screen = "play"

    # ── 입력 ──
    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            self.window = pygame.display.get_surface()
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.held.clear()
        elif event.type == pygame.KEYUP:
            self.held.discard(event.key)
        elif event.type == pygame.KEYDOWN:
            self.held.add(event.key)
            if self.screen == "play":
                self.play_key(event.key)
            elif event.key == pygame.K_RETURN and (self.screen == "title" or self.result_time > 0.6):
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
            world.toggle_digit()
        elif pygame.K_1 <= key <= pygame.K_8:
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
        if self.screen == "result":
            self.result_time += dt
        if self.screen != "play" or self.paused:
            return
        self.hold_coef(dt)
        self.jump_time = max(0, self.jump_time - dt)
        controls = Controls(move=(pygame.K_d in self.held) - (pygame.K_a in self.held),
                            jump=self.jump_time > 0, fire=pygame.K_j in self.held)
        if controls.jump and self.world.on_ground:
            self.jump_time = 0
        self.world.update(dt, controls)
        self.effects.handle(self.world.take_events(), C.FUNCTION_COLORS[self.world.current])
        self.effects.update(dt)
        if self.world.lost:
            self.finish()

    def finish(self):
        self.screen, self.result_time = "result", 0.0
        distance = int(self.world.distance)
        if distance > self.best:
            self.best, self.is_new = distance, True
            save_best(distance)

    def draw(self):
        if self.screen == "title":
            ui.draw_title(self.canvas, self.best)
        else:
            ui.draw_world(self.canvas, self.world, self.effects, self.backdrop)
            if self.screen == "result":
                ui.draw_result(self.canvas, self.world, self.best, self.is_new)
            elif self.paused:
                ui.draw_text(self.canvas, "잠깐 멈춤 (P)", (640, 330), 48, bold=True, anchor="center")
        w, h = self.window.get_size()
        scale = min(w / C.SCREEN_W, h / C.SCREEN_H)
        view = pygame.Rect(0, 0, max(1, int(C.SCREEN_W * scale)), max(1, int(C.SCREEN_H * scale)))
        view.center = (w // 2, h // 2)
        self.window.fill(C.WHITE)
        self.window.blit(pygame.transform.smoothscale(self.canvas, view.size), view)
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

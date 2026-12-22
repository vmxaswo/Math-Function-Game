"""실행과 화면 전환"""
import pygame

import config as C
import logger
import rewards
import ui
from combat import Battle
from functions import WEAPONS, make_weapon

SKILL_KEYS = {pygame.K_q: "derivative", pygame.K_w: "integral"}
CLEAR_DELAY = 1.3       # 웨이브가 끝난 뒤 보상 화면까지의 여유(초)
CLICK_GUARD = 0.4       # 화면이 바뀐 직후의 실수 클릭을 막는 시간(초)


class App:
    """화면 이름(self.screen)에 따라 입력과 그리기를 나눈다.

    title → learn → play → (learn / card / upgrade) → play → ... → result
    """

    def __init__(self):
        pygame.mixer.pre_init(ui.Sounds.RATE, -16, 1, 512, allowedchanges=0)
        pygame.init()
        pygame.display.set_caption("그래프 방어선")
        self.window = pygame.display.set_mode(self.window_size(), pygame.RESIZABLE)
        self.canvas = pygame.Surface((C.SCREEN_W, C.SCREEN_H))
        self.effects = ui.Effects(ui.Sounds())
        self.nickname = ""
        self.running = True
        self.mouse = (0, 0)
        self.go("title")

    @staticmethod
    def window_size():
        """작은 노트북 화면에서도 창이 다 보이게 줄인다."""
        info = pygame.display.Info()
        scale = min(1, info.current_w * 0.95 / C.SCREEN_W, info.current_h * 0.88 / C.SCREEN_H)
        return int(C.SCREEN_W * scale), int(C.SCREEN_H * scale)

    # ── 화면 전환 ──
    def go(self, screen):
        self.screen, self.screen_time = screen, 0
        if screen == "title":
            pygame.key.start_text_input()
        else:
            pygame.key.stop_text_input()

    def new_game(self):
        self.stats, self.log = rewards.Stats(), logger.PlayLog()
        self.battle = Battle(self.stats, self.log)
        self.weapons = {key: make_weapon(key) for key in WEAPONS}
        self.learn("quadratic")

    def learn(self, key):
        self.current = key
        self.effects.clear()
        self.control = ui.GraphInput(make_weapon(key))      # 연습용 그래프
        self.go("learn")

    def start_wave(self, number):
        if number != 1:
            self.battle.start_wave(number)
        self.control = ui.GraphInput(self.weapons[self.current])
        self.shot_waiting = False
        self.clear_time = 0
        self.effects.clear()
        name = self.battle.boss.name if self.battle.boss else f"웨이브 {number}"
        self.effects.float_text(name, (4, 1), 64, C.BLACK, 1.5)
        self.go("play")

    def give_reward(self):
        kind, name = rewards.WAVE_REWARDS[self.battle.wave]
        self.stats.unlock(kind, name)
        if kind == "weapon":
            self.learn(name)
        elif kind == "skill":
            self.card = name
            self.go("card")
        elif kind == "upgrade":
            self.choices = rewards.roll_upgrades(self.stats)
            self.go("upgrade")
        else:
            self.finish(won=True)

    def finish(self, won):
        self.won = won
        row = logger.to_row(self.log, self.nickname, self.battle.wave, won, self.battle.hp)
        try:
            logger.save_csv(row)
            self.saved = True
        except OSError:
            self.saved = False
        self.go("result")

    def next_wave(self):
        """1웨이브 앞의 연습 화면이면 1웨이브, 아니면 다음 웨이브"""
        first = self.screen == "learn" and self.current == "quadratic"
        self.start_wave(1 if first else self.battle.wave + 1)

    # ── 입력 ──
    def to_canvas(self, pos):
        """창 크기가 바뀌어도 마우스 위치를 논리 해상도로 바꾼다."""
        view = self.view_rect()
        return ((pos[0] - view.x) * C.SCREEN_W / view.w, (pos[1] - view.y) * C.SCREEN_H / view.h)

    def view_rect(self):
        w, h = self.window.get_size()
        scale = min(w / C.SCREEN_W, h / C.SCREEN_H)
        view = pygame.Rect(0, 0, max(1, int(C.SCREEN_W * scale)), max(1, int(C.SCREEN_H * scale)))
        view.center = (w // 2, h // 2)
        return view

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            self.window = pygame.display.get_surface()
        elif event.type == pygame.MOUSEMOTION:
            self.mouse = self.to_canvas(event.pos)
            if self.screen in ("learn", "play"):
                self.control.move(self.mouse)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.press(self.to_canvas(event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.release()
        elif event.type == pygame.MOUSEWHEEL and self.screen in ("learn", "play"):
            self.control.wheel(event.y)
        elif event.type == pygame.TEXTINPUT and self.screen == "title":
            self.nickname = (self.nickname + event.text)[:12]
        elif event.type == pygame.KEYDOWN:
            self.key(event.key)

    def press(self, pos):
        if self.screen == "play":
            if self.control.press(pos):
                self.shot_waiting = False
        elif self.screen == "learn" and self.control.press(pos):
            return
        elif self.screen_time < CLICK_GUARD:
            return
        elif self.screen == "learn":
            if ui.NEXT_BUTTON.collidepoint(pos):
                self.next_wave()
        elif self.screen == "upgrade":
            for i, rect in enumerate(ui.upgrade_rects()):
                if rect.collidepoint(pos):
                    self.choose_upgrade(i)
                    break
        elif ui.CENTER_BUTTON.collidepoint(pos):
            {"title": self.new_game, "card": self.next_wave,
             "result": lambda: self.go("title")}[self.screen]()

    def release(self):
        if self.screen == "learn" and self.control.release():
            self.effects.fire(self.control.weapon, "")
            self.effects.sounds.play("fire")
        elif self.screen == "play" and self.control.release():
            self.shot_waiting = True        # 대기시간 중이면 끝나는 순간 발사된다

    def key(self, key):
        if self.screen == "title":
            if key == pygame.K_BACKSPACE:
                self.nickname = self.nickname[:-1]
            elif key == pygame.K_RETURN:
                self.new_game()
        elif self.screen == "play":
            # 조준하는 도중에는 함수와 스킬을 바꿀 수 없다.
            if self.control.held:
                return
            if key in SKILL_KEYS:
                self.battle.toggle_skill(SKILL_KEYS[key])
            elif pygame.K_1 <= key <= pygame.K_4:
                self.switch_weapon(list(WEAPONS)[key - pygame.K_1])
        elif self.screen == "upgrade" and pygame.K_1 <= key <= pygame.K_3:
            self.choose_upgrade(key - pygame.K_1)

    def switch_weapon(self, key):
        if key in self.stats.weapons:
            self.current = key
            self.control.use(self.weapons[key])
            self.shot_waiting = False

    def choose_upgrade(self, index):
        rewards.apply_upgrade(self.stats, self.choices[index])
        self.next_wave()

    # ── 매 프레임 ──
    def update(self, dt):
        self.screen_time += dt
        self.effects.update(dt)
        if self.screen != "play":
            return
        if self.shot_waiting and self.battle.fire(self.control.weapon):
            self.shot_waiting = False
        self.battle.update(dt)
        self.effects.handle_all(self.battle.take_events(), self.control.weapon)
        if self.battle.lost:
            self.finish(won=False)
        elif self.battle.cleared:
            self.clear_time += dt
            if self.clear_time > CLEAR_DELAY:
                self.give_reward()

    def draw(self):
        if self.screen == "title":
            ui.draw_title(self.canvas, self.nickname)
        elif self.screen == "learn":
            ui.draw_learn(self.canvas, self.control, self.effects, self.control.changed())
        elif self.screen == "play":
            ui.draw_battle(self.canvas, self.battle, self.control, self.effects,
                           self.control.changed())
        elif self.screen == "card":
            title, lines = rewards.SKILL_GUIDES[self.card]
            ui.draw_card(self.canvas, title, lines, ui.skill_color(self.card))
        elif self.screen == "upgrade":
            ui.draw_upgrades(self.canvas, self.choices, self.mouse)
        elif self.screen == "result":
            ui.draw_result(self.canvas, self.won, self.battle.wave, self.log, self.saved)
        view = self.view_rect()
        self.window.fill(C.WHITE)
        self.window.blit(pygame.transform.smoothscale(self.canvas, view.size), view)
        pygame.display.flip()

    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            dt = min(clock.tick(C.FPS) / 1000, 0.05)    # 창을 옮겨도 적이 순간이동하지 않게
            for event in pygame.event.get():
                self.handle(event)
            self.update(dt)
            self.draw()
        pygame.quit()


if __name__ == "__main__":
    App().run()

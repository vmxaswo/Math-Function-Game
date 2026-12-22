"""적, 함수 적, 보스. Pygame을 쓰지 않는다."""
from fractions import Fraction

import config as C


class Enemy:
    """일반 적: circle(원), triangle(삼각형), square(사각형)"""
    is_function = False

    def __init__(self, kind, x, y):
        data = C.ENEMIES[kind]
        self.kind, self.x, self.y = kind, x, y
        self.hp = self.max_hp = data["hp"]
        self.speed, self.radius, self.damage = data["speed"], data["radius"], data["damage"]

    @property
    def alive(self):
        return self.hp > 0

    @property
    def on_screen(self):
        return self.x <= C.X_MAX

    def move(self, dt):
        self.x -= self.speed * dt

    def reached_line(self):
        return self.x - self.radius <= C.X_MIN


SUPERSCRIPT = {2: "²", 3: "³"}


def monomial_text(coef, degree):
    """단항식을 글자로: (3, 2) → '3x²'"""
    if coef == 0:
        return "0"
    if degree == 0:
        return str(coef)
    number = "" if coef == 1 else str(coef) if coef.denominator == 1 else f"({coef})"
    return f"{number}x{SUPERSCRIPT.get(degree, '')}"


class FunctionEnemy(Enemy):
    """식이 곧 체력인 적. coef·x^degree 꼴이다."""
    is_function = True
    kind = "function"

    def __init__(self, coef, degree, x, y):
        self.x, self.y = x, y
        self.coef, self.degree = Fraction(coef), degree
        self.radius, self.damage = C.FUNC_RADIUS, C.FUNC_DAMAGE
        self.differentiated = False     # 한 번이라도 미분됐는가 (기록용)

    @property
    def alive(self):
        return self.coef != 0

    @property
    def speed(self):
        return C.FUNC_SPEED[self.degree]

    def text(self):
        return monomial_text(self.coef, self.degree)

    def differentiate(self):
        """(c·xⁿ)' = c·n·xⁿ⁻¹,  상수의 미분은 0"""
        self.coef *= self.degree
        self.degree = max(0, self.degree - 1)

    def integrate(self):
        """∫c·xⁿ dx = c/(n+1)·xⁿ⁺¹ + C.  차수는 3까지만 오른다."""
        if self.degree >= C.MAX_DEGREE:
            return False
        self.degree += 1
        self.coef /= self.degree
        return True


class Boss:
    """약점을 드러내는 보스. phases = [{"hp", "patterns": [{"points", "answer"}]}]"""

    def __init__(self, name, phases):
        self.name, self.phases = name, phases
        self.phase = self.pattern = 0
        self.hp = self.max_hp = phases[0]["hp"]

    @property
    def alive(self):
        return self.hp > 0

    @property
    def points(self):
        return self.phases[self.phase]["patterns"][self.pattern]["points"]

    def take_damage(self, amount, all_hit):
        """모든 약점을 맞히면 다음 배치로 넘어간다. 단계가 바뀌면 True."""
        self.hp = max(0, self.hp - amount)
        if self.hp == 0 and self.phase + 1 < len(self.phases):
            self.phase += 1
            self.pattern = 0
            self.hp = self.max_hp = self.phases[self.phase]["hp"]
            return True
        if all_hit:
            self.pattern = (self.pattern + 1) % len(self.phases[self.phase]["patterns"])
        return False

"""조절용 수치 모음. 길이 단위는 '칸'(1칸 = UNIT 픽셀), 시간 단위는 초."""

# ── 화면 ───────────────────────────────
SCREEN_W, SCREEN_H = 1280, 720
FPS = 60
UNIT = 48
GROUND_Y = 620                  # 땅(y = 0)이 그려지는 화면 높이
VIEW_W = SCREEN_W / UNIT        # 화면에 보이는 가로 칸 수
VIEW_TOP = GROUND_Y / UNIT      # 화면 위 끝의 높이
CAMERA_LEAD = 9                 # 주인공은 화면 왼쪽에서 이만큼 떨어져 있다

# ── 색: 검정, 흰색, 노랑 하나만 쓴다. 노랑은 '내 것'(총알, 조준, 아이템)이다 ──
BLACK = (3, 3, 4)
WHITE = (245, 245, 240)
ACCENT = (255, 206, 0)
ACCENT_DIM = (112, 91, 6)
GRAY = (138, 138, 140)
DARK = (52, 52, 56)

# ── 연출 ───────────────────────────────
BLOOM = 115                     # 빛 번짐 세기 (0이면 끔, 느린 컴퓨터는 0으로)
GRAIN = True                    # 필름 입자
STOP_HIT, STOP_KILL, STOP_STRONG, STOP_HURT = 0.0, 0.035, 0.08, 0.16   # 순간 멈춤(초)
DEATH_TIME = 1.6                # 쓰러진 뒤 결과 화면까지

# ── 주인공 ──────────────────────────────
PLAYER_HP = 5
RUN_SPEED = 7.0
JUMP_SPEED = 14.5
GRAVITY = 32.0
PLAYER_W, PLAYER_H = 0.7, 1.7
MUZZLE_X, MUZZLE_Y = 0.8, 1.1   # 발밑에서 잰 총구 위치. 여기가 함수의 원점이다
HURT_SAFE_TIME = 1.3            # 맞은 뒤 무적 시간

# ── 총과 조준 ─────────────────────────────
COEF_LIMIT = 5.0
COEF_STEP = 0.1
COEF_SPEED = 5.0                # 키를 누르고 있을 때 1초에 변하는 계수
COEF_HOLD_DELAY = 0.18          # 이보다 오래 누르면 연속으로 변한다
FIRE_COOLDOWN = 0.28
BULLET_SPEED = 20.0
BULLET_RADIUS = 0.16
BULLET_RANGE = 26.0             # 곡선을 따라 날아가는 최대 길이
BULLET_STEP = 0.15              # 이만큼씩 나눠 움직여 적을 뚫고 지나가지 않게 한다
DAMAGE = 3
DIGIT_BULLET_RADIUS = 0.34
MAX_DIGITS = 5                  # 들고 다닐 수 있는 숫자 개수
DIGIT_DROP_CHANCE = 0.3
DIGIT_LIFE = 12.0               # 떨어진 숫자가 사라지기까지의 시간

# ── 연산 기호 (내 총 강화) ──────────────────────
OPERATOR_TIME = 12.0
PLUS_DAMAGE = 3                 # +: 피해 증가
MINUS_COOLDOWN = 0.55           # -: 대기시간에 곱하는 값
TIMES_SPREAD = 0.8              # ×: 양옆 총알의 계수 차이
DIVIDE_COEF = 2.0               # ÷: 갈라진 총알의 계수 (위아래로 ±)
DIVIDE_DAMAGE = 0.5             # ÷: 갈라진 총알의 피해 비율
OPERATOR_EVERY = 20.0           # 연산 기호가 놓이는 간격(칸)

# ── f(x) 아이템 ──────────────────────────
FUNCTION_FIRST = 30.0
FUNCTION_EVERY = 60.0
FUNCTION_RETRY = 25.0           # 놓치면 이만큼 더 가서 다시 나온다

# ── 적 ────────────────────────────────
MAX_ENEMIES = 25                # 한 번에 나와 있을 수 있는 적의 수
SPAWN_START, SPAWN_MIN = 2.6, 0.55      # 적이 나오는 간격(처음, 최소)
SPAWN_FASTER = 300.0            # 간격이 1초 줄어드는 데 필요한 거리
VALUE_BASE = 3                  # 처음 적의 최대 숫자
VALUE_GROWTH = 22.0             # 이만큼 갈 때마다 최대 숫자가 1 커진다
BEHIND_FROM, BEHIND_CHANCE = 120.0, 0.2  # 이 거리부터 뒤에서도 나온다
#             처음 나오는 거리, 속도, 반지름, 숫자 배율, 나올 비중
ENEMIES = {
    "number": {"from": 0,   "speed": 2.2, "radius": 0.55, "scale": 1.0, "weight": 5},
    "wave":   {"from": 50,  "speed": 2.8, "radius": 0.50, "scale": 0.7, "weight": 3},
    "root":   {"from": 100, "speed": 3.0, "radius": 0.55, "scale": 1.0, "weight": 3},
    "sum":    {"from": 170, "speed": 1.0, "radius": 0.90, "scale": 4.0, "weight": 1},
}
SPEED_SPREAD = 0.2              # 적마다 빠르기를 ±20% 다르게 해 한곳에 겹치지 않게 한다
SUM_EVERY = 3.5                 # Σ가 숫자 적을 만들어 내는 간격

# ── 기록 ───────────────────────────────
BEST_FILE = "records/math_shooter_best.txt"

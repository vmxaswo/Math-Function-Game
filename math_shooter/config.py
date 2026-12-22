"""조절용 수치 모음. 길이 단위는 '칸'(1칸 = UNIT 픽셀), 시간 단위는 초."""

# ── 화면 ───────────────────────────────
SCREEN_W, SCREEN_H = 1280, 720
FPS = 60
UNIT = 48
GROUND_Y = 620                  # 땅(y = 0)이 그려지는 화면 높이
VIEW_W = SCREEN_W / UNIT        # 화면에 보이는 가로 칸 수
VIEW_TOP = GROUND_Y / UNIT      # 화면 위 끝의 높이
CAMERA_LEAD = 9                 # 주인공은 화면 왼쪽에서 이만큼 떨어져 있다

# ── 색: 흰색과 검은색 두 가지만 쓴다 ─────────────────
# 구분은 색 대신 굵기와 흑백 반전으로 한다.
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

# ── 연출 ───────────────────────────────
STOP_HIT, STOP_KILL, STOP_STRONG, STOP_HURT = 0.0, 0.035, 0.08, 0.16   # 순간 멈춤(초)
DEATH_TIME = 1.6                # 쓰러진 뒤 결과 화면까지

# ── 주인공 ──────────────────────────────
PLAYER_HP = 5
RUN_SPEED = 7.0
JUMP_SPEED = 14.5
GRAVITY = 32.0
PLAYER_W, PLAYER_H = 0.7, 1.7
MUZZLE_X, MUZZLE_Y = 1.8, 1.1   # 발밑에서 잰 총구 위치. 여기가 함수의 원점이다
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
WALL_SPAN = 26.0                # 점근선이 있는 함수는 가로로 이만큼까지 난다
MAX_DIGITS = 5                  # 들고 다닐 수 있는 숫자 개수
DIGIT_DROP_CHANCE = 0.3
DIGIT_LIFE = 12.0               # 떨어진 숫자가 사라지기까지의 시간

# ── 과열: 같은 함수만 쏘지 않게 하는 장치 ─────────────
HEAT_WINDOW = 20.0              # 최근 몇 초 동안의 발사 수를 셀까
HEAT_LIMIT = 24                 # 그동안 한 함수로 이만큼 쏘면 과열된다
HEAT_DAMAGE = 1 / 3             # 과열된 함수의 피해 비율
COEF_MIN = 1.0                  # 상수함수 말고는 |a|가 이보다 작아질 수 없다 (a = 0이면 모두 y = 0)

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
# 총을 든 숫자는 나를 조준해 직선으로 쏜다. 쏘기 직전에 총구에 고리가 모인다.
GUN_FROM = 60.0                 # 이 거리부터 나온다
GUN_CHANCE = 0.5                # 숫자가 총을 들 확률
GUN_FIRST = 0.9                 # 화면에 나타나 첫 발을 쏘기까지(초)
GUN_EVERY = 2.2                 # 그 뒤로 쏘는 간격(초)
GUN_WARN = 0.6                  # 쏘기 전에 알려 주는 시간
GUN_RANGE = 17.0                # 이보다 멀면 쏘지 않는다
SHOT_SPEED = 7.5
SHOT_RADIUS = 0.2
SHOT_LIFE = 4.0
# 하늘을 나는 ∫는 둘 중 하나다: 멀찍이 떠서 총을 쏘거나, 멈칫했다가 내 자리로 돌진한다.
WAVE_GUN_CHANCE = 0.5           # 총을 들 확률. 나머지는 박치기를 한다
WAVE_HOVER = 8.0                # 총 든 ∫가 멈춰 서는 거리
RAM_RANGE = 7.0                 # 이만큼 가까워지면 박치기를 준비한다
RAM_AIM = 0.55                  # 멈칫하는 시간 (피하라는 신호)
RAM_SPEED = 13.0
RAM_REST = 1.4                  # 박치기 뒤 다시 노리기까지
QUEUE_GAP = 1.35                # 줄지어 오는 숫자 사이의 간격. 겹치면 체력을 읽을 수 없다
SUM_EVERY = 3.5                 # Σ가 숫자 적을 만들어 내는 간격

# ── 기록 ───────────────────────────────
BEST_FILE = "records/math_shooter_best.txt"
TUTORIAL_FILE = "records/math_shooter_tutorial.txt"     # 있으면 튜토리얼을 이미 한 것

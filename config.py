"""조절용 수치 모음. 난이도나 느낌을 바꾸고 싶으면 이 파일만 고치면 된다."""

# ── 좌표평면 ──────────────────────────────
X_MIN, X_MAX = 0, 8
Y_MIN, Y_MAX = -3, 3

# ── 화면 (논리 해상도. 실제 창 크기에 맞춰 늘리거나 줄인다) ──
SCREEN_W, SCREEN_H = 1280, 780
FPS = 60
UNIT = 108                # 좌표 1칸의 픽셀 수
PLOT_LEFT, PLOT_TOP = 50, 106
MARKER_RADIUS = 9         # 그래프의 기준점 그림 크기(픽셀)
FONT_NAMES = ["malgungothic", "applesdgothicneo", "applegothic", "nanumgothic",
              "nanumbarungothic", "notosanscjkkr", "notosanskr"]

# ── 색 (선명한 색은 그래프, 공격, 약점에만) ──
WHITE = (255, 255, 255)
BLACK = (25, 25, 30)
GRID = (228, 230, 234)
GRAY = (120, 125, 133)
LIGHT = (243, 244, 247)
ENEMY_FILL = (196, 200, 207)
ENEMY_LINE = (70, 74, 82)
GRAPH_COLORS = {"quadratic": (37, 99, 235), "cubic": (147, 51, 234),
                "quartic": (217, 70, 40), "sine": (13, 148, 136)}
CHANGED = (230, 30, 90)       # 끄는 동안 바뀐 계수
DERIVATIVE = (234, 120, 0)
INTEGRAL = (22, 163, 74)
WEAK = (225, 29, 72)

# ── 그래프 계수 제한 ─────────────────────────
COEF_STEP = 0.05           # 마우스 위치와 위아래 이동(q)의 최소 단위
WHEEL_STEP = 0.1           # 휠 한 칸에 위아래로 움직이는 거리
MAX_A = 2.0                # 이차함수의 |a| 한도
MIN_PERIOD, MAX_PERIOD = 2.0, 32.0   # 최대는 첫 봉우리가 화면 오른쪽 끝에 올 때
CUBIC_MIN_K = 0.6
QUARTIC_MIN_H = 0.5
QUARTIC_DEPTH = 1.0        # 사차함수의 극솟값이 출발점·극댓값보다 내려가는 깊이

# ── 계산 정밀도 ───────────────────────────
DIFF_H = 1e-4              # 중앙차분의 h
INTEGRAL_STEPS = 640       # 사다리꼴 개수

# ── 발사와 스킬 ───────────────────────────
BASE_HP = 20
SHOT_COOLDOWN = 0.5
SHOT_DAMAGE = 10
HIT_MARGIN = 0.1           # 적 반지름에 더하는 명중 여유
DERIVATIVE_COOLDOWN = 2.0
INTEGRAL_DAMAGE = 40
GAUGE_NEED = 100
GAUGE_PER_HIT = 4
GAUGE_MULTI_BONUS = 2      # 한 발에 n명 → (n-1)×이 값×n/2 추가
INTEGRAL_FILL_TIME = 0.8   # 넓이가 차오르는 시간(초). 이동안 적이 멈춘다

# ── 적 ────────────────────────────────
#            체력, 속도, 반지름, 방어선 피해
ENEMIES = {
    "circle":   {"hp": 10, "speed": 0.48, "radius": 0.20, "damage": 1},
    "triangle": {"hp": 5,  "speed": 0.80, "radius": 0.20, "damage": 1},
    "square":   {"hp": 30, "speed": 0.30, "radius": 0.23, "damage": 2},
}
FUNC_SPEED = {0: 0.40, 1: 0.33, 2: 0.25, 3: 0.20}  # 차수가 높을수록 느리다
FUNC_RADIUS = 0.27
FUNC_DAMAGE = 3
FUNC_PUSH = 0.07           # 일반 공격에 밀려나는 거리
MAX_DEGREE = 3
SPAWN_X = 8.3

# ── 보스 ───────────────────────────────
# 지금은 꺼 두었다. 켜기 전에 waves.py의 약점을 새 함수에 맞게 다시 만들어야 한다.
BOSS_ENABLED = False
WEAK_RADIUS = 0.13
BOSS_FULL_DAMAGE = 40      # 한 발로 약점을 모두 지났을 때
BOSS_PARTIAL_DAMAGE = 2    # 일부만 지났을 때, 적분에 닿았을 때
BOSS_MINION_EVERY = 7.0    # 부하를 부르는 간격(초)

# ── 강화 ───────────────────────────────
UP_DAMAGE = 5
UP_INTEGRAL_DAMAGE = 20
UP_MARGIN = 0.04
UP_GAUGE = 20
MIN_GAUGE_NEED = 40
UP_COOLDOWN = 0.5
MIN_DERIVATIVE_COOLDOWN = 0.5

# ── 기록 ───────────────────────────────
RECORD_FILE = "records/play_log.csv"
DEFAULT_NICKNAME = "플레이어"

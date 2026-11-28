"""Shared configuration for Challenging gunner."""

SCREEN_WIDTH = 1800
SCREEN_HEIGHT = 1200
HUD_FONT_SIZE = 40
FPS = 60
FRAME_TIME = 1.0 / FPS
DISTANCE_EPSILON = 1e-6

# 총기 선택 화면의 난이도 옵션.
DIFFICULTY_EASY = "EASY"
DIFFICULTY_NORMAL = "NORMAL"
DIFFICULTY_HARD = "HARD"
DIFFICULTIES = (DIFFICULTY_EASY, DIFFICULTY_NORMAL, DIFFICULTY_HARD)
DEFAULT_DIFFICULTY = DIFFICULTY_NORMAL


def normalize_difficulty(value):
    """Return a canonical difficulty name or reject unknown values."""
    if not isinstance(value, str):
        raise ValueError("difficulty must be a string: {!r}".format(value))
    normalized = value.strip().upper()
    if normalized not in DIFFICULTIES:
        raise ValueError("unknown difficulty: {!r}".format(value))
    return normalized

# 거리 단위: 1 m = 60 px
PIXELS_PER_METER = 60
# km/h를 px/초로 환산: (1000 m / 3600 s) × 60 px/m
KMH_TO_PIXELS_PER_SECOND = 1000 / 3600 * PIXELS_PER_METER

WORLD_WIDTH = 3600
WORLD_HEIGHT = 2400

# 로비 맵은 화면 크기와 같다.
LOBBY_WORLD_WIDTH = SCREEN_WIDTH
LOBBY_WORLD_HEIGHT = SCREEN_HEIGHT
LOBBY_PLAYER_START_X = 900.0
LOBBY_PLAYER_START_Y = 450.0

PLAYER_MAX_HP = 100
# 20 km/h
PLAYER_SPEED = 20 * KMH_TO_PIXELS_PER_SECOND
PLAYER_RADIUS = 48.0
# 피격 후 무적 시간과 피격 애니메이션 타이밍.
PLAYER_INVULNERABILITY_SECONDS = 0.3
PLAYER_HIT_FLASH_SECONDS = 0.05
PLAYER_BLINK_INTERVAL_SECONDS = 0.05

PISTOL_DAMAGE = 5
# 게임플레이 시간은 모두 초 단위로 관리한다(기존 60 FPS 기준 값에서 변환).
PISTOL_FIRE_INTERVAL_SECONDS = 0.25
SINGLE_FIRE_INTERVAL_MULTIPLIER = 2.0
PISTOL_RELOAD_SECONDS = 3.0
PISTOL_TEMPERATURE_LIMIT = 200.0
PISTOL_MAGAZINE_SIZE = 10
PISTOL_STARTING_AMMO = 100

RIFLE_DAMAGE = 20
RIFLE_FIRE_INTERVAL_SECONDS = 10.0 / FPS
RIFLE_RELOAD_SECONDS = 4.0
RIFLE_TEMPERATURE_LIMIT = 300.0
RIFLE_MAGAZINE_SIZE = 30
RIFLE_STARTING_AMMO = 300

MACHINE_GUN_DAMAGE = 12
MACHINE_GUN_FIRE_INTERVAL_SECONDS = 10.0 / (FPS * 1.5)
MACHINE_GUN_RELOAD_SECONDS = 5.0
MACHINE_GUN_TEMPERATURE_LIMIT = 500.0
MACHINE_GUN_MAGAZINE_SIZE = 50
MACHINE_GUN_STARTING_AMMO = 500

# Gun temperature
MIN_TEMPERATURE = 10.0
AUTO_SHOT_HEAT_BASE = 0.5
AUTO_SHOT_HEAT_STEP = 0.1
AUTO_STREAK_DECAY_SECONDS = 1.0
COOLING_PER_SECOND_FIREABLE = 0.05 * FPS
OVERHEAT_COOLDOWN_SECONDS = 6.0
# 사격을 멈춘 시간이 길수록 온도 감소 속도가 2차 함수로 빨라진다.
# 감소 속도 = 기본 속도 * (1 + (사격 정지 시간 / 이 값)^2)
COOLING_ACCELERATION_SCALE_SECONDS = 5.0
OVERHEAT_INITIAL_REDUCTION = 0.8
OVERHEAT_REDUCTION_HOLD_SECONDS = 10.0
OVERHEAT_REDUCTION_RECOVERY_SECONDS = 50.0
# 회복 곡선: f(x) = 0.8 * (e^k - e^(k*x/T)) / (e^k - 1), T = 회복 시간(초)
# k/T 가 초당 회복 속도를 결정하므로 총 회복 시간을 60초에서 50초로 줄일 때
# k 를 3.0에서 2.5로 재조정해 초당 회복 속도를 유지한다.
OVERHEAT_REDUCTION_CURVE_EXPONENT = 2.5

# Waves
TOTAL_WAVES = 10
WAVE_ENEMIES_PER_WAVE = 10
WAVE_SPAWN_RATE_PER_SECOND = 10.0
# 10웨이브부터 마지막 웨이브 배율을 적용한다.
WAVE_STAT_MULTIPLIER_EVERY = 10
# 난이도별 적 스탯 배율: (1~9웨이브, 10웨이브).
DIFFICULTY_WAVE_STAT_MULTIPLIERS = {
    DIFFICULTY_EASY: (0.5, 1),
    DIFFICULTY_NORMAL: (1, 2),
    DIFFICULTY_HARD: (2, 4),
}
# 난이도별 플레이어 최대 HP.
DIFFICULTY_PLAYER_MAX_HP = {
    DIFFICULTY_EASY: 100,
    DIFFICULTY_NORMAL: 150,
    DIFFICULTY_HARD: 200,
}


def player_max_hp(difficulty):
    """Return the player's maximum HP for one difficulty."""
    return DIFFICULTY_PLAYER_MAX_HP[normalize_difficulty(difficulty)]


SPAWN_WARNING_SECONDS = 0.5

# Rewards and drops
COIN_REWARD_MIN = 1
COIN_REWARD_MAX = 5
# 훈련장에서 처치한 표적 수에 따른 코인 보상. 높은 등급만 한 번 지급한다.
TRAINING_COIN_REWARD_TIERS = (
    (50, 100),
    (60, 1000),
    (70, 5000),
)


def training_coin_reward(targets_destroyed):
    """Return the highest coin reward earned by the destroyed target count."""
    reward = 0
    for threshold, coins in TRAINING_COIN_REWARD_TIERS:
        if targets_destroyed >= threshold:
            reward = coins
    return reward


MAGAZINE_PICKUP_AMMO = 10
# 냉각 아이템 드롭 확률
COOLING_DROP_CHANCE = 0.2
# 맵에 유지 가능한 냉각 아이템 최대 개수
COOLING_PICKUP_LIMIT = 1
# 냉각 아이템 사용 시 현재 온도 감소 비율
COOLING_TEMPERATURE_REDUCTION = 0.8
# 냉각 아이템 사용 시 공격력 감소 패널티
COOLING_DAMAGE_PENALTY = 0.3
# 냉각 아이템 공격력 감소 패널티 지속 시간(초)
COOLING_DAMAGE_PENALTY_DURATION = 10.0
# 탄창 드롭 확률은 남은 탄약 수와 무관하게 30%로 고정한다.
MAGAZINE_DROP_CHANCE = 0.30
# 현재 HP 비율(%)이 상한 미만일 때 적용되는 회복 아이템 드롭 확률
HEALTH_DROP_TIERS = (
    (20, 0.70),  # HP 1 ~ 19
    (40, 0.40),  # HP 20 ~ 39
    (60, 0.30),  # HP 40 ~ 59
    (91, 0.10),  # HP 60 ~ 90
)
HEALTH_PICKUP_HEAL = 10
HEALTH_PICKUP_LIMIT = 2
PICKUP_RADIUS = 30.0
PICKUP_COLLECT_MARGIN = 16.0
PICKUP_DRAW_SIZE = 96
# 드롭 아이템 상하 움직임(사인 곡선)
PICKUP_BOB_AMPLITUDE = 12.0
PICKUP_BOB_PERIOD_SECONDS = 1.5

# 마우스 조준점
AIM_CURSOR_RADIUS = 24.0
AIM_CURSOR_GAP = 10.0
AIM_CURSOR_THICKNESS = 4.0
AIM_CURSOR_COLOR = (255, 255, 255)
AIM_CURSOR_ALPHA = 220

# 100 km/h
BULLET_SPEED = 100 * KMH_TO_PIXELS_PER_SECOND
BULLET_SIZE = 32.0
# 50 km/h
ARROW_SPEED = 50 * KMH_TO_PIXELS_PER_SECOND
ARROW_SIZE = 48.0
ARROW_HIT_RADIUS = 6.0

HEADSHOT_CHANCE = 0.01

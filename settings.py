"""Global constants. All tunable numbers live here or in data/*.json."""
import math

TITLE = "Throttle Brawl"
VERSION = "1.0.0"

# --- display -------------------------------------------------------------
WIDTH, HEIGHT = 960, 540          # logical resolution (scaled to window by SDL)
FPS = 60
STEP = 1.0 / 60.0                 # fixed simulation timestep

# --- road geometry ---------------------------------------------------------
SEGMENT_LENGTH = 200
RUMBLE_LENGTH = 3
ROAD_WIDTH = 2000                 # half-width of the road in world units
LANES = 4
FOV = 100
CAMERA_HEIGHT = 1000
CAMERA_DEPTH = 1.0 / math.tan(math.radians(FOV / 2))
DRAW_DISTANCE = 220               # segments drawn ahead
FOG_DENSITY = 5
PLAYER_Z = CAMERA_HEIGHT * CAMERA_DEPTH

# --- physics (world units / second) ---------------------------------------
MAX_SPEED = SEGMENT_LENGTH / STEP          # 12000: one segment per tick
ACCEL = MAX_SPEED / 5
BRAKING = MAX_SPEED
DECEL = MAX_SPEED / 5
OFFROAD_DECEL = MAX_SPEED / 1.6
OFFROAD_LIMIT = MAX_SPEED / 4
CENTRIFUGAL = 0.3
STEER_RATE = 2.0
CRASH_TIME = 2.4
KO_RESPAWN_TIME = 3.5
KMH_AT_MAX = 260                  # speedometer value at MAX_SPEED

RIDER_WORLD_W = 300               # bike + rider width in world units
RIDER_W = RIDER_WORLD_W / ROAD_WIDTH   # in x units (-1..1 = road)

# --- race -------------------------------------------------------------------
COUNTDOWN = 3.0
RUBBER_BAND_RANGE = 40 * SEGMENT_LENGTH
RUBBER_BAND_MAX = 0.06
AI_THINK_INTERVAL = 0.1
ACTIVE_RANGE = DRAW_DISTANCE * 2 * SEGMENT_LENGTH

# --- combat -----------------------------------------------------------------
COMBAT_DZ = SEGMENT_LENGTH * 1.3
KO_BONUS = 150

# --- background parallax ---------------------------------------------------
SKY_SPEED = 0.001
HILL_SPEED = 0.002
TREE_SPEED = 0.003

# --- colours ----------------------------------------------------------------
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
YELLOW = (255, 214, 64)
RED = (220, 50, 47)
GREEN = (80, 200, 90)
ORANGE = (255, 140, 40)
UI_BG = (14, 16, 24)
UI_ACCENT = (255, 176, 32)
UI_DIM = (140, 146, 160)

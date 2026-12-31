import pygame
import chess
import chess.engine
import csv
import json
import os
import random
import shutil
import struct
import sys
import math
import threading

# ==================================================
# CHESS MACHINE
# ==================================================

pygame.init()

WIDTH, HEIGHT = 1000, 650
BOARD_SIZE = 480
SQUARE = BOARD_SIZE // 8
BOARD_Y = 100

BOARD_X_HEAD = 20
BOARD_X_ANALYSIS = 20
BOARD_X_PUZZLE = 245

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Chess Machine")

clock = pygame.time.Clock()

FONT = pygame.font.SysFont("arial", 22)
SMALL_FONT = pygame.font.SysFont("arial", 16)
TINY_FONT = pygame.font.SysFont("arial", 13)
BOLD_FONT = pygame.font.SysFont("arial", 16, bold=True)
BIG_FONT = pygame.font.SysFont("arial", 34, bold=True)
MED_FONT = pygame.font.SysFont("arial", 24, bold=True)
INPUT_FONT = pygame.font.SysFont("arial", 20)
WELCOME_BIG_FONT = pygame.font.SysFont("arial", 48, bold=True)

# ==================================================
# PIECE FONT LOADING
# ==================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def load_piece_font(size=50):
    local_candidates = [
        os.path.join(BASE_DIR, "chess_merida_unicode.ttf"),
        os.path.join(BASE_DIR, "ChessMeridaUnicode.ttf"),
        r"C:\Windows\Fonts\chess_merida_unicode.ttf",
    ]
    for path in local_candidates:
        if os.path.exists(path):
            try:
                return pygame.font.Font(path, size), True
            except Exception:
                pass

    for name in ("freeserif", "freeserifregular", "dejavuserif", "segoeuisymbol"):
        try:
            f = pygame.font.SysFont(name, size)
            return f, False
        except Exception:
            continue

    return pygame.font.SysFont("segoeuisymbol", size), False

PIECE_FONT, USING_MERIDA = load_piece_font(50)

BG = (27, 31, 39)
PANEL = (37, 42, 52)
PANEL_DARK = (28, 32, 40)
PANEL_LIGHT = (48, 55, 68)
WHITE = (240, 240, 240)
GREY = (160, 170, 185)
GREEN = (100, 170, 110)
LIGHT_GREEN = (120, 190, 125)
BLUE = (75, 125, 190)
LIGHT_BLUE = (70, 155, 235)
YELLOW = (235, 205, 90)
RED = (210, 75, 75)

board_colors = [((238, 218, 181), (181, 136, 99))]

# ==================================================
# FILES
# ==================================================

DATABASE_FILE = "lichess_db_puzzle.csv"
INDEX_FILE = "lichess_db_puzzle.idx"
STATS_FILE = "chess_machine_stats.json"
SETTINGS_FILE = "chess_machine_settings.json"
USERS_FILE = "users.json"
SESSION_FILE = "session.json"

# ==================================================
# USERS / AUTH / SESSION / WELCOME
# ==================================================

current_user = None
auth_mode = "login"
auth_username = ""
auth_password = ""
auth_active_field = "username"
auth_message = ""
auth_message_color = RED

keep_logged_in = False
show_auth_password = False

welcome_started_at = None
welcome_fade_started_at = None
WELCOME_HOLD_MS = 1200
WELCOME_FADE_MS = 700

profile_menu_open = False

PROFILE_BTN_RECT = pygame.Rect(770, 16, 200, 40)
PROFILE_STATS_RECT = pygame.Rect(770, 58, 200, 38)
PROFILE_SETTINGS_RECT = pygame.Rect(770, 98, 200, 38)

# ==================================================
# PAGE FADE TRANSITION
# ==================================================

fade_transition_active = False
fade_old_surface = None
fade_start = 0
FADE_DURATION = 420
pending_page_change = None

# ==================================================
# SETTINGS DRAWER STATE
# ==================================================

settings_section = "board"
settings_drawer_open_amount = 0.0
SETTINGS_DRAWER_WIDTH = 480

cp_old = ""
cp_new = ""
cp_confirm = ""
cp_active = "old"
cp_message = ""
cp_message_color = RED
cp_show_old = False
cp_show_new = False
cp_show_confirm = False

cu_password = ""
cu_new_name = ""
cu_active = "password"
cu_message = ""
cu_message_color = RED
cu_show_password = False

def load_users():
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r") as f:
                data = json.load(f)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {}

def save_users(data):
    with open(USERS_FILE, "w") as f:
        json.dump(data, f, indent=4)

def get_stats_file_for_user(username):
    if not username:
        return STATS_FILE
    return f"chess_machine_stats_{username.lower()}.json"

def load_session():
    if os.path.exists(SESSION_FILE):
        try:
            with open(SESSION_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_session(data):
    with open(SESSION_FILE, "w") as f:
        json.dump(data, f, indent=4)

def clear_session():
    if os.path.exists(SESSION_FILE):
        try:
            os.remove(SESSION_FILE)
        except Exception:
            pass

# ==================================================
# STOCKFISH DETECTION
# ==================================================

def find_stockfish():
    base = os.path.dirname(os.path.abspath(__file__))
    try:
        for name in os.listdir(base):
            lower = name.lower()
            if lower.startswith("stockfish") and lower.endswith(".exe"):
                return os.path.join(base, name)
    except Exception:
        pass

    which = shutil.which("stockfish") or shutil.which("stockfish.exe")
    if which:
        return which

    for p in [
        r"C:\Program Files\Stockfish\stockfish.exe",
        r"C:\Program Files (x86)\Stockfish\stockfish.exe",
        r"C:\stockfish\stockfish.exe",
    ]:
        if os.path.exists(p):
            return p
    return None

STOCKFISH_PATH = find_stockfish()
engine = None
engine_lock = threading.Lock()

def start_engine():
    global engine
    if engine is not None:
        return True
    if not STOCKFISH_PATH:
        print("Stockfish not found. Place stockfish.exe next to main.py.")
        return False
    try:
        engine = chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH)
        engine.configure({"Threads": 2, "Hash": 64})
        return True
    except Exception as e:
        print("Stockfish failed to start:", e)
        engine = None
        return False

# ==================================================
# SETTINGS
# ==================================================

default_settings = {
    "theme": "classic",
    "analysis_lines": 3,
    "difficulty": 1500,
    "puzzle_stockfish": True,
}

def load_settings():
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                data = json.load(f)
            for k in default_settings:
                data.setdefault(k, default_settings[k])
            return data
        except Exception:
            pass
    return default_settings.copy()

def save_settings():
    with open(SETTINGS_FILE, "w") as f:
        json.dump(settings, f, indent=4)

settings = load_settings()

THEMES = {
    "classic": ((238, 218, 181), (181, 136, 99)),
    "blue":    ((190, 210, 230), (80, 120, 165)),
    "dark":    ((170, 175, 185), (65, 70, 85)),
}
board_colors[0] = THEMES.get(settings.get("theme", "classic"), THEMES["classic"])

DIFFICULTIES = [
    ("Easy", 1200),
    ("Medium", 1500),
    ("Hard", 1800),
    ("Master", 2200),
    ("Random", 0)
]

# ==================================================
# STATISTICS
# ==================================================

default_stats = {
    "played": 0, "solved": 0, "streak": 0,
    "best_streak": 0, "wrong_moves": 0, "puzzle_rating": 1500
}

stats = default_stats.copy()

def load_stats_for_user(username):
    global stats
    path = get_stats_file_for_user(username)
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                data = json.load(f)
            for k in default_stats:
                data.setdefault(k, default_stats[k])
            stats = data
            return
        except Exception:
            pass
    stats = default_stats.copy()

def save_stats():
    path = get_stats_file_for_user(current_user)
    with open(path, "w") as f:
        json.dump(stats, f, indent=4)

# ==================================================
# DATABASE INDEX
# ==================================================

database_handle = None
index_handle = None
index_count = 0

def prepare_database():
    global database_handle, index_handle, index_count
    if not os.path.exists(DATABASE_FILE):
        raise FileNotFoundError(
            "Cannot find " + DATABASE_FILE +
            ". Put it in the same folder as main.py."
        )

    index_valid = os.path.exists(INDEX_FILE) and os.path.getsize(INDEX_FILE) % 8 == 0
    if not index_valid:
        print("\nBuilding Lichess puzzle index... one-time process.\n")
        temp_index = INDEX_FILE + ".tmp"
        count = 0
        with open(DATABASE_FILE, "rb") as src:
            with open(temp_index, "wb") as out:
                src.readline()
                while True:
                    pos = src.tell()
                    line = src.readline()
                    if not line:
                        break
                    if line.strip():
                        out.write(struct.pack("<Q", pos))
                        count += 1
                    if count % 500000 == 0:
                        print("Indexed", format(count, ","), "puzzles...")
        os.replace(temp_index, INDEX_FILE)
        print("Index complete! Total puzzles:", format(count, ","))

    index_count = os.path.getsize(INDEX_FILE) // 8
    if index_count == 0:
        raise RuntimeError("The puzzle database appears to be empty.")

    database_handle = open(DATABASE_FILE, "rb")
    index_handle = open(INDEX_FILE, "rb")
    print("Ready:", format(index_count, ","), "puzzles indexed.")

def get_random_puzzle():
    target = int(settings.get("difficulty", 1500))
    for _ in range(50):
        n = random.randrange(index_count)
        index_handle.seek(n * 8)
        pos = struct.unpack("<Q", index_handle.read(8))[0]
        database_handle.seek(pos)
        line = database_handle.readline().decode("utf-8-sig", errors="replace")
        row = next(csv.reader([line]))
        if len(row) < 8:
            continue
        try:
            puzzle_rating = int(row[3])
        except ValueError:
            continue

        if target == 0:
            return {
                "id": row[0], "fen": row[1], "moves": row[2].split(),
                "rating": row[3]
            }

        if target - 300 <= puzzle_rating <= target + 300:
            return {
                "id": row[0], "fen": row[1], "moves": row[2].split(),
                "rating": row[3]
            }

    n = random.randrange(index_count)
    index_handle.seek(n * 8)
    pos = struct.unpack("<Q", index_handle.read(8))[0]
    database_handle.seek(pos)
    line = database_handle.readline().decode("utf-8-sig", errors="replace")
    row = next(csv.reader([line]))
    return {
        "id": row[0], "fen": row[1], "moves": row[2].split(),
        "rating": row[3]
    }

# ==================================================
# GAME STATE
# ==================================================

board = chess.Board()
analysis_board = chess.Board()
page = "auth"

menu_target_open = False
MENU_WIDTH = 270
menu_x = -MENU_WIDTH
MENU_SPEED = 0.22

selected_square = None
dragging = False
drag_piece = None
drag_mouse = (0, 0)

board_arrows = []
right_drag_start = None
right_drag_end = None

message = ""
message_color = WHITE

current_puzzle = None
correct_move = None
puzzle_attempted = False
puzzle_solved = False
rating_recorded = False
puzzle_player_color = chess.WHITE
auto_next = False
auto_next_at = None
AUTO_NEXT_DELAY = 2500

puzzle_moves = []
puzzle_move_index = 0

analysis_ready = False
analysis_running = False
analysis_eval = ""
analysis_depth = 0
analysis_nps = 0
analysis_pv = ""
analysis_lines_data = []
analysis_thread = None

# Separate Stockfish state for Analysis Board
an_ready = False
an_running = False
an_eval = ""
an_depth = 0
an_nps = 0
an_lines_data = []

move_history = []
last_move_feedback = None

h2h_history = []
analysis_history = []

# ==================================================
# ANIMATION STATE
# ==================================================

animating = False
anim_piece = None
anim_from = (0, 0)
anim_to = (0, 0)
anim_start = 0
ANIM_DURATION = 180

pending_reply_move = None
pending_after_reply = None

# ==================================================
# AUTO-LOGIN FROM SESSION
# ==================================================

saved_session = load_session()
if saved_session.get("keep_logged_in") and saved_session.get("username"):
    users_check = load_users()
    sess_user = saved_session["username"]
    if sess_user in users_check:
        current_user = sess_user
        keep_logged_in = True
        load_stats_for_user(current_user)
        now0 = pygame.time.get_ticks()
        welcome_started_at = now0
        welcome_fade_started_at = now0 + WELCOME_HOLD_MS
        page = "welcome"

# ==================================================
# PAGE CHANGE WITH FADE
# ==================================================

def request_page_change(new_page):
    global pending_page_change, fade_transition_active
    global fade_old_surface, fade_start

    if new_page == page:
        return

    fade_old_surface = screen.copy()
    fade_start = pygame.time.get_ticks()
    fade_transition_active = True
    pending_page_change = new_page

def switch_page_now(new_page):
    global page, selected_square, dragging, animating, anim_piece
    global board_arrows, right_drag_start, right_drag_end
    global profile_menu_open, menu_target_open, h2h_history, analysis_history
    global current_puzzle, settings_section

    page = new_page
    selected_square = None
    dragging = False
    animating = False
    anim_piece = None
    board_arrows.clear()
    right_drag_start = None
    right_drag_end = None
    profile_menu_open = False
    menu_target_open = False

    if page == "head":
        board.reset()
        h2h_history.clear()
    elif page == "puzzle":
        if current_puzzle is None:
            load_puzzle()
        else:
            reset_current_puzzle()
    elif page == "analysis":
        board.reset()
        analysis_history.clear()
        if settings.get("puzzle_stockfish", True):
            analyse_board_async(board.fen())
    elif page == "settings":
        settings_section = "board"

# ==================================================
# HELPERS
# ==================================================

def board_x():
    if page == "puzzle":
        return BOARD_X_PUZZLE
    if page in ("head", "analysis"):
        return BOARD_X_HEAD
    return BOARD_X_HEAD

def board_is_flipped():
    return page == "puzzle" and puzzle_player_color == chess.BLACK

def square_to_screen(sq):
    f = chess.square_file(sq)
    r = chess.square_rank(sq)
    if board_is_flipped():
        return 7 - f, r
    return f, 7 - r

def square_center(sq):
    bx = board_x()
    c, r = square_to_screen(sq)
    return (bx + c * SQUARE + SQUARE // 2,
            BOARD_Y + r * SQUARE + SQUARE // 2)

def square_from_mouse(pos):
    bx = board_x()
    col = (pos[0] - bx) // SQUARE
    row = (pos[1] - BOARD_Y) // SQUARE
    if 0 <= col < 8 and 0 <= row < 8:
        if board_is_flipped():
            return chess.square(7 - col, row)
        return chess.square(col, 7 - row)
    return None

def format_score(score_obj):
    if score_obj is None:
        return "0.0"
    if score_obj.is_mate():
        m = score_obj.mate()
        return f"#{m}" if m > 0 else f"#-{abs(m)}"
    cp = score_obj.score()
    if cp is None:
        return "0.0"
    return f"{cp / 100.0:+.1f}"

# ==================================================
# ANIMATION CONTROL
# ==================================================

def start_animation(move, piece_symbol, piece_color, on_finish=None):
    global animating, anim_piece, anim_from, anim_to, anim_start
    global dragging, drag_piece

    dragging = False
    drag_piece = None

    anim_piece = (piece_symbol, piece_color)
    anim_from = square_center(move.from_square)
    anim_to = square_center(move.to_square)
    anim_start = pygame.time.get_ticks()
    animating = True
    start_animation.on_finish = on_finish

def animation_progress():
    if not animating:
        return 1.0
    elapsed = pygame.time.get_ticks() - anim_start
    return min(1.0, elapsed / ANIM_DURATION)

def animation_current_center():
    t = animation_progress()
    t = 1 - (1 - t) * (1 - t)
    x = anim_from[0] + (anim_to[0] - anim_from[0]) * t
    y = anim_from[1] + (anim_to[1] - anim_from[1]) * t
    return (x, y)

def finish_animation():
    global animating, anim_piece
    global pending_reply_move, pending_after_reply

    animating = False
    anim_piece = None

    cb = getattr(start_animation, "on_finish", None)
    start_animation.on_finish = None

    if pending_reply_move is not None:
        reply = pending_reply_move
        after = pending_after_reply
        pending_reply_move = None
        pending_after_reply = None
        play_move_with_animation(reply, on_finish=after, is_reply=True)
        return

    if cb:
        cb()

# ==================================================
# STOCKFISH MULTI-PV ANALYSIS (Puzzles)
# ==================================================

def analyse_position_async(fen):
    global analysis_ready, analysis_running, analysis_eval
    global analysis_depth, analysis_nps, analysis_pv, analysis_lines_data
    global analysis_thread

    if not settings.get("puzzle_stockfish", True):
        analysis_ready = False
        analysis_running = False
        analysis_lines_data = []
        return

    analysis_ready = False
    analysis_running = True
    analysis_eval = "..."
    analysis_depth = 0
    analysis_nps = 0
    analysis_pv = ""
    analysis_lines_data = []

    num_lines = int(settings.get("analysis_lines", 3))
    num_lines = max(1, min(5, num_lines))

    def worker():
        global analysis_ready, analysis_running, analysis_eval
        global analysis_depth, analysis_nps, analysis_pv, analysis_lines_data
        try:
            if not start_engine():
                analysis_eval = "No engine"
                analysis_ready = True
                analysis_running = False
                return

            b = chess.Board(fen)
            if b.is_game_over():
                analysis_eval = "#" if b.is_checkmate() else "0.0"
                analysis_ready = True
                analysis_running = False
                return

            with engine_lock:
                infos = engine.analyse(
                    b,
                    chess.engine.Limit(depth=18),
                    multipv=num_lines
                )

            if isinstance(infos, dict):
                infos = [infos]

            lines = []
            for info in infos:
                score_w = info["score"].white()
                ev_str = format_score(score_w)
                pv = info.get("pv", [])
                temp = b.copy()
                san_parts = []
                for mv in pv[:10]:
                    try:
                        san_parts.append(temp.san(mv))
                        temp.push(mv)
                    except Exception:
                        break
                lines.append({
                    "eval": ev_str,
                    "pv": " ".join(san_parts),
                    "raw_eval": score_w
                })

            def sort_key(item):
                sc = item["raw_eval"]
                if sc.is_mate():
                    m = sc.mate()
                    return 100000 - m if m > 0 else -100000 - m
                return sc.score() if sc.score() is not None else 0

            lines.sort(key=sort_key)

            if lines:
                analysis_eval = lines[0]["eval"]
                analysis_pv = lines[0]["pv"]
            if infos:
                first = infos[0]
                analysis_depth = first.get("depth", 18)
                analysis_nps = first.get("nps", 0)

            analysis_lines_data = lines
            analysis_ready = True
            analysis_running = False

        except Exception as e:
            print("Analyse error:", e)
            analysis_eval = "Err"
            analysis_ready = True
            analysis_running = False

    analysis_thread = threading.Thread(target=worker, daemon=True)
    analysis_thread.start()

# ==================================================
# STOCKFISH ANALYSIS BOARD (Left panel)
# ==================================================

def analyse_board_async(fen):
    global an_ready, an_running, an_eval, an_depth, an_nps, an_lines_data

    if not settings.get("puzzle_stockfish", True):
        an_ready = False
        an_running = False
        an_lines_data = []
        return

    an_ready = False
    an_running = True
    an_eval = "..."
    an_depth = 0
    an_nps = 0
    an_lines_data = []

    num_lines = int(settings.get("analysis_lines", 3))
    num_lines = max(1, min(5, num_lines))

    def worker():
        global an_ready, an_running, an_eval, an_depth, an_nps, an_lines_data
        try:
            if not start_engine():
                an_eval = "No engine"
                an_ready = True
                an_running = False
                return

            b = chess.Board(fen)
            if b.is_game_over():
                an_eval = "#" if b.is_checkmate() else "0.0"
                an_ready = True
                an_running = False
                return

            with engine_lock:
                infos = engine.analyse(
                    b,
                    chess.engine.Limit(depth=18),
                    multipv=num_lines
                )

            if isinstance(infos, dict):
                infos = [infos]

            lines = []
            for info in infos:
                score_w = info["score"].white()
                ev_str = format_score(score_w)
                pv = info.get("pv", [])
                temp = b.copy()
                san_parts = []
                for mv in pv[:10]:
                    try:
                        san_parts.append(temp.san(mv))
                        temp.push(mv)
                    except Exception:
                        break
                lines.append({
                    "eval": ev_str,
                    "pv": " ".join(san_parts),
                    "raw_eval": score_w
                })

            def sort_key(item):
                sc = item["raw_eval"]
                if sc.is_mate():
                    m = sc.mate()
                    return 100000 - m if m > 0 else -100000 - m
                return sc.score() if sc.score() is not None else 0

            lines.sort(key=sort_key)

            if lines:
                an_eval = lines[0]["eval"]
            if infos:
                first = infos[0]
                an_depth = first.get("depth", 18)
                an_nps = first.get("nps", 0)

            an_lines_data = lines
            an_ready = True
            an_running = False

        except Exception as e:
            print("Board analyse error:", e)
            an_eval = "Err"
            an_ready = True
            an_running = False

    threading.Thread(target=worker, daemon=True).start()

# ==================================================
# PUZZLES
# ==================================================

def reset_current_puzzle():
    global board, correct_move, selected_square
    global dragging, drag_piece, board_arrows
    global puzzle_move_index, last_move_feedback
    global analysis_ready, analysis_running, analysis_lines_data, analysis_eval, analysis_pv
    global message, message_color, move_history
    global animating, anim_piece, pending_reply_move, pending_after_reply

    if not current_puzzle:
        return

    try:
        pb = chess.Board(current_puzzle["fen"])
        moves = current_puzzle["moves"]
        opp = chess.Move.from_uci(moves[0])
        pb.push(opp)
        board = pb

        puzzle_move_index = 1
        correct_move = chess.Move.from_uci(moves[1])
        selected_square = None
        dragging = False
        drag_piece = None
        board_arrows.clear()
        animating = False
        anim_piece = None
        pending_reply_move = None
        pending_after_reply = None

        analysis_ready = False
        analysis_running = False
        analysis_lines_data = []
        analysis_eval = ""
        analysis_pv = ""
        last_move_feedback = None
        move_history = []

        message = "Incorrect! Try again."
        message_color = RED
    except Exception as e:
        print("Reset puzzle error:", e)

def load_puzzle():
    global board, current_puzzle, correct_move, selected_square
    global message, message_color, puzzle_attempted
    global puzzle_solved, rating_recorded
    global puzzle_player_color, auto_next_at
    global dragging, drag_piece, board_arrows
    global puzzle_moves, puzzle_move_index
    global analysis_ready, analysis_running, move_history, last_move_feedback
    global analysis_lines_data, analysis_eval, analysis_pv
    global animating, anim_piece, pending_reply_move, pending_after_reply

    board_arrows.clear()
    message = "Loading random Lichess puzzle..."
    message_color = YELLOW

    try:
        puzzle = get_random_puzzle()
        pb = chess.Board(puzzle["fen"])
        moves = puzzle["moves"]
        if len(moves) < 2:
            raise ValueError("Puzzle has no solution move.")

        opp = chess.Move.from_uci(moves[0])
        sol = chess.Move.from_uci(moves[1])
        if opp not in pb.legal_moves:
            raise ValueError("Invalid opening move in puzzle.")

        pb.push(opp)
        puzzle_player_color = pb.turn
        if sol not in pb.legal_moves:
            raise ValueError("Invalid solution move in puzzle.")

        board = pb
        current_puzzle = puzzle
        puzzle_moves = [chess.Move.from_uci(m) for m in moves]
        puzzle_move_index = 1
        correct_move = sol

        selected_square = None
        dragging = False
        drag_piece = None
        animating = False
        anim_piece = None
        pending_reply_move = None
        pending_after_reply = None

        puzzle_attempted = False
        puzzle_solved = False
        rating_recorded = False
        auto_next_at = None
        analysis_ready = False
        analysis_running = False
        analysis_lines_data = []
        analysis_eval = ""
        analysis_pv = ""
        last_move_feedback = None
        move_history = []

        message = "Find the best move!"
        message_color = WHITE

    except Exception as e:
        message = "Puzzle loading error: " + str(e)
        message_color = RED
        print("Puzzle error:", e)

# ==================================================
# DRAWING HELPERS
# ==================================================

def draw_text(text, x, y, font=FONT, color=WHITE):
    img = font.render(str(text), True, color)
    screen.blit(img, (x, y))

def draw_centered(text, rect, font=FONT, color=WHITE):
    img = font.render(str(text), True, color)
    screen.blit(img, img.get_rect(center=rect.center))

def draw_button(text, rect, color=BLUE, font=FONT, text_color=WHITE, border=False):
    pygame.draw.rect(screen, color, rect, border_radius=8)
    if border:
        pygame.draw.rect(screen, WHITE, rect, 2, border_radius=8)
    draw_centered(text, rect, font, text_color)

def draw_hamburger():
    pygame.draw.rect(screen, PANEL_LIGHT, (15, 10, 48, 45), border_radius=8)
    for y in (22, 32, 42):
        pygame.draw.line(screen, WHITE, (27, y), (51, y), 3)

def draw_badge(cx, cy, ok=True, radius=11):
    color = GREEN if ok else RED
    pygame.draw.circle(screen, color, (cx, cy), radius)
    pygame.draw.lines(screen, WHITE, False,
                      [(cx - 4, cy), (cx - 1, cy + 3), (cx + 5, cy - 3)], 2)

def draw_play_icon(cx, cy, size=14, color=WHITE):
    pygame.draw.polygon(screen, color, [
        (cx - size, cy - size),
        (cx - size, cy + size),
        (cx + size, cy)
    ])

def draw_icon(kind, x, y, color=WHITE):
    if kind == "home":
        pygame.draw.polygon(screen, color, [(x, y + 12), (x + 15, y), (x + 30, y + 12)], 3)
        pygame.draw.rect(screen, color, (x + 5, y + 12, 20, 17), 3)
        pygame.draw.rect(screen, color, (x + 13, y + 19, 6, 10))
    elif kind == "head":
        pygame.draw.line(screen, color, (x + 5, y + 5), (x + 25, y + 25), 3)
        pygame.draw.line(screen, color, (x + 25, y + 5), (x + 5, y + 25), 3)
        pygame.draw.line(screen, color, (x + 2, y + 10), (x + 10, y + 2), 3)
        pygame.draw.line(screen, color, (x + 20, y + 2), (x + 28, y + 10), 3)
    elif kind == "analysis":
        pygame.draw.circle(screen, color, (x + 15, y + 15), 12, 3)
        pygame.draw.line(screen, color, (x + 8, y + 15), (x + 22, y + 15), 3)
        pygame.draw.line(screen, color, (x + 15, y + 8), (x + 15, y + 22), 3)
    elif kind == "puzzle":
        pygame.draw.rect(screen, color, (x + 5, y + 5, 20, 20), 3, border_radius=4)
        pygame.draw.circle(screen, color, (x + 15, y + 5), 5)
        pygame.draw.circle(screen, color, (x + 25, y + 15), 5)
        pygame.draw.circle(screen, color, (x + 15, y + 25), 5)
        pygame.draw.circle(screen, color, (x + 5, y + 15), 5)

def draw_password_field(rect, value, show, active, x_text_offset=12):
    pygame.draw.rect(screen, PANEL_DARK, rect, border_radius=8)
    pygame.draw.rect(screen, YELLOW if active else PANEL_LIGHT, rect, 2, border_radius=8)
    display = value if show else "•" * len(value)
    cursor = "|" if active and (pygame.time.get_ticks() // 500) % 2 == 0 else ""
    draw_text(display + cursor, rect.x + x_text_offset, rect.y + 10, INPUT_FONT, WHITE)

    btn = pygame.Rect(rect.right - 48, rect.y + 6, 40, rect.height - 12)
    pygame.draw.rect(screen, PANEL_LIGHT if not show else BLUE, btn, border_radius=5)
    draw_text("👁", btn.x + 8, btn.y + 1, SMALL_FONT, WHITE)

PIECE_SYMBOLS = {
    "K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "P": "♟",
    "k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"
}

def draw_piece(piece, center):
    if piece.color == chess.WHITE:
        symbol = PIECE_SYMBOLS[piece.symbol().upper()]
        fill = (255, 255, 255)
        outline = (20, 20, 20)
    else:
        symbol = PIECE_SYMBOLS[piece.symbol().lower()]
        fill = (18, 18, 22)
        outline = (245, 235, 215)

    img = PIECE_FONT.render(symbol, True, fill)
    rect = img.get_rect(center=center)
    shadow = PIECE_FONT.render(symbol, True, outline)
    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
        screen.blit(shadow, rect.move(dx, dy))
    screen.blit(img, rect)

def draw_anim_piece(center):
    if anim_piece is None:
        return
    sym, color = anim_piece
    if color == chess.WHITE:
        fill = (255, 255, 255)
        outline = (20, 20, 20)
        glyph = PIECE_SYMBOLS[sym.upper()]
    else:
        fill = (18, 18, 22)
        outline = (245, 235, 215)
        glyph = PIECE_SYMBOLS[sym.lower()]

    img = PIECE_FONT.render(glyph, True, fill)
    rect = img.get_rect(center=center)
    shadow = PIECE_FONT.render(glyph, True, outline)
    for dx, dy in [(-2, 0), (2, 0), (0, -2), (0, 2)]:
        screen.blit(shadow, rect.move(dx, dy))
    screen.blit(img, rect)

def draw_arrow(start_square, end_square, color=(35, 115, 235, 190)):
    if start_square == end_square:
        return
    bx = board_x()
    sc, sr = square_to_screen(start_square)
    ec, er = square_to_screen(end_square)
    start = (bx + sc * SQUARE + SQUARE // 2, BOARD_Y + sr * SQUARE + SQUARE // 2)
    end = (bx + ec * SQUARE + SQUARE // 2, BOARD_Y + er * SQUARE + SQUARE // 2)
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return
    ux, uy = dx / length, dy / length
    tip = (end[0] - ux * 13, end[1] - uy * 13)
    base = (tip[0] - ux * 18, tip[1] - uy * 18)
    px, py = -uy, ux
    head = [
        (int(tip[0]), int(tip[1])),
        (int(base[0] + px * 12), int(base[1] + py * 12)),
        (int(base[0] - px * 12), int(base[1] - py * 12))
    ]
    layer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    pygame.draw.line(layer, color, start, base, 10)
    pygame.draw.polygon(layer, color, head)
    screen.blit(layer, (0, 0))

def draw_board():
    light, dark = board_colors[0]
    bx = board_x()

    for row in range(8):
        for col in range(8):
            x = bx + col * SQUARE
            y = BOARD_Y + row * SQUARE
            color = light if (row + col) % 2 == 0 else dark
            pygame.draw.rect(screen, color, (x, y, SQUARE, SQUARE))

    if board.move_stack:
        last = board.peek()
        for sq in (last.from_square, last.to_square):
            col, row = square_to_screen(sq)
            overlay = pygame.Surface((SQUARE, SQUARE), pygame.SRCALPHA)
            overlay.fill((255, 220, 0, 65))
            screen.blit(overlay, (bx + col * SQUARE, BOARD_Y + row * SQUARE))

    if last_move_feedback and not puzzle_solved:
        sq, ok = last_move_feedback
        col, row = square_to_screen(sq)
        cx = bx + col * SQUARE + SQUARE - 16
        cy = BOARD_Y + row * SQUARE + 16
        draw_badge(cx, cy, ok, radius=11)

    if selected_square is not None:
        col, row = square_to_screen(selected_square)
        pygame.draw.rect(screen, YELLOW,
                         (bx + col * SQUARE, BOARD_Y + row * SQUARE, SQUARE, SQUARE), 4)
        for move in board.legal_moves:
            if move.from_square == selected_square:
                tc, tr = square_to_screen(move.to_square)
                cx = bx + tc * SQUARE + SQUARE // 2
                cy = BOARD_Y + tr * SQUARE + SQUARE // 2
                pygame.draw.circle(screen, (60, 90, 60), (cx, cy), 9)

    anim_target_sq = None
    if animating:
        for sq in chess.SQUARES:
            cx, cy = square_center(sq)
            if abs(cx - anim_to[0]) < 2 and abs(cy - anim_to[1]) < 2:
                anim_target_sq = sq
                break

    for sq in chess.SQUARES:
        piece = board.piece_at(sq)
        if piece is None:
            continue
        if dragging and sq == selected_square:
            continue
        if animating and sq == anim_target_sq:
            continue
        col, row = square_to_screen(sq)
        center = (bx + col * SQUARE + SQUARE // 2,
                  BOARD_Y + row * SQUARE + SQUARE // 2)
        draw_piece(piece, center)

    for i in range(8):
        rank_label = str(i + 1) if board_is_flipped() else str(8 - i)
        file_label = chr(104 - i) if board_is_flipped() else chr(97 + i)
        draw_text(rank_label, bx - 17, BOARD_Y + i * SQUARE + 20, SMALL_FONT, GREY)
        draw_text(file_label, bx + i * SQUARE + 23, BOARD_Y + BOARD_SIZE + 5, SMALL_FONT, GREY)

    for a_start, a_end in board_arrows:
        draw_arrow(a_start, a_end)

    if right_drag_start is not None and right_drag_end is not None:
        draw_arrow(right_drag_start, right_drag_end, (235, 70, 70, 190))

    if dragging and drag_piece:
        draw_piece(drag_piece, drag_mouse)

    if animating:
        draw_anim_piece(animation_current_center())

# ==================================================
# SIDEBAR (with Analysis Board)
# ==================================================

def draw_sidebar(x, progress):
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, int(145 * progress)))
    screen.blit(overlay, (0, 0))

    panel_x = int(x)
    pygame.draw.rect(screen, PANEL, (panel_x, 0, MENU_WIDTH, HEIGHT))
    draw_text("MENU", panel_x + 25, 75, BIG_FONT)

    items = [
        ("home", "HOME"),
        ("head", "HEAD TO HEAD"),
        ("analysis", "ANALYSIS BOARD"),
        ("puzzle", "PUZZLES"),
    ]

    for i, (kind, label) in enumerate(items):
        rect = pygame.Rect(panel_x + 12, 130 + i * 65, 246, 52)
        if page == kind:
            pygame.draw.rect(screen, PANEL_LIGHT, rect, border_radius=8)
        draw_icon(kind, panel_x + 25, rect.y + 11)
        draw_text(label, panel_x + 70, rect.y + 15, FONT)

# ==================================================
# PROFILE DROPDOWN
# ==================================================

def draw_profile_button():
    if not current_user or page in ("auth", "welcome"):
        return

    pygame.draw.rect(screen, PANEL_LIGHT, PROFILE_BTN_RECT, border_radius=8)
    name_img = BOLD_FONT.render(current_user, True, WHITE)
    screen.blit(name_img, (PROFILE_BTN_RECT.x + 14,
                           PROFILE_BTN_RECT.y + 10))

    ax = PROFILE_BTN_RECT.right - 22
    ay = PROFILE_BTN_RECT.y + 16
    pygame.draw.polygon(screen, GREY, [
        (ax, ay), (ax + 10, ay), (ax + 5, ay + 7)
    ])

def draw_profile_dropdown():
    if not profile_menu_open or not current_user or page in ("auth", "welcome"):
        return

    panel = pygame.Rect(770, 58, 200, 82)
    pygame.draw.rect(screen, PANEL, panel, border_radius=8)
    pygame.draw.rect(screen, PANEL_LIGHT, panel, 1, border_radius=8)

    if page == "stats":
        pygame.draw.rect(screen, PANEL_LIGHT, PROFILE_STATS_RECT, border_radius=6)
    draw_text("Puzzle Stats", PROFILE_STATS_RECT.x + 16,
              PROFILE_STATS_RECT.y + 9, SMALL_FONT, WHITE)

    if page == "settings":
        pygame.draw.rect(screen, PANEL_LIGHT, PROFILE_SETTINGS_RECT, border_radius=6)
    draw_text("Settings", PROFILE_SETTINGS_RECT.x + 16,
              PROFILE_SETTINGS_RECT.y + 9, SMALL_FONT, WHITE)

# ==================================================
# AUTH PAGE
# ==================================================

def draw_auth():
    screen.fill(BG)

    panel = pygame.Rect(250, 95, 500, 470)
    pygame.draw.rect(screen, PANEL, panel, border_radius=16)

    draw_text("CHESS MACHINE", 310, 112, BIG_FONT, WHITE)
    draw_text("Login or create an account to continue", 310, 154, SMALL_FONT, GREY)

    login_tab = pygame.Rect(310, 190, 180, 42)
    reg_tab = pygame.Rect(510, 190, 180, 42)

    draw_button("LOGIN", login_tab,
                BLUE if auth_mode == "login" else PANEL_LIGHT,
                SMALL_FONT, border=(auth_mode == "login"))
    draw_button("REGISTER", reg_tab,
                GREEN if auth_mode == "register" else PANEL_LIGHT,
                SMALL_FONT, border=(auth_mode == "register"))

    draw_text("USERNAME", 310, 252, TINY_FONT, GREY)
    u_rect = pygame.Rect(310, 272, 380, 42)
    pygame.draw.rect(screen, PANEL_DARK, u_rect, border_radius=8)
    pygame.draw.rect(screen, YELLOW if auth_active_field == "username" else PANEL_LIGHT,
                     u_rect, 2, border_radius=8)
    draw_text(auth_username + ("|" if auth_active_field == "username" and (pygame.time.get_ticks() // 500) % 2 == 0 else ""),
              322, 282, INPUT_FONT, WHITE)

    draw_text("PASSWORD", 310, 332, TINY_FONT, GREY)
    p_rect = pygame.Rect(310, 352, 380, 42)
    draw_password_field(p_rect, auth_password, show_auth_password,
                        auth_active_field == "password")

    km_rect = pygame.Rect(310, 408, 22, 22)
    pygame.draw.rect(screen, PANEL_LIGHT, km_rect, border_radius=5)
    if keep_logged_in:
        pygame.draw.rect(screen, GREEN, km_rect.inflate(-6, -6), border_radius=3)
    draw_text("Keep me logged in", 340, 409, SMALL_FONT, GREY)

    if auth_mode == "login":
        action_text = "LOG IN"
        action_color = BLUE
    else:
        action_text = "SIGN UP"
        action_color = GREEN

    draw_button(action_text, pygame.Rect(310, 448, 380, 48), action_color, FONT)

    if auth_message:
        draw_text(auth_message, 310, 510, SMALL_FONT, auth_message_color)

def handle_auth_text_input(text):
    global auth_username, auth_password
    if len(text) == 0:
        return
    if auth_active_field == "username":
        if len(auth_username) < 20:
            auth_username += text
    else:
        if len(auth_password) < 24:
            auth_password += text

def handle_auth_key(event):
    global auth_username, auth_password, auth_active_field

    if event.key == pygame.K_TAB:
        auth_active_field = "password" if auth_active_field == "username" else "username"
        return

    if event.key == pygame.K_BACKSPACE:
        if auth_active_field == "username":
            auth_username = auth_username[:-1]
        else:
            auth_password = auth_password[:-1]
        return

    if event.key == pygame.K_RETURN:
        attempt_auth_submit()
        return

    if event.unicode and event.unicode.isprintable():
        handle_auth_text_input(event.unicode)

def attempt_auth_submit():
    global current_user, page, auth_message, auth_message_color
    global auth_username, auth_password
    global welcome_started_at, welcome_fade_started_at, profile_menu_open

    username = auth_username.strip()
    password = auth_password

    if not username or not password:
        auth_message = "Enter both username and password."
        auth_message_color = RED
        return

    users = load_users()

    if auth_mode == "register":
        if username in users:
            auth_message = "Username already exists. Try logging in."
            auth_message_color = RED
            return
        users[username] = {"password": password}
        save_users(users)
        current_user = username
        load_stats_for_user(username)
        save_stats()
    else:
        if username not in users or users[username].get("password") != password:
            auth_message = "Invalid username or password."
            auth_message_color = RED
            return
        current_user = username
        load_stats_for_user(username)

    auth_message = ""
    auth_username = ""
    auth_password = ""
    profile_menu_open = False

    if keep_logged_in:
        save_session({"keep_logged_in": True, "username": current_user})
    else:
        clear_session()

    now = pygame.time.get_ticks()
    welcome_started_at = now
    welcome_fade_started_at = now + WELCOME_HOLD_MS
    page = "welcome"

# ==================================================
# WELCOME PAGE
# ==================================================

def draw_welcome():
    screen.fill(BG)
    title = "WELCOME TO CHESS MACHINE"
    img = WELCOME_BIG_FONT.render(title, True, WHITE)
    rect = img.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 20))
    screen.blit(img, rect)

    if current_user:
        sub = SMALL_FONT.render(f"Hello, {current_user}!", True, GREEN)
        sub_rect = sub.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 40))
        screen.blit(sub, sub_rect)

# ==================================================
# HOME
# ==================================================

def draw_home():
    draw_text("CHESS MACHINE", 90, 17, BIG_FONT)
    draw_text("Your chess training dashboard", 90, 57, SMALL_FONT, GREY)

    draw_text("QUICK START", 45, 180, BIG_FONT)
    draw_button("PLAY PUZZLES", pygame.Rect(45, 250, 435, 75), GREEN)
    draw_button("HEAD TO HEAD", pygame.Rect(520, 250, 435, 75), BLUE)
    draw_text("Choose a mode and start playing.", 45, 360, SMALL_FONT, GREY)

# ==================================================
# STATS PAGE
# ==================================================

def draw_stats():
    draw_text("PUZZLE STATISTICS", 45, 80, BIG_FONT)
    draw_text("Your puzzle performance dashboard", 45, 120, SMALL_FONT, GREY)

    accuracy = round(stats["solved"] / stats["played"] * 100) if stats["played"] > 0 else 0
    cards = [
        ("PUZZLES PLAYED", stats["played"]),
        ("PUZZLES SOLVED", stats["solved"]),
        ("CURRENT STREAK", stats["streak"]),
        ("BEST STREAK", stats["best_streak"]),
        ("ACCURACY", str(accuracy) + "%"),
        ("PUZZLE RATING", stats.get("puzzle_rating", 1500))
    ]
    card_positions = [
        (45, 180), (355, 180), (665, 180),
        (45, 290), (355, 290), (665, 290)
    ]

    for (label, value), (x, y) in zip(cards, card_positions):
        pygame.draw.rect(screen, PANEL, (x, y, 290, 90), border_radius=12)
        draw_text(label, x + 16, y + 14, SMALL_FONT, GREY)
        draw_text(str(value), x + 16, y + 42, BIG_FONT)

# ==================================================
# HEAD TO HEAD
# ==================================================

def draw_head():
    draw_text("HEAD TO HEAD", 90, 17, BIG_FONT)
    draw_text("Local two-player chess", 90, 57, SMALL_FONT, GREY)
    draw_text("White to move" if board.turn else "Black to move", 540, 120)
    draw_text("Move: " + str(board.fullmove_number), 540, 165)
    draw_button("UNDO (U)", pygame.Rect(540, 230, 150, 45), BLUE)
    draw_button("RESTART (R)", pygame.Rect(710, 230, 150, 45), RED)

    if board.is_checkmate():
        winner = "Black" if board.turn else "White"
        draw_text(winner + " wins by checkmate!", 540, 330, FONT, GREEN)
    elif board.is_stalemate():
        draw_text("Draw by stalemate!", 540, 330, FONT, YELLOW)
    elif board.is_insufficient_material():
        draw_text("Draw: insufficient material", 540, 330, FONT, YELLOW)
    elif board.is_seventyfive_moves():
        draw_text("Draw: 75-move rule", 540, 330, FONT, YELLOW)
    elif board.is_fivefold_repetition():
        draw_text("Draw: repetition", 540, 330, FONT, YELLOW)
    elif board.is_check():
        draw_text("CHECK!", 540, 330, BIG_FONT, RED)

    hist_rect = pygame.Rect(540, 390, 430, 220)
    pygame.draw.rect(screen, PANEL, hist_rect, border_radius=12)
    draw_text("MOVE HISTORY", 555, 402, SMALL_FONT, GREY)

    col_w_x = 585
    col_b_x = 760
    row_y = 435
    max_rows = 9
    start_pair = max(0, (len(h2h_history) // 2) - max_rows + 1)
    idx = start_pair * 2
    row_count = 0

    while idx < len(h2h_history) and row_count < max_rows:
        move_no = start_pair + row_count + 1
        draw_text(f"{move_no}.", 555, row_y, TINY_FONT, GREY)
        white_move = h2h_history[idx] if idx < len(h2h_history) else ""
        draw_text(white_move, col_w_x, row_y, SMALL_FONT, WHITE)
        if idx + 1 < len(h2h_history):
            draw_text(h2h_history[idx + 1], col_b_x, row_y, SMALL_FONT, WHITE)
        row_y += 20
        idx += 2
        row_count += 1

# ==================================================
# ANALYSIS BOARD PAGE
# ==================================================

def draw_analysis():
    draw_text("ANALYSIS BOARD", 90, 17, BIG_FONT)
    draw_text("Analyse any position with Stockfish", 90, 57, SMALL_FONT, GREY)

    draw_text("White to move" if board.turn else "Black to move", 540, 120)
    draw_text("Move: " + str(board.fullmove_number), 540, 165)

    draw_button("UNDO (U)", pygame.Rect(540, 230, 150, 45), BLUE)
    draw_button("RESTART (R)", pygame.Rect(710, 230, 150, 45), RED)

    # Stockfish ON/OFF toggle
    toggle_rect = pygame.Rect(540, 295, 320, 44)
    pygame.draw.rect(screen, PANEL, toggle_rect, border_radius=9)
    draw_text("STOCKFISH", 555, 306, SMALL_FONT)
    active = settings.get("puzzle_stockfish", True)
    pygame.draw.rect(screen, GREEN if active else RED,
                     (rx_toggle := 770, 304, 52, 24), border_radius=12)
    knob_x = rx_toggle + 41 if active else rx_toggle + 11
    pygame.draw.circle(screen, WHITE, (knob_x, 316), 9)
    draw_text("ON" if active else "OFF", 830, 307, SMALL_FONT, GREY)

    # Stockfish panel on the right side
    sf_top = 360
    sf_rect = pygame.Rect(540, sf_top, 430, 250)
    pygame.draw.rect(screen, PANEL, sf_rect, border_radius=10)

    if not active:
        draw_text("Stockfish is turned off.", 560, sf_top + 60, SMALL_FONT, GREY)
    else:
        header_h = 56
        pygame.draw.rect(screen, PANEL_DARK, (540, sf_top, 430, header_h),
                         border_top_left_radius=10, border_top_right_radius=10)
        draw_badge(562, sf_top + 28, True, radius=12)
        draw_text(an_eval if an_eval else "...", 584, sf_top + 10, MED_FONT, WHITE)
        draw_text("Stockfish HCE" if STOCKFISH_PATH else "Stockfish not found",
                  680, sf_top + 8, TINY_FONT, GREY)
        if an_nps:
            depth_line = f"Depth {an_depth} · {an_nps / 1_000_000:.1f} Mn/s"
        elif an_running:
            depth_line = "Analyzing..."
        elif an_ready:
            depth_line = f"Depth {an_depth}"
        else:
            depth_line = "Waiting..."
        draw_text(depth_line, 680, sf_top + 28, TINY_FONT, LIGHT_BLUE)

        row_y = sf_top + header_h + 8
        lines = an_lines_data[:int(settings.get("analysis_lines", 3))]
        if not lines:
            draw_text("Analyzing position...", 556, row_y + 8, SMALL_FONT, GREY)
        else:
            for line in lines:
                ev = line.get("eval", "")
                if ev.startswith("#"):
                    ev_color = YELLOW
                elif ev.startswith("-"):
                    ev_color = LIGHT_BLUE
                else:
                    ev_color = LIGHT_GREEN
                draw_text(ev, 556, row_y, BOLD_FONT, ev_color)
                draw_text(line.get("pv", "")[:46], 606, row_y, TINY_FONT, WHITE)
                row_y += 26

# ==================================================
# PUZZLE PAGE
# ==================================================

def draw_puzzles():
    draw_text("PUZZLES", 90, 17, BIG_FONT)
    draw_text("Solve puzzles from the Lichess database", 90, 57, SMALL_FONT, GREY)

    if current_puzzle:
        card = pygame.Rect(8, 100, 220, 122)
        pygame.draw.rect(screen, PANEL, card, border_radius=12)
        draw_text("Puzzle #" + current_puzzle["id"], 18, 112, SMALL_FONT, GREY)
        draw_text("Difficulty: " + str(current_puzzle["rating"]),
                  18, 138, BOLD_FONT, YELLOW)
        draw_text("Played " + str(stats["played"]) + " times",
                  18, 164, TINY_FONT, GREY)

        rcard = pygame.Rect(8, 235, 220, 122)
        pygame.draw.rect(screen, PANEL, rcard, border_radius=12)
        draw_text("YOUR PUZZLE RATING", 18, 248, TINY_FONT, GREY)
        draw_text(str(stats.get("puzzle_rating", 1500)),
                  18, 270, BIG_FONT, WHITE)

        if message and ("RATING" in message or "Rating" in message):
            delta = message.replace("CORRECT! ", "").replace("Incorrect! ", "")
            draw_text(delta, 18, 318, SMALL_FONT, message_color)

        dcard = pygame.Rect(8, 370, 220, 175)
        pygame.draw.rect(screen, PANEL, dcard, border_radius=12)
        draw_text("DIFFICULTY", 18, 384, SMALL_FONT, BLUE)
        current_diff = int(settings.get("difficulty", 1500))
        for i, (label, val) in enumerate(DIFFICULTIES):
            btn_rect = pygame.Rect(18, 412 + i * 25, 200, 22)
            active = (current_diff == val)
            if active:
                pygame.draw.rect(screen, BLUE, btn_rect, border_radius=5)
            else:
                pygame.draw.rect(screen, PANEL_LIGHT, btn_rect, border_radius=5)
            draw_text(label + (f" ({val})" if val else ""), 28, 415 + i * 25,
                      TINY_FONT, WHITE if active else GREY)

    draw_board()

    rx, rw = 740, 252

    if not puzzle_solved:
        panel = pygame.Rect(rx, 100, rw, 120)
        pygame.draw.rect(screen, PANEL, panel, border_radius=12)
        turn = "White" if board.turn == chess.WHITE else "Black"
        draw_text("YOUR TURN", rx + 15, 114, SMALL_FONT, GREY)
        draw_text("Find the best move", rx + 15, 142, SMALL_FONT, WHITE)
        draw_text("for " + turn.lower(), rx + 15, 166, SMALL_FONT, WHITE)

        toggle_rect = pygame.Rect(rx, 240, rw, 44)
        pygame.draw.rect(screen, PANEL, toggle_rect, border_radius=9)
        draw_text("AUTO NEXT", rx + 12, 251, SMALL_FONT)
        pygame.draw.rect(screen, GREEN if auto_next else RED,
                         (rx + 155, 249, 52, 24), border_radius=12)
        knob_x = rx + 196 if auto_next else rx + 164
        pygame.draw.circle(screen, WHITE, (knob_x, 261), 9)

        draw_button("NEXT (N)", pygame.Rect(rx, 305, 118, 42), PANEL_LIGHT, SMALL_FONT)
        draw_button("RETRY (R)", pygame.Rect(rx + 128, 305, 118, 42), PANEL_LIGHT, SMALL_FONT)

        if message and message != "Find the best move!":
            draw_text(message[:30], rx, 365, SMALL_FONT, message_color)
    else:
        sf_top = 100
        sf_height = 330
        sf_rect = pygame.Rect(rx, sf_top, rw, sf_height)
        pygame.draw.rect(screen, PANEL, sf_rect, border_radius=10)

        header_h = 58
        pygame.draw.rect(screen, PANEL_DARK, (rx, sf_top, rw, header_h),
                         border_top_left_radius=10, border_top_right_radius=10)

        draw_badge(rx + 22, sf_top + 28, True, radius=13)

        eval_to_show = analysis_eval if analysis_eval else "..."
        draw_text(eval_to_show, rx + 44, sf_top + 10, MED_FONT, WHITE)

        engine_label = "Stockfish HCE" if STOCKFISH_PATH else "Stockfish not found"
        draw_text(engine_label, rx + 115, sf_top + 8, TINY_FONT, GREY)

        if analysis_nps:
            depth_line = f"Depth {analysis_depth} · {analysis_nps / 1_000_000:.1f} Mn/s"
        elif analysis_running:
            depth_line = "Analyzing..."
        elif analysis_ready:
            depth_line = f"Depth {analysis_depth}"
        else:
            depth_line = "Waiting..."
        draw_text(depth_line, rx + 115, sf_top + 28, TINY_FONT, LIGHT_BLUE)

        pygame.draw.line(screen, PANEL_LIGHT, (rx, sf_top + header_h),
                         (rx + rw, sf_top + header_h), 1)

        lines = analysis_lines_data[:int(settings.get("analysis_lines", 3))]
        row_y = sf_top + header_h + 8

        if not lines:
            draw_text("Analyzing position...", rx + 14, row_y + 10, SMALL_FONT, GREY)
        else:
            for line in lines:
                ev = line.get("eval", "")
                if ev.startswith("#"):
                    ev_color = YELLOW
                elif ev.startswith("-"):
                    ev_color = LIGHT_BLUE
                else:
                    ev_color = LIGHT_GREEN

                draw_text(ev, rx + 12, row_y, BOLD_FONT, ev_color)
                pv_str = line.get("pv", "")
                draw_text(pv_str[:34], rx + 58, row_y, TINY_FONT, WHITE)
                row_y += 26

        pygame.draw.line(screen, PANEL_LIGHT, (rx, sf_top + 215),
                         (rx + rw, sf_top + 215), 1)

        hist_y = sf_top + 225
        start_idx = max(0, len(move_history) - 3)
        for item in move_history[start_idx:]:
            num = item.get("num", "")
            san = item.get("san", "")
            ok = item.get("ok")
            color = GREEN if ok is True else WHITE
            draw_text(num, rx + 12, hist_y, SMALL_FONT, GREY)
            draw_text(san, rx + 55, hist_y, SMALL_FONT, color)
            if ok is True:
                draw_text("✓", rx + rw - 25, hist_y, SMALL_FONT, GREEN)
            hist_y += 24

        btn = pygame.Rect(rx, 445, rw, 85)
        pygame.draw.rect(screen, LIGHT_BLUE, btn, border_radius=8)
        draw_play_icon(rx + 42, 487, 16, WHITE)
        draw_text("CONTINUE TRAINING", rx + 72, 478, SMALL_FONT, WHITE)

# ==================================================
# SETTINGS DRAWER
# ==================================================

SETTINGS_ITEMS = [
    ("board", "Board Colors"),
    ("password", "Change Password"),
    ("username", "Change Username"),
    ("stockfish", "Stockfish Analysis"),
    ("logout", "Log Out"),
]

def draw_settings_drawer():
    global settings_drawer_open_amount

    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 160))
    screen.blit(overlay, (0, 0))

    drawer_x = int(WIDTH - SETTINGS_DRAWER_WIDTH * settings_drawer_open_amount)
    panel = pygame.Rect(drawer_x, 0, SETTINGS_DRAWER_WIDTH, HEIGHT)
    pygame.draw.rect(screen, PANEL, panel)

    left_w = 180
    pygame.draw.rect(screen, PANEL_DARK, (drawer_x, 0, left_w, HEIGHT))
    draw_text("SETTINGS", drawer_x + 16, 28, BIG_FONT, WHITE)

    for i, (key, label) in enumerate(SETTINGS_ITEMS):
        rect = pygame.Rect(drawer_x + 8, 100 + i * 52, left_w - 16, 42)
        active = (settings_section == key)
        if active:
            pygame.draw.rect(screen, PANEL_LIGHT, rect, border_radius=8)
        color = RED if key == "logout" else (WHITE if active else GREY)
        draw_text(label, rect.x + 12, rect.y + 12, SMALL_FONT, color)

    cx = drawer_x + left_w + 20
    cw = SETTINGS_DRAWER_WIDTH - left_w - 40

    if settings_section == "board":
        draw_text("BOARD COLORS", cx, 90, FONT, WHITE)
        theme_buttons = [
            ("classic", pygame.Rect(cx, 150, 140, 45), GREEN, "CLASSIC"),
            ("blue",    pygame.Rect(cx + 155, 150, 140, 45), BLUE, "BLUE"),
            ("dark",    pygame.Rect(cx, 215, 140, 45), PANEL_LIGHT, "DARK"),
        ]
        for key, rect, color, label in theme_buttons:
            draw_button(label, rect, color, SMALL_FONT,
                        border=(settings.get("theme") == key))

    elif settings_section == "stockfish":
        draw_text("STOCKFISH ANALYSIS", cx, 90, FONT, WHITE)
        draw_text("Number of lines (MultiPV):", cx, 130, SMALL_FONT, GREY)
        current_lines = int(settings.get("analysis_lines", 3))

        for i, n in enumerate([1, 2, 3, 4, 5]):
            rect = pygame.Rect(cx + i * 52, 170, 42, 42)
            color = BLUE if current_lines == n else PANEL_LIGHT
            draw_button(str(n), rect, color, SMALL_FONT, border=(current_lines == n))

        draw_text("Selected: " + str(current_lines) + " line(s)",
                  cx, 230, SMALL_FONT, GREY)

        # Stockfish enabled/disabled toggle (controls puzzles + analysis)
        toggle_rect = pygame.Rect(cx, 275, cw, 44)
        pygame.draw.rect(screen, PANEL_DARK, toggle_rect, border_radius=8)
        draw_text("Enable Stockfish Analysis", cx + 12, 286, SMALL_FONT, WHITE)
        sf_on = settings.get("puzzle_stockfish", True)
        pygame.draw.rect(screen, GREEN if sf_on else RED,
                         (toggle_rect.right - 70, 284, 52, 24), border_radius=12)
        knob_x = toggle_rect.right - 29 if sf_on else toggle_rect.right - 59
        pygame.draw.circle(screen, WHITE, (knob_x, 296), 9)

        status = "Stockfish: Found" if STOCKFISH_PATH else "Stockfish: Not found"
        draw_text(status, cx, 340, SMALL_FONT,
                  GREEN if STOCKFISH_PATH else RED)

    elif settings_section == "password":
        draw_text("CHANGE PASSWORD", cx, 90, FONT, WHITE)

        draw_text("Current Password", cx, 140, TINY_FONT, GREY)
        r1 = pygame.Rect(cx, 160, cw, 40)
        draw_password_field(r1, cp_old, cp_show_old, cp_active == "old")

        draw_text("New Password", cx, 220, TINY_FONT, GREY)
        r2 = pygame.Rect(cx, 240, cw, 40)
        draw_password_field(r2, cp_new, cp_show_new, cp_active == "new")

        draw_text("Confirm New Password", cx, 300, TINY_FONT, GREY)
        r3 = pygame.Rect(cx, 320, cw, 40)
        draw_password_field(r3, cp_confirm, cp_show_confirm, cp_active == "confirm")

        draw_button("SAVE PASSWORD", pygame.Rect(cx, 390, cw, 44), BLUE, SMALL_FONT)

        if cp_message:
            draw_text(cp_message, cx, 450, SMALL_FONT, cp_message_color)

    elif settings_section == "username":
        draw_text("CHANGE USERNAME", cx, 90, FONT, WHITE)

        draw_text("Current Password", cx, 140, TINY_FONT, GREY)
        r1 = pygame.Rect(cx, 160, cw, 40)
        draw_password_field(r1, cu_password, cu_show_password, cu_active == "password")

        draw_text("New Username", cx, 220, TINY_FONT, GREY)
        r2 = pygame.Rect(cx, 240, cw, 40)
        pygame.draw.rect(screen, PANEL_DARK, r2, border_radius=8)
        pygame.draw.rect(screen, YELLOW if cu_active == "new_name" else PANEL_LIGHT, r2, 2, border_radius=8)
        draw_text(cu_new_name, r2.x + 12, r2.y + 10, INPUT_FONT, WHITE)

        draw_button("SAVE USERNAME", pygame.Rect(cx, 310, cw, 44), BLUE, SMALL_FONT)

        if cu_message:
            draw_text(cu_message, cx, 370, SMALL_FONT, cu_message_color)

# ==================================================
# SETTINGS HANDLERS
# ==================================================

def apply_change_password():
    global cp_message, cp_message_color, cp_old, cp_new, cp_confirm

    users = load_users()
    if current_user not in users:
        cp_message = "User not found."
        cp_message_color = RED
        return

    if users[current_user].get("password") != cp_old:
        cp_message = "Current password is incorrect."
        cp_message_color = RED
        return

    if not cp_new or len(cp_new) < 3:
        cp_message = "New password too short."
        cp_message_color = RED
        return

    if cp_new != cp_confirm:
        cp_message = "Passwords do not match."
        cp_message_color = RED
        return

    users[current_user]["password"] = cp_new
    save_users(users)
    cp_old = ""
    cp_new = ""
    cp_confirm = ""
    cp_message = "Password changed successfully!"
    cp_message_color = GREEN

def apply_change_username():
    global cu_message, cu_message_color, cu_password, cu_new_name
    global current_user

    users = load_users()
    if current_user not in users:
        cu_message = "User not found."
        cu_message_color = RED
        return

    if users[current_user].get("password") != cu_password:
        cu_message = "Password is incorrect."
        cu_message_color = RED
        return

    new_name = cu_new_name.strip()
    if not new_name:
        cu_message = "Enter a new username."
        cu_message_color = RED
        return

    if new_name == current_user:
        cu_message = "That is already your username."
        cu_message_color = RED
        return

    if new_name in users:
        cu_message = "Username already exists."
        cu_message_color = RED
        return

    old_user = current_user
    old_stats_path = get_stats_file_for_user(old_user)

    users[new_name] = users.pop(old_user)
    save_users(users)

    new_stats_path = get_stats_file_for_user(new_name)
    if os.path.exists(old_stats_path):
        try:
            os.replace(old_stats_path, new_stats_path)
        except Exception:
            pass
    else:
        save_stats()

    current_user = new_name
    if keep_logged_in:
        save_session({"keep_logged_in": True, "username": current_user})

    cu_password = ""
    cu_new_name = ""
    cu_message = "Username changed to " + new_name + "!"
    cu_message_color = GREEN

# ==================================================
# RATING + MOVE HANDLING
# ==================================================

def update_puzzle_rating(correct):
    global rating_recorded
    if rating_recorded:
        return 0
    try:
        opp = int(current_puzzle.get("rating", 1500))
    except Exception:
        opp = 1500
    player = int(stats.get("puzzle_rating", 1500))
    exp = 1 / (1 + 10 ** ((opp - player) / 400))
    change = round(24 * ((1.0 if correct else 0.0) - exp))
    if correct and change <= 0:
        change = 1
    if not correct and change >= 0:
        change = -1
    stats["puzzle_rating"] = max(100, player + change)
    rating_recorded = True
    return change

def play_move_with_animation(move, on_finish=None, is_reply=False):
    global selected_square, dragging, drag_piece

    piece = board.piece_at(move.from_square)
    if piece is None:
        return
    symbol = piece.symbol()
    color = piece.color

    board.push(move)
    start_animation(move, symbol, color, on_finish=on_finish)

def make_move(move, animate=True):
    global selected_square, dragging, drag_piece
    global message, message_color, puzzle_attempted
    global puzzle_solved, auto_next_at
    global puzzle_move_index, correct_move, last_move_feedback
    global pending_reply_move, pending_after_reply
    global h2h_history, analysis_history

    if move not in board.legal_moves:
        return False
    if animating:
        return False

    # PUZZLE POST-SOLVE FREE ANALYSIS
    if page == "puzzle" and puzzle_solved:
        san = board.san(move)
        move_history.append({
            "num": f"{board.fullmove_number}.",
            "san": san,
            "ok": None
        })

        def after():
            if settings.get("puzzle_stockfish", True):
                analyse_position_async(board.fen())

        if animate:
            play_move_with_animation(move, on_finish=after)
        else:
            board.push(move)
            after()
        selected_square = None
        dragging = False
        drag_piece = None
        return True

    if page == "puzzle":
        if not puzzle_attempted:
            puzzle_attempted = True
            stats["played"] += 1

        if move == correct_move:
            san = board.san(move)
            move_history.append({
                "num": f"{board.fullmove_number}.",
                "san": san,
                "ok": True
            })
            last_move_feedback = (move.to_square, True)

            puzzle_move_index += 1
            reply_move = None
            if puzzle_move_index < len(puzzle_moves):
                reply_move = puzzle_moves[puzzle_move_index]
                if reply_move in board.legal_moves:
                    puzzle_move_index += 1
                else:
                    reply_move = None

            def after_player_move():
                global puzzle_solved, auto_next_at, correct_move
                global message, message_color

                if reply_move is None:
                    stats["solved"] += 1
                    stats["streak"] += 1
                    stats["best_streak"] = max(stats["best_streak"], stats["streak"])
                    rc = update_puzzle_rating(True)
                    message = f"CORRECT! RATING {'+' if rc >= 0 else ''}{rc}"
                    message_color = GREEN
                    puzzle_solved = True
                    auto_next_at = pygame.time.get_ticks() + AUTO_NEXT_DELAY if auto_next else None
                    save_stats()
                    if settings.get("puzzle_stockfish", True):
                        analyse_position_async(board.fen())

            if reply_move is not None:
                if animate:
                    def after_player():
                        global correct_move, message, message_color
                        if puzzle_move_index < len(puzzle_moves):
                            correct_move = puzzle_moves[puzzle_move_index]
                        message = "Correct! Keep going..."
                        message_color = GREEN

                        def after_reply():
                            global puzzle_solved, auto_next_at
                            if puzzle_move_index >= len(puzzle_moves):
                                stats["solved"] += 1
                                stats["streak"] += 1
                                stats["best_streak"] = max(stats["best_streak"], stats["streak"])
                                rc = update_puzzle_rating(True)
                                message = f"CORRECT! RATING {'+' if rc >= 0 else ''}{rc}"
                                message_color = GREEN
                                puzzle_solved = True
                                auto_next_at = pygame.time.get_ticks() + AUTO_NEXT_DELAY if auto_next else None
                                save_stats()
                                if settings.get("puzzle_stockfish", True):
                                    analyse_position_async(board.fen())
                            else:
                                message = "Correct! Keep going..."
                                message_color = GREEN

                        play_move_with_animation(reply_move, on_finish=after_reply, is_reply=True)

                    play_move_with_animation(move, on_finish=after_player)
                else:
                    board.push(move)
                    board.push(reply_move)
                    if puzzle_move_index >= len(puzzle_moves):
                        stats["solved"] += 1
                        stats["streak"] += 1
                        stats["best_streak"] = max(stats["best_streak"], stats["streak"])
                        rc = update_puzzle_rating(True)
                        message = f"CORRECT! RATING {'+' if rc >= 0 else ''}{rc}"
                        message_color = GREEN
                        puzzle_solved = True
                        auto_next_at = pygame.time.get_ticks() + AUTO_NEXT_DELAY if auto_next else None
                        save_stats()
                        if settings.get("puzzle_stockfish", True):
                            analyse_position_async(board.fen())
                    else:
                        correct_move = puzzle_moves[puzzle_move_index]
                        message = "Correct! Keep going..."
                        message_color = GREEN
            else:
                if animate:
                    play_move_with_animation(move, on_finish=after_player_move)
                else:
                    board.push(move)
                    after_player_move()
        else:
            stats["wrong_moves"] += 1
            stats["streak"] = 0
            save_stats()
            reset_current_puzzle()
            selected_square = None
            dragging = False
            drag_piece = None
            return True

    elif page == "analysis":
        san = board.san(move)
        analysis_history.append(san)
        if animate:
            def after():
                if settings.get("puzzle_stockfish", True):
                    analyse_board_async(board.fen())
            play_move_with_animation(move, on_finish=after)
        else:
            board.push(move)
            if settings.get("puzzle_stockfish", True):
                analyse_board_async(board.fen())

    else:
        san = board.san(move)
        h2h_history.append(san)
        if animate:
            play_move_with_animation(move)
        else:
            board.push(move)

    selected_square = None
    dragging = False
    drag_piece = None
    return True

# ==================================================
# STARTUP
# ==================================================

print("Starting Chess Machine...")

try:
    prepare_database()
except Exception as error:
    print("\nDATABASE ERROR:", error)
    input("\nPress Enter to close...")
    pygame.quit()
    sys.exit()

if STOCKFISH_PATH:
    print("Stockfish found at:", STOCKFISH_PATH)
else:
    print("Stockfish not found. Post-puzzle analysis will be disabled.")

print("\nChess Machine is ready!")

# ==================================================
# MAIN LOOP
# ==================================================

running = True

while running:
    now = pygame.time.get_ticks()

    if page == "welcome" and welcome_fade_started_at is not None:
        if now >= welcome_fade_started_at + WELCOME_FADE_MS:
            page = "home"

    if page == "puzzle" and puzzle_solved and auto_next and auto_next_at is not None and now >= auto_next_at:
        load_puzzle()

    if animating and animation_progress() >= 1.0:
        finish_animation()

    screen.fill(BG)

    if page == "auth":
        draw_auth()
    elif page == "welcome":
        draw_hamburger()
        draw_home()

        if welcome_fade_started_at is not None and now >= welcome_fade_started_at:
            t = min(1.0, (now - welcome_fade_started_at) / WELCOME_FADE_MS)
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((27, 31, 39, int(255 * (1 - t))))
            screen.blit(overlay, (0, 0))

            title = "WELCOME TO CHESS MACHINE"
            img = WELCOME_BIG_FONT.render(title, True, WHITE)
            rect = img.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 20))
            img.set_alpha(int(255 * (1 - t)))
            screen.blit(img, rect)

            if current_user:
                sub = SMALL_FONT.render(f"Hello, {current_user}!", True, GREEN)
                sub_rect = sub.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 40))
                sub.set_alpha(int(255 * (1 - t)))
                screen.blit(sub, sub_rect)
        else:
            draw_welcome()
    else:
        draw_hamburger()

        if page == "home":
            draw_home()
        elif page == "stats":
            draw_stats()
        elif page == "head":
            draw_head()
            draw_board()
        elif page == "analysis":
            draw_analysis()
            draw_board()
        elif page == "puzzle":
            draw_puzzles()

        draw_profile_button()
        draw_profile_dropdown()

        menu_target_x = 0 if menu_target_open else -MENU_WIDTH
        menu_x += (menu_target_x - menu_x) * MENU_SPEED
        if abs(menu_target_x - menu_x) < 1:
            menu_x = menu_target_x

        if menu_x > -MENU_WIDTH + 1:
            progress = max(0.0, min(1.0, (menu_x + MENU_WIDTH) / MENU_WIDTH))
            draw_sidebar(menu_x, progress)

        if page == "settings":
            target = 1.0
            settings_drawer_open_amount += (target - settings_drawer_open_amount) * 0.2
            if abs(settings_drawer_open_amount - target) < 0.01:
                settings_drawer_open_amount = target
            draw_settings_drawer()
        else:
            settings_drawer_open_amount *= 0.8
            if settings_drawer_open_amount < 0.01:
                settings_drawer_open_amount = 0.0

    if fade_transition_active:
        elapsed = now - fade_start
        if elapsed >= FADE_DURATION:
            fade_transition_active = False
            if pending_page_change is not None:
                switch_page_now(pending_page_change)
                pending_page_change = None
        else:
            t = elapsed / FADE_DURATION
            t = t * t * (3 - 2 * t)
            if fade_old_surface is not None:
                overlay = fade_old_surface.copy()
                overlay.set_alpha(int(255 * (1 - t)))
                screen.blit(overlay, (0, 0))

    pygame.display.flip()

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        # AUTH PAGE
        if page == "auth":
            if event.type == pygame.KEYDOWN:
                handle_auth_key(event)

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if pygame.Rect(310, 190, 180, 42).collidepoint(event.pos):
                    auth_mode = "login"
                    auth_message = ""
                    continue
                if pygame.Rect(510, 190, 180, 42).collidepoint(event.pos):
                    auth_mode = "register"
                    auth_message = ""
                    continue
                if pygame.Rect(310, 272, 380, 42).collidepoint(event.pos):
                    auth_active_field = "username"
                    continue
                if pygame.Rect(310, 352, 380, 42).collidepoint(event.pos):
                    p_rect = pygame.Rect(310, 352, 380, 42)
                    toggle_btn = pygame.Rect(p_rect.right - 48, p_rect.y + 6, 40, p_rect.height - 12)
                    if toggle_btn.collidepoint(event.pos):
                        show_auth_password = not show_auth_password
                    else:
                        auth_active_field = "password"
                    continue
                if pygame.Rect(310, 408, 22, 22).collidepoint(event.pos) or pygame.Rect(310, 405, 200, 28).collidepoint(event.pos):
                    keep_logged_in = not keep_logged_in
                    continue
                if pygame.Rect(310, 448, 380, 48).collidepoint(event.pos):
                    attempt_auth_submit()
                    continue
            continue

        if page == "welcome":
            continue

        # SETTINGS TEXT INPUT
        if page == "settings":
            if event.type == pygame.KEYDOWN:
                if settings_section == "password":
                    if event.key == pygame.K_TAB:
                        if cp_active == "old":
                            cp_active = "new"
                        elif cp_active == "new":
                            cp_active = "confirm"
                        else:
                            cp_active = "old"
                    elif event.key == pygame.K_BACKSPACE:
                        if cp_active == "old":
                            cp_old = cp_old[:-1]
                        elif cp_active == "new":
                            cp_new = cp_new[:-1]
                        else:
                            cp_confirm = cp_confirm[:-1]
                    elif event.key == pygame.K_RETURN:
                        apply_change_password()
                    elif event.unicode and event.unicode.isprintable():
                        if cp_active == "old":
                            cp_old += event.unicode
                        elif cp_active == "new":
                            cp_new += event.unicode
                        else:
                            cp_confirm += event.unicode
                elif settings_section == "username":
                    if event.key == pygame.K_TAB:
                        cu_active = "new_name" if cu_active == "password" else "password"
                    elif event.key == pygame.K_BACKSPACE:
                        if cu_active == "password":
                            cu_password = cu_password[:-1]
                        else:
                            cu_new_name = cu_new_name[:-1]
                    elif event.key == pygame.K_RETURN:
                        apply_change_username()
                    elif event.unicode and event.unicode.isprintable():
                        if cu_active == "password":
                            cu_password += event.unicode
                        else:
                            cu_new_name += event.unicode

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                menu_target_open = not menu_target_open
            if event.key == pygame.K_n and page == "puzzle":
                load_puzzle()
            if event.key == pygame.K_r:
                if page == "puzzle":
                    load_puzzle()
                elif page == "head":
                    board.reset()
                    h2h_history.clear()
                    selected_square = None
                elif page == "analysis":
                    board.reset()
                    analysis_history.clear()
                    if settings.get("puzzle_stockfish", True):
                        analyse_board_async(board.fen())
            if event.key == pygame.K_u and page in ("head", "analysis"):
                if board.move_stack and not animating:
                    board.pop()
                    if page == "head" and h2h_history:
                        h2h_history.pop()
                    if page == "analysis" and analysis_history:
                        analysis_history.pop()
                    selected_square = None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            if page in ("head", "analysis", "puzzle"):
                right_drag_start = square_from_mouse(event.pos)
                right_drag_end = right_drag_start

        if event.type == pygame.MOUSEMOTION and right_drag_start is not None:
            right_drag_end = square_from_mouse(event.pos)

        if event.type == pygame.MOUSEBUTTONUP and event.button == 3:
            if right_drag_start is not None:
                destination = square_from_mouse(event.pos)
                if destination is not None and destination != right_drag_start:
                    arrow = (right_drag_start, destination)
                    if arrow in board_arrows:
                        board_arrows.remove(arrow)
                    else:
                        board_arrows.append(arrow)
                right_drag_start = None
                right_drag_end = None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            board_arrows.clear()
            right_drag_start = None
            right_drag_end = None
            mx, my = event.pos

            # SETTINGS DRAWER
            if page == "settings":
                drawer_x = int(WIDTH - SETTINGS_DRAWER_WIDTH * settings_drawer_open_amount)
                left_w = 180

                # Click outside drawer → back to home
                if mx < drawer_x:
                    request_page_change("home")
                    continue

                for i, (key, label) in enumerate(SETTINGS_ITEMS):
                    rect = pygame.Rect(drawer_x + 8, 100 + i * 52, left_w - 16, 42)
                    if rect.collidepoint(event.pos):
                        if key == "logout":
                            save_stats()
                            current_user = None
                            auth_username = ""
                            auth_password = ""
                            auth_mode = "login"
                            auth_message = "Logged out."
                            auth_message_color = GREEN
                            keep_logged_in = False
                            clear_session()
                            page = "auth"
                            menu_target_open = False
                            profile_menu_open = False
                        else:
                            settings_section = key
                        break

                cx = drawer_x + left_w + 20
                cw = SETTINGS_DRAWER_WIDTH - left_w - 40

                if settings_section == "board":
                    if pygame.Rect(cx, 150, 140, 45).collidepoint(event.pos):
                        settings["theme"] = "classic"
                        board_colors[0] = THEMES["classic"]
                        save_settings()
                    elif pygame.Rect(cx + 155, 150, 140, 45).collidepoint(event.pos):
                        settings["theme"] = "blue"
                        board_colors[0] = THEMES["blue"]
                        save_settings()
                    elif pygame.Rect(cx, 215, 140, 45).collidepoint(event.pos):
                        settings["theme"] = "dark"
                        board_colors[0] = THEMES["dark"]
                        save_settings()

                elif settings_section == "stockfish":
                    for i, n in enumerate([1, 2, 3, 4, 5]):
                        if pygame.Rect(cx + i * 52, 170, 42, 42).collidepoint(event.pos):
                            settings["analysis_lines"] = n
                            save_settings()

                    if pygame.Rect(cx, 275, cw, 44).collidepoint(event.pos):
                        settings["puzzle_stockfish"] = not settings.get("puzzle_stockfish", True)
                        save_settings()
                        if page == "analysis" and settings["puzzle_stockfish"]:
                            analyse_board_async(board.fen())

                elif settings_section == "password":
                    r1 = pygame.Rect(cx, 160, cw, 40)
                    r2 = pygame.Rect(cx, 240, cw, 40)
                    r3 = pygame.Rect(cx, 320, cw, 40)
                    for r, name in ((r1, "old"), (r2, "new"), (r3, "confirm")):
                        tb = pygame.Rect(r.right - 48, r.y + 6, 40, r.height - 12)
                        if tb.collidepoint(event.pos):
                            if name == "old":
                                cp_show_old = not cp_show_old
                            elif name == "new":
                                cp_show_new = not cp_show_new
                            else:
                                cp_show_confirm = not cp_show_confirm
                    if r1.collidepoint(event.pos):
                        cp_active = "old"
                    elif r2.collidepoint(event.pos):
                        cp_active = "new"
                    elif r3.collidepoint(event.pos):
                        cp_active = "confirm"
                    elif pygame.Rect(cx, 390, cw, 44).collidepoint(event.pos):
                        apply_change_password()

                elif settings_section == "username":
                    r1 = pygame.Rect(cx, 160, cw, 40)
                    r2 = pygame.Rect(cx, 240, cw, 40)
                    tb = pygame.Rect(r1.right - 48, r1.y + 6, 40, r1.height - 12)
                    if tb.collidepoint(event.pos):
                        cu_show_password = not cu_show_password
                    if r1.collidepoint(event.pos):
                        cu_active = "password"
                    elif r2.collidepoint(event.pos):
                        cu_active = "new_name"
                    elif pygame.Rect(cx, 310, cw, 44).collidepoint(event.pos):
                        apply_change_username()
                continue

            # PROFILE DROPDOWN
            if current_user and PROFILE_BTN_RECT.collidepoint(event.pos):
                profile_menu_open = not profile_menu_open
                continue

            if profile_menu_open:
                if PROFILE_STATS_RECT.collidepoint(event.pos):
                    request_page_change("stats")
                    profile_menu_open = False
                    continue
                if PROFILE_SETTINGS_RECT.collidepoint(event.pos):
                    request_page_change("settings")
                    profile_menu_open = False
                    continue
                profile_menu_open = False

            if pygame.Rect(15, 10, 48, 45).collidepoint(event.pos):
                menu_target_open = not menu_target_open
                profile_menu_open = False
                continue

            if menu_target_open:
                if menu_x >= -12 and mx < MENU_WIDTH:
                    items = ["home", "head", "analysis", "puzzle"]
                    for i, item in enumerate(items):
                        rect = pygame.Rect(int(menu_x) + 12, 130 + i * 65, 246, 52)
                        if rect.collidepoint(event.pos):
                            request_page_change(item)
                            break
                else:
                    menu_target_open = False
                continue

            if page == "home":
                if pygame.Rect(45, 250, 435, 75).collidepoint(event.pos):
                    request_page_change("puzzle")
                elif pygame.Rect(520, 250, 435, 75).collidepoint(event.pos):
                    request_page_change("head")

            elif page in ("head", "analysis"):
                if pygame.Rect(540, 230, 150, 45).collidepoint(event.pos):
                    if board.move_stack and not animating:
                        board.pop()
                        if page == "head" and h2h_history:
                            h2h_history.pop()
                        if page == "analysis" and analysis_history:
                            analysis_history.pop()
                        selected_square = None
                    continue
                if pygame.Rect(710, 230, 150, 45).collidepoint(event.pos):
                    board.reset()
                    if page == "head":
                        h2h_history.clear()
                    else:
                        analysis_history.clear()
                        if settings.get("puzzle_stockfish", True):
                            analyse_board_async(board.fen())
                    selected_square = None
                    continue

                if page == "analysis":
                    if pygame.Rect(540, 295, 320, 44).collidepoint(event.pos):
                        settings["puzzle_stockfish"] = not settings.get("puzzle_stockfish", True)
                        save_settings()
                        if settings["puzzle_stockfish"]:
                            analyse_board_async(board.fen())
                        continue

            elif page == "puzzle":
                rx, rw = 740, 252
                for i, (label, val) in enumerate(DIFFICULTIES):
                    if pygame.Rect(18, 412 + i * 25, 200, 22).collidepoint(event.pos):
                        settings["difficulty"] = val
                        save_settings()
                        load_puzzle()
                        break

                if not puzzle_solved:
                    if pygame.Rect(rx, 240, rw, 44).collidepoint(event.pos):
                        auto_next = not auto_next
                        if auto_next and puzzle_solved:
                            auto_next_at = pygame.time.get_ticks() + AUTO_NEXT_DELAY
                        else:
                            auto_next_at = None
                        continue
                    if pygame.Rect(rx, 305, 118, 42).collidepoint(event.pos):
                        load_puzzle()
                        continue
                    if pygame.Rect(rx + 128, 305, 118, 42).collidepoint(event.pos):
                        load_puzzle()
                        continue
                else:
                    if pygame.Rect(rx, 445, rw, 85).collidepoint(event.pos):
                        load_puzzle()
                        continue

            if page in ("head", "analysis", "puzzle") and not animating:
                square = square_from_mouse(event.pos)
                if square is not None:
                    if selected_square is not None:
                        move = chess.Move(selected_square, square)
                        piece = board.piece_at(selected_square)
                        if piece and piece.piece_type == chess.PAWN:
                            if chess.square_rank(square) in (0, 7):
                                move = chess.Move(selected_square, square, promotion=chess.QUEEN)
                        if move in board.legal_moves:
                            make_move(move, animate=True)
                            continue

                    piece = board.piece_at(square)
                    if piece and piece.color == board.turn:
                        selected_square = square
                        dragging = True
                        drag_piece = piece
                        drag_mouse = event.pos
                    else:
                        selected_square = None

        if event.type == pygame.MOUSEMOTION and dragging:
            drag_mouse = event.pos

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and dragging and not animating:
            destination = square_from_mouse(event.pos)
            if destination is not None and selected_square is not None:
                move = chess.Move(selected_square, destination)
                piece = board.piece_at(selected_square)
                if piece and piece.piece_type == chess.PAWN:
                    if chess.square_rank(destination) in (0, 7):
                        move = chess.Move(selected_square, destination, promotion=chess.QUEEN)
                if move in board.legal_moves:
                    make_move(move, animate=True)
                else:
                    dragging = False
                    drag_piece = None
            else:
                dragging = False
                drag_piece = None

    clock.tick(60)

# ==================================================
# SHUTDOWN
# ==================================================

if current_user:
    save_stats()

if engine is not None:
    try:
        engine.quit()
    except Exception:
        pass

if database_handle:
    database_handle.close()
if index_handle:
    index_handle.close()

pygame.quit()
sys.exit()
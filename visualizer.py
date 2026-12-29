# Phím tắt:
#   Space      : Phát / Tạm dừng
#   ← / →      : Lùi / Tiến 1 bước
#   Home / End : Về đầu / Đến cuối
#   Enter      : Giải
#   T          : Chuyển giữa tab "Lời giải" và "Trace code"
#   [ / ]      : Giảm / Tăng limit của DLS hoặc k của Local Beam Search

import keyword
import math
import random
import re
import threading
import time
from types import SimpleNamespace

import pygame

import ac3
import and_or
import astar
import backtracking
import bfs
import dfs
import dfs_po
import csp
import dls
import forward_checking
import hill_climbing
import gbfs
import ids
import local_beam
import ucs
import problems as P
import rbfs
import simulated_annealing
import scaling as gfx
import tracer

W, H = 1200, 850
SIDEBAR_W = 300
LIST_W = 320
TRACE_LIST_W = 270
FPS = 60
SPEEDS = [0.5, 1, 2, 4, 8, 16, 32, 64, 128]

DLS_DEFAULT_LIMIT = {"puzzle": 2, "vacuum": 3}   # giống DLS.ipynb
DLS_MAX_LIMIT = 31
LBS_DEFAULT_K = {"puzzle": 3, "vacuum": 3}       # giống local-beam-search.ipynb
LBS_MAX_K = 10
# Mã giả Local Beam Search không có điều kiện dừng khi beam kẹt ở cực đại cục bộ
# -> worker tự dừng sau chừng này lần mở rộng (không sửa thuật toán)
LBS_MAX_EXPAND = 3000
ALGOS = ("BFS", "DFS", "UCS", "DLS", "IDS", "GBFS", "A*", "RBFS", "HC", "SA", "LBS",
         "AO", "BFS-SL", "DFS-PO")
ALGO_ROWS = (ALGOS[:6], ALGOS[6:11], ALGOS[11:])    # 3 hàng nút thuật toán
# Tìm kiếm trên belief state (BFS-belief-state.ipynb / DFS-belief-state.ipynb)
BELIEF = ("BFS-SL", "DFS-PO")
BELIEF_DEFAULT = {"BFS-SL": P.SENSORLESS_INITIAL, "DFS-PO": P.PO_INITIAL}
VACUUM_ONLY = ("AO", *BELIEF)                        # chỉ minh họa trên Vacuum
BELIEF_TRACE_LIST_W = 330
SIDEBAR_DY = 38                                      # thêm 1 hàng nút -> phần dưới dời xuống                            # cột frontier/explored rộng hơn cho belief state
MODULES = {"BFS": bfs, "DFS": dfs, "UCS": ucs, "DLS": dls, "IDS": ids, "GBFS": gbfs, "A*": astar,
           "RBFS": rbfs, "HC": hill_climbing, "SA": simulated_annealing, "LBS": local_beam,
           "AO": and_or, "BFS-SL": bfs, "DFS-PO": dfs_po}
FUNC_NAME = {"A*": "A_Star", "HC": "HILL_CLIMBING", "SA": "SIMULATED_ANNEALING",
             "LBS": "LOCAL_BEAM_SEARCH",
             "AO": "AND_OR_SEARCH", "BFS-SL": "BFS", "DFS-PO": "DFS"}                 # tên hàm trong module (mặc định = tên thuật toán)
# DLS: ghi lại hàm đệ quy, không phải hàm bọc. IDS: ghi lại cả 3 hàm IDS -> DLS -> Recursive_DLS
TRACED_FUNC = {"DLS": dls.Recursive_DLS, "IDS": (ids.DLS, ids.Recursive_DLS, ids.IDS),
               "RBFS": (rbfs.RBFS, rbfs.RBFS_Recursive),
               "AO": (and_or.AND_OR_SEARCH, and_or.OR_SEARCH, and_or.AND_SEARCH)}
RECURSIVE = ("DLS", "IDS")                   # không có frontier/explored, trace theo call stack
USES_COST = ("UCS", "A*", "RBFS")                  # có action_cost
USES_H = ("GBFS", "A*", "RBFS", "HC", "SA", "LBS")                  # có heuristic
PQ_KEY = {"UCS": ("path_cost", "g"), "GBFS": ("h", "h"), "A*": ("f", "f")}   # thuộc tính sắp frontier
FRONTIER_KIND = {"BFS": "(Queue)", "DFS": "(Stack)", "UCS": "(PQ)", "GBFS": "(PQ)", "A*": "(PQ)",
                 "BFS-SL": "(Queue)", "DFS-PO": "(Stack)"}
STACK_ALGOS = ("DFS", "DFS-PO")                      # frontier là Stack (LIFO)
ALGO_HINT = {"BFS": "Frontier: Queue (FIFO)", "DFS": "Frontier: Stack (LIFO)",
             "UCS": "Frontier: Priority queue theo g",
             "IDS": "Gọi DLS với limit = 0, 1, 2, ...",
             "GBFS": "Frontier: Priority queue theo h",
             "A*": "Frontier: Priority queue theo f = g + h",
             "RBFS": "Đệ quy theo f, giới hạn f_limit",
             "HC": "Đi sang láng giềng có VALUE lớn nhất",
             "SA": "Nhận bước xấu với xác suất e^(ΔE/T)",
             "LBS": "Giữ k trạng thái có VALUE lớn nhất",
             "AO": "Môi trường không xác định, kế hoạch có điều kiện",
             "BFS-SL": "Sensorless: BFS trên belief state",
             "DFS-PO": "Partially observable: DFS trên belief"}
# Tìm kiếm cục bộ: VALUE = -h, không có frontier/explored, có thể dừng khi chưa tới đích
LOCAL = ("HC", "SA", "LBS")
FULL_NAME = {"HC": "Hill Climbing", "SA": "Simulated Annealing", "LBS": "Local Beam Search",
             "AO": "AND-OR Search", "BFS-SL": "BFS Sensorless",
             "DFS-PO": "DFS Partially Obs."}
LOCAL_FAIL = {"HC": "Kẹt ở cực đại cục bộ", "SA": "Nhiệt độ về 0, chưa tới đích",
              "LBS": "Beam bị kẹt"}


# ---- CSP: tô màu bản đồ (backtracking.ipynb / forward-checking.ipynb / AC-3.ipynb) ----
CSP_ALGOS = ("BT", "FC", "AC3")
CSP_MODULES = {"BT": backtracking, "FC": forward_checking, "AC3": ac3}
FULL_NAME.update({"BT": "Backtracking", "FC": "Forward Checking", "AC3": "AC-3"})
ALGO_HINT.update({"BT": "Quay lui, không suy diễn",
                  "FC": "Quay lui + xóa giá trị ở vùng kề",
                  "AC3": "AC-3 thu hẹp miền, rồi quay lui + FC"})
# Các hàm được trace, chia nhóm: mỗi lúc chỉ hiện mã nguồn của nhóm chứa hàm đang chạy
CSP_TRACED = {
    "BT": ((backtracking.BACKTRACKING_SEARCH, backtracking.BACKTRACK),),
    "FC": ((forward_checking.BACKTRACKING_SEARCH, forward_checking.BACKTRACK),
           (forward_checking.FORWARD_CHECKING,)),
    "AC3": ((ac3.BACKTRACKING_SEARCH, forward_checking.BACKTRACK),
            (forward_checking.FORWARD_CHECKING,), (ac3.AC_3, ac3.RM_INCONSISTENT_VALUES)),
}
MAP_SIZE = (482, 443)
MAP_POLYGONS = {
    "WA": ((47, 338), (55, 318), (20, 253), (0, 203), (2, 163), (20, 131), (50, 115), (78, 93),
           (100, 63), (118, 51), (146, 63), (148, 71), (162, 71), (170, 198), (174, 286),
           (150, 298), (120, 318), (90, 328), (65, 341)),
    "NT": ((162, 71), (172, 68), (178, 43), (200, 25), (220, 19), (245, 27), (290, 26), (275, 43),
           (257, 63), (275, 78), (296, 93), (295, 196), (170, 198)),
    "SA": ((170, 198), (295, 196), (335, 196), (335, 230), (333, 300), (332, 358), (320, 328),
           (305, 298), (293, 325), (285, 308), (265, 283), (235, 272), (200, 274), (174, 286)),
    "Q": ((296, 93), (325, 105), (340, 93), (350, 53), (363, 0), (378, 48), (390, 53), (402, 93),
          (430, 128), (455, 158), (478, 198), (482, 235), (460, 238), (450, 234), (335, 230),
          (335, 196), (295, 196)),
    "NSW": ((335, 230), (450, 234), (460, 238), (482, 235), (480, 263), (465, 318), (442, 366),
            (428, 343), (420, 333), (385, 328), (360, 311), (348, 305), (333, 300)),
    "V": ((333, 300), (348, 305), (360, 311), (385, 328), (420, 333), (428, 343), (442, 366),
          (410, 373), (395, 368), (380, 376), (355, 371), (332, 358)),
    "T": ((362, 406), (380, 410), (403, 405), (400, 433), (385, 443), (370, 431)),
}
# (tâm của tên vùng, tâm của các chấm màu trong miền)
MAP_LABELS = {"WA": ((92, 196), (92, 222)), "NT": ((228, 110), (228, 136)),
              "SA": ((250, 225), (250, 251)), "Q": ((385, 160), (385, 186)),
              "NSW": ((405, 268), (405, 294)), "V": ((349, 340), (384, 350)),
              "T": ((344, 420), (436, 420))}


def in_polygon(p, poly):
    """Điểm p có nằm trong đa giác không (ray casting)."""
    x, y = p
    inside = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def fmt_assignment(a):
    return "{" + ", ".join(f"{X}={v}" for X, v in a.items()) + "}"


class BeamLimit(tracer.TraceLimit):
    """Local Beam Search vượt LBS_MAX_EXPAND lần mở rộng. Là TraceLimit nên run_traced
    dừng êm và vẫn trả về trace đã ghi."""


def and_or_path(problem, plan):
    """Đi theo 1 nhánh đại diện của kế hoạch điều kiện (luôn chọn kết quả đầu tiên
    của RESULTS khi AND-SEARCH phân nhánh) để có path/actions phục vụ hoạt cảnh."""
    path, actions = [problem.initial_state], []
    state = problem.initial_state
    while plan:
        action, sub = plan
        actions.append(action)
        state = problem.results(state, action)[0]
        path.append(state)
        plan = sub[state] if isinstance(sub, dict) else sub
    return path, actions

C = SimpleNamespace(
    BG=(8, 8, 8), PANEL=(18, 18, 18), BORDER=(48, 48, 48), TEXT=(240, 240, 240),
    MUTED=(150, 150, 150), ACCENT=(34, 197, 94), ACCENT_LIGHT=(14, 46, 26),
    ACCENT_TEXT=(0, 0, 0), PRIMARY_HOVER=(74, 222, 128),
    GREEN=(74, 222, 128), RED=(248, 113, 113), ORANGE=(251, 191, 36),
    TILE=(72, 72, 72), TILE_OK=(22, 163, 74), TILE_TEXT=(255, 255, 255),
    TILE_SHADOW=(0, 0, 0), BOARD=(26, 26, 26), CELL=(14, 14, 14),
    BTN_HOVER=(30, 30, 30), DISABLED_BG=(20, 20, 20), DISABLED_FG=(80, 80, 80),
    BOX=(22, 22, 22), SCROLL=(70, 70, 70),
    FLOOR=(24, 24, 24), FLOOR_LINE=(36, 36, 36), WALL=(110, 110, 110),
    DIRT=(176, 126, 78), BADGE=(18, 18, 18),
    ROBOT_BODY=(220, 220, 220), ROBOT_RING=(60, 60, 60), ROBOT_SHADOW=(0, 0, 0),
    WAVE=(34, 197, 94), PUPIL=(10, 10, 10),
    MAP={"R": (205, 52, 52), "G": (28, 150, 70), "B": (48, 104, 222)}, MAP_LINE=(214, 178, 74),
)


class Cancelled(Exception):
    pass


def font(size, bold=False):
    return gfx.SFont("segoeui,arial,tahoma", size, bold=bold)


_mono_cache = {}


def mono(size):
    if size not in _mono_cache:
        _mono_cache[size] = gfx.SFont("consolas,couriernew,dejavusansmono", size)
    return _mono_cache[size]


def compact_state(s):
    """Viết state 8-puzzle gọn trên 1 dòng: 1 2 3 | 4 _ 6 | 7 5 8
    Belief state (frozenset) của Vacuum: {ADD BCD ...} (vị trí robot, phòng A, phòng B)"""
    if isinstance(s, frozenset):
        return "{" + " ".join(belief_codes(s)) + "}"
    if isinstance(s[0], tuple):
        return " | ".join(" ".join(str(v) if v else "_" for v in row) for row in s)
    return str(s)


def belief_codes(b):
    """('A', 'D', 'C') -> 'ADC', sắp xếp theo thứ tự cố định."""
    return ["".join(t) for t in sorted(b)]


_scope_cache = {}


def trace_scopes(src):
    """Từ mã nguồn [(số dòng, nội dung)], trả về tập số dòng thuộc thân vòng
    "for action in ..." (nơi action/child là của node hiện tại)."""
    key = tuple(src)
    if key in _scope_cache:
        return _scope_cache[key]

    def indent(t):
        return len(t) - len(t.lstrip())

    def body_after(i):
        """Các dòng nằm sau dòng i và thụt vào sâu hơn dòng i."""
        lines, base = set(), indent(src[i][1])
        for ln, t in src[i + 1:]:
            if t.strip() and indent(t) <= base:
                break
            lines.add(ln)
        return lines

    loop = set()
    for i, (ln, t) in enumerate(src):
        if t.strip().startswith("for action in"):
            loop = body_after(i)
    _scope_cache[key] = loop
    return loop


def lerp(a, b, t):
    return a + (b - a) * t


def ease(t):
    return t * t * (3 - 2 * t)


class Button:
    def __init__(self, rect, label, on_click, kind="normal", small=False):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.on_click = on_click
        self.kind = kind
        self.small = small
        self.active = False
        self.enabled = True
        self.visible = True

    def draw(self, surf, f, mouse, f_small=None):
        if not self.visible:
            return
        hover = self.rect.collidepoint(mouse) and self.enabled
        if not self.enabled:
            bg, fg, bd = C.DISABLED_BG, C.DISABLED_FG, C.BORDER
        elif self.kind == "primary":
            bg = C.PRIMARY_HOVER if hover else C.ACCENT
            fg, bd = C.ACCENT_TEXT, bg
        elif self.active:
            bg, fg, bd = C.ACCENT_LIGHT, C.ACCENT, C.ACCENT
        else:
            bg = C.BTN_HOVER if hover else C.PANEL
            fg, bd = C.TEXT, C.BORDER
        gfx.rect(surf, bg, self.rect, border_radius=8)
        gfx.rect(surf, bd, self.rect, 1, border_radius=8)
        txt = (f_small if self.small and f_small else f).render(self.label, True, fg)
        surf.blit(txt, txt.get_rect(center=self.rect.center))

    def handle(self, pos):
        if self.visible and self.enabled and self.rect.collidepoint(pos):
            self.on_click()
            return True
        return False


class App:
    def __init__(self):
        gfx.enable_dpi_awareness()
        pygame.init()
        pygame.display.set_caption("BFS / DFS / UCS / DLS / IDS / GBFS / A* / RBFS / HC / SA / LBS / AND-OR / Belief-state / Backtracking / Forward Checking / AC-3 Visualizer - 8-Puzzle, Vacuum Robot & Map Coloring")
        gfx.set_scale(gfx.choose_scale(W, H))
        self.screen = gfx.Canvas(pygame.display.set_mode((gfx.sc(W), gfx.sc(H))))
        self.clock = pygame.time.Clock()

        self.f_title = font(24, True)
        self.f_h = font(17, True)
        self.f = font(16)
        self.f_small = font(14)
        self.f_tile = font(50, True)
        self.f_tile_small = font(20, True)
        self.f_tile_tiny = font(15, True)
        self.f_mono = mono(13)
        self.code_cache = {}          # (cỡ chữ, dòng code) -> surface đã tô màu cú pháp

        self.mode = "puzzle"          # "puzzle" | "vacuum"
        self.algo = "BFS"             # "BFS" | "DFS" | "UCS"
        self.puzzle_init = P.PUZZLE_INITIAL
        self.puzzle_goal = P.PUZZLE_GOAL
        self.vacuum_init = P.VACUUM_INITIAL
        self.belief_init = dict(BELIEF_DEFAULT)    # belief state ban đầu của BFS-SL / DFS-PO
        self.dls_limit = dict(DLS_DEFAULT_LIMIT)   # limit của DLS, riêng cho từng bài toán
        self.lbs_k = dict(LBS_DEFAULT_K)           # k của Local Beam Search, riêng cho từng bài toán

        self.map_vars = list(P.MAP_VARIABLES)      # thứ tự chọn biến khi tô màu bản đồ
        self.map_fixed = {}                        # vùng bị buộc tô 1 màu cho trước
        self.other_algo = {"map": "BT", "search": "BFS"}   # thuật toán chọn gần nhất mỗi nhóm

        self.result = None            
        self.history = {}             
        self.step = 0
        self.anim_t = 0.0
        self.playing = False
        self.speed_idx = 2
        self.list_scroll = 0
        self.follow = True
        self.view = "solution"        # "solution" | "trace"
        self.tstep = 0                # vị trí hiện tại trong trace

        self.searching = False
        self.search_start = 0
        self.cancel_flag = False
        self.search_thread = None
        self.pending = None
        self.message = ""

        self._build_buttons()

    def _build_buttons(self):
        x, w = 20, SIDEBAR_W - 40
        half = (w - 10) // 2
        third = (w - 12) // 3
        self.btn_puzzle = Button((x, 80, third, 36), "8-Puzzle", lambda: self.set_mode("puzzle"))
        self.btn_vacuum = Button((x + third + 6, 80, third, 36), "Vacuum", lambda: self.set_mode("vacuum"))
        self.btn_map = Button((x + 2 * (third + 6), 80, third, 36), "Tô màu", lambda: self.set_mode("map"))
        # 3 hàng nút thuật toán: BFS DFS UCS DLS IDS GBFS / A* RBFS HC SA LBS / AO BFS-SL DFS-PO
        self.algo_btns = {}
        for ri, row in enumerate(ALGO_ROWS):
            n = len(row)
            bw_r = (w - 6 * (n - 1)) // n
            for i, a in enumerate(row):
                bx = x + i * (bw_r + 6)
                bw_a = bw_r if i < n - 1 else x + w - bx
                self.algo_btns[a] = Button((bx, 146 + ri * 38, bw_a, 32), a,
                                           lambda a=a: self.set_algo(a), small=True)
        # Bài toán tô màu dùng 3 nút riêng, thay chỗ các nút trên
        for i, a in enumerate(CSP_ALGOS):
            self.algo_btns[a] = Button((x, 146 + i * 38, w, 32), FULL_NAME[a],
                                       lambda a=a: self.set_algo(a), small=True)
        # Chọn limit cho DLS / k cho Local Beam Search (chỉ hiện khi đang chọn 1 trong 2)
        dy = SIDEBAR_DY
        self.btn_lim_minus = Button((x + w - 104, 226 + dy, 32, 30), "-", lambda: self.change_limit(-1))
        self.btn_lim_plus = Button((x + w - 32, 226 + dy, 32, 30), "+", lambda: self.change_limit(1))
        self.btn_solve = Button((x, 266 + dy, w, 40), "Giải", self.solve, kind="primary")
        self.btn_shuffle = Button((x, 314 + dy, half, 32), "Xáo trộn", self.shuffle)
        self.btn_reset = Button((x + half + 10, 314 + dy, half, 32), "Mặc định", self.reset_initial)

        bw = (w - 4 * 6) // 5
        y = 380 + dy
        self.btn_first = Button((x, y, bw, 36), "|<", self.go_first)
        self.btn_prev = Button((x + (bw + 6), y, bw, 36), "<", self.go_prev)
        self.btn_play = Button((x + 2 * (bw + 6), y, bw, 36), "Chạy", self.toggle_play)
        self.btn_next = Button((x + 3 * (bw + 6), y, bw, 36), ">", self.go_next)
        self.btn_last = Button((x + 4 * (bw + 6), y, bw, 36), ">|", self.go_last)
        self.btn_slower = Button((x, y + 44, 40, 30), "-", lambda: self.change_speed(-1))
        self.btn_faster = Button((x + w - 40, y + 44, 40, 30), "+", lambda: self.change_speed(1))

        self.buttons = [self.btn_puzzle, self.btn_vacuum, self.btn_map, *self.algo_btns.values(),
                        self.btn_lim_minus, self.btn_lim_plus,
                        self.btn_solve, self.btn_shuffle, self.btn_reset,
                        self.btn_first, self.btn_prev, self.btn_play, self.btn_next,
                        self.btn_last, self.btn_slower, self.btn_faster]

        # Tab chuyển chế độ xem, nằm ở góc phải tiêu đề khung chính
        self.btn_tab_sol = Button((0, 0, 96, 30), "Lời giải", lambda: self.set_view("solution"))
        self.btn_tab_trace = Button((0, 0, 110, 30), "Trace code", lambda: self.set_view("trace"))
        self.tabs = [self.btn_tab_sol, self.btn_tab_trace]

    def _refresh_buttons(self):
        m = self.main_rect()
        self.btn_tab_trace.rect.topright = (m.right - 16, m.y + 16)
        self.btn_tab_sol.rect.topright = (self.btn_tab_trace.rect.x - 8, m.y + 16)
        tracing = self.in_trace()
        self.btn_tab_sol.active = not tracing
        self.btn_tab_trace.active = tracing
        for b in self.tabs:
            b.visible = self.result is not None and not self.searching
        self.btn_tab_trace.enabled = bool(self.result and self.result.get("trace"))

        self.btn_puzzle.active = self.mode == "puzzle"
        self.btn_vacuum.active = self.mode == "vacuum"
        self.btn_map.active = self.mode == "map"
        for a, b in self.algo_btns.items():
            b.active = self.algo == a
            b.visible = (a in CSP_ALGOS) == (self.mode == "map")
        if self.algo == "LBS":
            lim, lo, hi = self.lbs_k[self.mode], 1, LBS_MAX_K
        else:
            lim, lo, hi = self.dls_limit.get(self.mode, 0), 0, DLS_MAX_LIMIT
        self.btn_lim_minus.visible = self.btn_lim_plus.visible = self.algo in ("DLS", "LBS")
        self.btn_lim_minus.enabled = not self.searching and lim > lo
        self.btn_lim_plus.enabled = not self.searching and lim < hi
        self.btn_solve.label = "Hủy tìm kiếm" if self.searching else f"Giải bằng {FULL_NAME.get(self.algo, self.algo)}"
        self.btn_play.label = "Dừng" if self.playing else "Chạy"
        has = self.result is not None and not self.searching
        for b in (self.btn_first, self.btn_prev, self.btn_play, self.btn_next, self.btn_last):
            b.enabled = has
        for b in (self.btn_puzzle, self.btn_vacuum, self.btn_map, *self.algo_btns.values(),
                  self.btn_shuffle, self.btn_reset):
            b.enabled = not self.searching
        self.btn_puzzle.enabled = self.btn_puzzle.enabled and self.algo not in VACUUM_ONLY
        if self.algo == "BFS-SL":
            # Sensorless: belief ban đầu luôn là cả 8 trạng thái
            self.btn_shuffle.enabled = self.btn_reset.enabled = False
        self.btn_shuffle.label = {"puzzle": "Xáo trộn", "map": "Đảo thứ tự"}.get(self.mode, "Ngẫu nhiên")


    def set_mode(self, m):
        if m != self.mode:
            # Tô màu bản đồ chỉ dùng CSP_ALGOS, 2 bài toán kia chỉ dùng ALGOS
            if m == "map":
                self.other_algo["search"], self.algo = self.algo, self.other_algo["map"]
            elif self.mode == "map":
                self.other_algo["map"], self.algo = self.algo, self.other_algo["search"]
                if m == "puzzle" and self.algo in VACUUM_ONLY:
                    self.algo = "BFS"
            self.mode = m
            self.clear_result()

    def set_algo(self, a):
        if a != self.algo:
            self.algo = a
            if a in VACUUM_ONLY:
                self.mode = "vacuum"       # AND-OR / belief state chỉ minh họa trên Vacuum
            key = (self.mode, a)
            if key in self.history:
                self.load_result(self.history[key])
            else:
                self.clear_result(keep_history=True)

    def change_limit(self, d):
        if self.searching:
            return
        if self.algo == "LBS":
            old = self.lbs_k[self.mode]
            new = max(1, min(LBS_MAX_K, old + d))
            if new == old:
                return
            self.lbs_k[self.mode] = new
            self.history.pop((self.mode, "LBS"), None)
            self.clear_result(keep_history=True)
            return
        old = self.dls_limit[self.mode]
        new = max(0, min(DLS_MAX_LIMIT, old + d))
        if new == old:
            return
        self.dls_limit[self.mode] = new
        # Kết quả DLS cũ ứng với limit cũ -> bỏ đi
        self.history.pop((self.mode, "DLS"), None)
        if self.algo == "DLS":
            self.clear_result(keep_history=True)

    def clear_result(self, keep_history=False):
        self.result = None
        self.step = 0
        self.tstep = 0
        self.anim_t = 0
        self.playing = False
        self.list_scroll = 0
        self.message = ""
        if not keep_history:
            self.history = {}

    def initial_state(self):
        if self.algo in BELIEF:
            return self.belief_init[self.algo]
        return self.puzzle_init if self.mode == "puzzle" else self.vacuum_init

    def set_belief_init(self, b):
        """Đổi belief ban đầu: chỉ bỏ kết quả cũ của chính thuật toán này."""
        self.belief_init[self.algo] = frozenset(b)
        self.history.pop(("vacuum", self.algo), None)
        self.clear_result(keep_history=True)

    def shuffle(self):
        if self.mode == "map":
            random.shuffle(self.map_vars)
            self.clear_result()
            return
        if self.algo in BELIEF:
            k = random.randint(2, len(P.ALL_VACUUM_STATES) - 1)
            self.set_belief_init(random.sample(P.ALL_VACUUM_STATES, k))
            return
        if self.mode == "puzzle":
            s = self.puzzle_goal
            prev = None
            for _ in range(random.randint(8, 16)):
                acts = P.get_actions_8puzzle(s)
                nxt = [P.get_result_8puzzle(s, a) for a in acts]
                nxt = [n for n in nxt if n != prev] or nxt
                prev = s
                s = random.choice(nxt)
            self.puzzle_init = s
        else:
            self.vacuum_init = (random.choice("AB"), random.choice("CD"), random.choice("CD"))
        self.clear_result()

    def reset_initial(self):
        if self.mode == "map":
            self.map_vars, self.map_fixed = list(P.MAP_VARIABLES), {}
            self.clear_result()
            return
        if self.algo in BELIEF:
            self.set_belief_init(BELIEF_DEFAULT[self.algo])
            return
        if self.mode == "puzzle":
            self.puzzle_init = P.PUZZLE_INITIAL
        else:
            self.vacuum_init = P.VACUUM_INITIAL
        self.clear_result()

    def change_speed(self, d):
        self.speed_idx = max(0, min(len(SPEEDS) - 1, self.speed_idx + d))

    # ---- Xem lời giải / trace code: dùng chung các nút điều khiển ----
    def in_trace(self):
        return self.view == "trace" and bool(self.result and self.result.get("trace"))

    def set_view(self, v):
        if v != self.view:
            self.view = v
            self.playing, self.anim_t, self.follow = False, 0, True

    def _seq_len(self):
        if not self.result:
            return 1
        return len(self.result["trace"]) if self.in_trace() else len(self.result["path"])

    def _pos(self):
        return self.tstep if self.in_trace() else self.step

    def _set_pos(self, v):
        if self.in_trace():
            self.tstep = v
        else:
            self.step = v

    def toggle_play(self):
        if not self.result:
            return
        if self._pos() >= self._seq_len() - 1:
            self._set_pos(0)
            self.anim_t = 0
        self.playing = not self.playing
        self.follow = True

    def go_first(self):
        self._set_pos(0)
        self.anim_t, self.playing, self.follow = 0, False, True

    def go_last(self):
        if self.result:
            self._set_pos(self._seq_len() - 1)
            self.anim_t, self.playing, self.follow = 0, False, True

    def go_prev(self):
        self.playing, self.follow = False, True
        if self.anim_t > 0:
            self.anim_t = 0
        else:
            self._set_pos(max(0, self._pos() - 1))

    def go_next(self):
        if self.result:
            self.playing, self.follow = False, True
            self.anim_t = 0
            self._set_pos(min(self._seq_len() - 1, self._pos() + 1))


    def solve(self):
        if self.searching:
            self.cancel_flag = True
            return
        self.clear_result(keep_history=True)
        self.searching = True
        self.cancel_flag = False
        self.search_start = time.perf_counter()
        if self.mode == "map":
            self.search_thread = threading.Thread(target=self._worker_csp, daemon=True,
                                                  args=(self.algo, list(self.map_vars), self.map_domains()))
            self.search_thread.start()
            return
        goal = self.puzzle_goal if self.mode == "puzzle" else P.is_goal_vacuum
        args = (self.mode, self.algo, self.initial_state(), goal, self.dls_limit[self.mode],
                self.lbs_k[self.mode])
        self.search_thread = threading.Thread(target=self._worker, args=args, daemon=True)
        self.search_thread.start()

    def _worker(self, mode, algo, init, goal, limit, k):
        module = MODULES[algo]
        func = getattr(module, FUNC_NAME.get(algo, algo))
        if algo == "DLS":
            kwargs = {"limit": limit}
        elif algo == "LBS":
            kwargs = {"k": k}
        else:
            kwargs = {}
        expanded = [0]
        beam_limited = False

        if mode == "puzzle":
            base_actions, result_fn = P.get_actions_8puzzle, P.get_result_8puzzle
            cost_fn, h_fn = P.get_cost_8puzzle, P.h_8puzzle
            results_fn = P.get_results_8puzzle
        else:
            # IDS.ipynb dùng tập hành động riêng cho robot (Suck + đi sang phòng còn lại)
            base_actions = P.get_actions_vacuum_ids if algo == "IDS" else P.get_actions_vacuum
            result_fn = P.get_result_vacuum
            cost_fn, h_fn = P.get_cost_vacuum, P.h_vacuum
            results_fn = P.get_results_vacuum   # Suck không xác định, dùng cho AND-OR Search
            if algo in LOCAL:
                h_fn = P.h_vacuum_local      # heuristic riêng như hill-climbing.ipynb
        extra = {}
        if algo in USES_H:
            extra["heuristic"] = h_fn
        if algo in USES_COST:
            extra["action_cost"] = cost_fn

        def actions_fn(state):
            if self.cancel_flag:
                raise Cancelled()
            expanded[0] += 1
            if algo == "LBS" and expanded[0] > LBS_MAX_EXPAND:
                raise BeamLimit()
            return base_actions(state)

        if algo in BELIEF:
            # Tìm kiếm trên belief state: state = frozenset các trạng thái vật lý có thể
            base_actions, result_fn = P.get_actions_vacuum_belief, P.get_result_vacuum_belief
            goal = P.is_goal_vacuum_belief

        if algo == "AO":
            problem = and_or.Problem(
                initial_state=init,
                goal_condition=goal,
                actions=actions_fn,
                results=results_fn,
            )
        else:
            problem = module.Problem(
                initial_state=init,
                goal_condition=goal,
                actions=actions_fn,
                result=result_fn,
                **extra,
            )
        if algo == "SA":
            kwargs = {"schedule": simulated_annealing.schedule}
        seed = random.randrange(1 << 30)    # SA: chạy lại khi trace phải ra đúng đường đi cũ
        random.seed(seed)
        t0 = time.perf_counter()
        try:
            res = func(problem, **kwargs)
        except Cancelled:
            self.pending = {"cancelled": True}
            return
        except BeamLimit:
            res, beam_limited = local_beam.FAILURE, True
        elapsed = time.perf_counter() - t0
        if algo == "RBFS":
            res = res[0]                # RBFS trả về (lời giải hoặc FAILURE, f)

        if algo == "AO":
            # AND-OR-SEARCH trả về kế hoạch điều kiện ([] / [action, plan]) hoặc FAILURE (None)
            found, status = res is not None, None
        elif algo == "LBS":
            # LOCAL_BEAM_SEARCH trả về node đích hoặc FAILURE (None)
            found = res is not None
            status = None if found else "local"
        else:
            # DLS/IDS trả về dict khi tìm thấy, "cutoff"/"failure" khi không; các thuật toán khác trả về None
            found = isinstance(res, dict)
            status = None if found else (res if isinstance(res, str) else None)
            if algo in LOCAL:
                # Hill Climbing / SA luôn trả về trạng thái cuối, có thể chưa phải đích
                found = res["is_goal"]
                status = None if found else "local"
        if not found and algo not in RECURSIVE and algo not in LOCAL and algo != "AO":
            self.pending = {"mode": mode, "algo": algo, "found": False,
                            "expanded": expanded[0], "time": elapsed}
            return

        if algo == "AO":
            path, acts = (and_or_path(problem, res) if found else ([init], []))
        elif algo == "LBS":
            path, acts = (local_beam.solution(res) if found else ([init], []))
        elif found or algo in LOCAL:
            acts = []
            node = res["goal_node"]
            while node.parent is not None:
                acts.append(node.action)
                node = node.parent
            acts.reverse()
            path = res["path"]
        else:
            # DLS không tìm thấy: vẫn giữ trace để xem vì sao cutoff/failure
            acts, path = [], [init]
        costs = [cost_fn(path[i], a, path[i + 1]) for i, a in enumerate(acts)]
        hs = [0 if algo in BELIEF else h_fn(s) for s in path]

        # Chạy lại chính hàm tìm kiếm dưới sys.settrace để ghi lại từng dòng code
        # (chạy riêng, sau khi đã đo thời gian, nên không ảnh hưởng số liệu ở trên)
        trace_expanded = [0]

        def trace_actions(state):
            if self.cancel_flag:
                raise Cancelled()
            trace_expanded[0] += 1
            if algo == "LBS" and trace_expanded[0] > LBS_MAX_EXPAND:
                raise BeamLimit()
            return base_actions(state)

        if algo == "AO":
            trace_problem = and_or.Problem(initial_state=init, goal_condition=goal,
                                           actions=trace_actions, results=results_fn)
        else:
            trace_problem = module.Problem(initial_state=init, goal_condition=goal,
                                           actions=trace_actions, result=result_fn, **extra)
        traced = TRACED_FUNC.get(algo, func)
        random.seed(seed)
        try:
            events, truncated = tracer.run_traced(func, (trace_problem,), kwargs,
                                                  priority=PQ_KEY.get(algo, (None,))[0],
                                                  traced=traced,
                                                  stack=algo in RECURSIVE or algo in ("RBFS", "AO", *LOCAL))
        except Cancelled:
            self.pending = {"cancelled": True}
            return

        self.pending = {"mode": mode, "algo": algo, "found": found, "path": path,
                        "actions": acts, "costs": costs, "cost": sum(costs), "hs": hs,
                        "expanded": min(expanded[0], LBS_MAX_EXPAND) if beam_limited else expanded[0],
                        "time": elapsed,
                        "limit": limit if algo == "DLS" else None, "status": status,
                        "k": k if algo == "LBS" else None, "beam_limited": beam_limited,
                        "depth": len(path) - 1 if algo == "IDS" and found else None,
                        "trace": events, "trace_src": tracer.source_lines(traced),
                        "trace_truncated": truncated}

    def map_domains(self):
        return {X: [self.map_fixed[X]] if X in self.map_fixed else list(P.MAP_COLORS)
                for X in P.MAP_VARIABLES}

    def _worker_csp(self, algo, variables, domains):
        search = CSP_MODULES[algo].BACKTRACKING_SEARCH
        problem = csp.CSP(variables, domains, P.MAP_CONSTRAINTS)
        t0 = time.perf_counter()
        found = search(problem) != csp.FAILURE
        elapsed = time.perf_counter() - t0

        # path: (phép gán, miền, biến vừa xét) sau từng bước, lấy từ csp.steps
        actions = [action for action, _, _ in problem.steps]
        path = [({}, domains, None)]
        for action, assigned, doms in problem.steps:
            words = action.split()
            path.append((assigned, doms, words[-3] if words[-2] == "=" else None))
        n_assign = sum(action.split()[0] in variables for action in actions)
        n_undo = sum(action.startswith("Bỏ") for action in actions)

        groups = CSP_TRACED[algo]
        events, truncated = tracer.run_traced(
            search, (csp.CSP(variables, domains, P.MAP_CONSTRAINTS),), csp=True,
            traced=[f for group in groups for f in group])
        src = {f.__name__: tracer.source_lines(group) for group in groups for f in group}
        self.pending = {"mode": "map", "algo": algo, "found": found, "path": path,
                        "actions": actions, "assigns": n_assign, "undos": n_undo, "time": elapsed,
                        "trace": events, "trace_src": src, "trace_truncated": truncated}

    def _poll_search(self):
        if self.searching and self.pending is not None:
            r, self.pending = self.pending, None
            self.searching = False
            if r.get("cancelled"):
                self.message = "Đã hủy tìm kiếm."
                return
            self.history[(r["mode"], r["algo"])] = r
            if r["mode"] == self.mode and r["algo"] == self.algo:
                self.load_result(r)

    def load_result(self, r):
        self.clear_result(keep_history=True)
        if r["found"] or r.get("trace"):
            self.result = r          # DLS cutoff/failure vẫn có trace để xem
        if r["found"]:
            self.message = ""
        elif r.get("status") == "local":
            self.message = LOCAL_FAIL[r["algo"]]
        elif r.get("status") == dls.CUTOFF:
            self.message = f"Cutoff (limit = {r['limit']})"
        elif r.get("status") == dls.FAILURE:
            self.message = (f"Failure (limit = {r['limit']})" if r["algo"] == "DLS"
                            else "Failure: không có lời giải")
        else:
            self.message = "Không tìm thấy lời giải!"


    def puzzle_cell_at(self, pos):
        ox, oy, s, g = self.board_geom()
        for r in range(3):
            for c in range(3):
                if pygame.Rect(ox + c * (s + g), oy + r * (s + g), s, s).collidepoint(pos):
                    return r, c
        return None

    def handle_board_click(self, pos, button):
        if self.searching or self.in_trace():
            return
        if self.mode == "map":
            self.click_map(pos, button)
            return
        if self.algo in BELIEF:
            if self.result is not None or self.algo != "DFS-PO":
                return                      # Sensorless: belief ban đầu cố định = 8 trạng thái
            for state, rect in self.belief_card_rects():
                if rect.collidepoint(pos):
                    b = set(self.belief_init[self.algo])
                    b.symmetric_difference_update({state})
                    if b:                   # belief không được rỗng
                        self.set_belief_init(b)
                    return
            return
        if self.mode == "puzzle":
            cell = self.puzzle_cell_at(pos)
            if cell is None:
                return
            if self.result is not None:
                self.clear_result(keep_history=True)
                return
            r, c = cell
            br, bc = P.find_blank(self.puzzle_init)
            if abs(r - br) + abs(c - bc) != 1:
                return
            g = [list(row) for row in self.puzzle_init]
            g[br][bc], g[r][c] = g[r][c], 0
            self.puzzle_init = tuple(tuple(row) for row in g)
            self.clear_result()
        else:
            if self.result is not None:
                return
            rooms = self.room_rects()
            for i, rect in enumerate(rooms):
                if rect.collidepoint(pos):
                    pos_r, a, b = self.vacuum_init
                    name = "AB"[i]
                    if button == 3:
                        pos_r = name
                    else:
                        if name == "A":
                            a = "C" if a == "D" else "D"
                        else:
                            b = "C" if b == "D" else "D"
                    self.vacuum_init = (pos_r, a, b)
                    self.clear_result()
                    return

    def update(self, dt):
        self._poll_search()
        if self.playing and self.result:
            last = self._seq_len() - 1
            self.anim_t += dt * SPEEDS[self.speed_idx]
            while self.anim_t >= 1:
                self.anim_t -= 1
                self._set_pos(self._pos() + 1)
                if self._pos() >= last:
                    self._set_pos(last)
                    self.anim_t, self.playing = 0, False
                    break
        self._refresh_buttons()

    def list_w(self):
        if self.in_trace():
            return BELIEF_TRACE_LIST_W if self.result["algo"] in BELIEF else TRACE_LIST_W
        return LIST_W

    def main_rect(self):
        lw = self.list_w()
        return pygame.Rect(SIDEBAR_W + 20, 20, W - SIDEBAR_W - lw - 40, H - 40)

    def list_rect(self):
        lw = self.list_w()
        return pygame.Rect(W - lw, 20, lw - 20, H - 40)

    def board_geom(self):
        m = self.main_rect()
        size, gap = 112, 8
        total = 3 * size + 2 * gap
        ox = m.centerx - total // 2
        oy = m.y + 100
        return ox, oy, size, gap

    def goal_geom(self):
        m = self.main_rect()
        gs, gg = 44, 5
        return m.x + 36, m.y + 512, gs, gg

    def room_rects(self):
        m = self.main_rect()
        rw, rh = 250, 280
        ox = m.centerx - rw
        oy = m.y + 120
        return [pygame.Rect(ox, oy, rw, rh), pygame.Rect(ox + rw, oy, rw, rh)]

    def panel(self, rect):
        gfx.rect(self.screen, C.PANEL, rect, border_radius=12)
        gfx.rect(self.screen, C.BORDER, rect, 1, border_radius=12)

    def text(self, s, pos, f=None, color=None, center=False, right=False):
        f = f or self.f
        img = f.render(s, True, color or C.TEXT)
        r = img.get_rect()
        if center:
            r.center = pos
        elif right:
            r.topright = pos
        else:
            r.topleft = pos
        self.screen.blit(img, r)
        return r

    def draw_mini_grid(self, state, x, y, s, g, highlight=None, fnt=None):
        fnt = fnt or self.f_tile_small
        for r in range(3):
            for c in range(3):
                v = state[r][c]
                rect = pygame.Rect(x + c * (s + g), y + r * (s + g), s, s)
                gfx.rect(self.screen, C.TILE_OK if v else C.CELL, rect, border_radius=6)
                if v:
                    self.text(str(v), rect.center, fnt, C.TILE_TEXT, center=True)
                if highlight == (r, c):
                    gfx.rect(self.screen, C.ORANGE, rect.inflate(6, 6), 3, border_radius=8)

    def draw(self):
        self.screen.fill(C.BG)
        self.draw_sidebar()
        self.draw_main()
        self.draw_list()
        pygame.display.flip()

    # =========================== TÔ MÀU BẢN ĐỒ (CSP) ===========================
    def map_origin(self):
        m = self.main_rect()
        return m.centerx - MAP_SIZE[0] // 2, m.y + 90

    def click_map(self, pos, button):
        """Click trái: đổi màu bắt buộc của vùng (tự do -> R -> G -> B -> tự do). Click phải: bỏ."""
        ox, oy = self.map_origin()
        p = pos[0] - ox, pos[1] - oy
        X = next((X for X, poly in MAP_POLYGONS.items() if in_polygon(p, poly)), None)
        if X is None:
            return
        if self.result is not None:
            self.clear_result(keep_history=True)
            return
        order = [None, *P.MAP_COLORS, None]
        color = None if button == 3 else order[order.index(self.map_fixed.get(X)) + 1]
        self.map_fixed.pop(X, None)
        if color:
            self.map_fixed[X] = color
        self.clear_result()

    def draw_color_dots(self, colors, center, r, gap):
        """Miền giá trị = các chấm màu. Miền rỗng: chữ Ø."""
        if not colors:
            self.text("Ø", center, self.f_h, C.RED, center=True)
            return
        x = center[0] - (len(colors) - 1) * gap / 2
        for c in colors:
            gfx.circle(self.screen, C.MAP[c], (x, center[1]), r)
            gfx.circle(self.screen, C.TEXT, (x, center[1]), r, 1)
            x += gap

    def draw_map(self, ox, oy, k, assigned, domains, marks=()):
        """Bản đồ phóng k lần. Vùng đã gán được tô màu, vùng chưa gán hiện miền còn lại.
        marks: [(vùng, màu viền)]."""
        def pts(X):
            return [(ox + x * k, oy + y * k) for x, y in MAP_POLYGONS[X]]
        for X in MAP_POLYGONS:
            gfx.polygon(self.screen, C.MAP[assigned[X]] if X in assigned else C.BOARD, pts(X))
        for X in MAP_POLYGONS:
            gfx.polygon(self.screen, C.MAP_LINE, pts(X), 2)
        for X, col in marks:
            gfx.polygon(self.screen, col, pts(X), 4)
        big = k > 0.8
        for X, ((lx, ly), (dx, dy)) in MAP_LABELS.items():
            on_land = X != "T"
            self.text(X, (ox + lx * k, oy + ly * k), self.f_h if big else self.f_small,
                      C.TILE_TEXT if on_land else C.TEXT, center=True)
            if X not in assigned:
                self.draw_color_dots(domains[X], (ox + dx * k, oy + dy * k), 7 if big else 4, 20 if big else 11)

    def map_subtitle(self):
        """Dòng mô tả bước hiện tại và màu chữ."""
        r = self.result
        if r is None:
            return "Click vùng: buộc tô R / G / B  •  Click phải: bỏ", C.MUTED
        n = len(r["path"]) - 1
        name = FULL_NAME[r["algo"]]
        if self.step == 0:
            return f"{name}  •  Bước 0/{n}  •  Bắt đầu", C.ACCENT
        act = r["actions"][self.step - 1]
        sub, col = f"{name}  •  Bước {self.step}/{n}  •  {act}", C.ACCENT
        if act.startswith("Bỏ"):
            col = C.ORANGE
            # Vừa gán xong đã bỏ -> suy diễn làm rỗng miền của 1 vùng
            wiped = r["algo"] != "BT" and r["actions"][self.step - 2] == act[3:]
            sub += "  •  " + ("có miền rỗng" if wiped else "quay lui")
        if self.step == n:
            sub += "  •  " + ("HOÀN THÀNH" if r["found"] else "VÔ NGHIỆM")
            col = C.ACCENT if r["found"] else C.RED
        return sub, col

    def draw_map_main(self, m):
        sub, col = self.map_subtitle()
        self.text(sub, (m.x + 20, m.y + 54), self.f, col)
        if self.result:
            assigned, domains, var = self.result["path"][self.step]
        else:
            assigned, domains, var = {}, self.map_domains(), None
        ox, oy = self.map_origin()
        marks = [(var, C.ORANGE if col == C.ORANGE else C.TEXT)] if var else []
        self.draw_map(ox, oy, 1, assigned, domains, marks)

        x, y = m.x + 20, oy + MAP_SIZE[1] + 22
        for label, val in (("X =", "{" + ", ".join(self.map_vars) + "}"),
                           ("D =", "{" + ", ".join(P.MAP_COLORS) + "}"),
                           ("AS =", fmt_assignment(assigned))):
            self.text(label, (x, y), self.f_mono, C.MUTED)
            self.text(val, (x + 36, y), self.f_mono, C.ACCENT if label == "AS =" else C.TEXT)
            y += 22

        # 9 ràng buộc: xanh = cả 2 vùng đã gán và khác màu
        self.text("C =", (x, y + 4), self.f_mono, C.MUTED)
        for i, (a, b) in enumerate(P.MAP_CONSTRAINTS):
            chip = pygame.Rect(x + 36 + (i % 5) * 92, y + (i // 5) * 30, 86, 24)
            ok = a in assigned and b in assigned
            gfx.rect(self.screen, C.ACCENT_LIGHT if ok else C.BOX, chip, border_radius=6)
            gfx.rect(self.screen, C.ACCENT if ok else C.BORDER, chip, 1, border_radius=6)
            self.text(f"{a} ≠ {b}", chip.center, self.f_small, C.ACCENT if ok else C.MUTED, center=True)
        y += 70
        notes = {"BT": "Chỉ kiểm tra màu với các vùng kề đã gán, miền của các vùng không đổi",
                 "FC": "Gán xong 1 vùng: xóa màu đó khỏi miền của các vùng kề chưa gán",
                 "AC3": "AC-3 thu hẹp miền 1 lần trước khi gán, sau đó làm như Forward Checking"}
        self.text("Chấm màu trong vùng = miền giá trị còn lại  •  Biến được chọn theo thứ tự của X",
                  (x, y), self.f_small, C.MUTED)
        self.text(notes[self.algo], (x, y + 22), self.f_small, C.MUTED)

    def draw_map_trace(self, m):
        r = self.result
        ev = r["trace"][self.tstep]
        src = r["trace_src"][ev.fn]
        sub = f"Trace {FULL_NAME[r['algo']]}  •  {ev.fn}()  •  Dòng {ev.line}  •  {self.tstep + 1}/{len(r['trace'])}"
        self.text(sub, (m.x + 20, m.y + 54), self.f_small, C.ACCENT)
        box = self.draw_code_box(src, ev.line, m, 262)

        y0 = box.bottom + 14
        marks = [(ev.var, C.TEXT)] if ev.var else []
        if ev.arc:
            marks = [(ev.arc[1], C.TEXT), (ev.arc[0], C.ORANGE)]
        elif ev.near and ev.fn == "FORWARD_CHECKING":
            marks.append((ev.near, C.ORANGE))
        self.draw_map(m.x + 20, y0, 0.52, ev.assignment, ev.domains, marks)

        # Biến inferences / result còn giữ giá trị của vòng lặp trước -> chỉ hiện sau dòng gán
        def after(name):
            return ev.var in ev.assignment and any(
                ln is not None and ln < ev.line and t.strip().startswith(name + " =") for ln, t in src)
        in_ac3 = ev.fn in ("AC_3", "RM_INCONSISTENT_VALUES")     # chạy trước khi gán: chưa có var
        vals = [] if in_ac3 else [("var", ev.var), ("value", ev.value)]
        if ev.fn == "BACKTRACK":
            if r["algo"] != "BT":
                vals.append(("inferences", ev.inferences if after("inferences") else None))
            vals.append(("result", ev.result if after("result") else None))
        elif ev.fn == "FORWARD_CHECKING":
            vals.append(("X (vùng kề)", ev.near))
        elif ev.arc:
            vals.append(("cung (Xi, Xj)", f"({ev.arc[0]}, {ev.arc[1]})"))
            if ev.fn == "AC_3":
                vals.append(("Xk", ev.near))
            else:
                vals += [("x", ev.x), ("removed", ev.removed)]
        x = m.x + 300
        for i, (label, v) in enumerate(vals):
            xx, yy = x + (i % 2) * 116, y0 + (i // 2) * 46
            self.text(label, (xx, yy), self.f_mono, C.MUTED)
            self.text("—" if v is None else str(v), (xx, yy + 16), self.f_h,
                      C.RED if v == "FAILURE" else C.TEXT)
        y = y0 + 3 * 46 + 4
        if ev.ret:
            self.text(f"return {ev.rv}", (x, y), self.f_h,
                      {"FAILURE": C.RED, "False": C.TEXT}.get(ev.rv, C.GREEN))
        y += 26
        if ev.arc:
            self.text("Viền cam: Xi  •  viền trắng: Xj", (x, y), self.f_small, C.MUTED)
        elif ev.fn == "FORWARD_CHECKING":
            self.text("Viền trắng: var  •  viền cam: X", (x, y), self.f_small, C.MUTED)

    def draw_map_trace_panel(self):
        """Bảng miền giá trị của 7 vùng; bên dưới là hàng đợi cung (AC-3) hoặc call stack."""
        lr = self.list_rect()
        self.panel(lr)
        r = self.result
        ev = r["trace"][self.tstep]
        x, right, y = lr.x + 14, lr.right - 14, lr.y + 14
        self.text("assignment, domains", (x, y), self.f_h)
        y += 28
        for label, xx in (("vùng", x), ("miền", x + 62), ("gán", right)):
            self.text(label, (xx, y), self.f_small, C.MUTED, right=xx == right)
        y += 24
        for X in self.map_vars:
            if X == ev.var:
                gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 2, lr.w - 16, 24), border_radius=4)
            self.text(X, (x, y + 2), self.f_mono, C.ACCENT if X == ev.var else C.TEXT)
            colors = ev.domains[X]
            self.draw_color_dots(colors, (x + 70 + max(0, len(colors) - 1) * 9, y + 10), 6, 18)
            self.text(ev.assignment.get(X, "—"), (right, y + 2), self.f_mono, C.TEXT, right=True)
            y += 26

        y += 8
        gfx.line(self.screen, C.BORDER, (x, y), (right, y))
        y += 12
        if ev.fn in ("AC_3", "RM_INCONSISTENT_VALUES"):
            queue = ev.queue or ()
            title, hint, count = "queue", "↑ đầu hàng đợi (dequeue)", f"{len(queue)} cung"
            rows = [f"({a}, {b})" for a, b in queue]
        else:
            # Mỗi vùng đã gán ứng với 1 lời gọi BACKTRACK đang chờ
            rows = [f"{X} = {v}" for X, v in reversed(ev.assignment.items())]
            title, hint, count = "assignment (stack)", "↑ vùng vừa gán, quay lui sẽ bỏ trước", f"{len(rows)}/7 vùng"
        self.text(title, (x, y), self.f_h)
        self.text(count, (right, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text(hint, (x, y), self.f_small, C.MUTED)
        y += 24
        if not rows:
            self.text("(rỗng)", (x, y), self.f_mono, C.MUTED)
        fit = (lr.bottom - 54 - y) // 21
        for i, row in enumerate(rows[:fit]):
            self.text(row, (x, y), self.f_mono, C.ACCENT if i == 0 else C.TEXT)
            y += 21
        if len(rows) > fit:
            self.text(f"… {len(rows) - fit} cung nữa …", (x, y), self.f_small, C.MUTED)
        if r.get("trace_truncated"):
            self.text(f"Chỉ ghi lại {tracer.MAX_EVENTS} dòng đầu tiên.", (x, lr.bottom - 28), self.f_small,
                      C.ORANGE)

    def draw_sidebar(self):
        sb = pygame.Rect(0, 0, SIDEBAR_W, H)
        gfx.rect(self.screen, C.PANEL, sb)
        gfx.line(self.screen, C.BORDER, (SIDEBAR_W, 0), (SIDEBAR_W, H))
        self.text("Search Visualizer", (20, 20), self.f_title)
        self.text("Bài toán", (20, 58), self.f_small, C.MUTED)
        self.text("Thuật toán", (20, 124), self.f_small, C.MUTED)
        if self.algo in ("DLS", "LBS"):
            is_dls = self.algo == "DLS"
            label = "Limit (độ sâu tối đa)" if is_dls else "k (độ rộng beam)"
            val = self.dls_limit[self.mode] if is_dls else self.lbs_k[self.mode]
            self.text(label, (20, 231 + SIDEBAR_DY), self.f_small, C.MUTED)
            lim_box = pygame.Rect(SIDEBAR_W - 20 - 68, 226 + SIDEBAR_DY, 32, 30)
            self.text(str(val), lim_box.center, self.f_h, C.ACCENT, center=True)
        else:
            self.text(ALGO_HINT[self.algo], (20, 231 + SIDEBAR_DY), self.f_small, C.MUTED)
        self.text("Điều khiển lời giải", (20, 358 + SIDEBAR_DY), self.f_small, C.MUTED)

        sp = SPEEDS[self.speed_idx]
        unit = "dòng/giây" if self.in_trace() else "bước/giây"
        self.text(f"Tốc độ: {sp:g} {unit}", (SIDEBAR_W // 2, 439 + SIDEBAR_DY), self.f, center=True)

        mouse = gfx.mouse_pos()
        for b in self.buttons:
            b.draw(self.screen, self.f, mouse, self.f_small)

        # Thông tin kết quả: bảng gọn, mỗi thuật toán 1 dòng
        y = 468 + SIDEBAR_DY
        gfx.line(self.screen, C.BORDER, (20, y), (SIDEBAR_W - 20, y))
        y += 10
        self.text("Kết quả", (20, y), self.f_h)
        if self.searching:
            el = time.perf_counter() - self.search_start
            dots = "." * (int(el * 3) % 4)
            self.text(f"Đang tìm kiếm{dots} {el:.1f}s", (SIDEBAR_W - 20, y + 2), self.f_small,
                      C.ORANGE, right=True)
        elif self.message:
            col = C.ORANGE if self.message.startswith("Cutoff") or self.message in LOCAL_FAIL.values() else C.RED
            self.text(self.message, (SIDEBAR_W - 20, y + 2), self.f_small, col, right=True)
        y += 30

        x0, x1 = 20, SIDEBAR_W - 20
        if self.mode == "map":
            self.draw_map_results(x0, x1, y)
            return
        c_step, c_cost, c_exp = x0 + 114, x0 + 146, x0 + 212      # cạnh phải của từng cột
        self.text("Thuật toán", (x0 + 8, y), self.f_small, C.MUTED)
        self.text("Bước", (c_step, y), self.f_small, C.MUTED, right=True)
        self.text("g", (c_cost, y), self.f_small, C.MUTED, right=True)
        self.text("Mở rộng", (c_exp, y), self.f_small, C.MUTED, right=True)
        self.text("ms", (x1 - 8, y), self.f_small, C.MUTED, right=True)
        y += 22
        row_h = 19
        for algo in ALGOS:
            r = self.history.get((self.mode, algo))
            row = pygame.Rect(x0, y, x1 - x0, row_h - 2)
            sel = algo == self.algo
            gfx.rect(self.screen, C.ACCENT_LIGHT if sel else C.BOX, row, border_radius=6)
            if sel:
                gfx.rect(self.screen, C.ACCENT, row, 1, border_radius=6)
            name = algo
            if algo == "DLS":
                lim = r["limit"] if r is not None and r.get("limit") is not None else self.dls_limit[self.mode]
                name += f" ({lim})"
            elif algo == "LBS":
                kk = r["k"] if r is not None and r.get("k") is not None else self.lbs_k[self.mode]
                name += f" ({kk})"
            ty = y + 1
            self.text(name, (x0 + 8, ty), self.f_small, C.ACCENT if sel else C.TEXT)
            if r is None:
                self.text("Chưa chạy", (c_exp, ty), self.f_small, C.DISABLED_FG, right=True)
            else:
                self.text(f"{r['time'] * 1000:.1f}", (x1 - 8, ty), self.f_small, C.MUTED, right=True)
                self.text(str(r["expanded"]), (c_exp, ty), self.f_small, C.TEXT, right=True)
                if r["found"]:
                    self.text(str(len(r["actions"])), (c_step, ty), self.f_small, C.TEXT, right=True)
                    if algo in USES_COST:
                        self.text(str(r["cost"]), (c_cost, ty), self.f_small, C.TEXT, right=True)
                elif r.get("status") == "local":
                    self.text(str(len(r["actions"])), (c_step, ty), self.f_small, C.TEXT, right=True)
                    self.text("Kẹt", (c_cost, ty), self.f_small, C.ORANGE, right=True)
                elif r.get("status"):
                    self.text(r["status"].capitalize(), (c_cost, ty), self.f_small,
                              C.ORANGE if r["status"] == dls.CUTOFF else C.RED, right=True)
                else:
                    self.text("Không có", (c_cost, ty), self.f_small, C.RED, right=True)
            y += row_h


    def draw_map_results(self, x0, x1, y):
        c_assign, c_undo = x0 + 152, x0 + 212
        self.text("Thuật toán", (x0 + 8, y), self.f_small, C.MUTED)
        self.text("Gán", (c_assign, y), self.f_small, C.MUTED, right=True)
        self.text("Quay lui", (c_undo, y), self.f_small, C.MUTED, right=True)
        self.text("ms", (x1 - 8, y), self.f_small, C.MUTED, right=True)
        y += 24
        for algo in CSP_ALGOS:
            r = self.history.get(("map", algo))
            row = pygame.Rect(x0, y, x1 - x0, 26)
            sel = algo == self.algo
            gfx.rect(self.screen, C.ACCENT_LIGHT if sel else C.BOX, row, border_radius=6)
            if sel:
                gfx.rect(self.screen, C.ACCENT, row, 1, border_radius=6)
            self.text(FULL_NAME[algo], (x0 + 8, y + 4), self.f_small, C.ACCENT if sel else C.TEXT)
            if r is None:
                self.text("Chưa chạy", (x1 - 8, y + 4), self.f_small, C.DISABLED_FG, right=True)
            else:
                for val, xx in ((r["assigns"], c_assign), (r["undos"], c_undo), (f"{r['time'] * 1000:.2f}", x1 - 8)):
                    self.text(str(val), (xx, y + 4), self.f_small, C.TEXT, right=True)
            y += 30

    def current_states(self):
        if self.result:
            path = self.result["path"]
            s0 = path[self.step]
            if self.anim_t > 0 and self.step < len(path) - 1:
                t = self.anim_t if SPEEDS[self.speed_idx] <= 16 else 1.0
                return s0, path[self.step + 1], ease(min(1.0, t))
            return s0, None, 0
        return self.initial_state(), None, 0

    def draw_main(self):
        m = self.main_rect()
        self.panel(m)
        if self.algo in BELIEF:
            title = "Belief state"
        elif self.mode == "map":
            title = "Tô màu bản đồ Úc"
        else:
            title = "8-Puzzle (ma trận 3x3)" if self.mode == "puzzle" else "Vacuum Robot (1x2)"
        self.text(title, (m.x + 20, m.y + 16), self.f_title)

        mouse = gfx.mouse_pos()
        for b in self.tabs:
            b.draw(self.screen, self.f_small, mouse)

        if self.mode == "map":
            if self.in_trace():
                self.draw_map_trace(m)
            else:
                self.draw_map_main(m)
            return

        if self.in_trace():
            self.draw_trace_main(m)
            return

        if self.result and not self.result["found"] and self.algo not in LOCAL:
            st = self.result.get("status")
            lim = self.result.get("limit")
            if self.result["algo"] == "IDS":
                sub = "IDS  •  Failure: không có lời giải  •  xem Trace code"
            elif self.result["algo"] == "AO":
                sub = "AND-OR Search  •  FAILURE: không có kế hoạch điều kiện  •  xem Trace code"
            elif st == dls.CUTOFF:
                sub = f"DLS  •  Cutoff: chưa tìm thấy lời giải với limit = {lim}  •  xem Trace code"
            else:
                sub = f"DLS  •  Failure: không có lời giải với limit = {lim}  •  xem Trace code"
            self.text(sub, (m.x + 20, m.y + 54), self.f, C.ORANGE if st == dls.CUTOFF else C.RED)
        elif self.result:
            n = len(self.result["path"]) - 1
            act = self.result["actions"][self.step - 1] if self.step > 0 else "Bắt đầu"
            sub = f"{self.algo}  •  Bước {self.step}/{n}  •  Hành động: {act}"
            if self.algo in USES_COST:
                sub += f"  •  g = {sum(self.result['costs'][:self.step])}"
            if self.algo in USES_H:
                sub += f"  •  h = {self.result['hs'][self.step]}"
            if self.algo in LOCAL:
                sub += f"  •  VALUE = {-self.result['hs'][self.step]}"
            col = C.ACCENT
            if self.step == n:
                if self.result["found"]:
                    sub += "  •  ĐẠT ĐÍCH"
                else:
                    sub += "  •  " + LOCAL_FAIL[self.algo].upper()
                    col = C.ORANGE
            self.text(sub, (m.x + 20, m.y + 54), self.f, col)
        else:
            if self.algo == "BFS-SL":
                hint = "Sensorless: robot không biết mình ở trạng thái nào"
            elif self.algo == "DFS-PO":
                hint = "Click vào trạng thái để thêm/bớt khỏi belief ban đầu"
            else:
                hint = ("Trạng thái đầu  —  click ô kề ô trống để trượt" if self.mode == "puzzle"
                        else "Click trái: đổi Sạch/Bẩn  •  Click phải: đặt robot")
            self.text(hint, (m.x + 20, m.y + 54), self.f, C.MUTED)

        if self.algo in BELIEF:
            self.draw_belief()
        elif self.mode == "puzzle":
            self.draw_puzzle()
        else:
            self.draw_vacuum()

    def draw_puzzle(self):
        s0, s1, t = self.current_states()
        goal = self.puzzle_goal
        ox, oy, size, gap = self.board_geom()
        total = 3 * size + 2 * gap
        board = pygame.Rect(ox - 12, oy - 12, total + 24, total + 24)
        gfx.rect(self.screen, C.BOARD, board, border_radius=14)

        for r in range(3):
            for c in range(3):
                cell = pygame.Rect(ox + c * (size + gap), oy + r * (size + gap), size, size)
                gfx.rect(self.screen, C.CELL, cell, border_radius=10)

        moving_val, frm, to = None, None, None
        if s1 is not None:
            br0 = P.find_blank(s0)
            br1 = P.find_blank(s1)
            moving_val = s0[br1[0]][br1[1]]
            frm, to = br1, br0

        for r in range(3):
            for c in range(3):
                v = s0[r][c]
                x = ox + c * (size + gap)
                y = oy + r * (size + gap)
                if v != 0:
                    if v == moving_val:
                        x = lerp(ox + frm[1] * (size + gap), ox + to[1] * (size + gap), t)
                        y = lerp(oy + frm[0] * (size + gap), oy + to[0] * (size + gap), t)
                    ok = goal[r][c] == v and v != moving_val
                    rect = pygame.Rect(int(x), int(y), size, size)
                    gfx.rect(self.screen, C.TILE_SHADOW, rect.move(0, 4), border_radius=10)
                    gfx.rect(self.screen, C.TILE_OK if ok else C.TILE, rect, border_radius=10)
                    self.text(str(v), rect.center, self.f_tile, C.TILE_TEXT, center=True)

        gx, gy, gs, gg = self.goal_geom()
        self.text("Trạng thái đích", (gx, gy - 30), self.f_h)
        self.draw_mini_grid(goal, gx, gy, gs, gg)

        lx = gx + 3 * (gs + gg) + 34
        ly = gy - 28
        gfx.rect(self.screen, C.TILE_OK, (lx, ly + 2, 16, 16), border_radius=4)
        self.text("Ô đúng vị trí đích", (lx + 24, ly), self.f_small, C.MUTED)
        gfx.rect(self.screen, C.TILE, (lx, ly + 26, 16, 16), border_radius=4)
        self.text("Ô chưa đúng vị trí", (lx + 24, ly + 24), self.f_small, C.MUTED)
        self.text("Hành động = hướng di chuyển của ô trống", (lx, ly + 52), self.f_small, C.MUTED)
        hy = ly + 74
        if self.algo in USES_COST:
            self.text("Chi phí: Up/Down = 1, Left/Right = 2", (lx, hy), self.f_small, C.MUTED)
            hy += 22
        if self.algo in USES_H:
            self.text("h(n) = số ô sai vị trí (trừ ô trống)", (lx, hy), self.f_small, C.MUTED)
            hy += 22
        if self.algo in LOCAL:
            self.text("VALUE(n) = -h(n), càng lớn càng tốt", (lx, hy), self.f_small, C.MUTED)
    def draw_vacuum(self):
        s0, s1, t = self.current_states()
        rooms = self.room_rects()
        pos0, a0, b0 = s0
        dirt0 = {"A": a0, "B": b0}
        dirt1 = dirt0 if s1 is None else {"A": s1[1], "B": s1[2]}

        for i, rect in enumerate(rooms):
            name = "AB"[i]
            gfx.rect(self.screen, C.FLOOR, rect)
            for k in range(1, 7):
                yy = rect.y + 60 + k * 30
                if yy < rect.bottom:
                    gfx.line(self.screen, C.FLOOR_LINE, (rect.x, yy), (rect.right, yy))
            gfx.rect(self.screen, C.WALL, rect, 4)
            self.text(f"Phòng {name}", (rect.centerx, rect.y + 24), self.f_title, center=True)

            alpha = 1.0
            if dirt0[name] == "D" and dirt1[name] == "C":
                alpha = 1 - t
            elif dirt0[name] == "C":
                alpha = 0
            if alpha > 0:
                rnd = random.Random(i * 97 + 13)
                dust = pygame.Surface(rect.size, pygame.SRCALPHA)
                for _ in range(26):
                    dx = rnd.randint(25, rect.w - 25)
                    dy = rnd.randint(90, rect.h - 25)
                    rad = rnd.randint(4, 9)
                    gfx.circle(dust, (*C.DIRT, int(230 * alpha)), (dx, dy),
                                       int(rad * (0.4 + 0.6 * alpha)))
                self.screen.blit(dust, rect.topleft)

            st = dirt1[name] if t >= 1 else dirt0[name]
            label = "Bẩn (D)" if st == "D" else "Sạch (C)"
            col = C.DIRT if st == "D" else C.GREEN
            badge = pygame.Rect(0, 0, 110, 28)
            badge.center = (rect.centerx, rect.y + 58)
            gfx.rect(self.screen, C.BADGE, badge, border_radius=14)
            gfx.rect(self.screen, col, badge, 2, border_radius=14)
            self.text(label, badge.center, self.f, col, center=True)

        cx_a, cx_b = rooms[0].centerx, rooms[1].centerx
        x0 = cx_a if pos0 == "A" else cx_b
        x = x0
        sucking = False
        if s1 is not None:
            x1 = cx_a if s1[0] == "A" else cx_b
            x = lerp(x0, x1, t)
            sucking = s1[0] == pos0 and (s1[1] != a0 or s1[2] != b0)
        self.draw_robot(int(x), rooms[0].y + 200, sucking)

        m = self.main_rect()
        st = s1 if (s1 is not None and t >= 1) else s0
        ty = rooms[0].bottom + 40
        self.text(f"Trạng thái: {st}", (m.centerx, ty), self.f_h, center=True)
        self.text("Đích: ('A','C','C') hoặc ('B','C','C')", (m.centerx, ty + 30), self.f, C.MUTED, center=True)
        if self.algo == "IDS":
            acts_hint = "Hành động (IDS): ở A: Suck, Right  •  ở B: Suck, Left"
        else:
            acts_hint = "Mỗi lượt robot làm 1 trong 3 hành động: Left, Right, Suck"
        self.text(acts_hint, (m.centerx, ty + 56), self.f, C.MUTED, center=True)
        hy = ty + 82
        if self.algo in USES_COST:
            self.text("Chi phí: Suck = 1, Left/Right = 2", (m.centerx, hy), self.f, C.MUTED, center=True)
            hy += 26
        if self.algo in USES_H:
            if self.algo in LOCAL:
                self.text("h(n) = 2 × số phòng bẩn (+1 nếu robot đứng ở phòng sạch)  •  VALUE = -h(n)",
                          (m.centerx, hy), self.f, C.MUTED, center=True)
            else:
                self.text("h(n) = số phòng còn bẩn", (m.centerx, hy), self.f, C.MUTED, center=True)
        if self.algo == "AO":
            self.text("Suck không xác định: có thể dọn luôn phòng kia, hoặc làm bẩn phòng đang sạch",
                      (m.centerx, hy), self.f, C.MUTED, center=True)

    def belief_card_rects(self):
        """8 trạng thái vật lý của Vacuum xếp lưới 4x2: hàng trên robot ở A, hàng dưới ở B."""
        m = self.main_rect()
        cw, ch, gx, gy = 108, 70, 18, 26
        ox = m.centerx - (4 * cw + 3 * gx) // 2
        oy = m.y + 120
        return [(s, pygame.Rect(ox + (i % 4) * (cw + gx), oy + (i // 4) * (ch + gy), cw, ch))
                for i, s in enumerate(P.ALL_VACUUM_STATES)]

    def draw_vacuum_card(self, state, rect, on):
        """1 trạng thái vật lý: 2 phòng nhỏ + mã trạng thái. on=False: không thuộc belief (mờ)."""
        pos, a, b = state
        rw, rh = rect.w // 2, rect.h - 22
        goal = P.is_goal_vacuum(state)
        for i, (name, st) in enumerate((("A", a), ("B", b))):
            room = pygame.Rect(rect.x + i * rw, rect.y, rw, rh)
            gfx.rect(self.screen, C.FLOOR if on else C.CELL, room)
            gfx.rect(self.screen, C.WALL if on else C.BORDER, room, 2)
            self.text(name, (room.x + 5, room.y + 2), self.f_small, C.MUTED if on else C.DISABLED_FG)
            if st == "D":
                for dx, dy in ((12, 32), (24, 24), (36, 34), (44, 20)):
                    gfx.circle(self.screen, C.DIRT if on else C.BORDER, (room.x + dx, room.y + dy), 4)
            if pos == name:
                cx, cy = room.centerx + 8, room.centery + 4
                gfx.circle(self.screen, C.ROBOT_BODY if on else C.BORDER, (cx, cy), 11)
                gfx.circle(self.screen, C.ACCENT if on else C.DISABLED_FG, (cx, cy), 5)
        if on:
            gfx.rect(self.screen, C.GREEN if goal else C.ACCENT, rect.inflate(8, 8), 2, border_radius=6)
        code = "".join(state)
        col = (C.GREEN if goal else C.TEXT) if on else C.DISABLED_FG
        self.text(code, (rect.centerx, rect.bottom - 10), self.f_mono, col, center=True)

    def draw_belief(self):
        """Belief state = tập các trạng thái robot cho là có thể. Vẽ cả 8 trạng thái,
        trạng thái thuộc belief hiện tại được tô sáng."""
        s0, s1, t = self.current_states()
        belief = s1 if (s1 is not None and t >= 0.5) else s0
        rects = self.belief_card_rects()
        for state, rect in rects:
            self.draw_vacuum_card(state, rect, state in belief)

        m = self.main_rect()
        ty = rects[-1][1].bottom + 36
        n_goal = sum(P.is_goal_vacuum(st) for st in belief)
        self.text(f"Belief state: {len(belief)} trạng thái", (m.centerx, ty), self.f_h, C.ACCENT, center=True)
        self.text(compact_state(belief), (m.centerx, ty + 28), self.f_mono, C.TEXT, center=True)
        self.text(f"({n_goal}/{len(belief)} trạng thái đã là đích)", (m.centerx, ty + 50), self.f_small,
                  C.MUTED, center=True)
        notes = ["Mã trạng thái: vị trí robot + phòng A + phòng B (C = sạch, D = bẩn)",
                 "Đích: MỌI trạng thái trong belief đều là ACC hoặc BCC",
                 "Hành động (Left, Right, Suck) áp lên từng trạng thái trong belief"]
        if self.algo == "BFS-SL":
            notes.append("Sensorless: không có cảm biến -> belief ban đầu gồm cả 8 trạng thái")
        else:
            notes.append("Partially observable: belief ban đầu chỉ gồm một phần các trạng thái")
        y = ty + 84
        for ln in notes:
            self.text(ln, (m.centerx, y), self.f_small, C.MUTED, center=True)
            y += 22

    def draw_robot(self, x, y, sucking):
        tt = pygame.time.get_ticks() / 1000
        if sucking:
            for k in range(3):
                r = 40 + ((tt * 60 + k * 15) % 45)
                gfx.circle(self.screen, C.WAVE, (x, y + 10), int(r), 2)
        gfx.ellipse(self.screen, C.ROBOT_SHADOW, (x - 46, y + 34, 92, 16))
        gfx.circle(self.screen, C.ROBOT_RING, (x, y), 44)
        gfx.circle(self.screen, C.ROBOT_BODY, (x, y), 38)
        gfx.circle(self.screen, C.ACCENT, (x, y), 20)
        for ex in (x - 7, x + 7):
            gfx.circle(self.screen, (255, 255, 255), (ex, y - 4), 5)
            gfx.circle(self.screen, C.PUPIL, (ex, y - 4), 2)
        gfx.circle(self.screen, C.ORANGE if sucking else C.GREEN, (x, y - 30), 4)

    # =========================== TRACE CODE ===========================
    def code_line_surface(self, f, size, text):
        """Render 1 dòng code có tô màu cú pháp đơn giản (có cache)."""
        key = (size, text)
        surf = self.code_cache.get(key)
        if surf is None:
            # Render ở độ phân giải thật (f.raw) để chữ code không bị mờ
            raw = f.raw
            surf = pygame.Surface(raw.size(text or " "), pygame.SRCALPHA)
            x = 0
            for tok in re.findall(r"\w+|\s+|[^\w\s]", text):
                if keyword.iskeyword(tok):
                    col = C.GREEN
                elif tok.isdigit():
                    col = C.ORANGE
                elif tok in ("Node", "Queue", "Stack", "enqueue", "dequeue", "push", "pop",
                             "is_empty", "child_node", "solution", "set", "len",
                             "PriorityQueue", "find_in_frontier", "heapq", "heapify",
                             "Recursive_DLS", "CUTOFF", "FAILURE", "DLS", "IDS",
                             "itertools", "count", "heuristic", "RBFS", "RBFS_Recursive",
                             "expand", "INFINITY", "min", "max", "VALUE", "HILL_CLIMBING",
                             "SIMULATED_ANNEALING", "schedule", "random", "choice", "math", "exp",
                             "AND_OR_SEARCH", "OR_SEARCH", "AND_SEARCH",
                             "LOCAL_BEAM_SEARCH", "random_node", "sorted", "extend",
                             "BACKTRACKING_SEARCH", "BACKTRACK", "SELECT_UNASSIGNED_VARIABLE",
                             "ORDER_DOMAIN_VALUES", "is_complete", "is_consistent", "FORWARD_CHECKING",
                             "AC_3", "RM_INCONSISTENT_VALUES", "is_satisfied", "CSP"):
                    col = (125, 200, 255)
                else:
                    col = C.TEXT
                if not tok.isspace():
                    surf.blit(raw.render(tok, True, col), (x, 0))
                x += raw.size(tok)[0]
            surf = gfx.HiSurf(surf)
            self.code_cache[key] = surf
        return surf

    def draw_code_box(self, src, line, m, reserve=150):
        """Khung mã nguồn, tô sáng dòng sắp thực thi. Trả về khung để vẽ tiếp bên dưới."""
        box = pygame.Rect(m.x + 16, m.y + 84, m.w - 32, 0)
        gutter = 34
        widest = max((t for _, t in src), key=len)
        max_h = m.bottom - box.y - reserve          # chừa chỗ cho khung giá trị biến bên dưới
        size = 14
        while size > 9 and (mono(size).size(widest)[0] > box.w - gutter - 20
                            or len(src) * (mono(size).get_linesize() + 1) + 14 > max_h):
            size -= 1
        f = mono(size)
        lh = f.get_linesize() + 1
        box.h = len(src) * lh + 14
        gfx.rect(self.screen, C.CELL, box, border_radius=10)
        gfx.rect(self.screen, C.BORDER, box, 1, border_radius=10)
        for i, (ln, text) in enumerate(src):
            y = box.y + 7 + i * lh
            if ln is None:                      # dòng trống ngăn cách các hàm
                continue
            cur = ln == line
            if cur:
                row = pygame.Rect(box.x + 4, y - 1, box.w - 8, lh)
                gfx.rect(self.screen, C.ACCENT_LIGHT, row, border_radius=4)
                gfx.rect(self.screen, C.ACCENT, (row.x, row.y, 3, row.h))
            num = f.render(str(ln), True, C.ACCENT if cur else C.DISABLED_FG)
            self.screen.blit(num, num.get_rect(topright=(box.x + gutter, y)))
            self.screen.blit(self.code_line_surface(f, size, text), (box.x + gutter + 12, y))
        return box

    def draw_trace_main(self, m):
        r = self.result
        events, src = r["trace"], r["trace_src"]
        ev = events[self.tstep]

        is_dls = r["algo"] in RECURSIVE
        sub = f"Trace {r['algo']}  •  Dòng {ev.line}  •  {self.tstep + 1}/{len(events)}"
        if r["algo"] == "IDS" and ev.depth is not None:
            sub += f"  •  depth = {ev.depth}"
        if is_dls and ev.stack:
            sub += f"  •  Độ sâu {len(ev.stack) - 1}"
        if r["algo"] == "SA" and ev.it is not None:
            sub += f"  •  t = {ev.it}"
        if r["algo"] == "RBFS" and ev.stack:
            sub += f"  •  Độ sâu {len(ev.stack) - 1}"
        if r["algo"] == "LBS":
            sub += f"  •  k = {r['k']}"
        if r["algo"] == "AO":
            sub += f"  •  {ev.fn}()"
            if ev.stack:
                sub += f"  •  Độ sâu {len(ev.stack) - 1}"
        if ev.ret:
            sub += "  •  return " + (ev.rv if is_dls or r["algo"] in ("RBFS", *LOCAL)
                                     else ("lời giải" if ev.found else "None"))
        self.text(sub, (m.x + 20, m.y + 54), self.f, C.ACCENT)

        box = self.draw_code_box(src, ev.line, m)

        # --- Giá trị các biến tại thời điểm này ---
        # action/child chỉ có nghĩa bên trong vòng "for action in ...". Ngoài đó biến
        # vẫn giữ giá trị cũ của node trước -> ẩn đi để không bị hiểu nhầm
        # (vd: child cũ hiện ra lúc tìm thấy đích).
        loop_lines = trace_scopes(src)
        action = ev.action if ev.line in loop_lines else None
        child = ev.child if ev.line in loop_lines else None

        y0 = box.bottom + 14
        if r["algo"] == "RBFS":
            self.draw_rbfs_vars(ev, m, y0)
            return
        if r["algo"] == "LBS":
            self.draw_lbs_vars(ev, m, y0)
            return
        if r["algo"] in LOCAL:
            self.draw_local_vars(ev, m, y0)
            return
        if r["algo"] == "AO":
            self.draw_and_or_vars(ev, m, y0)
            return
        x = m.x + 20
        self.trace_state_cell("node.state", ev.node, x, y0)
        x += 150
        self.text("action", (x, y0), self.f_mono, C.MUTED)
        self.text(repr(action) if action is not None else "—", (x, y0 + 24), self.f_h)
        if is_dls:
            self.text("limit", (x, y0 + 56), self.f_mono, C.MUTED)
            self.text(str(ev.limit) if ev.limit is not None else "—", (x + 48, y0 + 52), self.f_h)
            self.text("cutoff_occurred", (x, y0 + 84), self.f_mono, C.MUTED)
            self.text(str(ev.cut) if ev.cut is not None else "—", (x, y0 + 102), self.f_h)
        elif r["algo"] == "UCS":
            self.text("node.g", (x, y0 + 56), self.f_mono, C.MUTED)
            self.text(str(ev.ng) if ev.node is not None else "—", (x + 56, y0 + 52), self.f_h)
            self.text("child.g", (x, y0 + 84), self.f_mono, C.MUTED)
            self.text(str(ev.cg) if child is not None else "—", (x + 64, y0 + 80), self.f_h)
        elif r["algo"] == "GBFS":
            self.text("node.h", (x, y0 + 56), self.f_mono, C.MUTED)
            self.text(str(ev.nh) if ev.node is not None else "—", (x + 56, y0 + 52), self.f_h)
            self.text("child.h", (x, y0 + 84), self.f_mono, C.MUTED)
            self.text(str(ev.ch) if child is not None else "—", (x + 64, y0 + 80), self.f_h)
        elif r["algo"] == "A*":
            # f = g + h, hiển thị dạng "f (g+h)"
            def fgh(g, h):
                return f"{g + h} ({g}+{h})"
            self.text("node.f (g+h)", (x, y0 + 52), self.f_mono, C.MUTED)
            self.text(fgh(ev.ng, ev.nh) if ev.node is not None else "—", (x, y0 + 68), self.f_h)
            self.text("child.f (g+h)", (x, y0 + 96), self.f_mono, C.MUTED)
            self.text(fgh(ev.cg, ev.ch) if child is not None else "—", (x, y0 + 112), self.f_h)
        x += 120
        self.trace_state_cell("child.state", child, x, y0)
        if is_dls:
            # result chỉ có nghĩa trong vòng for (giá trị trả về của lời gọi con)
            res = ev.res if (ev.line in loop_lines or ev.fn == "IDS") else None
            self.text("result", (m.right - 20, y0), self.f_mono, C.MUTED, right=True)
            self.text(res or "—", (m.right - 20, y0 + 24), self.f_h, self.ret_color(res), right=True)
            if ev.ret:
                if ev.fn == "IDS":
                    where = "người gọi"
                elif ev.fn == "DLS":
                    where = "IDS"
                else:
                    where = "DLS" if len(ev.stack) <= 1 else "lời gọi cha"
                self.text(f"return {ev.rv}", (m.right - 20, y0 + 64), self.f_h,
                          self.ret_color(ev.rv), right=True)
                self.text(f"→ trả về cho {where}", (m.right - 20, y0 + 90), self.f_small,
                          C.MUTED, right=True)
        elif ev.ret:
            msg, col = ("Tìm thấy đích!", C.GREEN) if ev.found else ("Không có lời giải", C.RED)
            my = y0 + (104 if r["algo"] in BELIEF else 30)     # belief: tránh đè lên ô child.state
            self.text(msg, (m.right - 20, my), self.f_h, col, right=True)

    def draw_rbfs_vars(self, ev, m, y0):
        """Biến của RBFS_Recursive: node, node.f, f_limit, alternative, best."""
        x = m.x + 20
        self.trace_state_cell("node.state", ev.node, x, y0)
        x += 150
        vals = (("node.f", tracer.fmt_f(ev.nf) if ev.node is not None else "—"),
                ("f_limit", tracer.fmt_f(ev.flim)),
                ("alternative", tracer.fmt_f(ev.alt)))
        for i, (label, val) in enumerate(vals):
            self.text(label, (x, y0 + i * 42), self.f_mono, C.MUTED)
            self.text(val, (x, y0 + i * 42 + 16), self.f_h)
        x += 120
        self.trace_state_cell("best.state", ev.best, x, y0)
        self.text("best.f", (x + 126, y0), self.f_mono, C.MUTED)
        self.text(tracer.fmt_f(ev.bf) if ev.best is not None else "—", (x + 126, y0 + 16), self.f_h)
        if ev.ret:
            found = ev.rv is not None and ev.rv.startswith("(lời giải")
            where = "người gọi" if ev.fn == "RBFS" else ("RBFS" if len(ev.stack) <= 1 else "lời gọi cha")
            self.text(f"return {ev.rv}", (m.right - 20, y0 + 30), self.f_h,
                      C.GREEN if found else C.RED, right=True)
            self.text(f"→ trả về cho {where}", (m.right - 20, y0 + 56), self.f_small, C.MUTED, right=True)

    def draw_local_vars(self, ev, m, y0):
        """Biến của Hill Climbing / Simulated Annealing: current, neighbor/next_node, T, delta_E."""
        is_sa = self.result["algo"] == "SA"
        nb_name = "next_node" if is_sa else "neighbor"
        x = m.x + 20
        self.trace_state_cell("current.state", ev.cur, x, y0)
        x += 150
        self.text("VALUE(current)", (x, y0), self.f_mono, C.MUTED)
        self.text(str(ev.cv) if ev.cur is not None else "—", (x, y0 + 16), self.f_h)
        self.text(f"VALUE({nb_name})", (x, y0 + 42), self.f_mono, C.MUTED)
        self.text(str(ev.nv) if ev.nb is not None else "—", (x, y0 + 58), self.f_h)
        if is_sa:
            self.text("delta_E", (x, y0 + 84), self.f_mono, C.MUTED)
            self.text(str(ev.de) if ev.de is not None else "—", (x, y0 + 100), self.f_h)
        x += 140
        self.trace_state_cell(f"{nb_name}.state", ev.nb, x, y0)
        if is_sa:
            x += 130
            temp = "—" if ev.temp is None else (f"{ev.temp:.4f}" if ev.temp else "0")
            self.text("T", (x, y0), self.f_mono, C.MUTED)
            self.text(temp, (x, y0 + 16), self.f_h)
            if ev.temp and ev.de is not None and ev.de <= 0:
                self.text("e^(ΔE/T)", (x, y0 + 42), self.f_mono, C.MUTED)
                self.text(f"{math.exp(ev.de / ev.temp):.4f}", (x, y0 + 58), self.f_h)
        if ev.ret:
            self.text(f"return {ev.rv}", (m.right - 20, y0 + 100), self.f_h,
                      C.GREEN if ev.found else C.ORANGE, right=True)

    def draw_and_or_vars(self, ev, m, y0):
        """Biến của OR_SEARCH / AND_SEARCH: state, path (độ sâu), action, states, conditional_plan."""
        x = m.x + 20
        self.trace_state_cell("state", ev.aost, x, y0)
        x += 150
        self.text("fn đang chạy", (x, y0), self.f_mono, C.MUTED)
        self.text(ev.fn or "—", (x, y0 + 16), self.f_h)
        self.text("độ sâu path", (x, y0 + 48), self.f_mono, C.MUTED)
        self.text(str(max(0, len(ev.stack) - 1)) if ev.stack else "0", (x, y0 + 64), self.f_h)
        if ev.fn == "OR_SEARCH":
            self.text("action", (x, y0 + 96), self.f_mono, C.MUTED)
            self.text(repr(ev.action) if ev.action is not None else "—", (x, y0 + 112), self.f_h)
        x += 180
        states = ev.aostates or ()
        self.text("states (AND_SEARCH)", (x, y0), self.f_mono, C.MUTED)
        self.text(", ".join(compact_state(s) for s in states) if states else "—",
                  (x, y0 + 16), self.f_small)
        self.text("conditional_plan", (x, y0 + 48), self.f_mono, C.MUTED)
        done = len(ev.aoplan) if ev.aoplan is not None else 0
        self.text(f"{done}/{len(states)} đã giải" if states else ("{}" if ev.aoplan is not None else "—"),
                  (x, y0 + 64), self.f_h)
        if ev.ret:
            msg, col = ("Tìm thấy kế hoạch!", C.GREEN) if ev.found else ("FAILURE", C.RED)
            self.text(f"return: {msg}", (m.right - 20, y0 + 30), self.f_h, col, right=True)

    def draw_lbs_vars(self, ev, m, y0):
        """Biến của LOCAL_BEAM_SEARCH: node đang xét, k, states (beam), successors."""
        beam = ev.beam or ()
        succ = ev.succ or ()
        x = m.x + 20
        self.trace_state_cell("node.state", ev.node, x, y0)
        x += 150
        val = next((v for s, v in beam + succ if s == ev.node), None) if ev.node is not None else None
        self.text("VALUE(node)", (x, y0), self.f_mono, C.MUTED)
        self.text(str(val) if val is not None else "—", (x, y0 + 16), self.f_h)
        self.text("k", (x, y0 + 42), self.f_mono, C.MUTED)
        self.text(str(self.result["k"]), (x, y0 + 58), self.f_h)
        self.text("độ sâu node", (x, y0 + 84), self.f_mono, C.MUTED)
        self.text(str(len(ev.stack) - 1) if ev.stack else "—", (x, y0 + 100), self.f_h)
        x += 150
        best = max((v for _, v in beam), default=None)
        vals = (("len(states)", str(len(beam)) if ev.beam is not None else "—"),
                ("len(successors)", str(len(succ)) if ev.succ is not None else "—"),
                ("VALUE tốt nhất", str(best) if best is not None else "—"))
        for i, (label, v) in enumerate(vals):
            self.text(label, (x, y0 + i * 42), self.f_mono, C.MUTED)
            self.text(v, (x, y0 + i * 42 + 16), self.f_h)
        if ev.ret:
            msg, col = ("Tìm thấy đích!", C.GREEN) if ev.found else ("FAILURE", C.RED)
            self.text(f"return: {msg}", (m.right - 20, y0 + 30), self.f_h, col, right=True)

    def draw_lbs_panel(self):
        """Local Beam Search giữ k trạng thái: hiển thị beam (states) và successors gom từ cả
        beam, đánh dấu k successor có VALUE lớn nhất sẽ thành beam mới."""
        lr = self.list_rect()
        self.panel(lr)
        r = self.result
        ev = r["trace"][self.tstep]
        x, y = lr.x + 14, lr.y + 14
        row_h = 21
        k = r["k"]
        beam = ev.beam or ()
        if r["mode"] == "puzzle":
            def goal_of(s):
                return s == self.puzzle_goal
        else:
            goal_of = P.is_goal_vacuum

        self.text("states (beam)", (x, y), self.f_h)
        self.text(f"k = {k}", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("↑ k trạng thái đang giữ", (x, y), self.f_small, C.MUTED)
        y += 22
        self.text("state", (x, y), self.f_small, C.MUTED)
        self.text("VALUE", (lr.right - 14, y), self.f_small, C.MUTED, right=True)
        y += 22

        split = lr.y + lr.h // 2
        if not beam:
            self.text("(chưa khởi tạo)", (x, y), self.f_mono, C.MUTED)
            y += row_h
        for s, v in beam:
            cur = ev.node is not None and s == ev.node
            if cur:
                gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
            col = C.GREEN if goal_of(s) else (C.ACCENT if cur else C.TEXT)
            self.text(compact_state(s), (x, y), self.f_mono, col)
            self.text(str(v), (lr.right - 14, y), self.f_mono, col, right=True)
            y += row_h

        y = max(y, split) + 10
        gfx.line(self.screen, C.BORDER, (x, y), (lr.right - 14, y))
        y += 12
        succ = ev.succ or ()
        self.text("successors", (x, y), self.f_h)
        self.text(f"{len(succ)} node", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text(f"↑ {k} node VALUE lớn nhất → beam mới", (x, y), self.f_small, C.MUTED)
        y += 24
        if not succ:
            self.text("(chưa expand)" if ev.succ is None else "(rỗng)", (x, y), self.f_mono, C.MUTED)
        ranked = sorted(succ, key=lambda t: t[1], reverse=True)
        max_rows = max(1, (lr.bottom - 44 - y) // row_h)
        for i, (s, v) in enumerate(ranked[:max_rows]):
            kept = i < k
            if kept:
                gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
            col = C.ACCENT if kept else C.TEXT
            self.text(compact_state(s), (x, y), self.f_mono, col)
            self.text(str(v), (lr.right - 14, y), self.f_mono, C.MUTED, right=True)
            y += row_h
        if len(ranked) > max_rows:
            self.text(f"… {len(ranked) - max_rows} node nữa …", (x, y), self.f_small, C.MUTED)

        if r.get("beam_limited"):
            self.text(f"Dừng sau {LBS_MAX_EXPAND} lần mở rộng: beam kẹt.", (x, lr.bottom - 28),
                      self.f_small, C.ORANGE)
        elif r.get("trace_truncated"):
            self.text(f"Chỉ ghi lại {tracer.MAX_EVENTS} dòng đầu tiên.", (x, lr.bottom - 28), self.f_small,
                      C.ORANGE)

    def draw_local_panel(self):
        """Tìm kiếm cục bộ chỉ giữ current: hiển thị đường đi tới current và các láng giềng."""
        lr = self.list_rect()
        self.panel(lr)
        r = self.result
        ev = r["trace"][self.tstep]
        is_sa = r["algo"] == "SA"
        x, y = lr.x + 14, lr.y + 14
        row_h = 21
        path = ev.stack or ()

        self.text("đường đi tới current", (x, y), self.f_h)
        self.text(f"{max(0, len(path) - 1)} bước", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("↑ current (chỉ lưu 1 trạng thái)", (x, y), self.f_small, C.MUTED)
        y += 24

        split = lr.y + lr.h // 2
        max_rows = max(2, (split - y) // row_h)
        rows = list(enumerate(path))[::-1]
        hidden = 0
        if len(rows) > max_rows:
            hidden = len(rows) - (max_rows - 1)
            rows = rows[:max_rows - 2] + [None] + rows[-1:]
        if not rows:
            self.text("(rỗng)", (x, y), self.f_mono, C.MUTED)
            y += row_h
        for item in rows:
            if item is None:
                self.text(f"… {hidden} trạng thái nữa …", (x + 26, y), self.f_small, C.MUTED)
            else:
                k, s = item
                cur = k == len(path) - 1
                if cur:
                    gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
                self.text(str(k), (x, y), self.f_mono, C.ACCENT if cur else C.DISABLED_FG)
                self.text(compact_state(s), (x + 26, y), self.f_mono, C.ACCENT if cur else C.TEXT)
            y += row_h

        y = max(y, split) + 10
        gfx.line(self.screen, C.BORDER, (x, y), (lr.right - 14, y))
        y += 12
        succ = ev.succ or ()
        self.text("successors", (x, y), self.f_h)
        self.text(f"{len(succ)} node", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("next_node = chọn ngẫu nhiên" if is_sa else "neighbor = VALUE lớn nhất",
                  (x, y), self.f_small, C.MUTED)
        y += 24
        if not succ:
            self.text("(chưa expand)" if ev.succ is None else "(rỗng)", (x, y), self.f_mono, C.MUTED)
        for s, v in succ:
            chosen = ev.nb is not None and s == ev.nb
            if chosen:
                gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
            self.text(compact_state(s), (x, y), self.f_mono, C.ACCENT if chosen else C.TEXT)
            self.text(f"VALUE={v}", (lr.right - 14, y), self.f_mono, C.MUTED, right=True)
            y += row_h

        if r.get("trace_truncated"):
            self.text(f"Chỉ ghi lại {tracer.MAX_EVENTS} dòng đầu tiên.", (x, lr.bottom - 28), self.f_small,
                      C.ORANGE)

    def draw_rbfs_panel(self):
        """RBFS không có frontier/explored: hiển thị call stack và các successor của node hiện tại."""
        lr = self.list_rect()
        self.panel(lr)
        r = self.result
        ev = r["trace"][self.tstep]
        x, y = lr.x + 14, lr.y + 14
        row_h = 21
        stack = ev.stack or ()

        self.text("call stack", (x, y), self.f_h)
        self.text(f"{len(stack)} lời gọi", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("↑ lời gọi RBFS_Recursive hiện tại", (x, y), self.f_small, C.MUTED)
        y += 22
        self.text("d", (x, y), self.f_small, C.MUTED)
        self.text("node.state", (x + 26, y), self.f_small, C.MUTED)
        y += 22

        split = lr.y + lr.h // 2
        max_rows = max(2, (split - y) // row_h)
        rows = list(enumerate(stack))[::-1]
        hidden = 0
        if len(rows) > max_rows:
            hidden = len(rows) - (max_rows - 1)
            rows = rows[:max_rows - 2] + [None] + rows[-1:]
        if not rows:
            self.text("(rỗng)", (x, y), self.f_mono, C.MUTED)
            y += row_h
        for item in rows:
            if item is None:
                self.text(f"… {hidden} lời gọi nữa …", (x + 26, y), self.f_small, C.MUTED)
            else:
                k, s = item
                cur = k == len(stack) - 1
                if cur:
                    gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
                self.text(str(k), (x, y), self.f_mono, C.ACCENT if cur else C.DISABLED_FG)
                self.text(compact_state(s), (x + 26, y), self.f_mono, C.ACCENT if cur else C.TEXT)
            y += row_h

        y = max(y, split) + 10
        gfx.line(self.screen, C.BORDER, (x, y), (lr.right - 14, y))
        y += 12
        succ = ev.succ or ()
        self.text("successors", (x, y), self.f_h)
        self.text(f"{len(succ)} node", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("best = successor có f nhỏ nhất", (x, y), self.f_small, C.MUTED)
        y += 24
        if not succ:
            self.text("(chưa expand)" if ev.succ is None else "(rỗng)", (x, y), self.f_mono, C.MUTED)
        for s, fv in succ:
            is_best = ev.best is not None and s == ev.best
            if is_best:
                gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
            col = C.ACCENT if is_best else C.TEXT
            self.text(compact_state(s), (x, y), self.f_mono, col)
            self.text(f"f={tracer.fmt_f(fv)}", (lr.right - 14, y), self.f_mono, C.MUTED, right=True)
            y += row_h

        if r.get("trace_truncated"):
            self.text(f"Chỉ ghi lại {tracer.MAX_EVENTS} dòng đầu tiên.", (x, lr.bottom - 28), self.f_small,
                      C.ORANGE)

    def draw_and_or_panel(self):
        """AND-OR Search không có frontier/explored: hiển thị call stack OR-SEARCH/AND-SEARCH
        (path + state hiện tại) và các states mà AND-SEARCH đang cần giải."""
        lr = self.list_rect()
        self.panel(lr)
        r = self.result
        ev = r["trace"][self.tstep]
        x, y = lr.x + 14, lr.y + 14
        row_h = 21
        stack = ev.stack or ()

        self.text("call stack", (x, y), self.f_h)
        self.text(f"{len(stack)} lời gọi", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text(f"↑ lời gọi {ev.fn}() hiện tại", (x, y), self.f_small, C.MUTED)
        y += 22
        self.text("d", (x, y), self.f_small, C.MUTED)
        self.text("state", (x + 26, y), self.f_small, C.MUTED)
        y += 22

        split = lr.y + lr.h // 2
        max_rows = max(2, (split - y) // row_h)
        rows = list(enumerate(stack))[::-1]
        hidden = 0
        if len(rows) > max_rows:
            hidden = len(rows) - (max_rows - 1)
            rows = rows[:max_rows - 2] + [None] + rows[-1:]
        if not rows:
            self.text("(rỗng)", (x, y), self.f_mono, C.MUTED)
            y += row_h
        for item in rows:
            if item is None:
                self.text(f"… {hidden} lời gọi nữa …", (x + 26, y), self.f_small, C.MUTED)
            else:
                k, s = item
                cur = k == len(stack) - 1
                if cur:
                    gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
                self.text(str(k), (x, y), self.f_mono, C.ACCENT if cur else C.DISABLED_FG)
                self.text(compact_state(s), (x + 26, y), self.f_mono, C.ACCENT if cur else C.TEXT)
            y += row_h

        y = max(y, split) + 10
        gfx.line(self.screen, C.BORDER, (x, y), (lr.right - 14, y))
        y += 12
        states = ev.aostates or ()
        self.text("states", (x, y), self.f_h)
        self.text(f"{len(states)} trạng thái", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("↑ mỗi trạng thái cần 1 lời giải con", (x, y), self.f_small, C.MUTED)
        y += 24
        if not states:
            self.text("(không ở trong AND_SEARCH)", (x, y), self.f_mono, C.MUTED)
        for s in states:
            done = ev.aoplan is not None and s in ev.aoplan
            col = C.ACCENT if done else C.TEXT
            self.text(compact_state(s), (x, y), self.f_mono, col)
            self.text("đã giải" if done else "chưa giải", (lr.right - 14, y), self.f_mono, C.MUTED, right=True)
            y += row_h

        if r.get("trace_truncated"):
            self.text(f"Chỉ ghi lại {tracer.MAX_EVENTS} dòng đầu tiên.", (x, lr.bottom - 28), self.f_small,
                      C.ORANGE)

    @staticmethod
    def ret_color(v):
        if v == dls.CUTOFF:
            return C.ORANGE
        if v == dls.FAILURE:
            return C.RED
        if v is None:
            return C.TEXT
        return C.GREEN

    def trace_state_cell(self, label, state, x, y):
        self.text(label, (x, y), self.f_mono, C.MUTED)
        if state is None:
            self.text("—", (x, y + 24), self.f_h)
        elif isinstance(state, frozenset):
            # belief state: số trạng thái + mã từng trạng thái, 4 mã / dòng
            self.text(f"{len(state)} trạng thái", (x, y + 20), self.f_small, C.ACCENT)
            codes = belief_codes(state)
            for i in range(0, len(codes), 4):
                yy = y + 42 + (i // 4) * 18
                xx = x
                for c in codes[i:i + 4]:
                    col = C.GREEN if c in ("ACC", "BCC") else C.TEXT
                    xx = self.text(c, (xx, yy), self.f_mono, col).right + 6
        elif self.mode == "puzzle":
            self.draw_state_grid(state, x, y + 22, 26, 3)
        else:
            self.draw_mini_vacuum(state, x, y + 24)

    def draw_state_grid(self, state, x, y, s, g):
        goal = self.puzzle_goal
        for r in range(3):
            for c in range(3):
                v = state[r][c]
                rect = pygame.Rect(x + c * (s + g), y + r * (s + g), s, s)
                if v:
                    col = C.TILE_OK if goal[r][c] == v else C.TILE
                    gfx.rect(self.screen, col, rect, border_radius=5)
                    self.text(str(v), rect.center, self.f_tile_tiny, C.TILE_TEXT, center=True)
                else:
                    gfx.rect(self.screen, C.CELL, rect, border_radius=5)
                    gfx.rect(self.screen, C.BORDER, rect, 1, border_radius=5)

    def draw_mini_vacuum(self, state, x, y):
        pos, a, b = state
        for i, (name, st) in enumerate((("A", a), ("B", b))):
            rect = pygame.Rect(x + i * 56, y, 56, 44)
            gfx.rect(self.screen, C.FLOOR, rect)
            gfx.rect(self.screen, C.WALL, rect, 2)
            self.text(name, (rect.x + 6, rect.y + 3), self.f_small, C.MUTED)
            if st == "D":
                for dx, dy in ((14, 30), (26, 22), (38, 32), (44, 18)):
                    gfx.circle(self.screen, C.DIRT, (rect.x + dx, rect.y + dy), 4)
            if pos == name:
                gfx.circle(self.screen, C.ROBOT_BODY, (rect.centerx + 8, rect.centery + 4), 11)
                gfx.circle(self.screen, C.ACCENT, (rect.centerx + 8, rect.centery + 4), 5)
        self.text(str(state), (x, y + 50), self.f_small, C.MUTED)

    def draw_dls_stack(self):
        """DLS không có frontier/explored: hiển thị call stack của Recursive_DLS."""
        lr = self.list_rect()
        self.panel(lr)
        r = self.result
        ev = r["trace"][self.tstep]
        x, y = lr.x + 14, lr.y + 14
        row_h = 21
        stack = ev.stack or ()

        self.text("call stack", (x, y), self.f_h)
        self.text(f"{len(stack)} lời gọi", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("↑ lời gọi Recursive_DLS hiện tại", (x, y), self.f_small, C.MUTED)
        y += 22
        is_ids = r["algo"] == "IDS"
        root_limit = ev.depth if is_ids else r["limit"]
        if is_ids:
            self.text(f"IDS: depth = {ev.depth if ev.depth is not None else '—'}", (x, y), self.f_small,
                      C.ACCENT)
            y += 20
            self.text(f"đang chạy: {ev.fn}()", (x, y), self.f_small, C.MUTED)
            y += 22
        self.text("d", (x, y), self.f_small, C.MUTED)
        self.text("node.state", (x + 26, y), self.f_small, C.MUTED)
        self.text("limit", (lr.right - 14, y), self.f_small, C.MUTED, right=True)
        y += 22

        max_rows = (lr.bottom - 130 - y) // row_h
        rows = list(enumerate(stack))[::-1]           # đỉnh stack (sâu nhất) ở trên
        hidden = 0
        if len(rows) > max_rows:
            hidden = len(rows) - (max_rows - 1)
            rows = rows[:max_rows - 2] + [None] + rows[-1:]
        if not rows:
            self.text("(rỗng)", (x, y), self.f_mono, C.MUTED)
            y += row_h
        for item in rows:
            if item is None:
                self.text(f"… {hidden} lời gọi nữa …", (x + 26, y), self.f_small, C.MUTED)
            else:
                k, s = item
                cur = k == len(stack) - 1
                if cur:
                    gfx.rect(self.screen, C.ACCENT_LIGHT, (x - 6, y - 1, lr.w - 16, row_h), border_radius=4)
                col = C.ACCENT if cur else C.TEXT
                self.text(str(k), (x, y), self.f_mono, C.ACCENT if cur else C.DISABLED_FG)
                self.text(compact_state(s), (x + 26, y), self.f_mono, col)
                if root_limit is not None:
                    self.text(str(root_limit - k), (lr.right - 14, y), self.f_mono, C.MUTED, right=True)
            y += row_h

        y = lr.bottom - 120
        gfx.line(self.screen, C.BORDER, (x, y), (lr.right - 14, y))
        y += 10
        if is_ids:
            notes = ("IDS gọi DLS với depth = 0, 1, 2, ...",
                     "mỗi vòng duyệt lại từ gốc, dừng khi",
                     "DLS trả về khác cutoff (lời giải",
                     "hoặc failure).")
        else:
            notes = ("DLS không dùng frontier/explored:",
                     "mỗi lời gọi đệ quy là một node,",
                     "limit giảm 1 khi xuống 1 tầng.",
                     "Có thể sinh lại trạng thái đã gặp.")
        for ln in notes:
            self.text(ln, (x, y), self.f_small, C.MUTED)
            y += 20
        if r.get("trace_truncated"):
            self.text(f"Chỉ ghi lại {tracer.MAX_EVENTS} dòng đầu tiên.", (x, y), self.f_small, C.ORANGE)

    def draw_trace_list(self):
        if self.mode == "map":
            self.draw_map_trace_panel()
            return
        if self.result["algo"] in RECURSIVE:
            self.draw_dls_stack()
            return
        if self.result["algo"] == "RBFS":
            self.draw_rbfs_panel()
            return
        if self.result["algo"] == "AO":
            self.draw_and_or_panel()
            return
        if self.result["algo"] == "LBS":
            self.draw_lbs_panel()
            return
        if self.result["algo"] in LOCAL:
            self.draw_local_panel()
            return
        lr = self.list_rect()
        self.panel(lr)
        r = self.result
        ev = r["trace"][self.tstep]
        is_queue = r["algo"] not in STACK_ALGOS
        is_pq = r["algo"] in PQ_KEY
        pq_name = PQ_KEY[r["algo"]][1] if is_pq else None
        x, y = lr.x + 14, lr.y + 14
        row_h = 21

        # --- frontier ---
        self.text("frontier", (x, y), self.f_h)
        self.text(FRONTIER_KIND[r["algo"]], (x + 76, y + 2), self.f_small, C.MUTED)
        self.text(f"{ev.flen} phần tử", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        if is_pq:
            hint = f"↑ {pq_name} nhỏ nhất (dequeue), xếp theo {pq_name}"
        elif is_queue:
            hint = "↑ đầu hàng đợi (dequeue)"
        else:
            hint = "↑ đỉnh stack (pop)"
        self.text(hint, (x, y), self.f_small, C.MUTED)
        y += 24

        n = ev.flen
        if ev.ftail:
            head = list(enumerate(ev.fhead))
            tail = [(n - len(ev.ftail) + i, s) for i, s in enumerate(ev.ftail)]
            hidden = n - len(head) - len(tail)
            rows = head + [None] + tail if is_queue else tail[::-1] + [None] + head[::-1]
        else:
            hidden = 0
            rows = list(enumerate(ev.fhead))
            if not is_queue:
                rows.reverse()
        if not rows:
            self.text("(rỗng)", (x, y), self.f_mono, C.MUTED)
            y += row_h
        for item in rows:
            if item is None:
                self.text(f"… {hidden} phần tử nữa …", (x + 34, y), self.f_small, C.MUTED)
            else:
                i, (s, g) = item
                self.text(f"[{i}]", (x, y), self.f_mono, C.DISABLED_FG)
                self.text(compact_state(s), (x + (34 if is_pq else 48), y), self.f_mono, C.TEXT)
                if is_pq:
                    self.text(f"{pq_name}={g}", (lr.right - 14, y), self.f_mono, C.MUTED, right=True)
            y += row_h

        # --- explored ---
        y += 14
        gfx.line(self.screen, C.BORDER, (x, y), (lr.right - 14, y))
        y += 12
        self.text("explored", (x, y), self.f_h)
        self.text("(set)", (x + 82, y + 2), self.f_small, C.MUTED)
        self.text(f"{ev.elen} trạng thái", (lr.right - 14, y + 2), self.f_small, C.ACCENT, right=True)
        y += 24
        self.text("mới thêm gần nhất ở trên", (x, y), self.f_small, C.MUTED)
        y += 24
        if not ev.erecent:
            self.text("(rỗng)", (x, y), self.f_mono, C.MUTED)
        for s, d in reversed(ev.erecent):
            self.text(compact_state(s), (x, y), self.f_mono, C.TEXT)
            if d is not None:
                self.text(f"d={d}", (lr.right - 14, y), self.f_mono, C.MUTED, right=True)
            y += row_h

        if r.get("trace_truncated"):
            self.text(f"Chỉ ghi lại {tracer.MAX_EVENTS} dòng", (x, lr.bottom - 48), self.f_small, C.ORANGE)
            self.text("thực thi đầu tiên.", (x, lr.bottom - 28), self.f_small, C.ORANGE)

    def draw_list(self):
        if self.in_trace():
            self.draw_trace_list()
            return
        lr = self.list_rect()
        self.panel(lr)
        self.text("Các bước gán" if self.mode == "map" else "Chuỗi hành động", (lr.x + 16, lr.y + 14), self.f_h)
        inner = pygame.Rect(lr.x + 8, lr.y + 48, lr.w - 16, lr.h - 56)
        if not self.result:
            self.text("Bấm \"Giải\" để chạy thuật toán", (lr.centerx, lr.centery), self.f_small, C.MUTED,
                      center=True)
            return
        path, acts = self.result["path"], self.result["actions"]
        self.text(f"{len(acts)} bước", (lr.right - 16, lr.y + 16), self.f_small, C.MUTED, right=True)
        row_h = 26
        visible = inner.h // row_h
        n = len(path)
        if self.follow:
            if self.step < self.list_scroll:
                self.list_scroll = self.step
            elif self.step >= self.list_scroll + visible:
                self.list_scroll = self.step - visible + 1
        self.list_scroll = max(0, min(self.list_scroll, max(0, n - visible)))

        self.screen.set_clip(inner)
        for i in range(self.list_scroll, min(n, self.list_scroll + visible + 1)):
            ry = inner.y + (i - self.list_scroll) * row_h
            row = pygame.Rect(inner.x, ry, inner.w, row_h - 2)
            if i == self.step:
                gfx.rect(self.screen, C.ACCENT_LIGHT, row, border_radius=6)
            label = "Bắt đầu" if i == 0 else acts[i - 1]
            col = C.ACCENT if i == self.step else (C.MUTED if i < self.step else C.TEXT)
            self.text(f"{i:>4}", (row.x + 8, row.y + 3), self.f_small, C.MUTED)
            self.text(label, (row.x + 56, row.y + 3), self.f_small, col)
            if isinstance(path[i], frozenset):
                self.text(f"belief: {len(path[i])} trạng thái", (row.right - 8, row.y + 3), self.f_small,
                          C.MUTED, right=True)
            elif self.mode == "vacuum":
                self.text(str(path[i]), (row.right - 8, row.y + 3), self.f_small, C.MUTED, right=True)
            if i == n - 1 and self.result["found"]:
                self.text("ĐÍCH", (row.x + 120 if self.mode == "vacuum" else row.right - 8, row.y + 3),
                          self.f_small, C.GREEN, right=self.mode != "vacuum")
        self.screen.set_clip(None)

        if n > visible:
            bar_h = max(30, inner.h * visible // n)
            bar_y = inner.y + (inner.h - bar_h) * self.list_scroll // max(1, n - visible)
            gfx.rect(self.screen, C.SCROLL, (lr.right - 6, bar_y, 3, bar_h), border_radius=2)

    def list_click(self, pos):
        if not self.result or self.in_trace():
            return
        lr = self.list_rect()
        inner = pygame.Rect(lr.x + 8, lr.y + 48, lr.w - 16, lr.h - 56)
        if inner.collidepoint(pos):
            i = self.list_scroll + (pos[1] - inner.y) // 26
            if 0 <= i < len(self.result["path"]):
                self.step, self.anim_t, self.playing = i, 0, False

    def handle_event(self, e):
        if e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
            pos = gfx.unscale_pos(e.pos)
            if e.button == 1 and any(b.handle(pos) for b in self.buttons + self.tabs):
                return
            if self.list_rect().collidepoint(pos):
                if e.button == 1:
                    self.list_click(pos)
            elif self.main_rect().collidepoint(pos):
                self.handle_board_click(pos, e.button)
        elif e.type == pygame.MOUSEWHEEL:
            if self.list_rect().collidepoint(gfx.mouse_pos()):
                self.follow = False
                self.list_scroll -= e.y * 3
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_SPACE:
                self.toggle_play()
            elif e.key == pygame.K_RIGHT:
                self.go_next()
            elif e.key == pygame.K_LEFT:
                self.go_prev()
            elif e.key == pygame.K_HOME:
                self.go_first()
            elif e.key == pygame.K_END:
                self.go_last()
            elif e.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                self.solve()
            elif e.key == pygame.K_t and self.result:
                self.set_view("solution" if self.in_trace() else "trace")
            elif e.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS):
                self.change_speed(1)
            elif e.key in (pygame.K_MINUS, pygame.K_KP_MINUS):
                self.change_speed(-1)
            elif e.key == pygame.K_LEFTBRACKET and self.algo in ("DLS", "LBS"):
                self.change_limit(-1)
            elif e.key == pygame.K_RIGHTBRACKET and self.algo in ("DLS", "LBS"):
                self.change_limit(1)

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                else:
                    self.handle_event(e)
            self.update(dt)
            self.draw()
        self.cancel_flag = True
        pygame.quit()


if __name__ == "__main__":
    App().run()

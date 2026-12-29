PUZZLE_INITIAL = (
    (1, 2, 3),
    (4, 0, 6),
    (7, 5, 8)
)

PUZZLE_GOAL = (
    (1, 2, 3),
    (4, 5, 6),
    (7, 8, 0)
)


def find_blank(state):
    for r in range(3):
        for c in range(3):
            if state[r][c] == 0:
                return r, c


def get_actions_8puzzle(state):
    r, c = find_blank(state)
    actions = []
    if r > 0:
        actions.append('Up')
    if r < 2:
        actions.append('Down')
    if c > 0:
        actions.append('Left')
    if c < 2:
        actions.append('Right')

    return actions


def get_result_8puzzle(state, action):
    r, c = find_blank(state)
    grid = [list(row) for row in state]
    if action == 'Up':
        grid[r][c], grid[r - 1][c] = grid[r - 1][c], grid[r][c]
    elif action == 'Down':
        grid[r][c], grid[r + 1][c] = grid[r + 1][c], grid[r][c]
    elif action == 'Left':
        grid[r][c], grid[r][c - 1] = grid[r][c - 1], grid[r][c]
    elif action == 'Right':
        grid[r][c], grid[r][c + 1] = grid[r][c + 1], grid[r][c]
    return tuple(tuple(row) for row in grid)


def get_cost_8puzzle(state, action, new_state):
    if action in ('Up', 'Down'):
        return 1
    return 2


def get_results_8puzzle(state, action):
    return [get_result_8puzzle(state, action)]


VACUUM_INITIAL = ('A', 'D', 'D')


def is_goal_vacuum(state):
    return state in [('A', 'C', 'C'), ('B', 'C', 'C')]


def get_actions_vacuum(state):
    return ['Suck', 'Left', 'Right']


def get_result_vacuum(state, action):
    pos, status_A, status_B = state

    if action == 'Suck':
        if pos == 'A':
            return ('A', 'C', status_B)
        elif pos == 'B':
            return ('B', status_A, 'C')

    elif action == 'Left':
        return ('A', status_A, status_B)

    elif action == 'Right':
        return ('B', status_A, status_B)

    return state


def get_cost_vacuum(state, action, new_state):
    if action == 'Suck':
        return 1
    return 2


def get_results_vacuum(state, action):
    pos, status_A, status_B = state

    if action == 'Suck':
        if pos == 'A':
            if status_A == 'D':
                return [('A', 'C', status_B), ('A', 'C', 'C')]
            else:
                return [('A', 'C', status_B), ('A', 'D', status_B)]
        else:
            if status_B == 'D':
                return [('B', status_A, 'C'), ('B', 'C', 'C')]
            else:
                return [('B', status_A, 'C'), ('B', status_A, 'D')]

    elif action == 'Left':
        return [('A', status_A, status_B)]

    elif action == 'Right':
        return [('B', status_A, status_B)]


# Heuristic h(n) cho GBFS / A*: số ô sai vị trí so với trạng thái đích (không tính ô trống)
def h_8puzzle(state):
    count = 0
    for r in range(3):
        for c in range(3):
            if state[r][c] != 0 and state[r][c] != PUZZLE_GOAL[r][c]:
                count += 1
    return count


# Heuristic h(n) cho GBFS / A*: số phòng còn bẩn
def h_vacuum(state):
    pos, status_A, status_B = state
    return (status_A == 'D') + (status_B == 'D')


# Hành động của robot trong IDS.ipynb: chỉ đi được sang phòng còn lại
def get_actions_vacuum_ids(state):
    pos = state[0]
    if pos == 'A':
        return ['Suck', 'Right']
    return ['Suck', 'Left']


# Heuristic h(n) cho Hill Climbing / Simulated Annealing (giống hill-climbing.ipynb):
# 2 * số phòng bẩn, +1 nếu robot đang ở phòng sạch mà vẫn còn phòng bẩn
def h_vacuum_local(state):
    pos, status_A, status_B = state
    dirty = (status_A == 'D') + (status_B == 'D')
    current_room = status_A if pos == 'A' else status_B
    if dirty > 0 and current_room == 'C':
        return 2 * dirty + 1
    return 2 * dirty


# ---- Belief state (BFS-belief-state.ipynb / DFS-belief-state.ipynb) ----
# Robot không biết chắc mình đang ở trạng thái nào -> tìm kiếm trên belief state
# (frozenset các trạng thái có thể). Hành động áp lên từng trạng thái trong belief.
ALL_VACUUM_STATES = tuple(
    (pos, status_A, status_B)
    for pos in ('A', 'B')
    for status_A in ('C', 'D')
    for status_B in ('C', 'D')
)

# Sensorless: robot không có cảm biến -> belief ban đầu gồm cả 8 trạng thái
SENSORLESS_INITIAL = frozenset(ALL_VACUUM_STATES)

# Partially observable: giống bài mẫu trong DFS-belief-state.ipynb
PO_INITIAL = frozenset([('A', 'D', 'D'), ('B', 'D', 'D'), ('A', 'D', 'C'), ('B', 'C', 'D')])


def is_goal_vacuum_belief(belief_state):
    return all(is_goal_vacuum(state) for state in belief_state)


def get_actions_vacuum_belief(belief_state):
    return get_actions_vacuum(belief_state)


def get_result_vacuum_belief(belief_state, action):
    return frozenset(get_result_vacuum(state, action) for state in belief_state)


# ---- Tô màu bản đồ nước Úc (CSP): dùng cho Backtracking, Forward Checking, AC-3 ----
MAP_VARIABLES = ['WA', 'NT', 'SA', 'Q', 'NSW', 'V', 'T']

MAP_COLORS = ['R', 'G', 'B']

MAP_CONSTRAINTS = [
    ('WA', 'NT'), ('WA', 'SA'), ('NT', 'Q'), ('NT', 'SA'), ('SA', 'Q'),
    ('SA', 'NSW'), ('SA', 'V'), ('V', 'NSW'), ('NSW', 'Q')
]

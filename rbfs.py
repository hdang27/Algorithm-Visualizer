import math


class Node:
    def __init__(self, state, parent=None, action=None, path_cost=0, h=0):
        self.state = state
        self.parent = parent
        self.action = action
        self.path_cost = path_cost      # g(n): tổng chi phí từ gốc đến node này
        self.h = h                      # h(n): ước lượng chi phí từ node này đến đích
        self.f = path_cost + h          # f(n) = g(n) + h(n), RBFS sẽ cập nhật lại khi quay lui


def is_goal(state, goal_condition):
    if callable(goal_condition):
        return goal_condition(state)
    return state == goal_condition


def child_node(problem, parent, action):
    new_state = problem.result(parent.state, action)
    cost = parent.path_cost + problem.action_cost(parent.state, action, new_state)
    child = Node(
        state=new_state,
        parent=parent,
        action=action,
        path_cost=cost,
        h=problem.heuristic(new_state)
    )
    return child


def expand(problem, node):
    successors = []
    for action in problem.actions(node.state):
        child = child_node(problem, node, action)
        if child.state != node.state:   # bỏ qua hành động không làm thay đổi trạng thái
            successors.append(child)
    return successors


def solution(node):
    path = []
    actions = []
    curr = node
    while curr is not None:
        path.append(curr.state)
        if curr.parent is not None:     # node gốc không có hành động
            actions.append(curr.action)
        curr = curr.parent
    path.reverse()
    actions.reverse()
    return {
        "path": path,
        "actions": actions,
        "cost": node.path_cost,
        "goal_node": node
    }


class Problem:
    def __init__(self, initial_state, goal_condition, actions, result, heuristic, action_cost=None):
        self.initial_state = initial_state
        self.goal_condition = goal_condition
        self._actions_fn = actions
        self._result_fn = result
        self._heuristic_fn = heuristic
        self._action_cost_fn = action_cost

    def is_goal(self, state):
        return is_goal(state, self.goal_condition)

    def actions(self, state):
        return self._actions_fn(state)

    def result(self, state, action):
        return self._result_fn(state, action)

    def heuristic(self, state):
        return self._heuristic_fn(state)

    def action_cost(self, state, action, new_state):
        if self._action_cost_fn is None:
            return 1                    # mặc định mỗi hành động có chi phí 1
        return self._action_cost_fn(state, action, new_state)   # phải không âm


FAILURE = None
INFINITY = math.inf


def RBFS(problem):
    node = Node(problem.initial_state, path_cost=0, h=problem.heuristic(problem.initial_state))
    return RBFS_Recursive(problem, node, INFINITY)


def RBFS_Recursive(problem, node, f_limit):
    if problem.is_goal(node.state):
        return solution(node), node.f

    successors = expand(problem, node)
    if len(successors) == 0:
        return FAILURE, INFINITY

    for child in successors:
        child.f = max(child.path_cost + child.h, node.f)    # child.f = max(child.g + h(child), node.f)

    while True:
        best = min(successors, key=lambda n: n.f)           # successor có f nhỏ nhất
        if best.f > f_limit:
            return FAILURE, best.f
        others = [n.f for n in successors if n is not best]
        alternative = min(others) if others else INFINITY   # f nhỏ thứ hai trong các successor
        result, best.f = RBFS_Recursive(problem, best, min(f_limit, alternative))
        if result is not FAILURE:
            return result, best.f

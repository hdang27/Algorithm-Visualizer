import itertools


class Node:
    def __init__(self, state, parent=None, action=None):
        self.state = state
        self.parent = parent
        self.action = action


def is_goal(state, goal_condition):
    if callable(goal_condition):
        return goal_condition(state)
    return state == goal_condition


CUTOFF = "cutoff"      # chạm giới hạn độ sâu (có thể còn lời giải ở sâu hơn)
FAILURE = "failure"    # đã duyệt hết, chắc chắn không có lời giải trong giới hạn


def child_node(problem, parent, action):
    new_state = problem.result(parent.state, action)
    child = Node(
        state=new_state,
        parent=parent,
        action=action
    )
    return child


def solution(node):
    path = []
    curr = node
    while curr is not None:
        path.append(curr.state)
        curr = curr.parent
    path.reverse()
    return path


class Problem:
    def __init__(self, initial_state, goal_condition, actions, result):
        self.initial_state = initial_state
        self.goal_condition = goal_condition
        self._actions_fn = actions
        self._result_fn = result

    def is_goal(self, state):
        return is_goal(state, self.goal_condition)

    def actions(self, state):
        return self._actions_fn(state)

    def result(self, state, action):
        return self._result_fn(state, action)


def DLS(problem, limit):
    return Recursive_DLS(Node(problem.initial_state), problem, limit)


def Recursive_DLS(node, problem, limit):
    if problem.is_goal(node.state):
        return {
            "path": solution(node),
            "goal_node": node
        }
    elif limit == 0:
        return CUTOFF                   # chạm giới hạn
    else:
        cutoff_occurred = False
        for action in problem.actions(node.state):
            child = child_node(problem, node, action)
            result = Recursive_DLS(child, problem, limit - 1)
            if result == CUTOFF:
                cutoff_occurred = True
            elif result != FAILURE:
                return result
        if cutoff_occurred:
            return CUTOFF
        else:
            return FAILURE


def IDS(problem):
    for depth in itertools.count(0):    # for depth = 0 to ∞
        result = DLS(problem, depth)
        if result != CUTOFF:
            return result

import random


class Node:
    def __init__(self, state, parent=None, action=None, value=0):
        self.state = state
        self.parent = parent
        self.action = action
        self.value = value


def is_goal(state, goal_condition):
    if callable(goal_condition):
        return goal_condition(state)
    return state == goal_condition


def child_node(problem, parent, action):
    new_state = problem.result(parent.state, action)
    child = Node(
        state=new_state,
        parent=parent,
        action=action,
        value=problem.value(new_state)
    )
    return child


def expand(problem, node):
    successors = []
    for action in problem.actions(node.state):
        child = child_node(problem, node, action)
        if child.state != node.state:
            successors.append(child)
    return successors


def solution(node):
    path = []
    actions = []
    curr = node
    while curr is not None:
        path.append(curr.state)
        if curr.parent is not None:
            actions.append(curr.action)
        curr = curr.parent
    path.reverse()
    actions.reverse()
    return path, actions


class Problem:
    def __init__(self, initial_state, goal_condition, actions, result, heuristic):
        self.initial_state = initial_state
        self.goal_condition = goal_condition
        self._actions_fn = actions
        self._result_fn = result
        self._heuristic_fn = heuristic

    def is_goal(self, state):
        return is_goal(state, self.goal_condition)

    def actions(self, state):
        return self._actions_fn(state)

    def result(self, state, action):
        return self._result_fn(state, action)

    def heuristic(self, state):
        return self._heuristic_fn(state)

    def value(self, state):
        return -self.heuristic(state)


def random_node(problem, max_steps=5):
    node = Node(problem.initial_state, value=problem.value(problem.initial_state))
    for _ in range(random.randint(0, max_steps)):
        successors = expand(problem, node)
        if len(successors) == 0:
            break
        node = random.choice(successors)
    return node


FAILURE = None


def VALUE(node):
    return node.value


def LOCAL_BEAM_SEARCH(problem, k):
    states = [random_node(problem) for _ in range(k)]

    while True:
        for node in states:
            if problem.is_goal(node.state):
                return node

        successors = []
        for node in states:
            successors.extend(expand(problem, node))

        if len(successors) == 0:
            return FAILURE

        states = sorted(successors, key=VALUE, reverse=True)[:k]

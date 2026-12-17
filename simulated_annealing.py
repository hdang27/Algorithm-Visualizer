import math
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


def VALUE(node):
    return node.value


def schedule(t, T0=1.0, alpha=0.95, T_min=1e-3):
    T = T0 * (alpha ** t)
    if T < T_min:
        return 0
    return T


def SIMULATED_ANNEALING(problem, schedule):
    current = Node(problem.initial_state, value=problem.value(problem.initial_state))

    t = 1
    while True:
        T = schedule(t)
        if T == 0 or problem.is_goal(current.state):
            break

        successors = expand(problem, current)
        if len(successors) == 0:
            break
        next_node = random.choice(successors)

        delta_E = VALUE(next_node) - VALUE(current)
        if delta_E > 0:
            current = next_node
        elif random.random() < math.exp(delta_E / T):
            current = next_node
        t += 1

    path, actions = solution(current)
    return {
        "path": path,
        "actions": actions,
        "goal_node": current,
        "is_goal": problem.is_goal(current.state),
        "iterations": t
    }

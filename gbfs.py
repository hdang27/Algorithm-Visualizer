import heapq


class Node:
    def __init__(self, state, parent=None, action=None, h=0):
        self.state = state
        self.parent = parent
        self.action = action
        self.h = h                      # h(n): ước lượng chi phí từ node này đến đích

    def __lt__(self, other):            # để heapq so sánh các node theo h(n)
        return self.h < other.h


def is_goal(state, goal_condition):
    if callable(goal_condition):
        return goal_condition(state)
    return state == goal_condition


def PriorityQueue():
    queue = []
    return queue


def enqueue(queue, node):
    heapq.heappush(queue, node)


def dequeue(queue):
    if is_empty(queue):
        return None
    return heapq.heappop(queue)         # node có h(n) nhỏ nhất


def is_empty(queue):
    return len(queue) == 0


def child_node(problem, parent, action):
    new_state = problem.result(parent.state, action)
    child = Node(
        state=new_state,
        parent=parent,
        action=action,
        h=problem.heuristic(new_state)
    )
    return child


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


def find_in_frontier(frontier, state):
    for i, node in enumerate(frontier):
        if node.state == state:
            return i
    return None


def GBFS(problem):
    node = Node(problem.initial_state, h=problem.heuristic(problem.initial_state))
    frontier = PriorityQueue()          # sắp xếp theo h(node)
    enqueue(frontier, node)
    explored = set()

    while not is_empty(frontier):
        node = dequeue(frontier)        # h(n) nhỏ nhất
        if problem.is_goal(node.state):
            path, actions = solution(node)
            return {
                "path": path,
                "actions": actions,
                "goal_node": node
            }

        explored.add(node.state)
        for action in problem.actions(node.state):
            child = child_node(problem, node, action)
            index = find_in_frontier(frontier, child.state)
            if child.state not in explored and index is None:
                enqueue(frontier, child)
            elif index is not None:
                existing = frontier[index]
                if child.h < existing.h:
                    frontier.pop(index)         # frontier.remove(existing)
                    heapq.heapify(frontier)
                    enqueue(frontier, child)    # frontier.insert(child)

    return None

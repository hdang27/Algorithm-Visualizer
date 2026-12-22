FAILURE = None


def is_goal(state, goal_condition):
    if callable(goal_condition):
        return goal_condition(state)
    return state == goal_condition


class Problem:
    def __init__(self, initial_state, goal_condition, actions, results):
        self.initial_state = initial_state
        self.goal_condition = goal_condition
        self._actions_fn = actions
        self._results_fn = results

    def is_goal(self, state):
        return is_goal(state, self.goal_condition)

    def actions(self, state):
        return self._actions_fn(state)

    def results(self, state, action):
        return self._results_fn(state, action)


def AND_OR_SEARCH(problem):
    return OR_SEARCH(problem.initial_state, problem, [])


def OR_SEARCH(state, problem, path):
    if problem.is_goal(state):
        return []

    if state in path:
        return FAILURE

    for action in problem.actions(state):
        plan = AND_SEARCH(
            problem.results(state, action),
            problem,
            path + [state]
        )
        if plan != FAILURE:
            return [action, plan]

    return FAILURE


def AND_SEARCH(states, problem, path):
    conditional_plan = {}

    for state in states:
        plan = OR_SEARCH(state, problem, path)
        if plan == FAILURE:
            return FAILURE
        conditional_plan[state] = plan

    return conditional_plan

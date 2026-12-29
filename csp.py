# Phần dùng chung của Backtracking, Forward Checking và AC-3
FAILURE = None


class CSP:
    def __init__(self, variables, domains, constraints):
        self.variables = variables
        self.domains = {X: list(domains[X]) for X in variables}
        self.constraints = constraints
        self.neighbors = {X: [] for X in variables}
        for Xi, Xj in constraints:
            self.neighbors[Xi].append(Xj)
            self.neighbors[Xj].append(Xi)
        self.steps = []

    def is_satisfied(self, Xi, x, Xj, y):
        return Xj not in self.neighbors[Xi] or x != y

    def record(self, assignment, action):
        domains = {X: list(self.domains[X]) for X in self.variables}
        self.steps.append((action, dict(assignment), domains))


def is_complete(assignment, csp):
    return len(assignment) == len(csp.variables)


def is_consistent(var, value, assignment, csp):
    for X in csp.neighbors[var]:
        if X in assignment and not csp.is_satisfied(var, value, X, assignment[X]):
            return False
    return True


def SELECT_UNASSIGNED_VARIABLE(assignment, csp):
    for X in csp.variables:
        if X not in assignment:
            return X


def ORDER_DOMAIN_VALUES(var, assignment, csp):
    return list(csp.domains[var])

from csp import (FAILURE, ORDER_DOMAIN_VALUES, SELECT_UNASSIGNED_VARIABLE,
                 is_complete, is_consistent)


def FORWARD_CHECKING(csp, var, value, assignment):
    inferences = {var: [value]}
    for X in csp.neighbors[var]:
        if X not in assignment:
            inferences[X] = [x for x in csp.domains[X]
                             if csp.is_satisfied(var, value, X, x)]
            if len(inferences[X]) == 0:
                return FAILURE

    return inferences


def BACKTRACKING_SEARCH(csp):
    return BACKTRACK({}, csp)


def BACKTRACK(assignment, csp):
    if is_complete(assignment, csp):
        return assignment

    var = SELECT_UNASSIGNED_VARIABLE(assignment, csp)
    for value in ORDER_DOMAIN_VALUES(var, assignment, csp):
        if is_consistent(var, value, assignment, csp):
            assignment[var] = value
            csp.record(assignment, f"{var} = {value}")

            old_domains = dict(csp.domains)
            inferences = FORWARD_CHECKING(csp, var, value, assignment)
            if inferences != FAILURE:
                csp.domains.update(inferences)
                csp.record(assignment, f"Suy diễn từ {var} = {value}")

                result = BACKTRACK(assignment, csp)
                if result != FAILURE:
                    return result

            csp.domains = old_domains
            del assignment[var]
            csp.record(assignment, f"Bỏ {var} = {value}")

    return FAILURE

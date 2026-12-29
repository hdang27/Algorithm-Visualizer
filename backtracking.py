from csp import (FAILURE, ORDER_DOMAIN_VALUES, SELECT_UNASSIGNED_VARIABLE,
                 is_complete, is_consistent)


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

            result = BACKTRACK(assignment, csp)
            if result != FAILURE:
                return result

            del assignment[var]
            csp.record(assignment, f"Bỏ {var} = {value}")

    return FAILURE

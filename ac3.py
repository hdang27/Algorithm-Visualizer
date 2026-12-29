from bfs import Queue, dequeue, enqueue, is_empty
from forward_checking import BACKTRACK


def RM_INCONSISTENT_VALUES(csp, Xi, Xj):
    removed = False
    for x in list(csp.domains[Xi]):
        if not any(csp.is_satisfied(Xi, x, Xj, y) for y in csp.domains[Xj]):
            csp.domains[Xi].remove(x)
            removed = True

    return removed


def AC_3(csp):
    queue = Queue()
    for Xi in csp.variables:
        for Xj in csp.neighbors[Xi]:
            enqueue(queue, (Xi, Xj))

    while not is_empty(queue):
        Xi, Xj = dequeue(queue)
        if RM_INCONSISTENT_VALUES(csp, Xi, Xj):
            for Xk in csp.neighbors[Xi]:
                enqueue(queue, (Xk, Xi))

    return csp


def BACKTRACKING_SEARCH(csp):
    AC_3(csp)
    csp.record({}, "AC-3 ban đầu")
    return BACKTRACK({}, csp)

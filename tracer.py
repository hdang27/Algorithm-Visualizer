import inspect
import sys
from collections import namedtuple
from operator import attrgetter

MAX_EVENTS = 100000
SHOW = 6

# limit/cut/res/stack/rv chỉ dùng cho DLS/IDS (đệ quy): giới hạn còn lại, cutoff_occurred,
# biến result, chuỗi node từ gốc tới node hiện tại (= call stack), giá trị return
# nh/ch: h(n) của node/child (GBFS, A*); depth: vòng lặp hiện tại của IDS;
# fn: tên hàm đang chạy (IDS / DLS / Recursive_DLS)
# flim/nf/best/bf/alt/succ chỉ dùng cho RBFS: f_limit, node.f, best.state, best.f, alternative,
# danh sách (state, f) của các successor (Hill Climbing / SA: (state, VALUE))
# cur/cv/nb/nv/temp/de/it chỉ dùng cho Hill Climbing / Simulated Annealing: current.state,
# VALUE(current), neighbor (hoặc next_node).state, VALUE của nó, T, delta_E, t
# aost/aostates/aoplan chỉ dùng cho AND-OR Search: state (OR_SEARCH) hoặc state đang
# xét trong vòng "for state in states" (AND_SEARCH), danh sách states của AND_SEARCH,
# conditional_plan đang xây dựng
# beam chỉ dùng cho Local Beam Search: danh sách (state, VALUE) của k trạng thái đang giữ
Event = namedtuple("Event", "line node action child d ng cg flen fhead ftail elen erecent ret found "
                            "limit cut res stack rv nh ch depth fn flim nf best bf alt succ "
                            "cur cv nb nv temp de it aost aostates aoplan beam",
                   defaults=(None,) * 26)


# Dùng cho CSP (Backtracking / Forward Checking / AC-3): var, value, assignment lấy từ lời gọi
# BACKTRACK gần nhất; domains: miền hiện tại; queue: hàng đợi cung; arc: cung (Xi, Xj) đang xét;
# x: giá trị đang xét; near: vùng kề đang xét; result: kết quả của lời gọi con
CspEvent = namedtuple("CspEvent", "line fn var value assignment domains inferences queue arc x "
                                  "removed near result ret rv found")


def csp_label(v):
    """Nhãn của giá trị trả về / biến result, inferences trong các hàm CSP."""
    if v is None:
        return "FAILURE"
    if isinstance(v, bool):
        return str(v)
    return "csp" if hasattr(v, "domains") else "{...}"


def csp_snapshot(frame, line, ret=False, arg=None):
    L = frame.f_locals
    fn = frame.f_code.co_name
    csp = L["csp"]
    domains = {X: tuple(csp.domains[X]) for X in csp.variables}
    if fn == "FORWARD_CHECKING":               # miền mới còn nằm trong inferences
        domains.update({X: tuple(d) for X, d in L.get("inferences", {}).items()})

    bt, qf = frame, frame
    while bt is not None and "assignment" not in bt.f_locals:
        bt = bt.f_back
    B = bt.f_locals if bt is not None else {}
    while qf is not None and "queue" not in qf.f_locals and qf is not bt:
        qf = qf.f_back
    assignment = B.get("assignment", {})
    if ret and fn == "BACKTRACKING_SEARCH" and arg:
        assignment = arg                       # dòng trace cuối: hiện luôn lời giải
    queue = qf.f_locals.get("queue") if qf is not None else None
    arc = (L["Xi"], L["Xj"]) if "Xi" in L and "Xj" in L else None

    return CspEvent(line=line, fn=fn, var=B.get("var"), value=B.get("value"),
                    assignment=dict(assignment), domains=domains,
                    inferences=csp_label(L["inferences"]) if fn == "BACKTRACK" and "inferences" in L else None,
                    queue=tuple(queue) if queue is not None else None, arc=arc, x=L.get("x"),
                    removed=L.get("removed"), near=L.get("Xk", L.get("X")),
                    result=csp_label(L["result"]) if "result" in L else None,
                    ret=ret, rv=csp_label(arg) if ret else None, found=ret and arg is not None)


def fmt_f(v):
    if v is None:
        return "—"
    if v == float("inf"):
        return "∞"
    return str(v)


class TraceLimit(Exception):
    pass


def source_lines(func):
    """func: 1 hàm hoặc tuple nhiều hàm (ghép lại, cách nhau 1 dòng trống không đánh số)."""
    if isinstance(func, (tuple, list)):
        out = []
        for i, f in enumerate(func):
            if i:
                out.append((None, ""))
            out.extend(source_lines(f))
        return out
    src, start = inspect.getsourcelines(func)
    out = []
    for i, line in enumerate(src):
        text = line.rstrip()
        if text.lstrip().startswith("#"):
            continue
        if "#" in text:
            text = text[:text.index("#")].rstrip()
        out.append((start + i, text))
    return out


def item(n, key="path_cost"):
    return n.state, getattr(n, key, None)


def ret_label(v):
    if v is None:
        return None
    if isinstance(v, str):
        return v
    return "lời giải"


def run_traced(func, args=(), kwargs=None, max_events=MAX_EVENTS, priority=False,
               traced=None, stack=False, csp=False):
    """traced: hàm (hoặc tuple các hàm) cần ghi lại từng dòng (mặc định chính là func).
    Với DLS, func là DLS còn traced là Recursive_DLS; với IDS, traced gồm cả IDS, DLS,
    Recursive_DLS. stack=True: ghi lại chuỗi node gốc -> node hiện tại.
    csp=True: ghi lại CspEvent thay cho Event.
    priority: tên thuộc tính dùng để sắp frontier (path_cost / h / f), True = path_cost."""
    kwargs = kwargs or {}
    traced = traced or func
    if not isinstance(traced, (tuple, list)):
        traced = (traced,)
    codes = {f.__code__ for f in traced}
    key = "path_cost" if priority is True else (priority or "path_cost")
    cur_depth = [None]
    events = []
    stopped = [False]
    last_node = [None, ()]
    ex_order = []
    last_len = [0]
    order_cache = [None, None]

    def snapshot(frame, line, ret=False, found=False):
        L = frame.f_locals
        node, child = L.get("node"), L.get("child")
        frontier, explored = L.get("frontier"), L.get("explored")

        flen, fhead, ftail = 0, (), ()
        if frontier is not None:
            flen = len(frontier)
            items = frontier
            if priority:
                sig = tuple(map(id, frontier))
                if sig != order_cache[0]:
                    order_cache[0] = sig
                    order_cache[1] = sorted(frontier, key=attrgetter(key))
                items = order_cache[1]
            if flen <= 2 * SHOW:
                fhead = tuple(item(n, key) for n in items)
            else:
                fhead = tuple(item(n, key) for n in items[:SHOW])
                ftail = tuple(item(n, key) for n in items[-SHOW:])

        elen, erecent = 0, ()
        if explored is not None:
            elen = len(explored)
            if elen > last_len[0] and node is not None:
                ex_order.append(node.state)
            last_len[0] = elen
            if isinstance(explored, dict):
                erecent = tuple((s, explored.get(s)) for s in ex_order[-SHOW:])
            else:
                erecent = tuple((s, None) for s in ex_order[-SHOW:])

        if events:
            prev = events[-1]
            if fhead == prev.fhead:
                fhead = prev.fhead
            if ftail == prev.ftail:
                ftail = prev.ftail
            if erecent == prev.erecent:
                erecent = prev.erecent

        if "depth" in L:
            cur_depth[0] = L["depth"]

        path_loc, state_loc = L.get("path"), L.get("state")

        st = ()
        top = node if node is not None else L.get("current")
        if stack and top is not None:
            if top is last_node[0]:
                st = last_node[1]
            else:
                chain, n = [], top
                while n is not None:
                    chain.append(n.state)
                    n = n.parent
                st = tuple(reversed(chain))
                last_node[0], last_node[1] = top, st
        elif stack and isinstance(path_loc, list):
            st = tuple(path_loc) + ((state_loc,) if state_loc is not None else ())

        states_loc = L.get("states")
        aostates = beam = None
        if isinstance(states_loc, list):
            if states_loc and hasattr(states_loc[0], "state"):
                beam = tuple(item(n, "value") for n in states_loc)
                if events and events[-1].beam == beam:
                    beam = events[-1].beam
            else:
                aostates = tuple(states_loc)
        if events and events[-1].aostates == aostates:
            aostates = events[-1].aostates
        cplan_loc = L.get("conditional_plan")
        aoplan = dict(cplan_loc) if isinstance(cplan_loc, dict) else None

        best = L.get("best")
        succ = L.get("successors")
        if succ is not None:
            succ = tuple((n.state, getattr(n, "f", getattr(n, "value", None))) for n in succ)
            if events and events[-1].succ == succ:
                succ = events[-1].succ

        cur = L.get("current")
        nb = L.get("neighbor", L.get("next_node"))

        return Event(line=line,
                     node=node.state if node is not None else None,
                     action=L.get("action"),
                     child=child.state if child is not None else None,
                     d=L.get("d"),
                     ng=getattr(node, "path_cost", None),
                     cg=getattr(child, "path_cost", None),
                     flen=flen, fhead=fhead, ftail=ftail,
                     elen=elen, erecent=erecent,
                     ret=ret, found=found,
                     limit=L.get("limit"), cut=L.get("cutoff_occurred"),
                     res=ret_label(L.get("result")), stack=st,
                     rv=ret_value[0] if ret else None,
                     nh=getattr(node, "h", None), ch=getattr(child, "h", None),
                     depth=cur_depth[0], fn=frame.f_code.co_name,
                     flim=L.get("f_limit"), nf=getattr(node, "f", None),
                     best=best.state if best is not None else None,
                     bf=getattr(best, "f", None), alt=L.get("alternative"), succ=succ,
                     cur=cur.state if cur is not None else None, cv=getattr(cur, "value", None),
                     nb=nb.state if nb is not None else None, nv=getattr(nb, "value", None),
                     temp=L.get("T"), de=L.get("delta_E"), it=L.get("t"),
                     aost=state_loc if node is None else None, aostates=aostates, aoplan=aoplan,
                     beam=beam)

    ret_value = [None]

    def local_trace(frame, event, arg):
        if stopped[0]:
            return None
        if event == "line":
            if len(events) >= max_events:
                stopped[0] = True
                raise TraceLimit()
            events.append(csp_snapshot(frame, frame.f_lineno) if csp
                          else snapshot(frame, frame.f_lineno))
        elif event == "return" and csp:
            events.append(csp_snapshot(frame, frame.f_lineno, ret=True, arg=arg))
        elif event == "return":
            # DLS trả về chuỗi "cutoff"/"failure" khi không tìm thấy, dict khi tìm thấy
            if isinstance(arg, tuple) and len(arg) == 2:
                # RBFS trả về (lời giải hoặc FAILURE, f)
                found = arg[0] is not None
                ret_value[0] = f"({'lời giải' if found else 'FAILURE'}, {fmt_f(arg[1])})"
            elif isinstance(arg, dict) and "is_goal" in arg:
                # Hill Climbing / SA luôn trả về dict, is_goal cho biết đã tới đích chưa
                found = arg["is_goal"]
                ret_value[0] = "đích" if found else "chưa tới đích"
            else:
                found = arg is not None and not isinstance(arg, str)
                ret_value[0] = ret_label(arg) or "None"
            events.append(snapshot(frame, frame.f_lineno, ret=True, found=found))
        return local_trace

    def global_trace(frame, event, arg):
        return local_trace if frame.f_code in codes else None

    truncated = False
    sys.settrace(global_trace)
    try:
        func(*args, **kwargs)
    except TraceLimit:
        truncated = True
    except BaseException:
        stopped[0] = True
        raise
    finally:
        sys.settrace(None)

    if truncated and events and events[-1].ret:
        events.pop()
    return events, truncated

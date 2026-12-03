import inspect
import sys
from collections import namedtuple
from operator import attrgetter

MAX_EVENTS = 100000
SHOW = 6

# limit/cut/res/stack/rv chỉ dùng cho DLS (đệ quy): giới hạn còn lại, cutoff_occurred,
# biến result, chuỗi node từ gốc tới node hiện tại (= call stack), giá trị return
Event = namedtuple("Event", "line node action child d ng cg flen fhead ftail elen erecent ret found "
                            "limit cut res stack rv", defaults=(None,) * 5)


class TraceLimit(Exception):
    pass


def source_lines(func):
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


def item(n):
    return n.state, getattr(n, "path_cost", None)


def ret_label(v):
    if v is None:
        return None
    if isinstance(v, str):
        return v
    return "lời giải"


def run_traced(func, args=(), kwargs=None, max_events=MAX_EVENTS, priority=False,
               traced=None, stack=False):
    """traced: hàm cần ghi lại từng dòng (mặc định chính là func). Với DLS, func là DLS
    còn traced là Recursive_DLS. stack=True: ghi lại chuỗi node gốc -> node hiện tại."""
    kwargs = kwargs or {}
    code = (traced or func).__code__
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
                    order_cache[1] = sorted(frontier, key=attrgetter("path_cost"))
                items = order_cache[1]
            if flen <= 2 * SHOW:
                fhead = tuple(map(item, items))
            else:
                fhead = tuple(map(item, items[:SHOW]))
                ftail = tuple(map(item, items[-SHOW:]))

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

        st = ()
        if stack and node is not None:
            if node is last_node[0]:
                st = last_node[1]
            else:
                chain, n = [], node
                while n is not None:
                    chain.append(n.state)
                    n = n.parent
                st = tuple(reversed(chain))
                last_node[0], last_node[1] = node, st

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
                     rv=ret_value[0] if ret else None)

    ret_value = [None]

    def local_trace(frame, event, arg):
        if stopped[0]:
            return None
        if event == "line":
            if len(events) >= max_events:
                stopped[0] = True
                raise TraceLimit()
            events.append(snapshot(frame, frame.f_lineno))
        elif event == "return":
            # DLS trả về chuỗi "cutoff"/"failure" khi không tìm thấy, dict khi tìm thấy
            found = arg is not None and not isinstance(arg, str)
            ret_value[0] = ret_label(arg) or "None"
            events.append(snapshot(frame, frame.f_lineno, ret=True, found=found))
        return local_trace

    def global_trace(frame, event, arg):
        return local_trace if frame.f_code is code else None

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

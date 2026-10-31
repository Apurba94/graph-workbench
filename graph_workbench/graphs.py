"""Graph model, contest input formats, generators, layouts and algorithms. Vertices are 0..n-1 internally."""
import heapq
import json
import math
import random
import sys
from collections import deque


class Graph:
    def __init__(self, n=0, edges=None, directed=False, pos=None):
        self.n, self.directed = n, directed
        self.edges = [tuple(e) if len(e) == 3 else (e[0], e[1], 1) for e in (edges or [])]
        self.pos = pos or []

    def adj(self):
        out = [[] for _ in range(self.n)]
        for i, (u, v, w) in enumerate(self.edges):
            out[u].append((v, w, i))
            if not self.directed:
                out[v].append((u, w, i))
        return out

    def add_vertex(self, x=0.5, y=0.5):
        self.n += 1
        self.pos.append((x, y))
        return self.n - 1

    def remove_vertex(self, v):
        self.edges = [(a - (a > v), b - (b > v), w) for a, b, w in self.edges if v not in (a, b)]
        self.n -= 1
        if v < len(self.pos):
            self.pos.pop(v)

    def to_json(self):
        return json.dumps({"n": self.n, "edges": self.edges, "directed": self.directed, "pos": self.pos})

    @staticmethod
    def from_json(text):
        d = json.loads(text)
        return Graph(d["n"], d["edges"], d["directed"], [tuple(p) for p in d.get("pos", [])])


def parse(text, directed=False, base=None):
    """'n m' then 'u v [w]' lines; vertices are 1-based unless a 0 appears."""
    rows = [l.split() for l in text.splitlines() if l.strip()]
    if not rows:
        raise ValueError("no input")
    try:
        n = int(rows[0][0])
        m = int(rows[0][1]) if len(rows[0]) > 1 else len(rows) - 1
        raw = [(int(r[0]), int(r[1]), int(r[2]) if len(r) > 2 else 1) for r in rows[1:1 + m]]
    except (ValueError, IndexError):
        raise ValueError("expected 'n m' then one 'u v [w]' per line")
    if base is None:
        base = 0 if any(0 in e[:2] for e in raw) else 1
    edges = [(u - base, v - base, w) for u, v, w in raw]
    if any(not (0 <= u < n and 0 <= v < n) for u, v, _ in edges):
        raise ValueError("a vertex is out of range")
    return Graph(n, edges, directed, circle(n))


def parse_matrix(text, directed=True):
    rows = [[int(x) for x in l.split()] for l in text.splitlines() if l.strip()]
    n = len(rows)
    if any(len(r) != n for r in rows):
        raise ValueError("the matrix must be square")
    edges = [(i, j, rows[i][j]) for i in range(n) for j in range(n) if rows[i][j] and (directed or i < j)]
    return Graph(n, edges, directed, circle(n))


def dump(g, base=1, weighted=True):
    rows = ["%d %d" % (g.n, len(g.edges))]
    for u, v, w in g.edges:
        rows.append("%d %d %d" % (u + base, v + base, w) if weighted else "%d %d" % (u + base, v + base))
    return "\n".join(rows) + "\n"


def to_matrix(g):
    m = [[0] * g.n for _ in range(g.n)]
    for u, v, w in g.edges:
        m[u][v] = w
        if not g.directed:
            m[v][u] = w
    return "\n".join(" ".join(map(str, r)) for r in m) + "\n"


def to_dot(g):
    arrow = "->" if g.directed else "--"
    return "%s G {\n%s}\n" % ("digraph" if g.directed else "graph",
                              "".join('  %d %s %d [label="%d"];\n' % (u, arrow, v, w) for u, v, w in g.edges))


# ---------------- generators and layouts ----------------
def circle(n):
    return [(0.5 + 0.42 * math.cos(2 * math.pi * i / max(1, n) - math.pi / 2),
             0.5 + 0.42 * math.sin(2 * math.pi * i / max(1, n) - math.pi / 2)) for i in range(n)]


def force(g, iterations=200, seed=1):
    rng = random.Random(seed)
    n = g.n
    if n == 0:
        return []
    pos = [[rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9)] for _ in range(n)]
    k = math.sqrt(1.0 / n)
    temp = 0.1
    for _ in range(iterations):
        d = [[0.0, 0.0] for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                dx, dy = pos[i][0] - pos[j][0], pos[i][1] - pos[j][1]
                dist = math.hypot(dx, dy) or 0.001
                f = k * k / dist
                d[i][0] += dx / dist * f
                d[i][1] += dy / dist * f
                d[j][0] -= dx / dist * f
                d[j][1] -= dy / dist * f
        for u, v, _ in g.edges:
            if u == v:
                continue
            dx, dy = pos[u][0] - pos[v][0], pos[u][1] - pos[v][1]
            dist = math.hypot(dx, dy) or 0.001
            f = dist * dist / k
            d[u][0] -= dx / dist * f
            d[u][1] -= dy / dist * f
            d[v][0] += dx / dist * f
            d[v][1] += dy / dist * f
        for i in range(n):
            dist = math.hypot(*d[i]) or 0.001
            step = min(dist, temp)
            pos[i][0] = min(0.95, max(0.05, pos[i][0] + d[i][0] / dist * step))
            pos[i][1] = min(0.95, max(0.05, pos[i][1] + d[i][1] / dist * step))
        temp *= 0.985
    return [tuple(p) for p in pos]


def generate(kind, n, m=None, directed=False, seed=None, max_w=9):
    rng = random.Random(seed)
    w = lambda: rng.randint(1, max_w)
    n = max(1, n)
    edges = []
    if kind == "Random":
        m = m if m is not None else 2 * n
        have = set()
        tries = 0
        while len(edges) < m and tries < 50 * max(1, m):
            tries += 1
            u, v = rng.randrange(n), rng.randrange(n)
            key = (u, v) if directed else (min(u, v), max(u, v))
            if u != v and key not in have:
                have.add(key)
                edges.append((u, v, w()))
    elif kind == "Tree":
        edges = [(rng.randrange(v), v, w()) for v in range(1, n)]
        directed = False
    elif kind == "Path":
        edges = [(v, v + 1, w()) for v in range(n - 1)]
    elif kind == "Cycle":
        edges = [(v, (v + 1) % n, w()) for v in range(n)] if n > 2 else []
    elif kind == "Complete":
        edges = [(i, j, w()) for i in range(n) for j in range(i + 1, n)]
    elif kind == "Grid":
        side = max(1, int(math.sqrt(n)))
        n = side * side
        for r in range(side):
            for c in range(side):
                if c + 1 < side:
                    edges.append((r * side + c, r * side + c + 1, w()))
                if r + 1 < side:
                    edges.append((r * side + c, (r + 1) * side + c, w()))
        g = Graph(n, edges, directed, [((c + 0.5) / side, (r + 0.5) / side) for r in range(side) for c in range(side)])
        return g
    elif kind == "Bipartite":
        left = n // 2
        edges = [(i, j, w()) for i in range(left) for j in range(left, n) if rng.random() < 0.4]
    elif kind == "DAG":
        order = list(range(n))
        rng.shuffle(order)
        m = m if m is not None else 2 * n
        have = set()
        for _ in range(m * 4):
            a, b = sorted(rng.sample(range(n), 2)) if n > 1 else (0, 0)
            if a != b and (a, b) not in have and len(have) < m:
                have.add((a, b))
                edges.append((order[a], order[b], w()))
        directed = True
    else:
        raise ValueError("unknown generator %r" % kind)
    return Graph(n, edges, directed, circle(n))


# ---------------- algorithms ----------------
def components(g):
    p = list(range(g.n))

    def find(x):
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x
    for u, v, _ in g.edges:
        p[find(u)] = find(v)
    groups = {}
    for i in range(g.n):
        groups.setdefault(find(i), []).append(i)
    return sorted(groups.values())


def bfs(g, s):
    dist, prev = {s: 0}, {s: None}
    adj = g.adj()
    q = deque([s])
    while q:
        u = q.popleft()
        for v, _, i in adj[u]:
            if v not in dist:
                dist[v], prev[v] = dist[u] + 1, (u, i)
                q.append(v)
    return dist, prev


def dijkstra(g, s):
    if any(w < 0 for _, _, w in g.edges):
        raise ValueError("Dijkstra needs non-negative weights: use Bellman-Ford")
    dist, prev = {s: 0}, {s: None}
    adj = g.adj()
    h = [(0, s)]
    while h:
        d, u = heapq.heappop(h)
        if d > dist[u]:
            continue
        for v, w, i in adj[u]:
            if v not in dist or d + w < dist[v]:
                dist[v], prev[v] = d + w, (u, i)
                heapq.heappush(h, (d + w, v))
    return dist, prev


def bellman_ford(g, s):
    """Returns (dist, prev, has_negative_cycle reachable from s)."""
    edges = list(g.edges) if g.directed else g.edges + [(v, u, w) for u, v, w in g.edges]
    index = list(range(len(g.edges))) if g.directed else list(range(len(g.edges))) * 2
    dist, prev = {s: 0}, {s: None}
    for _ in range(max(0, g.n - 1)):
        changed = False
        for (u, v, w), i in zip(edges, index):
            if u in dist and (v not in dist or dist[u] + w < dist[v]):
                dist[v], prev[v] = dist[u] + w, (u, i)
                changed = True
        if not changed:
            return dist, prev, False
    negative = any(u in dist and (v not in dist or dist[u] + w < dist[v]) for u, v, w in edges)
    return dist, prev, negative


def floyd(g):
    inf = float("inf")
    d = [[0 if i == j else inf for j in range(g.n)] for i in range(g.n)]
    for u, v, w in g.edges:
        d[u][v] = min(d[u][v], w)
        if not g.directed:
            d[v][u] = min(d[v][u], w)
    for k in range(g.n):
        for i in range(g.n):
            for j in range(g.n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    return d


def path_to(prev, t):
    """(vertices, edge indices) from the source to t, or None."""
    if t not in prev:
        return None
    verts, edges = [t], []
    while prev[t] is not None:
        t, i = prev[t]
        verts.append(t)
        edges.append(i)
    return verts[::-1], edges[::-1]


def kruskal(g):
    p = list(range(g.n))

    def find(x):
        while p[x] != x:
            p[x] = p[p[x]]
            x = p[x]
        return x
    chosen, total = [], 0
    for i in sorted(range(len(g.edges)), key=lambda i: g.edges[i][2]):
        u, v, w = g.edges[i]
        ru, rv = find(u), find(v)
        if ru != rv:
            p[ru] = rv
            chosen.append(i)
            total += w
    return total, chosen


def prim(g, s=0):
    adj = g.adj()
    seen = {s}
    h = [(w, i, v) for v, w, i in adj[s]]
    heapq.heapify(h)
    total, chosen = 0, []
    while h:
        w, i, v = heapq.heappop(h)
        if v in seen:
            continue
        seen.add(v)
        total += w
        chosen.append(i)
        for x, wx, ix in adj[v]:
            if x not in seen:
                heapq.heappush(h, (wx, ix, x))
    return total, chosen


def max_flow(g, s, t):
    """Dinic. Undirected edges carry flow both ways. Returns (value, flow per input edge, min cut source side)."""
    head = [[] for _ in range(g.n)]
    to, cap = [], []

    def add(u, v, c1, c2):
        head[u].append(len(to))
        to.append(v)
        cap.append(c1)
        head[v].append(len(to))
        to.append(u)
        cap.append(c2)
    for u, v, w in g.edges:
        add(u, v, w, 0 if g.directed else w)
    orig = cap[:]
    flow = 0
    while True:
        level = [-1] * g.n
        level[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            for e in head[u]:
                if cap[e] > 0 and level[to[e]] < 0:
                    level[to[e]] = level[u] + 1
                    q.append(to[e])
        if level[t] < 0:
            break
        it = [0] * g.n

        def dfs(u, f):
            if u == t:
                return f
            while it[u] < len(head[u]):
                e = head[u][it[u]]
                v = to[e]
                if cap[e] > 0 and level[v] == level[u] + 1:
                    d = dfs(v, min(f, cap[e]))
                    if d:
                        cap[e] -= d
                        cap[e ^ 1] += d
                        return d
                it[u] += 1
            return 0
        while True:
            f = dfs(s, float("inf"))
            if not f:
                break
            flow += f
    cut = {i for i, l in enumerate(level) if l >= 0}
    per_edge = [max(0, orig[2 * i] - cap[2 * i]) for i in range(len(g.edges))]
    return flow, per_edge, cut


def scc(g):
    """Tarjan, iterative. Components come in reverse topological order."""
    adj = [[] for _ in range(g.n)]
    for u, v, _ in g.edges:
        adj[u].append(v)
        if not g.directed:
            adj[v].append(u)
    index, low, on = {}, {}, set()
    stack, out = [], []
    counter = 0
    for s in range(g.n):
        if s in index:
            continue
        work = [(s, 0)]
        while work:
            u, i = work.pop()
            if i == 0:
                index[u] = low[u] = counter
                counter += 1
                stack.append(u)
                on.add(u)
            recursed = False
            for j in range(i, len(adj[u])):
                v = adj[u][j]
                if v not in index:
                    work.append((u, j + 1))
                    work.append((v, 0))
                    recursed = True
                    break
                if v in on:
                    low[u] = min(low[u], index[v])
            if recursed:
                continue
            if low[u] == index[u]:
                comp = []
                while True:
                    v = stack.pop()
                    on.discard(v)
                    comp.append(v)
                    if v == u:
                        break
                out.append(sorted(comp))
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[u])
    return out


def bridges(g):
    """Bridge edge indices and articulation vertices of the undirected view. Parallel edges are handled by edge id."""
    adj = [[] for _ in range(g.n)]
    for i, (u, v, _) in enumerate(g.edges):
        adj[u].append((v, i))
        adj[v].append((u, i))
    tin, low = {}, {}
    br, art = [], set()
    timer = [0]
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(limit, 2 * g.n + 100))

    def dfs(u, pe):
        tin[u] = low[u] = timer[0]
        timer[0] += 1
        kids = 0
        for v, i in adj[u]:
            if i == pe:
                continue
            if v in tin:
                low[u] = min(low[u], tin[v])
            else:
                kids += 1
                dfs(v, i)
                low[u] = min(low[u], low[v])
                if low[v] > tin[u]:
                    br.append(i)
                if pe is not None and low[v] >= tin[u]:
                    art.add(u)
        if pe is None and kids > 1:
            art.add(u)
    try:
        for s in range(g.n):
            if s not in tin:
                dfs(s, None)
    finally:
        sys.setrecursionlimit(limit)
    return sorted(br), sorted(art)


def topological(g):
    """Kahn; returns the order, or None when there is a cycle."""
    if not g.directed:
        raise ValueError("topological order needs a directed graph")
    indeg = [0] * g.n
    adj = [[] for _ in range(g.n)]
    for u, v, _ in g.edges:
        adj[u].append(v)
        indeg[v] += 1
    h = [i for i in range(g.n) if indeg[i] == 0]
    heapq.heapify(h)
    order = []
    while h:
        u = heapq.heappop(h)
        order.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                heapq.heappush(h, v)
    return order if len(order) == g.n else None


def bipartite(g):
    """Two-colouring as a list, or None."""
    color = [None] * g.n
    adj = [[] for _ in range(g.n)]
    for u, v, _ in g.edges:
        adj[u].append(v)
        adj[v].append(u)
    for s in range(g.n):
        if color[s] is None:
            color[s] = 0
            q = deque([s])
            while q:
                u = q.popleft()
                for v in adj[u]:
                    if color[v] is None:
                        color[v] = 1 - color[u]
                        q.append(v)
                    elif color[v] == color[u]:
                        return None
    return color


def max_matching(g):
    """Maximum bipartite matching (Kuhn). Returns matched edge indices. Needs a bipartite graph."""
    color = bipartite(g)
    if color is None:
        raise ValueError("matching here needs a bipartite graph")
    adj = {u: [] for u in range(g.n) if color[u] == 0}
    for i, (u, v, _) in enumerate(g.edges):
        a, b = (u, v) if color[u] == 0 else (v, u)
        adj[a].append((b, i))
    owner = {}

    def augment(u, seen):
        for v, i in adj[u]:
            if v not in seen:
                seen.add(v)
                if v not in owner or augment(owner[v][0], seen):
                    owner[v] = (u, i)
                    return True
        return False
    for u in adj:
        augment(u, set())
    return sorted(i for _, i in owner.values())


def euler(g):
    """Hierholzer: an Euler trail as a vertex list, or None when none exists."""
    if not g.edges:
        return None
    used = [False] * len(g.edges)
    adj = [[] for _ in range(g.n)]
    out, inn = [0] * g.n, [0] * g.n
    for i, (u, v, _) in enumerate(g.edges):
        adj[u].append((v, i))
        out[u] += 1
        inn[v] += 1
        if not g.directed:
            adj[v].append((u, i))
            out[v] += 1
            inn[u] += 1
    if g.directed:
        start = [i for i in range(g.n) if out[i] - inn[i] == 1]
        end = [i for i in range(g.n) if inn[i] - out[i] == 1]
        if len(start) > 1 or len(end) > 1 or any(abs(out[i] - inn[i]) > 1 for i in range(g.n)):
            return None
        s = start[0] if start else g.edges[0][0]
    else:
        odd = [i for i in range(g.n) if out[i] % 2]
        if len(odd) not in (0, 2):
            return None
        s = odd[0] if odd else g.edges[0][0]
    stack, trail = [s], []
    ptr = [0] * g.n
    while stack:
        u = stack[-1]
        while ptr[u] < len(adj[u]) and used[adj[u][ptr[u]][1]]:
            ptr[u] += 1
        if ptr[u] == len(adj[u]):
            trail.append(stack.pop())
        else:
            v, i = adj[u][ptr[u]]
            used[i] = True
            stack.append(v)
    trail.reverse()
    return trail if len(trail) == len(g.edges) + 1 else None


def greedy_coloring(g):
    """DSatur colouring (an upper bound on the chromatic number)."""
    adj = [set() for _ in range(g.n)]
    for u, v, _ in g.edges:
        if u != v:
            adj[u].add(v)
            adj[v].add(u)
    color = [-1] * g.n
    for _ in range(g.n):
        v = max((u for u in range(g.n) if color[u] < 0),
                key=lambda u: (len({color[w] for w in adj[u] if color[w] >= 0}), len(adj[u])))
        used = {color[w] for w in adj[v]}
        c = 0
        while c in used:
            c += 1
        color[v] = c
    return color


def diameter(g):
    """Longest shortest path by hops (over reachable pairs), with one pair achieving it."""
    best = (0, 0, 0)
    for s in range(g.n):
        dist, _ = bfs(g, s)
        for t, d in dist.items():
            if d > best[0]:
                best = (d, s, t)
    return best


def properties(g):
    deg = [0] * g.n
    for u, v, _ in g.edges:
        deg[u] += 1
        deg[v] += 1
    comps = components(g)
    max_e = g.n * (g.n - 1) // (1 if g.directed else 2)
    simple = len({(u, v) if g.directed else (min(u, v), max(u, v)) for u, v, _ in g.edges}) == len(g.edges) and all(u != v for u, v, _ in g.edges)
    tree = not g.directed and len(g.edges) == g.n - 1 and len(comps) == 1
    return {"vertices": g.n, "edges": len(g.edges), "components": len(comps), "density": len(g.edges) / max_e if max_e else 0,
            "degrees": deg, "min_degree": min(deg) if deg else 0, "max_degree": max(deg) if deg else 0, "simple": simple, "tree": tree,
            "bipartite": bipartite(g) is not None, "dag": g.directed and topological(g) is not None,
            "diameter": diameter(g)[0], "total_weight": sum(w for _, _, w in g.edges)}


# ---------------- a uniform run interface for the GUI ----------------
class Result:
    def __init__(self, text, verts=(), edges=(), colors=None):
        self.text, self.verts, self.edges, self.colors = text, set(verts), set(edges), colors


def _path_result(name, g, prev, dist, s, t):
    p = path_to(prev, t)
    if p is None:
        return Result("%s: vertex %d is not reachable from %d." % (name, t, s))
    return Result("%s from %d to %d: distance %s\nPath: %s" % (name, s, t, dist[t], " -> ".join(map(str, p[0]))), p[0], p[1])


def run(name, g, s=0, t=None):
    t = g.n - 1 if t is None else t
    if name != "Components" and not (0 <= s < g.n and 0 <= t < g.n):
        raise ValueError("source and target must be between 0 and %d" % (g.n - 1))
    if name == "BFS shortest path":
        d, p = bfs(g, s)
        return _path_result(name, g, p, d, s, t)
    if name == "Dijkstra":
        d, p = dijkstra(g, s)
        return _path_result(name, g, p, d, s, t)
    if name == "Bellman-Ford":
        d, p, neg = bellman_ford(g, s)
        if neg:
            return Result("A negative cycle is reachable from %d, so shortest paths are undefined." % s)
        return _path_result(name, g, p, d, s, t)
    if name == "All-pairs distances":
        m = floyd(g)
        rows = ["     " + " ".join("%4d" % j for j in range(g.n))]
        rows += ["%4d " % i + " ".join("%4s" % ("-" if x == float("inf") else x) for x in r) for i, r in enumerate(m)]
        return Result("\n".join(rows))
    if name == "Minimum spanning tree":
        total, ch = kruskal(g)
        return Result("Total weight %d using %d edges (%d component(s))." % (total, len(ch), len(components(g))), edges=ch)
    if name == "Maximum flow":
        if s == t:
            raise ValueError("source and target must differ")
        v, per, cut = max_flow(g, s, t)
        crossing = [i for i, (a, b, _) in enumerate(g.edges) if (a in cut) != (b in cut)]
        return Result("Max flow from %d to %d = %d\nMin cut source side: %s" % (s, t, v, sorted(cut)), cut, crossing)
    if name == "Strongly connected components":
        comps = scc(g)
        colors = {v: i for i, c in enumerate(comps) for v in c}
        return Result("%d component(s):\n%s" % (len(comps), "\n".join(map(str, comps))), colors=colors)
    if name == "Components":
        comps = components(g)
        return Result("%d component(s):\n%s" % (len(comps), "\n".join(map(str, comps))), colors={v: i for i, c in enumerate(comps) for v in c})
    if name == "Bridges and cut vertices":
        br, art = bridges(g)
        return Result("Bridges: %s\nCut vertices: %s" % ([g.edges[i][:2] for i in br], art), art, br)
    if name == "Topological order":
        order = topological(g)
        return Result("Order: %s" % order if order is not None else "The graph has a cycle, so no order exists.")
    if name == "Bipartite check":
        col = bipartite(g)
        if col is None:
            return Result("Not bipartite: there is an odd cycle.")
        return Result("Bipartite.\nSide A: %s\nSide B: %s" % ([i for i, c in enumerate(col) if c == 0], [i for i, c in enumerate(col) if c == 1]),
                      colors=dict(enumerate(col)))
    if name == "Maximum matching":
        m = max_matching(g)
        return Result("Matching of size %d: %s" % (len(m), [g.edges[i][:2] for i in m]), edges=m)
    if name == "Euler trail":
        tr = euler(g)
        return Result("Trail: %s" % " -> ".join(map(str, tr)) if tr else "No Euler trail exists.", verts=tr or ())
    if name == "Graph colouring":
        col = greedy_coloring(g)
        return Result("%d colours used (DSatur, an upper bound)." % (max(col) + 1 if col else 0), colors=dict(enumerate(col)))
    if name == "Diameter":
        d, a, b = diameter(g)
        return Result("Diameter %d hops, between %d and %d." % (d, a, b), (a, b))
    raise ValueError("unknown algorithm %r" % name)


ALGORITHMS = ["BFS shortest path", "Dijkstra", "Bellman-Ford", "All-pairs distances", "Minimum spanning tree", "Maximum flow",
              "Components", "Strongly connected components", "Bridges and cut vertices", "Topological order", "Bipartite check",
              "Maximum matching", "Euler trail", "Graph colouring", "Diameter"]
GENERATORS = ["Random", "Tree", "Path", "Cycle", "Complete", "Grid", "Bipartite", "DAG"]

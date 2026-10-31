import itertools
import os
import random
import shutil
import tempfile
import tkinter as tk
import unittest
from unittest import mock

from graph_workbench import app as A
from graph_workbench import appkit as ak
from graph_workbench import graphs as gr


def rand_graph(rng, n, m, directed=False, lo=1, hi=9):
    return gr.Graph(n, [(rng.randrange(n), rng.randrange(n), rng.randint(lo, hi)) for _ in range(m)], directed)


class TestFormats(unittest.TestCase):
    def test_parse_dump_roundtrip(self):
        g = gr.parse("3 2\n1 2 5\n2 3\n")
        self.assertEqual((g.n, g.edges), (3, [(0, 1, 5), (1, 2, 1)]))
        again = gr.parse(gr.dump(g), base=1)
        self.assertEqual(again.edges, g.edges)
        self.assertEqual(gr.parse("3 1\n0 2\n").edges, [(0, 2, 1)])
        for bad in ("", "x y\n", "2 1\n1 5\n"):
            with self.assertRaises(ValueError):
                gr.parse(bad)

    def test_matrix_json_dot(self):
        g = gr.parse_matrix("0 3\n0 0\n")
        self.assertEqual(g.edges, [(0, 1, 3)])
        self.assertEqual(gr.to_matrix(gr.Graph(2, [(0, 1, 3)])), "0 3\n3 0\n")
        with self.assertRaises(ValueError):
            gr.parse_matrix("0 1\n0\n")
        g = gr.Graph(2, [(0, 1, 4)], True, [(0.1, 0.2), (0.3, 0.4)])
        back = gr.Graph.from_json(g.to_json())
        self.assertEqual((back.n, back.directed, [tuple(e) for e in back.edges]), (2, True, [(0, 1, 4)]))
        self.assertIn("->", gr.to_dot(g))

    def test_generators(self):
        for kind in gr.GENERATORS:
            g = gr.generate(kind, 12, seed=1)
            self.assertGreater(g.n, 0, kind)
            for u, v, _ in g.edges:
                self.assertTrue(0 <= u < g.n and 0 <= v < g.n, kind)
        self.assertTrue(gr.properties(gr.generate("Tree", 20, seed=2))["tree"])
        self.assertTrue(gr.properties(gr.generate("Bipartite", 12, seed=2))["bipartite"])
        self.assertTrue(gr.properties(gr.generate("DAG", 12, seed=2))["dag"])
        self.assertEqual(len(gr.generate("Complete", 5).edges), 10)
        self.assertEqual(gr.generate("Grid", 16).n, 16)
        with self.assertRaises(ValueError):
            gr.generate("Star", 4)

    def test_remove_vertex_renumbers(self):
        g = gr.Graph(3, [(0, 1, 1), (1, 2, 2), (0, 2, 3)], pos=gr.circle(3))
        g.remove_vertex(1)
        self.assertEqual((g.n, g.edges), (2, [(0, 1, 3)]))
        self.assertEqual(len(g.pos), 2)

    def test_force_is_bounded_and_repeatable(self):
        g = gr.generate("Random", 12, seed=1)
        a = gr.force(g, 60)
        self.assertEqual(a, gr.force(g, 60))
        self.assertTrue(all(0 <= x <= 1 and 0 <= y <= 1 for x, y in a))


class TestAgainstBruteForce(unittest.TestCase):
    def test_shortest_paths(self):
        rng = random.Random(1)
        for i in range(120):
            g = rand_graph(rng, rng.randint(2, 9), rng.randint(1, 20), i % 2 == 0)
            m = gr.floyd(g)
            d, p = gr.dijkstra(g, 0)
            b, _, neg = gr.bellman_ford(g, 0)
            self.assertFalse(neg)
            for t in range(g.n):
                want = m[0][t]
                self.assertEqual(d.get(t, float("inf")), want)
                self.assertEqual(b.get(t, float("inf")), want)
                if t in d:
                    verts, edges = gr.path_to(p, t)
                    self.assertEqual((verts[0], verts[-1]), (0, t))
                    self.assertEqual(sum(g.edges[e][2] for e in edges), want)

    def test_negative_edges(self):
        g = gr.Graph(3, [(0, 1, 4), (1, 2, -2), (0, 2, 5)], True)
        self.assertEqual(gr.bellman_ford(g, 0)[0][2], 2)
        with self.assertRaises(ValueError):
            gr.dijkstra(g, 0)
        cyc = gr.Graph(3, [(0, 1, 1), (1, 2, -3), (2, 1, 1)], True)
        self.assertTrue(gr.bellman_ford(cyc, 0)[2])
        self.assertIn("negative cycle", gr.run("Bellman-Ford", cyc, 0, 2).text)

    def test_mst(self):
        rng = random.Random(2)
        for _ in range(80):
            n = rng.randint(2, 6)
            g = rand_graph(rng, n, rng.randint(n, 10))
            comps = len(gr.components(g))
            best = None
            for sub in itertools.combinations(range(len(g.edges)), n - comps):
                h = gr.Graph(n, [g.edges[i] for i in sub])
                if len(gr.components(h)) == comps:
                    w = sum(g.edges[i][2] for i in sub)
                    best = w if best is None else min(best, w)
            self.assertEqual(gr.kruskal(g)[0], best)
            if comps == 1:
                self.assertEqual(gr.prim(g)[0], best)

    def test_max_flow_equals_min_cut(self):
        rng = random.Random(3)
        for i in range(120):
            n = rng.randint(2, 7)
            g = rand_graph(rng, n, rng.randint(1, 14), i % 2 == 0)
            g.edges = [e for e in g.edges if e[0] != e[1]]
            s, t = 0, n - 1
            best = None
            others = list(range(1, n - 1))
            for mask in range(1 << len(others)):
                side = {0} | {others[k] for k in range(len(others)) if mask >> k & 1}
                cut = 0
                for u, v, w in g.edges:
                    if g.directed:
                        cut += w if u in side and v not in side else 0
                    else:
                        cut += w if (u in side) != (v in side) else 0
                best = cut if best is None else min(best, cut)
            flow, per, cutset = gr.max_flow(g, s, t)
            self.assertEqual(flow, best)
            self.assertIn(s, cutset)
            self.assertNotIn(t, cutset)
            for f, e in zip(per, g.edges):
                self.assertLessEqual(f, e[2])

    def test_scc_matches_reachability(self):
        rng = random.Random(4)
        for _ in range(120):
            g = rand_graph(rng, rng.randint(1, 8), rng.randint(0, 14), True)
            reach = gr.floyd(g)
            for comp in gr.scc(g):
                for a in comp:
                    for b in comp:
                        self.assertLess(reach[a][b], float("inf"))
            comp_of = {v: i for i, c in enumerate(gr.scc(g)) for v in c}
            self.assertEqual(sorted(comp_of), list(range(g.n)))
            for a in range(g.n):
                for b in range(g.n):
                    if reach[a][b] < float("inf") and reach[b][a] < float("inf"):
                        self.assertEqual(comp_of[a], comp_of[b])

    def test_scc_deep_path_is_iterative(self):
        n = 30000
        g = gr.Graph(n, [(i, i + 1, 1) for i in range(n - 1)], True)
        self.assertEqual(len(gr.scc(g)), n)

    def test_bridges_and_cut_vertices(self):
        rng = random.Random(5)
        for _ in range(120):
            n = rng.randint(2, 8)
            g = rand_graph(rng, n, rng.randint(1, 12))
            g.edges = [e for e in g.edges if e[0] != e[1]]
            base = len(gr.components(g))
            want_b = [i for i in range(len(g.edges)) if len(gr.components(gr.Graph(n, g.edges[:i] + g.edges[i + 1:]))) > base]
            want_a = []
            for v in range(n):
                rest = gr.Graph(n, [e for e in g.edges if v not in e[:2]])
                isolated = 0 if any(v in e[:2] for e in g.edges) else 1
                if len(gr.components(rest)) - 1 > base - isolated:
                    want_a.append(v)
            br, art = gr.bridges(g)
            self.assertEqual(br, want_b)
            self.assertEqual(art, want_a)

    def test_matching(self):
        rng = random.Random(6)
        for _ in range(100):
            left, right = rng.randint(1, 5), rng.randint(1, 5)
            edges = [(i, left + j, 1) for i in range(left) for j in range(right) if rng.random() < 0.5]
            g = gr.Graph(left + right, edges)
            best = 0
            for k in range(len(edges), 0, -1):
                if any(len({x for e in c for x in e[:2]}) == 2 * k for c in itertools.combinations(edges, k)):
                    best = k
                    break
            m = gr.max_matching(g)
            self.assertEqual(len(m), best)
            used = [x for i in m for x in g.edges[i][:2]]
            self.assertEqual(len(used), len(set(used)))
        with self.assertRaises(ValueError):
            gr.max_matching(gr.Graph(3, [(0, 1, 1), (1, 2, 1), (2, 0, 1)]))

    def test_euler(self):
        tr = gr.euler(gr.Graph(4, [(0, 1, 1), (1, 2, 1), (2, 0, 1), (0, 3, 1)]))
        self.assertEqual(len(tr), 5)
        self.assertIsNone(gr.euler(gr.Graph(4, [(0, 1, 1), (0, 2, 1), (0, 3, 1)])))
        self.assertIsNone(gr.euler(gr.Graph(4, [(0, 1, 1), (2, 3, 1)])))        # disconnected
        d = gr.euler(gr.Graph(3, [(0, 1, 1), (1, 2, 1), (2, 0, 1)], True))
        self.assertEqual(d[0], d[-1])
        rng = random.Random(7)
        for _ in range(60):
            g = rand_graph(rng, 5, 7)
            t = gr.euler(g)
            if t:
                pairs = sorted(tuple(sorted(p)) for p in zip(t, t[1:]))
                self.assertEqual(pairs, sorted(tuple(sorted(e[:2])) for e in g.edges))

    def test_others(self):
        self.assertIsNone(gr.bipartite(gr.Graph(3, [(0, 1, 1), (1, 2, 1), (2, 0, 1)])))
        self.assertEqual(gr.topological(gr.Graph(3, [(2, 1, 1), (1, 0, 1)], True)), [2, 1, 0])
        self.assertIsNone(gr.topological(gr.Graph(2, [(0, 1, 1), (1, 0, 1)], True)))
        with self.assertRaises(ValueError):
            gr.topological(gr.Graph(2, [(0, 1, 1)]))
        rng = random.Random(8)
        for _ in range(60):
            g = rand_graph(rng, 7, 12)
            g.edges = [e for e in g.edges if e[0] != e[1]]
            col = gr.greedy_coloring(g)
            self.assertTrue(all(col[u] != col[v] for u, v, _ in g.edges))
        self.assertEqual(gr.diameter(gr.generate("Path", 6))[0], 5)

    def test_run_interface(self):
        g = gr.generate("Random", 8, 12, seed=2)
        for name in gr.ALGORITHMS:
            try:
                r = gr.run(name, g, 0, 7)
            except ValueError as exc:
                self.assertTrue("directed" in str(exc) or "bipartite" in str(exc), name)
                continue
            self.assertTrue(r.text, name)
        with self.assertRaises(ValueError):
            gr.run("Dijkstra", g, 0, 99)


class TestGui(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.store = ak.Store(A.SCHEMA, os.path.join(self.dir, "t.sqlite3"), A.APP.APP_NAME)
        A.sample(self.store)
        try:
            self.app = A.APP(self.store)
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.errors = []
        self.app.report_callback_exception = lambda e, v, t: self.errors.append(repr(v))
        self.app.update()

    def tearDown(self):
        self.store.close()
        self.app.destroy()
        shutil.rmtree(self.dir, ignore_errors=True)
        self.assertEqual(self.errors, [])

    def test_every_screen_in_both_themes(self):
        for theme in ("Dark", "Light"):
            self.app.set_theme(theme)
            for t in self.app.titles():
                self.app.navigate(t)
                self.app.update()

    def test_mouse_editing(self):
        w = self.app.views["Workbench"]
        w.clear()
        b = w.board
        self.app.update()
        ev = lambda x, y, state=0: type("E", (), {"x": x, "y": y, "state": state})()
        for x, y in ((100, 100), (300, 100)):
            b.press(ev(x, y))
            b.release(ev(x, y))
        self.assertEqual(w.g.n, 2)
        b.press(ev(100, 100))
        b.motion(ev(200, 100))
        with mock.patch("tkinter.simpledialog.askinteger", return_value=7):
            b.release(ev(300, 100))
        self.assertEqual(w.g.edges, [(0, 1, 7)])
        b.press(ev(100, 100, 1))
        b.motion(ev(150, 180, 1))
        b.release(ev(150, 180, 1))
        self.assertEqual(b.vertex_at(150, 180), 0)
        b.context(ev(150, 180))
        self.assertEqual((w.g.n, w.g.edges), (1, []))

    def test_run_every_algorithm_from_screen(self):
        w = self.app.views["Workbench"]
        for name in gr.ALGORITHMS:
            w.algo.set(name)
            w.run()
            self.assertTrue(ak.get_text(w.output).strip(), name)
            self.app.update_idletasks()

    def test_import_export_and_save(self):
        self.app.navigate("Import and export")
        f = self.app.views["Import and export"]
        ak.set_text(f.text, "3 2\n1 2 4\n2 3 1\n")
        f.load()
        self.assertEqual(self.app.current, "Workbench")
        self.assertEqual(self.app.views["Workbench"].g.edges, [(0, 1, 4), (1, 2, 1)])
        self.app.navigate("Import and export")
        self.assertIn("1 2 4", ak.get_text(f.text))
        self.app.navigate("Saved graphs")
        s = self.app.views["Saved graphs"]
        s.save_current("Mine")
        self.assertEqual(self.store.list("graph")[0]["name"], "Mine")
        s.view.select(self.store.list("graph")[0]["id"])
        s.open()
        self.assertEqual(len(self.app.views["Workbench"].g.edges), 2)
        self.app.navigate("Properties")
        self.app.update()


if __name__ == "__main__":
    unittest.main()

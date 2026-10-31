"""Graph Workbench desktop program."""
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import appkit as ak
from . import graphs as gr
from .appkit import Entity, Field, entities

SCHEMA = entities(
    Entity("graph", "Graph", "Saved graphs", "name", [
        Field("name", "Name", required=True, list_col=True, width=30),
        Field("vertices", "Vertices", "int", list_col=True, width=8),
        Field("edges", "Edges", "int", list_col=True, width=8),
        Field("directed", "Directed", "bool", list_col=True, width=8),
        Field("day", "Saved", "date", list_col=True, width=11),
        Field("notes", "Notes", "long"),
        Field("data", "Data", "long"),
    ], "id DESC"),
)
PALETTE = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1", "#76b7b2", "#edc948", "#9c755f"]


def sample(store):
    for name, g in (("Sample weighted network", gr.generate("Random", 9, 14, seed=3)),
                    ("Sample flow network", gr.generate("DAG", 7, 12, seed=4)),
                    ("Sample bipartite graph", gr.generate("Bipartite", 10, seed=5)),
                    ("Sample grid", gr.generate("Grid", 16, seed=6))):
        if name != "Sample grid":
            g.pos = gr.force(g, 120, 2)
        store.insert("graph", name=name, vertices=g.n, edges=len(g.edges), directed=1 if g.directed else 0, day=ak.today(), data=g.to_json())


class Board(tk.Canvas):
    """Mouse editor: click empty space to add a vertex, drag between vertices to add an edge, drag a vertex to move it."""

    def __init__(self, parent, app, on_change):
        super().__init__(parent, bg=app.colors["panel"], highlightthickness=0)
        self.app, self.on_change = app, on_change
        self.g, self.result = gr.Graph(), None
        self.mode = "Edit"
        self.drag_from, self.pointer, self.moved = None, None, False
        self.bind("<Configure>", lambda e: self.draw())
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<B1-Motion>", self.motion)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Button-3>", self.context)

    def size(self):
        return max(self.winfo_width(), 200), max(self.winfo_height(), 200)

    def xy(self, i):
        w, h = self.size()
        return self.g.pos[i][0] * w, self.g.pos[i][1] * h

    def vertex_at(self, x, y):
        r = 18 * self.app.scale
        for i in range(self.g.n):
            a, b = self.xy(i)
            if (a - x) ** 2 + (b - y) ** 2 <= r * r:
                return i
        return None

    def edge_at(self, x, y):
        for i, (u, v, _) in enumerate(self.g.edges):
            a, b = self.xy(u), self.xy(v)
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = dx * dx + dy * dy or 1
            t = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / length))
            if (a[0] + t * dx - x) ** 2 + (a[1] + t * dy - y) ** 2 < (8 * self.app.scale) ** 2:
                return i
        return None

    def press(self, e):
        self.drag_from = self.vertex_at(e.x, e.y)
        self.moved = False
        self.pointer = (e.x, e.y)
        self.shift = bool(e.state & 1)

    def motion(self, e):
        self.pointer = (e.x, e.y)
        self.moved = True
        if self.drag_from is not None and self.shift:         # shift + drag moves a vertex
            w, h = self.size()
            self.g.pos[self.drag_from] = (min(0.98, max(0.02, e.x / w)), min(0.98, max(0.02, e.y / h)))
        self.draw()

    def release(self, e):
        w, h = self.size()
        target = self.vertex_at(e.x, e.y)
        if self.drag_from is None and not self.moved:
            self.g.add_vertex(e.x / w, e.y / h)
            self.changed()
        elif self.drag_from is not None and not self.shift and target is not None and self.moved:
            weight = simpledialog.askinteger("Edge weight", "Weight of edge %d - %d:" % (self.drag_from, target), parent=self, initialvalue=1)
            if weight is not None:
                self.g.edges.append((self.drag_from, target, weight))
                self.changed()
        self.drag_from, self.pointer = None, None
        self.draw()

    def context(self, e):
        v = self.vertex_at(e.x, e.y)
        if v is not None:
            self.g.remove_vertex(v)
            self.changed()
            return
        i = self.edge_at(e.x, e.y)
        if i is not None:
            self.g.edges.pop(i)
            self.changed()

    def changed(self):
        self.result = None
        self.on_change()
        self.draw()

    def draw(self):
        self.delete("all")
        c, s, g = self.app.colors, self.app.scale, self.g
        if len(g.pos) < g.n:
            g.pos = gr.circle(g.n)
        if g.n == 0:
            self.create_text(*(x / 2 for x in self.size()), text="Click to add vertices, drag between them to add edges,\n"
                             "or generate a graph on the right.", fill=c["muted"], justify="center")
        res = self.result
        for i, (u, v, w) in enumerate(g.edges):
            a, b = self.xy(u), self.xy(v)
            on = res is not None and i in res.edges
            col, width = (c["danger"], 3 * s) if on else (c["muted"], 1.5 * s)
            if u == v:
                self.create_oval(a[0] - 12 * s, a[1] - 34 * s, a[0] + 12 * s, a[1] - 10 * s, outline=col, width=width)
                continue
            d = max(1.0, ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** 0.5)
            ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
            r = 16 * s
            self.create_line(a[0] + ux * r, a[1] + uy * r, b[0] - ux * r, b[1] - uy * r, fill=col, width=width,
                             arrow="last" if g.directed else "none", arrowshape=(10 * s, 12 * s, 4 * s))
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            self.create_rectangle(mx - 9 * s, my - 7 * s, mx + 9 * s, my + 7 * s, fill=c["panel"], outline="")
            self.create_text(mx, my, text=str(w), fill=c["ink"], font=(ak.FONT, 9))
        if self.drag_from is not None and self.pointer and self.moved and not self.shift:
            self.create_line(*self.xy(self.drag_from), *self.pointer, fill=c["accent"], dash=(4, 3))
        r = 16 * s
        for i in range(g.n):
            x, y = self.xy(i)
            fill = c["sel"]
            ink = c["sel_ink"]
            if res is not None and res.colors is not None and i in res.colors:
                fill, ink = PALETTE[res.colors[i] % len(PALETTE)], "#ffffff"
            elif res is not None and i in res.verts:
                fill, ink = c["danger"], "#ffffff"
            self.create_oval(x - r, y - r, x + r, y + r, fill=fill, outline=c["accent"], width=1.5)
            self.create_text(x, y, text=str(i), fill=ink, font=(ak.FONT, 10, "bold"))


class Workbench(ttk.Frame):
    title = "Workbench"

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        pane = ttk.PanedWindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True)
        left, right = ttk.Frame(pane), ttk.Frame(pane)
        pane.add(left, weight=3)
        pane.add(right, weight=1)
        pane.bind("<Map>", lambda e: pane.after_idle(lambda: pane.sashpos(0, int(pane.winfo_width() * 0.7))))
        self.board = Board(left, app, self.changed)
        self.board.pack(fill="both", expand=True)
        ttk.Label(left, text="Click: new vertex.  Drag between vertices: new edge.  Shift + drag: move.  Right click: delete.",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        p = ak.panel(right, "Generate")
        p.pack(fill="x")
        self.kind, self.n_var, self.directed = tk.StringVar(value="Random"), tk.StringVar(value="9"), tk.IntVar()
        ak.labeled_combo(p, "Kind", self.kind, gr.GENERATORS, 14, style="PanelMuted.TLabel").pack(fill="x")
        ak.labeled_entry(p, "Vertices", self.n_var, style="PanelMuted.TLabel").pack(fill="x", pady=(4, 0))
        ttk.Checkbutton(p, text="Directed", variable=self.directed, command=self.flip).pack(anchor="w", pady=4)
        row = ttk.Frame(p, style="Panel.TFrame")
        row.pack(fill="x")
        ttk.Button(row, text="Generate", command=self.generate).pack(side="left")
        ttk.Button(row, text="Tidy", command=self.tidy).pack(side="left", padx=4)
        ttk.Button(row, text="Clear", command=self.clear).pack(side="left")
        q = ak.panel(right, "Run")
        q.pack(fill="both", expand=True, pady=(8, 0))
        self.algo, self.src, self.dst = tk.StringVar(value="Dijkstra"), tk.StringVar(value="0"), tk.StringVar()
        ak.labeled_combo(q, "Algorithm", self.algo, gr.ALGORITHMS, 26, self.run, "PanelMuted.TLabel").pack(fill="x")
        ends = ttk.Frame(q, style="Panel.TFrame")
        ends.pack(fill="x", pady=4)
        ak.labeled_entry(ends, "Source", self.src, 6, "PanelMuted.TLabel").pack(side="left")
        ak.labeled_entry(ends, "Target", self.dst, 6, "PanelMuted.TLabel").pack(side="left", padx=6)
        ttk.Button(ends, text="Run", style="Accent.TButton", command=self.run).pack(side="left", anchor="s")
        frame, self.output = ak.make_text(q, app.colors, height=8, mono=True)
        frame.pack(fill="both", expand=True, pady=(4, 0))
        self.name = None

    @property
    def g(self):
        return self.board.g

    def set_graph(self, g, name=None):
        self.board.g, self.board.result, self.name = g, None, name
        self.directed.set(1 if g.directed else 0)
        self.board.draw()
        self.changed()

    def changed(self):
        g = self.g
        self.app.status("%s%d vertices, %d edges" % ("%s: " % self.name if self.name else "", g.n, len(g.edges)))

    def flip(self):
        self.g.directed = bool(self.directed.get())
        self.board.result = None
        self.board.draw()

    def generate(self):
        try:
            n = int(self.n_var.get())
        except ValueError:
            messagebox.showerror("Generate", "Vertices must be a whole number.", parent=self)
            return
        if not 1 <= n <= 300:
            messagebox.showerror("Generate", "Use 1 to 300 vertices.", parent=self)
            return
        g = gr.generate(self.kind.get(), n, directed=bool(self.directed.get()))
        if self.kind.get() != "Grid" and n <= 60:
            g.pos = gr.force(g, 150)
        self.set_graph(g)

    def tidy(self):
        self.g.pos = gr.force(self.g, 150)
        self.board.draw()

    def clear(self):
        self.set_graph(gr.Graph(directed=bool(self.directed.get())))
        ak.set_text(self.output, "")

    def run(self):
        g = self.g
        if g.n == 0:
            return
        try:
            s = int(self.src.get() or 0)
            t = int(self.dst.get()) if self.dst.get().strip() else None
            res = gr.run(self.algo.get(), g, s, t)
        except ValueError as exc:
            ak.set_text(self.output, str(exc))
            return
        self.board.result = res
        self.board.draw()
        ak.set_text(self.output, res.text)

    def refresh(self):
        if self.g.n == 0:
            rows = self.app.store.list("graph")
            if rows:
                self.set_graph(gr.Graph.from_json(rows[0]["data"]), rows[0]["name"])
                self.run()


def current_graph(app):
    """The workbench graph, loading the latest saved one if this screen was opened first."""
    wb = app.view("Workbench")
    if wb.g.n == 0:
        wb.refresh()
    return wb.g


class Formats(ttk.Frame):
    title = "Import and export"

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        top = ttk.Frame(self)
        top.pack(fill="x", pady=(0, 6))
        self.fmt = tk.StringVar(value="Edge list, 1-based")
        ak.labeled_combo(top, "Format", self.fmt, ["Edge list, 1-based", "Edge list, 0-based", "Adjacency matrix", "Graphviz DOT"], 22, self.export).pack(side="left")
        self.directed = tk.IntVar()
        ttk.Checkbutton(top, text="Directed when importing", variable=self.directed, style="TCheckbutton").pack(side="left", padx=10, anchor="s")
        for text, cmd, st in (("Copy", self.copy, "TButton"), ("Save file", self.save_file, "TButton"), ("Open file", self.open_file, "TButton"),
                              ("Load into workbench", self.load, "Accent.TButton")):
            ttk.Button(top, text=text, style=st, command=cmd).pack(side="right", padx=(4, 0), anchor="s")
        frame, self.text = ak.make_text(self, app.colors, height=20, mono=True)
        frame.pack(fill="both", expand=True)

    def refresh(self):
        self.export()

    def export(self):
        g = current_graph(self.app)
        fmt = self.fmt.get()
        if fmt == "Adjacency matrix":
            text = gr.to_matrix(g)
        elif fmt == "Graphviz DOT":
            text = gr.to_dot(g)
        else:
            text = gr.dump(g, 0 if "0-based" in fmt else 1)
        ak.set_text(self.text, text)

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(ak.get_text(self.text))
        self.app.status("Copied")

    def save_file(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt", initialfile="graph.txt")
        if path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(ak.get_text(self.text))
            self.app.status("Saved " + path)

    def open_file(self):
        path = filedialog.askopenfilename(parent=self)
        if path:
            with open(path, encoding="utf-8", errors="replace") as fh:
                ak.set_text(self.text, fh.read())

    def parse(self):
        text, fmt = ak.get_text(self.text), self.fmt.get()
        directed = bool(self.directed.get())
        if fmt == "Adjacency matrix":
            return gr.parse_matrix(text, directed)
        if fmt == "Graphviz DOT":
            raise ValueError("DOT is export only")
        return gr.parse(text, directed, 0 if "0-based" in fmt else 1)

    def load(self):
        try:
            g = self.parse()
        except ValueError as exc:
            messagebox.showerror("Import", str(exc), parent=self)
            return
        if g.n <= 60:
            g.pos = gr.force(g, 150)
        self.app.view("Workbench").set_graph(g)
        self.app.navigate("Workbench")


class Properties(ttk.Frame):
    title = "Properties"

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.summary = ttk.Frame(self)
        self.summary.pack(fill="x", pady=(0, 8))
        cols = ttk.Frame(self)
        cols.pack(fill="both", expand=True)
        self.facts = ak.Table(cols, app, [("fact", "Property", 22), ("value", "Value", 16)])
        self.facts.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.degrees = ak.Table(cols, app, [("v", "Vertex", 8), ("deg", "Degree", 8)])
        self.degrees.pack(side="left", fill="both", expand=True)

    def refresh(self):
        g = current_graph(self.app)
        p = gr.properties(g)
        for w in self.summary.winfo_children():
            w.destroy()
        ak.tiles(self.summary, [("Vertices", str(p["vertices"]), ""), ("Edges", str(p["edges"]), "total weight %d" % p["total_weight"]),
                                ("Components", str(p["components"]), ""), ("Diameter", str(p["diameter"]), "hops")]).pack(fill="x")
        yes = lambda b: "Yes" if b else "No"
        self.facts.fill([["Directed", yes(g.directed)], ["Density", "%.3f" % p["density"]], ["Simple graph", yes(p["simple"])], ["Tree", yes(p["tree"])],
                         ["Bipartite", yes(p["bipartite"])], ["Directed acyclic", yes(p["dag"])], ["Minimum degree", p["min_degree"]],
                         ["Maximum degree", p["max_degree"]]])
        self.degrees.fill([[i, d] for i, d in enumerate(p["degrees"])])


class Saved(ttk.Frame):
    title = "Saved graphs"

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.view = ak.EntityView(self, app, "graph", skip=("data", "vertices", "edges", "day"),
                                  buttons=[("Open", self.open), ("Save current", self.save_current)])
        self.view.pack(fill="both", expand=True)
        self.refresh, self.commit = self.view.refresh, self.view.commit

    def open(self):
        if self.view.current:
            row = self.app.store.get("graph", self.view.current)
            self.app.view("Workbench").set_graph(gr.Graph.from_json(row["data"]), row["name"])
            self.app.navigate("Workbench")

    def save_current(self, name=None):
        g = self.app.view("Workbench").g
        name = name or simpledialog.askstring("Save graph", "Name:", parent=self)
        if name:
            self.app.store.insert("graph", name=name, vertices=g.n, edges=len(g.edges), directed=1 if g.directed else 0, day=ak.today(), data=g.to_json())
            self.refresh()


class APP(ak.BaseApp):
    APP_NAME, ACCENT = "Graph Workbench", "#0f766e"
    SCHEMA, SAMPLE = SCHEMA, staticmethod(sample)
    VIEWS = [Workbench, Properties, Formats, Saved, ak.DataView]


def main(argv=None):
    return ak.main(APP, argv)

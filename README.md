# Graph Workbench

A drawing board for graphs. Sketch a graph with the mouse, paste a contest input, or generate one, then run an
algorithm and see the answer on the picture.

**Editing:** click to add a vertex, drag between vertices to add an edge, Shift+drag to move, right-click to delete.
Tidy lays the graph out with a force simulation.

**Algorithms:** BFS, Dijkstra, Bellman-Ford with negative cycle detection, Floyd-Warshall, Kruskal minimum spanning
tree, Dinic maximum flow with minimum cut, connected and strongly connected components, bridges and cut vertices,
topological order, bipartite check, maximum bipartite matching, Euler trail, DSatur colouring and diameter.

**Formats:** `n m` edge lists (0-based or 1-based), adjacency matrices, and Graphviz DOT export. Paste a sample from a
problem statement to see what it looks like.

**Generators:** random, tree, path, cycle, complete, grid, bipartite and DAG. **Properties** shows density, degrees,
and whether the graph is a tree, bipartite or acyclic. Graphs can be saved by name.

`--demo` opens a temporary database with sample graphs.

## Download

Windows: get the `.exe` from [Releases](https://github.com/Apurba94/graph-workbench/releases/latest) and double-click it. No installation or Python is needed.
Windows may show a SmartScreen warning the first time because the program is not code-signed: choose *More info*, then *Run anyway*.

## From source

```bash
python -m graph_workbench
python -m unittest discover -s tests -t .
python build_exe.py
```

The tests compare the algorithms with brute force on hundreds of random graphs: shortest paths with Floyd-Warshall,
maximum flow with enumerated cuts, bridges and cut vertices by removing each one, and matching with subset search.

## Limits

DSatur gives an upper bound on the number of colours, not always the minimum. Very large graphs are slow to draw.

## License

MIT

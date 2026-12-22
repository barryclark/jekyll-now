---
layout: post
published: true
author:
- Maksim Levental
excerpt_separator: <!--more-->
title: The fourteen graph patterns that cover (almost) every LeetCode graph problem
tags: [algorithms, leetcode]
measure: 920px
render_with_liquid: false
---

<!--more-->

# Preliminaries: graph representations?

Most LeetCode graph problems hand you the graph in one of three forms:

1. **An edge list**: `edges = [[0, 1], [1, 2], ...]` (sometimes with weights `[u, v, w]`).
2. **An adjacency list**: `graph[i]` is the list of `i`'s neighbors (e.g., [785](https://leetcode.com/problems/is-graph-bipartite/)).
3. **A grid**: `grid[r][c]`, where each cell is a vertex and edges go to the 4 (sometimes 8) adjacent cells.

There's a fourth form which shows up in difficult DP problems: **no graph at all**, where the vertices are "states" and the edges are "moves" (more on that in [pattern 6](#state-space-bfs)).
Helpers for building the graph and getting grid neighbors:

```python
import heapq
from collections import defaultdict, deque

def build_graph(edges, directed=False):
    g = defaultdict(list)
    for u, v in edges:
        g[u].append(v)
        if not directed:
            g[v].append(u)
    return g

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

def grid_neighbors(grid, r, c):
    for dr, dc in DIRS:
        nr, nc = r + dr, c + dc
        if 0 <= nr < len(grid) and 0 <= nc < len(grid[0]):
            yield nr, nc
```

```cpp
// Headers used by the snippets in this post.
#include <algorithm>
#include <array>
#include <bit>
#include <climits>
#include <cstddef>
#include <deque>
#include <functional>
#include <numeric>
#include <optional>
#include <queue>
#include <unordered_set>
#include <utility>
#include <vector>

std::vector<std::vector<int>> build_graph(int n, const std::vector<std::vector<int>>& edges,
                                          bool directed = false) {
    std::vector<std::vector<int>> g(n);
    for (auto& e : edges) {
        g[e[0]].push_back(e[1]);
        if (!directed) g[e[1]].push_back(e[0]);
    }
    return g;
}

constexpr int DIRS[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};

// Calls f(nr, nc) for each in-bounds 4-neighbor of (r, c).
template <class Grid, class F>
void for_each_neighbor(const Grid& grid, int r, int c, F&& f) {
    for (auto [dr, dc] : DIRS) {
        int nr = r + dr, nc = c + dc;
        if (0 <= nr && nr < (int)grid.size() && 0 <= nc && nc < (int)grid[0].size()) f(nr, nc);
    }
}
```

Note that grid cells are just `(r, c)` tuples, which are hashable, so they go straight into sets and dicts.

# 1. BFS {#bfs}

**Tells**: "minimum number of steps", "shortest path", "nearest", "how many minutes until" - on an **unweighted** graph (or a grid where every move costs the same).

BFS explores vertices in order of their distance from the source(s), so the first time you reach a vertex you've reached it by a shortest path.

```python
def bfs(sources, neighbors):
    dist = {s: 0 for s in sources}
    q = deque(sources)
    while q:
        u = q.popleft()
        for v in neighbors(u):
            if v not in dist:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist
```

```cpp
std::vector<int> bfs(const std::vector<std::vector<int>>& g, const std::vector<int>& sources) {
    std::vector<int> dist(g.size(), -1);  // -1 = not visited
    std::queue<int> q;
    for (int s : sources) {
        dist[s] = 0;
        q.push(s);
    }
    while (!q.empty()) {
        int u = q.front();
        q.pop();
        for (int v : g[u]) {
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                q.push(v);
            }
        }
    }
    return dist;
}
```

Notice that `sources` is a list: **multi-source BFS** is the same algorithm, you just seed the queue with every source at distance 0.

**Gotchas**:
- **Mark visited when you enqueue, not when you dequeue.** If you mark on dequeue, the same vertex can be enqueued many times (once per neighbor that discovers it) and your "linear" BFS goes quadratic on grids. Here `dist` doubles as the visited set.
- Use `collections.deque`, not `list.pop(0)` (which is $$O(n)$$).
- "Distance from every cell to the nearest X" is multi-source BFS *from the X's*, not one BFS per cell.

**Problems**:
- [1091. Shortest Path in Binary Matrix](https://leetcode.com/problems/shortest-path-in-binary-matrix/) (8-directional neighbors)
- [994. Rotting Oranges](https://leetcode.com/problems/rotting-oranges/)
- [542. 01 Matrix](https://leetcode.com/problems/01-matrix/) (multi-source from all the zeros)
- [1926. Nearest Exit from Entrance in Maze](https://leetcode.com/problems/nearest-exit-from-entrance-in-maze/)
- [286. Walls and Gates](https://leetcode.com/problems/walls-and-gates/) 🔒

# 2. DFS / flood fill {#dfs}

**Tells**: "number of islands/provinces/groups", "is there a path", "can every node reach", "mark all cells connected to" - anything about **connectivity** where you don't care about distance.

When you don't need shortest paths, the order you explore in doesn't matter, and DFS is the simplest way to "paint" everything reachable from a vertex.
The canonical impl is "loop over all vertices; if not yet visited, start a new component and flood it":

```python
def count_components(nodes, neighbors):
    seen, count = set(), 0
    for s in nodes:
        if s in seen:
            continue
        count += 1
        seen.add(s)
        stack = [s]
        while stack:
            u = stack.pop()
            for v in neighbors(u):
                if v not in seen:
                    seen.add(v)
                    stack.append(v)
    return count
```

```cpp
int count_components(const std::vector<std::vector<int>>& g) {
    int n = g.size(), count = 0;
    std::vector<bool> seen(n);
    for (int s = 0; s < n; s++) {
        if (seen[s]) continue;
        count++;
        seen[s] = true;
        std::vector<int> stack = {s};
        while (!stack.empty()) {
            int u = stack.back();
            stack.pop_back();
            for (int v : g[u]) {
                if (!seen[v]) {
                    seen[v] = true;
                    stack.push_back(v);
                }
            }
        }
    }
    return count;
}
```

The other classic DFS application is **cycle detection in a directed graph**, which needs three colors instead of a boolean `seen`: white (unvisited), gray (on the current DFS path), black (fully explored).
A back edge to a gray vertex is a cycle:

```python
WHITE, GRAY, BLACK = 0, 1, 2

def has_cycle(n, g):
    color = [WHITE] * n

    def dfs(u):
        color[u] = GRAY
        for v in g[u]:
            if color[v] == GRAY:
                return True
            if color[v] == WHITE and dfs(v):
                return True
        color[u] = BLACK
        return False

    return any(color[u] == WHITE and dfs(u) for u in range(n))
```

```cpp
enum Color { WHITE, GRAY, BLACK };

bool has_cycle(const std::vector<std::vector<int>>& g) {
    int n = g.size();
    std::vector<Color> color(n, WHITE);

    auto dfs = [&](auto&& self, int u) -> bool {
        color[u] = GRAY;
        for (int v : g[u]) {
            if (color[v] == GRAY) return true;
            if (color[v] == WHITE && self(self, v)) return true;
        }
        color[u] = BLACK;
        return false;
    };

    for (int u = 0; u < n; u++)
        if (color[u] == WHITE && dfs(dfs, u)) return true;
    return false;
}
```

Can you do this with an explicit stack, like `count_components`?
Not naively. 
The flood-fill stack pops a vertex and pushes all of its neighbors at once, so there's no moment when you know a vertex's entire subtree is finished (and that's exactly when it needs to turn black).
The fix is to push each vertex together with an iterator over its neighbors, advance one neighbor at a time, and only blacken and pop the vertex when its iterator is exhausted (this is just simulating the recursive call stack, the gray vertices are exactly the ones currently on the stack):

```python
def has_cycle(n, g):
    color = [WHITE] * n
    for s in range(n):
        if color[s] != WHITE:
            continue
        color[s] = GRAY
        stack = [(s, iter(g[s]))]
        while stack:
            u, it = stack[-1]
            v = next(it, None)
            if v is None:  # all of u's neighbors explored
                color[u] = BLACK
                stack.pop()
            elif color[v] == GRAY:
                return True
            elif color[v] == WHITE:
                color[v] = GRAY
                stack.append((v, iter(g[v])))
    return False
```

```cpp
bool has_cycle(const std::vector<std::vector<int>>& g) {
    int n = g.size();
    std::vector<Color> color(n, WHITE);
    for (int s = 0; s < n; s++) {
        if (color[s] != WHITE) continue;
        color[s] = GRAY;
        // (vertex, index of its next neighbor to explore)
        std::vector<std::pair<int, std::size_t>> stack = {{s, 0}};
        while (!stack.empty()) {
            auto& [u, i] = stack.back();
            if (i == g[u].size()) {  // all of u's neighbors explored
                color[u] = BLACK;
                stack.pop_back();
                continue;
            }
            int v = g[u][i++];
            if (color[v] == GRAY) return true;
            if (color[v] == WHITE) {
                color[v] = GRAY;
                stack.push_back({v, 0});
            }
        }
    }
    return false;
}
```

**Gotchas**:
- In a directed graph, "I've seen this vertex before" is *not* a cycle - it might be a cross edge to an already-finished subtree. That's why you need gray vs black.
- If you write it recursively, add `sys.setrecursionlimit(10**6)` at the top.
- "Reverse the question" tricks are common: in [417](https://leetcode.com/problems/pacific-atlantic-water-flow/) flood *uphill* from each ocean and intersect; in [130](https://leetcode.com/problems/surrounded-regions/) flood from the border `O`s and flip everything else.

**Problems**:
- [200. Number of Islands](https://leetcode.com/problems/number-of-islands/)
- [695. Max Area of Island](https://leetcode.com/problems/max-area-of-island/)
- [133. Clone Graph](https://leetcode.com/problems/clone-graph/) (the `seen` set becomes an `old -> new` dict)
- [547. Number of Provinces](https://leetcode.com/problems/number-of-provinces/)
- [417. Pacific Atlantic Water Flow](https://leetcode.com/problems/pacific-atlantic-water-flow/)
- [130. Surrounded Regions](https://leetcode.com/problems/surrounded-regions/)

# 3. Topological sort {#topological-sort}

**Tells**: "prerequisites", "dependencies", "order of tasks/courses", "can all be finished", "build order" - a **directed** graph where edges mean "must come before".

A topological order exists iff the graph is a DAG (no cycles).
Kahn's algorithm is the version I'd reach for: repeatedly pull out vertices with no remaining incoming edges.

```python
def topo_sort(n, edges):
    g, indeg = defaultdict(list), [0] * n
    for u, v in edges:
        g[u].append(v)
        indeg[v] += 1
    q = deque(u for u in range(n) if indeg[u] == 0)
    order = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in g[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return order if len(order) == n else None  # None => cycle
```

```cpp
std::optional<std::vector<int>> topo_sort(int n, const std::vector<std::vector<int>>& edges) {
    std::vector<std::vector<int>> g(n);
    std::vector<int> indeg(n);
    for (auto& e : edges) {
        g[e[0]].push_back(e[1]);
        indeg[e[1]]++;
    }
    std::queue<int> q;
    for (int u = 0; u < n; u++)
        if (indeg[u] == 0) q.push(u);
    std::vector<int> order;
    while (!q.empty()) {
        int u = q.front();
        q.pop();
        order.push_back(u);
        for (int v : g[u])
            if (--indeg[v] == 0) q.push(v);
    }
    if ((int)order.size() != n) return std::nullopt;  // cycle
    return order;
}
```

The nice thing about Kahn's over the DFS-post-order version is that cycle detection is free (if you didn't emit all `n` vertices, the rest are stuck on a cycle), and it's iterative.
Also, if you process the queue level-by-level, the number of levels is the minimum number of "rounds" needed when independent tasks can run in parallel - that's [1136. Parallel Courses](https://leetcode.com/problems/parallel-courses/).

**Gotchas**:
- **Edge direction.** In Course Schedule, `prerequisites[i] = [a, b]` means "take `b` before `a`", i.e., the edge is `b -> a`. Getting this backwards gives you the reversed order, which still passes the "is it possible" version ([207](https://leetcode.com/problems/course-schedule/)) and then fails [210](https://leetcode.com/problems/course-schedule-ii/).
- [802. Find Eventual Safe States](https://leetcode.com/problems/find-eventual-safe-states/) is Kahn's on the *reversed* graph (peel off vertices with out-degree 0).
- In [269. Alien Dictionary](https://leetcode.com/problems/alien-dictionary/), building the graph is the hard part: compare adjacent words, the first differing character gives one edge, and `["abc", "ab"]` means the input is invalid.

**Problems**:
- [207. Course Schedule](https://leetcode.com/problems/course-schedule/)
- [210. Course Schedule II](https://leetcode.com/problems/course-schedule-ii/)
- [802. Find Eventual Safe States](https://leetcode.com/problems/find-eventual-safe-states/)
- [269. Alien Dictionary](https://leetcode.com/problems/alien-dictionary/) 🔒
- [1136. Parallel Courses](https://leetcode.com/problems/parallel-courses/) 🔒

# 4. Union-find (disjoint set union) {#union-find}

**Tells**: "connected components" where **edges arrive one at a time**, "which edge creates a cycle", "are these equivalent/merge these groups", "minimum operations to connect".

DFS can count components once, but union-find answers "are `a` and `b` connected?" *as you add edges*, in effectively constant time per operation.

```python
class DSU:
    def __init__(self, n):
        self.parent = list(range(n))
        self.size = [1] * n

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]  # path halving
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False  # already connected
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        return True
```

```cpp
struct DSU {
    std::vector<int> parent, size;

    DSU(int n) : parent(n), size(n, 1) { std::iota(parent.begin(), parent.end(), 0); }

    int find(int x) {
        while (parent[x] != x) {
            parent[x] = parent[parent[x]];  // path halving
            x = parent[x];
        }
        return x;
    }

    bool unite(int a, int b) {  // `union` is a keyword in C++
        a = find(a), b = find(b);
        if (a == b) return false;  // already connected
        if (size[a] < size[b]) std::swap(a, b);
        parent[b] = a;
        size[a] += size[b];
        return true;
    }
};
```

The return value of `union` is the whole point for half of these problems.
[684. Redundant Connection](https://leetcode.com/problems/redundant-connection/) is literally "return the first edge where `union` returns `False`".
[1319](https://leetcode.com/problems/number-of-operations-to-make-network-connected/) is "if there are fewer than `n - 1` cables, -1; otherwise, number of components minus one".
[990](https://leetcode.com/problems/satisfiability-of-equality-equations/) is "union every `==`, then check that no `!=` has both sides in the same set".

**Gotchas**:
- Without path compression *and* union by size/rank the tree can degenerate into a linked list. Either one alone is usually fine on LeetCode; both together give the famous inverse-Ackermann bound.
- Vertices that aren't integers (emails in [721. Accounts Merge](https://leetcode.com/problems/accounts-merge/)) - either map them to ids first or use a `dict` for `parent` with `parent.setdefault(x, x)` in `find`.
- Check whether the problem is 0- or 1-indexed. 684 is 1-indexed, so `DSU(n + 1)`.
- **Union-find can't delete, so run time backwards.** If the problem *removes* things and asks about connectivity after each removal, process the removals in reverse as additions. In [803. Bricks Falling When Hit](https://leetcode.com/problems/bricks-falling-when-hit/), apply all hits, union what's left (with a virtual "ceiling" vertex joined to the top row), then un-hit in reverse; the bricks that fell at step `i` are the growth of the ceiling's component when brick `i` comes back. [1970. Last Day Where You Can Still Cross](https://leetcode.com/problems/last-day-where-you-can-still-cross/) is the same idea: add land cells from the last day backwards, with virtual "top" and "bottom" vertices, until top and bottom connect.

**Problems**:
- [684. Redundant Connection](https://leetcode.com/problems/redundant-connection/)
- [721. Accounts Merge](https://leetcode.com/problems/accounts-merge/)
- [990. Satisfiability of Equality Equations](https://leetcode.com/problems/satisfiability-of-equality-equations/)
- [1319. Number of Operations to Make Network Connected](https://leetcode.com/problems/number-of-operations-to-make-network-connected/)
- [323. Number of Connected Components in an Undirected Graph](https://leetcode.com/problems/number-of-connected-components-in-an-undirected-graph/) 🔒
- [803. Bricks Falling When Hit](https://leetcode.com/problems/bricks-falling-when-hit/) (offline, reversed)
- [1970. Last Day Where You Can Still Cross](https://leetcode.com/problems/last-day-where-you-can-still-cross/) (offline, reversed)

# 5. Dijkstra {#dijkstra}

**Tells**: "shortest/cheapest/minimum time" on a graph with **non-negative edge weights** that aren't all equal.

Dijkstra is BFS where the queue is a priority queue keyed on distance-so-far.
Python's `heapq` has no decrease-key, so the standard move is "lazy deletion": push duplicates and skip the stale ones when they pop.

```python
def dijkstra(g, src):  # g[u] = [(v, w), ...]
    dist = {src: 0}
    pq = [(0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue  # stale entry
        for v, w in g[u]:
            nd = d + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                heapq.heappush(pq, (nd, v))
    return dist
```

```cpp
// g[u] = {(v, w), ...}
std::vector<long long> dijkstra(const std::vector<std::vector<std::pair<int, int>>>& g, int src) {
    std::vector<long long> dist(g.size(), LLONG_MAX);
    using Item = std::pair<long long, int>;                           // (distance, vertex)
    std::priority_queue<Item, std::vector<Item>, std::greater<>> pq;  // min-heap
    dist[src] = 0;
    pq.push({0, src});
    while (!pq.empty()) {
        auto [d, u] = pq.top();
        pq.pop();
        if (d > dist[u]) continue;  // stale entry
        for (auto [v, w] : g[u]) {
            long long nd = d + w;
            if (nd < dist[v]) {
                dist[v] = nd;
                pq.push({nd, v});
            }
        }
    }
    return dist;
}
```

[743. Network Delay Time](https://leetcode.com/problems/network-delay-time/) is just this plus `max(dist.values())`.

The interesting variants change what "path cost" means:
- **Minimax paths** ([1631](https://leetcode.com/problems/path-with-minimum-effort/), [778](https://leetcode.com/problems/swim-in-rising-water/)): the cost of a path is its *largest* edge, so replace `d + w` with `max(d, w)`. Dijkstra still works because `max` is monotone just like `+`[^monotone]. (Both are also solvable with binary search + BFS, or by adding edges in sorted order with union-find until source and target connect.)
- **Max-probability paths** ([1514](https://leetcode.com/problems/path-with-maximum-probability/)): the cost is a *product* of probabilities in $$[0, 1]$$, which you want to maximize. Use a max-heap (push `-p`) and `p * w` instead of `d + w`; since multiplying by something $$\le 1$$ never increases `p`, it's the same argument.

**Gotchas**:
- **Negative weights break Dijkstra.** Use Bellman-Ford ([pattern 9](#bellman-ford)).
- The `if d > dist[u]: continue` line is not optional for performance - without it you re-relax every stale entry.
- If you can stop at a specific target, return as soon as you *pop* it (not when you push it).
- **Extra state works here too.** Just like [pattern 6](#state-space-bfs), the "vertex" can be `(node, fuel_left)` or `(node, discounts_used)`; the heap holds `(cost, *state)` and `dist` is keyed on the full state.
- **Counting shortest paths** ([1976. Number of Ways to Arrive at Destination](https://leetcode.com/problems/number-of-ways-to-arrive-at-destination/)): keep a `ways` array next to `dist`. On a strict improvement, `ways[v] = ways[u]`; on a tie, `ways[v] += ways[u]`. This is correct because with positive weights, by the time `u` is popped, every vertex that can precede it on a shortest path has already been popped, so `ways[u]` is final:

  ```python
  if nd < dist[v]:
      dist[v], ways[v] = nd, ways[u]
      heapq.heappush(pq, (nd, v))
  elif nd == dist[v]:
      ways[v] = (ways[v] + ways[u]) % MOD
  ```

  ```cpp
  if (nd < dist[v]) {
      dist[v] = nd, ways[v] = ways[u];
      pq.push({nd, v});
  } else if (nd == dist[v]) {
      ways[v] = (ways[v] + ways[u]) % MOD;
  }
  ```

**Problems**:
- [743. Network Delay Time](https://leetcode.com/problems/network-delay-time/)
- [1631. Path With Minimum Effort](https://leetcode.com/problems/path-with-minimum-effort/)
- [1514. Path with Maximum Probability](https://leetcode.com/problems/path-with-maximum-probability/)
- [778. Swim in Rising Water](https://leetcode.com/problems/swim-in-rising-water/)
- [1976. Number of Ways to Arrive at Destination](https://leetcode.com/problems/number-of-ways-to-arrive-at-destination/)

# 6. Implicit graphs / state-space BFS {#state-space-bfs}

**Tells**: "minimum number of moves/transformations/mutations to get from X to Y", where X and Y are *not* nodes in a given graph but strings, board configurations, or tuples.

This is the pattern that's most often missed, because the problem statement never says "graph".
But if you can describe the problem as "here's a state, here are the legal moves, what's the fewest moves to the goal?", then states are vertices, moves are edges, and it's pattern 1.
The only new thing is that you generate neighbors on the fly instead of looking them up:

```python
def shortest(start, target, neighbors):
    if start == target:
        return 0
    seen, q = {start}, deque([(start, 0)])
    while q:
        u, d = q.popleft()
        for v in neighbors(u):
            if v == target:
                return d + 1
            if v not in seen:
                seen.add(v)
                q.append((v, d + 1))
    return -1
```

```cpp
template <class State, class Neighbors>  // neighbors(u) returns a vector<State>
int shortest(const State& start, const State& target, Neighbors&& neighbors) {
    if (start == target) return 0;
    std::unordered_set<State> seen = {start};
    std::queue<std::pair<State, int>> q;
    q.push({start, 0});
    while (!q.empty()) {
        auto [u, d] = q.front();
        q.pop();
        for (const State& v : neighbors(u)) {
            if (v == target) return d + 1;
            if (seen.insert(v).second) q.push({v, d + 1});
        }
    }
    return -1;
}
```

**Gotchas**:
- **The state has to capture everything that affects future moves.** In [1293](https://leetcode.com/problems/shortest-path-in-a-grid-with-obstacles-elimination/) the state isn't `(r, c)`, it's `(r, c, eliminations_left)` - two visits to the same cell with different budgets are different vertices.
- **"Visit all nodes" / "collect all keys" means the state includes a bitmask.** In [847. Shortest Path Visiting All Nodes](https://leetcode.com/problems/shortest-path-visiting-all-nodes/) the state is `(node, visited_mask)`, there are $$n \cdot 2^n$$ of them ($$n \le 12$$ is the giveaway), you start from every `(u, 1 << u)` at once (multi-source!), and you're done at the first state whose mask is `(1 << n) - 1`. [864. Shortest Path to Get All Keys](https://leetcode.com/problems/shortest-path-to-get-all-keys/) is `(r, c, keys_mask)`.
- States must be hashable: convert boards to tuples or strings ([773. Sliding Puzzle](https://leetcode.com/problems/sliding-puzzle/) flattens the 2x3 board into a 6-character string).
- Generating neighbors naively can be the bottleneck. In [127. Word Ladder](https://leetcode.com/problems/word-ladder/), comparing every pair of words is $$O(N^2 L)$$; instead bucket words by wildcard pattern (`"hot"` lives in buckets `"*ot"`, `"h*t"`, `"ho*"`) and neighbors are bucket-mates.
- When the state space is huge, **bidirectional BFS** (expand from both ends, always growing the smaller frontier) cuts the explored states roughly to the square root.

**Problems**:
- [127. Word Ladder](https://leetcode.com/problems/word-ladder/)
- [752. Open the Lock](https://leetcode.com/problems/open-the-lock/)
- [433. Minimum Genetic Mutation](https://leetcode.com/problems/minimum-genetic-mutation/)
- [773. Sliding Puzzle](https://leetcode.com/problems/sliding-puzzle/)
- [1293. Shortest Path in a Grid with Obstacles Elimination](https://leetcode.com/problems/shortest-path-in-a-grid-with-obstacles-elimination/)
- [847. Shortest Path Visiting All Nodes](https://leetcode.com/problems/shortest-path-visiting-all-nodes/)
- [864. Shortest Path to Get All Keys](https://leetcode.com/problems/shortest-path-to-get-all-keys/)

# 7. Bipartite check / 2-coloring {#bipartite}

**Tells**: "split into two groups such that no two X are in the same group", "dislikes", "is the graph bipartite".

A graph is bipartite iff you can 2-color it, iff it has no odd cycle.
To check, BFS (or DFS) and color each newly discovered vertex the opposite of its parent; if you ever see an edge between same-colored vertices, it's not bipartite.

```python
def is_bipartite(n, g):
    color = [-1] * n
    for s in range(n):
        if color[s] != -1:
            continue
        color[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            for v in g[u]:
                if color[v] == -1:
                    color[v] = color[u] ^ 1
                    q.append(v)
                elif color[v] == color[u]:
                    return False
    return True
```

```cpp
bool is_bipartite(const std::vector<std::vector<int>>& g) {
    int n = g.size();
    std::vector<int> color(n, -1);
    for (int s = 0; s < n; s++) {
        if (color[s] != -1) continue;
        color[s] = 0;
        std::queue<int> q;
        q.push(s);
        while (!q.empty()) {
            int u = q.front();
            q.pop();
            for (int v : g[u]) {
                if (color[v] == -1) {
                    color[v] = color[u] ^ 1;
                    q.push(v);
                } else if (color[v] == color[u]) {
                    return false;
                }
            }
        }
    }
    return true;
}
```

**Gotchas**:
- **The graph may be disconnected.** That's why there's an outer loop over all `s` - a single BFS from vertex 0 will miss components. This is the #1 way people fail [785](https://leetcode.com/problems/is-graph-bipartite/).
- [886. Possible Bipartition](https://leetcode.com/problems/possible-bipartition/) gives you an edge list and is 1-indexed; build the adjacency list first.
- Union-find also works: for every `u`, union all of `u`'s neighbors together, and fail if `u` ends up in the same set as any neighbor.

**Problems**:
- [785. Is Graph Bipartite?](https://leetcode.com/problems/is-graph-bipartite/)
- [886. Possible Bipartition](https://leetcode.com/problems/possible-bipartition/)

# 8. Minimum spanning tree {#mst}

**Tells**: "minimum cost to connect all", "every pair must be reachable", "cheapest network" - you're choosing a *subset* of weighted edges that connects everything.

Note the difference from shortest paths: Dijkstra minimizes the cost from one source to each vertex; an MST minimizes the *total* cost of the edges needed to connect everything.
**Kruskal's** algorithm is a two-liner once you have union-find from pattern 4: sort edges by weight, take each edge that doesn't create a cycle.

```python
def kruskal(n, edges):  # edges = [(w, u, v), ...]
    dsu, total, used = DSU(n), 0, 0
    for w, u, v in sorted(edges):
        if dsu.union(u, v):
            total += w
            used += 1
            if used == n - 1:
                break
    return total if used == n - 1 else -1  # -1 => disconnected
```

```cpp
long long kruskal(int n, std::vector<std::array<int, 3>> edges) {  // edges = {{w, u, v}, ...}
    std::sort(edges.begin(), edges.end());
    DSU dsu(n);
    long long total = 0;
    int used = 0;
    for (auto [w, u, v] : edges) {
        if (dsu.unite(u, v)) {
            total += w;
            if (++used == n - 1) break;
        }
    }
    return used == n - 1 ? total : -1;  // -1 => disconnected
}
```

**Prim's** algorithm grows a single tree from one vertex, always adding the cheapest edge leaving the tree.
For **dense** graphs - like [1584](https://leetcode.com/problems/min-cost-to-connect-all-points/), where every pair of points is an edge - the heap-free $$O(V^2)$$ version beats Kruskal's $$O(E \log E) = O(V^2 \log V)$$ and doesn't require materializing all $$V^2$$ edges:

```python
def prim_dense(n, cost):  # cost(i, j) -> weight
    in_tree = [False] * n
    best = [float("inf")] * n
    best[0], total = 0, 0
    for _ in range(n):
        u = min((i for i in range(n) if not in_tree[i]), key=best.__getitem__)
        in_tree[u] = True
        total += best[u]
        for v in range(n):
            if not in_tree[v]:
                best[v] = min(best[v], cost(u, v))
    return total
```

```cpp
template <class Cost>  // cost(i, j) -> weight
long long prim_dense(int n, Cost&& cost) {
    std::vector<bool> in_tree(n);
    std::vector<long long> best(n, LLONG_MAX);
    best[0] = 0;
    long long total = 0;
    for (int iter = 0; iter < n; iter++) {
        int u = -1;
        for (int i = 0; i < n; i++)
            if (!in_tree[i] && (u == -1 || best[i] < best[u])) u = i;
        in_tree[u] = true;
        total += best[u];
        for (int v = 0; v < n; v++)
            if (!in_tree[v]) best[v] = std::min(best[v], (long long)cost(u, v));
    }
    return total;
}
```

**Gotchas**:
- **The virtual node trick.** In [1168. Optimize Water Distribution](https://leetcode.com/problems/optimize-water-distribution-in-a-village/), each house can either dig a well (cost `wells[i]`) or pipe from a neighbor. Add a fake vertex 0 representing "the water table" with an edge of weight `wells[i]` to each house, and now it's a plain MST on `n + 1` vertices. This trick shows up a lot: whenever a vertex has an "intrinsic" cost, make it an edge to a super-source.
- If the graph might be disconnected ([1135](https://leetcode.com/problems/connecting-cities-with-minimum-cost/)), check `used == n - 1`.

**Problems**:
- [1584. Min Cost to Connect All Points](https://leetcode.com/problems/min-cost-to-connect-all-points/)
- [1135. Connecting Cities With Minimum Cost](https://leetcode.com/problems/connecting-cities-with-minimum-cost/) 🔒
- [1168. Optimize Water Distribution in a Village](https://leetcode.com/problems/optimize-water-distribution-in-a-village/) 🔒

# 9. Bellman-Ford {#bellman-ford}

**Tells**: "shortest path with **at most K edges/stops**", or negative edge weights, or "detect a negative cycle".

Bellman-Ford relaxes *every* edge, `n - 1` times.
After round `i`, `dist[v]` is at most the cost of the cheapest path to `v` using at most `i` edges - and that "at most `i` edges" property is exactly why it's the right tool for hop-limited problems, where Dijkstra is awkward.

```python
def bellman_ford(n, edges, src, max_edges=None):  # edges = [(u, v, w), ...]
    INF = float("inf")
    dist = [INF] * n
    dist[src] = 0
    for _ in range(n - 1 if max_edges is None else max_edges):
        prev = dist[:]
        changed = False
        for u, v, w in edges:
            if prev[u] + w < dist[v]:
                dist[v] = prev[u] + w
                changed = True
        if not changed:
            break
    return dist
```

```cpp
// edges = {{u, v, w}, ...}
std::vector<long long> bellman_ford(int n, const std::vector<std::vector<int>>& edges, int src,
                                    int max_edges = -1) {
    const long long INF = LLONG_MAX;
    std::vector<long long> dist(n, INF);
    dist[src] = 0;
    int rounds = max_edges == -1 ? n - 1 : max_edges;
    for (int r = 0; r < rounds; r++) {
        std::vector<long long> prev = dist;
        bool changed = false;
        for (auto& e : edges) {
            int u = e[0], v = e[1], w = e[2];
            if (prev[u] != INF && prev[u] + w < dist[v]) {  // INF + w would overflow
                dist[v] = prev[u] + w;
                changed = true;
            }
        }
        if (!changed) break;
    }
    return dist;
}
```

[787. Cheapest Flights Within K Stops](https://leetcode.com/problems/cheapest-flights-within-k-stops/) is `bellman_ford(n, flights, src, max_edges=k + 1)[dst]` (K stops = K + 1 flights).

**Gotchas**:
- **Relax from `prev`, not `dist`.** If you read from the array you're writing to, one round can chain several edges together (`a -> b` updates `dist[b]`, then `b -> c` reads the new `dist[b]` in the same round) and the "at most `i` edges" invariant breaks. For unlimited shortest paths that's harmless (it just converges faster), but for 787 it gives wrong answers.
- **Negative cycle detection**: run one more round after `n - 1`; if anything still relaxes, there's a negative cycle reachable from the source. LeetCode almost never asks for this, but interviewers do.
- Without the hop limit, 743 is also a Bellman-Ford problem - just slower than Dijkstra ($$O(VE)$$ vs $$O(E \log V)$$).

**Problems**:
- [787. Cheapest Flights Within K Stops](https://leetcode.com/problems/cheapest-flights-within-k-stops/)
- [743. Network Delay Time](https://leetcode.com/problems/network-delay-time/) (works, but use Dijkstra)

# 10. 0-1 BFS {#zero-one-bfs}

**Tells**: shortest path where every edge costs **either 0 or 1** - "minimum number of cells to modify/obstacles to remove/direction changes", where moving is free but some moves cost one.

You could run Dijkstra, but there's a neat trick that gets back to linear time.
Dijkstra's heap only ever contains distances `d` and `d + 1` (where `d` is the current minimum), so a heap is overkill: a deque suffices, as long as 0-cost edges go to the *front* (same distance as `u`) and 1-cost edges go to the *back*:

```python
def zero_one_bfs(src, neighbors):  # neighbors(u) yields (v, w) with w in {0, 1}
    dist = {src: 0}
    dq = deque([src])
    while dq:
        u = dq.popleft()
        for v, w in neighbors(u):
            nd = dist[u] + w
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                if w == 0:
                    dq.appendleft(v)
                else:
                    dq.append(v)
    return dist
```

```cpp
// g[u] = {(v, w), ...}, w in {0, 1}
std::vector<int> zero_one_bfs(const std::vector<std::vector<std::pair<int, int>>>& g, int src) {
    std::vector<int> dist(g.size(), INT_MAX);
    std::deque<int> dq;
    dist[src] = 0;
    dq.push_back(src);
    while (!dq.empty()) {
        int u = dq.front();
        dq.pop_front();
        for (auto [v, w] : g[u]) {
            if (dist[u] + w < dist[v]) {
                dist[v] = dist[u] + w;
                if (w == 0) dq.push_front(v);
                else dq.push_back(v);
            }
        }
    }
    return dist;
}
```

[1368](https://leetcode.com/problems/minimum-cost-to-make-at-least-one-valid-path-in-a-grid/) is the canonical example: following the arrow in a cell costs 0, moving in any of the other three directions costs 1 (you "changed the sign"):

```python
def min_cost(grid):
    m, n = len(grid), len(grid[0])
    arrows = {1: (0, 1), 2: (0, -1), 3: (1, 0), 4: (-1, 0)}

    def neighbors(u):
        r, c = u
        for sign, (dr, dc) in arrows.items():
            nr, nc = r + dr, c + dc
            if 0 <= nr < m and 0 <= nc < n:
                yield (nr, nc), int(grid[r][c] != sign)

    return zero_one_bfs((0, 0), neighbors)[(m - 1, n - 1)]
```

```cpp
int min_cost(const std::vector<std::vector<int>>& grid) {
    int m = grid.size(), n = grid[0].size();
    const int dr[4] = {0, 0, 1, -1}, dc[4] = {1, -1, 0, 0};  // signs 1..4: right, left, down, up
    std::vector<std::vector<std::pair<int, int>>> g(m * n);  // cell (r, c) is vertex r * n + c
    for (int r = 0; r < m; r++)
        for (int c = 0; c < n; c++)
            for (int k = 0; k < 4; k++) {
                int nr = r + dr[k], nc = c + dc[k];
                if (0 <= nr && nr < m && 0 <= nc && nc < n)
                    g[r * n + c].push_back({nr * n + nc, grid[r][c] != k + 1});
            }
    return zero_one_bfs(g, 0)[m * n - 1];
}
```

**Gotchas**:
- Unlike plain BFS, a vertex can be pushed more than once (first via a 1-edge, later improved via a 0-edge), so the check is `nd < dist[v]`, not `v not in dist`. That's the same relaxation as Dijkstra.
- [2290](https://leetcode.com/problems/minimum-obstacle-removal-to-reach-corner/): stepping onto an obstacle costs 1, onto empty costs 0 - the cost lives on the *destination* cell, i.e., `w = grid[nr][nc]`.
- [1824. Minimum Sideway Jumps](https://leetcode.com/problems/minimum-sideway-jumps/): state is `(position, lane)`; moving forward is 0, switching lanes is 1. (It also has a short DP solution.)

**Problems**:
- [1368. Minimum Cost to Make at Least One Valid Path in a Grid](https://leetcode.com/problems/minimum-cost-to-make-at-least-one-valid-path-in-a-grid/)
- [2290. Minimum Obstacle Removal to Reach Corner](https://leetcode.com/problems/minimum-obstacle-removal-to-reach-corner/)
- [1824. Minimum Sideway Jumps](https://leetcode.com/problems/minimum-sideway-jumps/)

# 11. DP on a DAG {#dag-dp}

**Tells**: "longest path", "maximum total time", "number of ways", "largest value along any path" - in a graph that's guaranteed (or required) to be acyclic: dependencies, strictly increasing moves, etc.

Longest path is NP-hard in general graphs, but on a DAG it's easy: process vertices in topological order, so that by the time you get to `v`, every path into `v` has already been accounted for.
It's literally Kahn's algorithm ([pattern 3](#topological-sort)) with one extra line:

```python
def heaviest_path(n, edges, weight):  # weight[v] = cost of vertex v
    g, indeg = defaultdict(list), [0] * n
    for u, v in edges:
        g[u].append(v)
        indeg[v] += 1
    best = weight[:]  # best[v] = heaviest path ending at v
    q = deque(u for u in range(n) if indeg[u] == 0)
    seen = 0
    while q:
        u = q.popleft()
        seen += 1
        for v in g[u]:
            best[v] = max(best[v], best[u] + weight[v])  # <- the DP
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return max(best) if seen == n else None  # None => cycle
```

```cpp
std::optional<long long> heaviest_path(int n, const std::vector<std::vector<int>>& edges,
                                       const std::vector<int>& weight) {
    std::vector<std::vector<int>> g(n);
    std::vector<int> indeg(n);
    for (auto& e : edges) {
        g[e[0]].push_back(e[1]);
        indeg[e[1]]++;
    }
    // best[v] = heaviest path ending at v
    std::vector<long long> best(weight.begin(), weight.end());
    std::queue<int> q;
    for (int u = 0; u < n; u++)
        if (indeg[u] == 0) q.push(u);
    int seen = 0;
    while (!q.empty()) {
        int u = q.front();
        q.pop();
        seen++;
        for (int v : g[u]) {
            best[v] = std::max(best[v], best[u] + weight[v]);  // <- the DP
            if (--indeg[v] == 0) q.push(v);
        }
    }
    if (seen != n) return std::nullopt;  // cycle
    return *std::max_element(best.begin(), best.end());
}
```

[2050. Parallel Courses III](https://leetcode.com/problems/parallel-courses-iii/) is exactly this (with `weight = time` and 1-indexed relations): the minimum time to finish everything, with unlimited parallelism, is the heaviest path.

When the DAG is implicit, the top-down version (memoized DFS) is usually less code, because recursion *is* a topological order.
In [329. Longest Increasing Path in a Matrix](https://leetcode.com/problems/longest-increasing-path-in-a-matrix/), "move to a strictly larger neighbor" can never cycle, so:

```python
from functools import cache

def longest_increasing_path(matrix):
    m, n = len(matrix), len(matrix[0])

    @cache
    def longest_from(r, c):
        best = 1
        for dr, dc in DIRS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < m and 0 <= nc < n and matrix[nr][nc] > matrix[r][c]:
                best = max(best, 1 + longest_from(nr, nc))
        return best

    return max(longest_from(r, c) for r in range(m) for c in range(n))
```

```cpp
int longest_increasing_path(const std::vector<std::vector<int>>& matrix) {
    int m = matrix.size(), n = matrix[0].size();
    std::vector<std::vector<int>> memo(m, std::vector<int>(n, 0));  // 0 = not computed yet

    auto longest_from = [&](auto&& self, int r, int c) -> int {
        if (memo[r][c]) return memo[r][c];
        int best = 1;
        for (auto [dr, dc] : DIRS) {
            int nr = r + dr, nc = c + dc;
            if (0 <= nr && nr < m && 0 <= nc && nc < n && matrix[nr][nc] > matrix[r][c])
                best = std::max(best, 1 + self(self, nr, nc));
        }
        return memo[r][c] = best;
    };

    int ans = 0;
    for (int r = 0; r < m; r++)
        for (int c = 0; c < n; c++) ans = std::max(ans, longest_from(longest_from, r, c));
    return ans;
}
```

**Gotchas**:
- **Swap `max`/`+` for whatever the problem wants.** Number of paths: `count[v] += count[u]`. Largest color count ([1857](https://leetcode.com/problems/largest-color-value-in-a-directed-graph/)): `best[v]` is a length-26 array and you take an elementwise max, then add 1 for `v`'s own color.
- The DP is only valid if there's no cycle - and Kahn's tells you for free (1857 requires returning -1 in that case).
- Memoized DFS is only correct when the "strictly increasing" (or similar) condition guarantees acyclicity. If cycles are possible, the cache will happily return a half-computed value.

**Problems**:
- [2050. Parallel Courses III](https://leetcode.com/problems/parallel-courses-iii/)
- [329. Longest Increasing Path in a Matrix](https://leetcode.com/problems/longest-increasing-path-in-a-matrix/)
- [1857. Largest Color Value in a Directed Graph](https://leetcode.com/problems/largest-color-value-in-a-directed-graph/)
- [2192. All Ancestors of a Node in a Directed Acyclic Graph](https://leetcode.com/problems/all-ancestors-of-a-node-in-a-directed-acyclic-graph/) (the DP value is a set)

# 12. Functional graphs (out-degree 1) {#functional-graphs}

**Tells**: the input is a single array `edges` or `nxt` where `edges[i]` is "the one node `i` points to" (or -1) - "favorite person", "next index", "jump by `nums[i]`".

When every vertex has exactly one outgoing edge, the graph has very rigid structure: each weakly connected component is **exactly one cycle with trees hanging into it** (like a "ρ").
That means you never need a general DFS: from any start, just follow the pointers, and you either fall off (-1) or end up going around a cycle.
To find all cycles in $$O(n)$$, walk from each unvisited vertex, stamping every vertex with "who started this walk" and "at which step":

```python
def cycle_lengths(nxt):  # nxt[u] = u's only successor, or -1
    n = len(nxt)
    owner, step = [-1] * n, [0] * n
    lengths = []
    for s in range(n):
        u, t = s, 0
        while u != -1 and owner[u] == -1:
            owner[u], step[u] = s, t
            u, t = nxt[u], t + 1
        if u != -1 and owner[u] == s:  # walked back into this walk => new cycle
            lengths.append(t - step[u])
    return lengths
```

```cpp
std::vector<int> cycle_lengths(const std::vector<int>& nxt) {  // nxt[u] = u's only successor, or -1
    int n = nxt.size();
    std::vector<int> owner(n, -1), step(n, 0), lengths;
    for (int s = 0; s < n; s++) {
        int u = s, t = 0;
        while (u != -1 && owner[u] == -1) {
            owner[u] = s, step[u] = t;
            u = nxt[u], t++;
        }
        if (u != -1 && owner[u] == s)  // walked back into this walk => new cycle
            lengths.push_back(t - step[u]);
    }
    return lengths;
}
```

If the walk runs into a vertex stamped by an *earlier* walk, it just joined an old tree or cycle and there's nothing new.
[2360. Longest Cycle in a Graph](https://leetcode.com/problems/longest-cycle-in-a-graph/) is `max(cycle_lengths(edges), default=-1)`.

The other famous member of this family is **Floyd's tortoise and hare**, which finds the cycle in $$O(1)$$ space.
In [287. Find the Duplicate Number](https://leetcode.com/problems/find-the-duplicate-number/), treat `i -> nums[i]` as a functional graph: the duplicate value is the vertex with two incoming edges, i.e., the entrance to the cycle:

```python
def find_duplicate(nums):
    slow = fast = 0
    while True:
        slow, fast = nums[slow], nums[nums[fast]]
        if slow == fast:
            break
    slow = 0  # restart one pointer; they meet at the cycle entrance
    while slow != fast:
        slow, fast = nums[slow], nums[fast]
    return slow
```

```cpp
int find_duplicate(const std::vector<int>& nums) {
    int slow = 0, fast = 0;
    do {
        slow = nums[slow];
        fast = nums[nums[fast]];
    } while (slow != fast);
    slow = 0;  // restart one pointer; they meet at the cycle entrance
    while (slow != fast) {
        slow = nums[slow];
        fast = nums[fast];
    }
    return slow;
}
```

**Gotchas**:
- [2127. Maximum Employees to Be Invited to a Meeting](https://leetcode.com/problems/maximum-employees-to-be-invited-to-a-meeting/) is the boss fight: the answer is the max of (a) the longest cycle of length ≥ 3 and (b) the sum, over all 2-cycles, of 2 + the longest tree chain into each endpoint. Peel the trees with Kahn's (in-degree) to get the chain lengths, then whatever is left is cycles.
- [457. Circular Array Loop](https://leetcode.com/problems/circular-array-loop/) adds conditions: a valid cycle must have length > 1 and all its steps in the same direction. Treat a step that breaks either rule as "falls off" (`nxt = -1`).
- If you're asked "where does `k` steps from `u` land?" for huge `k`, that's binary lifting from the [LCA section](#lca) - functional graphs are where `up[j][v]` tables come from.

**Problems**:
- [2360. Longest Cycle in a Graph](https://leetcode.com/problems/longest-cycle-in-a-graph/)
- [287. Find the Duplicate Number](https://leetcode.com/problems/find-the-duplicate-number/)
- [457. Circular Array Loop](https://leetcode.com/problems/circular-array-loop/)
- [2127. Maximum Employees to Be Invited to a Meeting](https://leetcode.com/problems/maximum-employees-to-be-invited-to-a-meeting/)

# 13. Trees as graphs: diameter, centers, rerooting {#trees}

**Tells**: "the input is a tree with `n` nodes and `n - 1` edges" plus "longest path", "minimum height when rooted at", "for every node, the sum of distances to all others".

A tree is a graph with no cycles, which means exactly one path between any two vertices; that makes several otherwise-hard questions easy.

**Diameter** (longest path): BFS from any vertex; the farthest vertex `a` is guaranteed to be an endpoint of some longest path; BFS again from `a`, and the farthest distance is the diameter.

```python
def tree_diameter(g, start=0):
    dist = bfs([start], lambda u: g[u])  # pattern 1's bfs
    a = max(dist, key=dist.get)
    dist = bfs([a], lambda u: g[u])
    return max(dist.values())
```

```cpp
int tree_diameter(const std::vector<std::vector<int>>& g, int start = 0) {
    std::vector<int> dist = bfs(g, {start});  // pattern 1's bfs
    int a = std::max_element(dist.begin(), dist.end()) - dist.begin();
    dist = bfs(g, {a});
    return *std::max_element(dist.begin(), dist.end());
}
```

**Centers** (roots that minimize height, [310](https://leetcode.com/problems/minimum-height-trees/)): peel off all leaves, layer by layer, like Kahn's algorithm on degrees, until one or two vertices remain.
Those are the middle of the diameter.

```python
def tree_centers(n, edges):
    if n <= 2:
        return list(range(n))
    g = build_graph(edges)
    deg = [len(g[u]) for u in range(n)]
    leaves = [u for u in range(n) if deg[u] == 1]
    remaining = n
    while remaining > 2:
        remaining -= len(leaves)
        next_leaves = []
        for u in leaves:
            for v in g[u]:
                deg[v] -= 1
                if deg[v] == 1:
                    next_leaves.append(v)
        leaves = next_leaves
    return leaves
```

```cpp
std::vector<int> tree_centers(int n, const std::vector<std::vector<int>>& edges) {
    if (n <= 2) {
        std::vector<int> all(n);
        std::iota(all.begin(), all.end(), 0);
        return all;
    }
    auto g = build_graph(n, edges);
    std::vector<int> deg(n), leaves;
    for (int u = 0; u < n; u++) {
        deg[u] = g[u].size();
        if (deg[u] == 1) leaves.push_back(u);
    }
    int remaining = n;
    while (remaining > 2) {
        remaining -= leaves.size();
        std::vector<int> next_leaves;
        for (int u : leaves)
            for (int v : g[u])
                if (--deg[v] == 1) next_leaves.push_back(v);
        leaves = std::move(next_leaves);
    }
    return leaves;
}
```

**Rerooting** answers "compute X for *every* possible root" in $$O(n)$$ instead of $$O(n^2)$$.
Do it in two passes: first root the tree at 0 and compute subtree aggregates bottom-up; then go top-down and derive each child's answer from its parent's.
For [834. Sum of Distances in Tree](https://leetcode.com/problems/sum-of-distances-in-tree/): moving the root from `p` to its child `u` brings the `size[u]` vertices in `u`'s subtree one step closer and pushes the other `n - size[u]` one step farther, so `ans[u] = ans[p] - size[u] + (n - size[u])`:

```python
def sum_of_distances(n, edges):
    g = build_graph(edges)
    parent, order = [-1] * n, []
    seen, stack = {0}, [0]
    while stack:  # preorder: every parent before its children
        u = stack.pop()
        order.append(u)
        for v in g[u]:
            if v not in seen:
                seen.add(v)
                parent[v] = u
                stack.append(v)
    size, down = [1] * n, [0] * n  # down[u] = sum of distances from u into its subtree
    for u in reversed(order):  # children before parents
        if parent[u] != -1:
            size[parent[u]] += size[u]
            down[parent[u]] += down[u] + size[u]
    ans = [0] * n
    ans[0] = down[0]
    for u in order[1:]:  # parents before children
        ans[u] = ans[parent[u]] - size[u] + (n - size[u])
    return ans
```

```cpp
std::vector<int> sum_of_distances(int n, const std::vector<std::vector<int>>& edges) {
    auto g = build_graph(n, edges);
    std::vector<int> parent(n, -1), order, stack = {0};
    std::vector<bool> seen(n);
    seen[0] = true;
    while (!stack.empty()) {  // preorder: every parent before its children
        int u = stack.back();
        stack.pop_back();
        order.push_back(u);
        for (int v : g[u]) {
            if (!seen[v]) {
                seen[v] = true;
                parent[v] = u;
                stack.push_back(v);
            }
        }
    }
    std::vector<int> size(n, 1), down(n, 0);  // down[u] = sum of distances from u into its subtree
    for (int i = n - 1; i >= 0; i--) {   // children before parents
        int u = order[i], p = parent[u];
        if (p != -1) {
            size[p] += size[u];
            down[p] += down[u] + size[u];
        }
    }
    std::vector<int> ans(n);
    ans[0] = down[0];
    for (int i = 1; i < n; i++) {  // parents before children
        int u = order[i];
        ans[u] = ans[parent[u]] - size[u] + (n - size[u]);
    }
    return ans;
}
```

Note the trick of recording a preorder with an explicit stack and then iterating it forwards (top-down) or backwards (bottom-up): no recursion and no recursion-limit headaches.

**Gotchas**:
- Double BFS only works for diameter when *all* paths are fair game. When there's a constraint on which edges can be used ([2246](https://leetcode.com/problems/longest-path-with-different-adjacent-characters/): adjacent nodes must have different characters), use the "top two chains" DP instead: for each node, the longest path *through* it is 1 + its two longest valid child chains, and it passes its single longest chain up to its parent.
- With weighted edges, replace BFS with any traversal that accumulates edge weights (in a tree, DFS gives the same distances as Dijkstra, since there's only one path).
- `n == 1` (zero edges) breaks code that assumes at least one leaf. 310 explicitly tests it.

**Problems**:
- [310. Minimum Height Trees](https://leetcode.com/problems/minimum-height-trees/)
- [834. Sum of Distances in Tree](https://leetcode.com/problems/sum-of-distances-in-tree/)
- [2246. Longest Path With Different Adjacent Characters](https://leetcode.com/problems/longest-path-with-different-adjacent-characters/)
- [1245. Tree Diameter](https://leetcode.com/problems/tree-diameter/) 🔒

# 14. Tarjan, Floyd-Warshall, Eulerian paths, LCA

## Bridges and articulation points (Tarjan) {#tarjan}

**Tells**: "critical connection", "which edges/vertices, if removed, disconnect the graph".

Do a DFS, recording each vertex's discovery time `disc[u]` and `low[u]`, the earliest discovery time reachable from `u`'s DFS subtree using at most one back edge.
An edge `u - v` (with `v` a child of `u`) is a bridge iff `low[v] > disc[u]`: nothing in `v`'s subtree can get back above `u` without that edge.

```python
def bridges(n, g):
    disc, low, out, t = [-1] * n, [0] * n, [], 0

    def dfs(u, parent):
        nonlocal t
        disc[u] = low[u] = t
        t += 1
        for v in g[u]:
            if v == parent:
                continue
            if disc[v] == -1:
                dfs(v, u)
                low[u] = min(low[u], low[v])
                if low[v] > disc[u]:
                    out.append([u, v])
            else:
                low[u] = min(low[u], disc[v])

    for u in range(n):
        if disc[u] == -1:
            dfs(u, -1)
    return out
```

```cpp
std::vector<std::vector<int>> bridges(const std::vector<std::vector<int>>& g) {
    int n = g.size(), t = 0;
    std::vector<int> disc(n, -1), low(n, 0);
    std::vector<std::vector<int>> out;

    auto dfs = [&](auto&& self, int u, int parent) -> void {
        disc[u] = low[u] = t++;
        for (int v : g[u]) {
            if (v == parent) continue;
            if (disc[v] == -1) {
                self(self, v, u);
                low[u] = std::min(low[u], low[v]);
                if (low[v] > disc[u]) out.push_back({u, v});
            } else {
                low[u] = std::min(low[u], disc[v]);
            }
        }
    };

    for (int u = 0; u < n; u++)
        if (disc[u] == -1) dfs(dfs, u, -1);
    return out;
}
```

(For articulation *points*, the condition is `low[v] >= disc[u]` for a non-root `u`, and "has more than one DFS child" for the root.)
**Gotcha**: [1192](https://leetcode.com/problems/critical-connections-in-a-network/) has `n` up to $$10^5$$, so set the recursion limit high (or convert to an iterative DFS, which is unpleasant). Also, skipping `parent` by *vertex* breaks if there are parallel edges; skip by edge id instead if the problem allows them.

- [1192. Critical Connections in a Network](https://leetcode.com/problems/critical-connections-in-a-network/)

## All-pairs shortest paths (Floyd-Warshall) {#floyd-warshall}

**Tells**: you need distances between **all pairs**, and `n` is small (≤ a few hundred).

```python
def floyd_warshall(n, edges):  # directed; add both directions for undirected
    INF = float("inf")
    d = [[INF] * n for _ in range(n)]
    for i in range(n):
        d[i][i] = 0
    for u, v, w in edges:
        d[u][v] = min(d[u][v], w)
    for k in range(n):  # k MUST be the outermost loop
        for i in range(n):
            for j in range(n):
                if d[i][k] + d[k][j] < d[i][j]:
                    d[i][j] = d[i][k] + d[k][j]
    return d
```

```cpp
// directed; add both directions for undirected
std::vector<std::vector<long long>> floyd_warshall(int n,
                                                   const std::vector<std::vector<int>>& edges) {
    const long long INF = LLONG_MAX / 2;  // halved so that INF + INF doesn't overflow
    std::vector<std::vector<long long>> d(n, std::vector<long long>(n, INF));
    for (int i = 0; i < n; i++) d[i][i] = 0;
    for (auto& e : edges) d[e[0]][e[1]] = std::min(d[e[0]][e[1]], (long long)e[2]);
    for (int k = 0; k < n; k++)  // k MUST be the outermost loop
        for (int i = 0; i < n; i++)
            for (int j = 0; j < n; j++)
                d[i][j] = std::min(d[i][j], d[i][k] + d[k][j]);
    return d;
}
```

The invariant is "after iteration `k`, `d[i][j]` is the shortest path using only intermediate vertices `0..k`", which is why `k` has to be outermost - put it inside and you get garbage that passes small tests.
[1462. Course Schedule IV](https://leetcode.com/problems/course-schedule-iv/) is the boolean version (transitive closure): replace `min`/`+` with `or`/`and`.

- [1334. Find the City With the Smallest Number of Neighbors at a Threshold Distance](https://leetcode.com/problems/find-the-city-with-the-smallest-number-of-neighbors-at-a-threshold-distance/)
- [1462. Course Schedule IV](https://leetcode.com/problems/course-schedule-iv/)

## Eulerian paths (Hierholzer) {#eulerian-paths}

**Tells**: "use every edge (ticket, pair, domino) exactly once".

An Eulerian path visits every *edge* exactly once (as opposed to a Hamiltonian path, which visits every *vertex* once and is NP-hard - if the problem looks like that, it's probably this instead).
In a directed graph one exists iff at most one vertex has `out - in = 1` (the start), at most one has `in - out = 1` (the end), and everything else is balanced.
Hierholzer's algorithm: walk edges greedily, deleting them as you go; when you get stuck, back up and emit the vertex.

```python
def euler_path(g, start):  # g[u] = list of successors; consumed destructively
    stack, path = [start], []
    while stack:
        u = stack[-1]
        if g[u]:
            stack.append(g[u].pop())
        else:
            path.append(stack.pop())
    return path[::-1]
```

```cpp
template <class Graph, class V>  // g[u] = vector of successors; consumed destructively
std::vector<V> euler_path(Graph& g, V start) {
    std::vector<V> stack = {start}, path;
    while (!stack.empty()) {
        V u = stack.back();
        if (!g[u].empty()) {
            stack.push_back(g[u].back());
            g[u].pop_back();
        } else {
            path.push_back(u);
            stack.pop_back();
        }
    }
    std::reverse(path.begin(), path.end());
    return path;
}
```

**Gotchas**:
- [332. Reconstruct Itinerary](https://leetcode.com/problems/reconstruct-itinerary/) wants the lexicographically smallest itinerary: sort each adjacency list in *reverse* so that `pop()` takes the smallest. Greedy DFS *without* the post-order emit fails on inputs like `[["JFK","KUL"],["JFK","NRT"],["NRT","JFK"]]` (going to `KUL` first strands you).
- [2097. Valid Arrangement of Pairs](https://leetcode.com/problems/valid-arrangement-of-pairs/): pick the start as the vertex with `out - in = 1` (or any vertex if all are balanced).
- [753. Cracking the Safe](https://leetcode.com/problems/cracking-the-safe/) is a de Bruijn sequence in disguise: vertices are the `n - 1`-digit strings, each `n`-digit password is an edge, and you want an Eulerian circuit.

- [332. Reconstruct Itinerary](https://leetcode.com/problems/reconstruct-itinerary/)
- [753. Cracking the Safe](https://leetcode.com/problems/cracking-the-safe/)
- [2097. Valid Arrangement of Pairs](https://leetcode.com/problems/valid-arrangement-of-pairs/)

## Lowest common ancestor (binary lifting) {#lca}

**Tells**: "lowest common ancestor", "k-th ancestor", "distance between two nodes in a tree", or many path queries on a tree.

For a single query on a binary tree ([236](https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-tree/)) you don't need anything fancy.
Recurse into both subtrees: if `p` and `q` show up on different sides, the current node is the LCA; otherwise the LCA is whatever bubbled up from the side that found something:

```python
def lowest_common_ancestor(root, p, q):
    if root is None or root is p or root is q:
        return root
    left, right = lowest_common_ancestor(root.left, p, q), lowest_common_ancestor(root.right, p, q)
    return root if left and right else left or right
```

```cpp
struct TreeNode {  // as defined by LeetCode
    int val;
    TreeNode* left;
    TreeNode* right;
};

TreeNode* lowest_common_ancestor(TreeNode* root, TreeNode* p, TreeNode* q) {
    if (!root || root == p || root == q) return root;
    TreeNode* left = lowest_common_ancestor(root->left, p, q);
    TreeNode* right = lowest_common_ancestor(root->right, p, q);
    return left && right ? root : left ? left : right;
}
```

When the tree arrives as an edge list and you have many queries, use **binary lifting**: precompute `up[j][v]`, the $$2^j$$-th ancestor of `v`, using `up[j][v] = up[j-1][up[j-1][v]]`.
Then any k-th ancestor is $$O(\log n)$$ jumps (one for each set bit of `k`).
For an LCA query, first lift the deeper node up to the shallower one's depth, then lift both together, from the largest jump down, as long as they *don't* meet.
When you're done they're both just below the LCA:

```python
class LCA:
    def __init__(self, n, edges, root=0):
        g = build_graph(edges)
        self.LOG = max(1, n.bit_length())
        self.depth = [0] * n
        parent = [root] * n  # the root is its own parent
        seen, stack = {root}, [root]
        while stack:
            u = stack.pop()
            for v in g[u]:
                if v not in seen:
                    seen.add(v)
                    self.depth[v] = self.depth[u] + 1
                    parent[v] = u
                    stack.append(v)
        # up[j][v] = 2^j-th ancestor of v
        self.up = [parent]
        for _ in range(1, self.LOG):
            prev = self.up[-1]
            self.up.append([prev[prev[v]] for v in range(n)])

    def kth_ancestor(self, v, k):
        for j in range(self.LOG):
            if k >> j & 1:
                v = self.up[j][v]
        return v

    def query(self, u, v):
        if self.depth[u] < self.depth[v]:
            u, v = v, u
        u = self.kth_ancestor(u, self.depth[u] - self.depth[v])
        if u == v:
            return u
        for j in reversed(range(self.LOG)):
            if self.up[j][u] != self.up[j][v]:
                u, v = self.up[j][u], self.up[j][v]
        return self.up[0][u]
```

```cpp
struct LCA {
    int LOG;
    std::vector<int> depth;
    std::vector<std::vector<int>> up;  // up[j][v] = 2^j-th ancestor of v

    LCA(int n, const std::vector<std::vector<int>>& edges, int root = 0)
        : LOG(std::max(1, (int)std::bit_width((unsigned)n))), depth(n, 0) {
        auto g = build_graph(n, edges);
        std::vector<int> parent(n, root);  // the root is its own parent
        std::vector<bool> seen(n);
        std::vector<int> stack = {root};
        seen[root] = true;
        while (!stack.empty()) {
            int u = stack.back();
            stack.pop_back();
            for (int v : g[u]) {
                if (!seen[v]) {
                    seen[v] = true;
                    depth[v] = depth[u] + 1;
                    parent[v] = u;
                    stack.push_back(v);
                }
            }
        }
        up.push_back(parent);
        for (int j = 1; j < LOG; j++) {
            std::vector<int> next(n);
            for (int v = 0; v < n; v++) next[v] = up[j - 1][up[j - 1][v]];
            up.push_back(std::move(next));
        }
    }

    int kth_ancestor(int v, int k) const {
        for (int j = 0; j < LOG; j++)
            if (k >> j & 1) v = up[j][v];
        return v;
    }

    int query(int u, int v) const {
        if (depth[u] < depth[v]) std::swap(u, v);
        u = kth_ancestor(u, depth[u] - depth[v]);
        if (u == v) return u;
        for (int j = LOG - 1; j >= 0; j--)
            if (up[j][u] != up[j][v]) u = up[j][u], v = up[j][v];
        return up[0][u];
    }
};
```

That's $$O(n \log n)$$ preprocessing and $$O(\log n)$$ per query.
Once you have the LCA, the distance between `u` and `v` in a tree is `depth[u] + depth[v] - 2 * depth[lca]`, and many "path query" problems reduce to "something about `u`'s root path plus `v`'s root path, minus twice the LCA's".

**Gotchas**:
- Making the root its own parent means jumps past the root stop at the root. That keeps `query` simple, but [1483. Kth Ancestor of a Tree Node](https://leetcode.com/problems/kth-ancestor-of-a-tree-node/) wants -1 when `k > depth[v]`, so check that first.
- In a BST ([235](https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-search-tree/)) you don't need either approach: walk down from the root until `p` and `q` fall on different sides (or one of them is the current node).
- With parent pointers ([1650](https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-tree-iii/)) it's really [160. Intersection of Two Linked Lists](https://leetcode.com/problems/intersection-of-two-linked-lists/): walk both pointers up, and when one hits the top, restart it from the other's start.
- [2846](https://leetcode.com/problems/minimum-edge-weight-equilibrium-queries-in-a-tree/) is the "path query" version: keep a per-node count of each weight (1-26) along its root path, and the counts on the `u`-`v` path are `cnt[u] + cnt[v] - 2 * cnt[lca]`.

- [236. Lowest Common Ancestor of a Binary Tree](https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-tree/)
- [235. Lowest Common Ancestor of a Binary Search Tree](https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-search-tree/)
- [1123. Lowest Common Ancestor of Deepest Leaves](https://leetcode.com/problems/lowest-common-ancestor-of-deepest-leaves/)
- [1483. Kth Ancestor of a Tree Node](https://leetcode.com/problems/kth-ancestor-of-a-tree-node/)
- [2846. Minimum Edge Weight Equilibrium Queries in a Tree](https://leetcode.com/problems/minimum-edge-weight-equilibrium-queries-in-a-tree/)
- [1650. Lowest Common Ancestor of a Binary Tree III](https://leetcode.com/problems/lowest-common-ancestor-of-a-binary-tree-iii/) 🔒

# Cheat sheet

| If the problem says...                                        | Pattern                     | Time                   |
|---------------------------------------------------------------|-----------------------------|------------------------|
| fewest steps / nearest, all moves cost the same               | [BFS](#bfs) (multi-source if many starts) | $$O(V + E)$$     |
| count groups / is there a path / mark connected region        | [DFS / flood fill](#dfs) | $$O(V + E)$$           |
| prerequisites / dependencies / order                          | [Topological sort](#topological-sort) (Kahn's) | $$O(V + E)$$           |
| edges arrive one at a time / which edge makes a cycle / merge | [Union-find](#union-find) | $$O(E\, \alpha(V))$$   |
| cheapest path, non-negative weights                           | [Dijkstra](#dijkstra) | $$O(E \log V)$$        |
| fewest moves between configurations                           | [State-space BFS](#state-space-bfs) | $$O(\text{states} \times \text{moves})$$ |
| split into two groups, no conflicts                           | [Bipartite / 2-coloring](#bipartite) | $$O(V + E)$$           |
| min total cost to connect everything                          | [MST](#mst) (Kruskal / Prim) | $$O(E \log E)$$ / $$O(V^2)$$ |
| at most K stops / negative weights                            | [Bellman-Ford](#bellman-ford) | $$O(K E)$$ / $$O(V E)$$ |
| shortest path, every move costs 0 or 1                        | [0-1 BFS](#zero-one-bfs) | $$O(V + E)$$           |
| longest path / number of ways / max over paths, acyclic       | [DP on a DAG](#dag-dp) (topo order) | $$O(V + E)$$           |
| each node points to exactly one other                         | [Functional graph walk](#functional-graphs) | $$O(n)$$               |
| tree: longest path / best root / answer for every root        | [Diameter, leaf peeling, rerooting](#trees) | $$O(n)$$         |
| critical edges / single point of failure                      | [Tarjan's bridges](#tarjan) | $$O(V + E)$$           |
| distances between all pairs, small `n`                        | [Floyd-Warshall](#floyd-warshall) | $$O(V^3)$$             |
| use every edge exactly once                                   | [Hierholzer](#eulerian-paths) (Eulerian path) | $$O(E)$$ (+ sort)      |
| LCA / k-th ancestor / tree path queries                       | [Binary lifting](#lca) | $$O(n \log n)$$ + $$O(\log n)$$ per query |

# Footnotes

[^monotone]: The property Dijkstra actually needs is that extending a path never makes it cheaper. That holds for sums of non-negative weights, for `max`, and for products of numbers in $$[0, 1]$$ (when maximizing). It fails for sums with negative weights, which is the whole reason Bellman-Ford exists.

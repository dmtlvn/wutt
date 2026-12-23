"""A small directed graph for the per-run work: adjacency, breadth-first distances and an acyclicity test.

networkx takes a third of a second to import, which every hook run would pay. It is still used, through
`to_networkx`, by the few places that need more: reporting cycles and printing a topological order.
"""

from __future__ import annotations

from collections import deque


class Graph:
    def __init__(self) -> None:
        self.succ: dict[str, set[str]] = {}
        self.pred: dict[str, set[str]] = {}

    def add_node(self, n: str) -> None:
        self.succ.setdefault(n, set())
        self.pred.setdefault(n, set())

    def add_nodes_from(self, nodes) -> None:
        for n in nodes:
            self.add_node(n)

    def add_edge(self, a: str, b: str) -> None:
        self.add_node(a)
        self.add_node(b)
        self.succ[a].add(b)
        self.pred[b].add(a)

    def __contains__(self, n: str) -> bool:
        return n in self.succ

    @property
    def nodes(self) -> list[str]:
        return sorted(self.succ)

    @property
    def edges(self) -> list[tuple[str, str]]:
        return sorted((a, b) for a, bs in self.succ.items() for b in bs)

    def predecessors(self, n: str) -> list[str]:
        return sorted(self.pred.get(n, ()))

    def distances(self, start: str, reverse: bool = False) -> dict[str, int]:
        """Breadth-first distances from `start`, following edges forwards or backwards."""
        if start not in self.succ:
            return {}
        adj = self.pred if reverse else self.succ
        dist, queue = {start: 0}, deque([start])
        while queue:
            n = queue.popleft()
            for m in adj[n]:
                if m not in dist:
                    dist[m] = dist[n] + 1
                    queue.append(m)
        return dist

    def has_cycle(self) -> bool:
        indegree = {n: len(p) for n, p in self.pred.items()}
        queue = deque(n for n, d in indegree.items() if d == 0)
        seen = 0
        while queue:
            n = queue.popleft()
            seen += 1
            for m in self.succ[n]:
                indegree[m] -= 1
                if indegree[m] == 0:
                    queue.append(m)
        return seen < len(self.succ)

    def to_networkx(self):
        import networkx as nx
        g = nx.DiGraph()
        g.add_nodes_from(self.succ)
        g.add_edges_from(self.edges)
        return g

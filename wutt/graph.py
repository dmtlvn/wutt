"""A small directed graph: adjacency, breadth-first distances, a topological order and cycles.

wutt used networkx for this before. That library takes 8 MB, and a third of a second to import, for a few functions.
"""

from __future__ import annotations

import heapq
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

    def order(self) -> list[str]:
        """The nodes with each one after its predecessors, by name where there is a choice.

        Nodes on a cycle, and nodes that come after one, have no place in it and are left out.
        """
        waiting = {n: len(p) for n, p in self.pred.items()}
        ready = [n for n, count in waiting.items() if count == 0]
        heapq.heapify(ready)
        out = []
        while ready:
            n = heapq.heappop(ready)
            out.append(n)
            for m in self.succ[n]:
                waiting[m] -= 1
                if waiting[m] == 0:
                    heapq.heappush(ready, m)
        return out

    def has_cycle(self) -> bool:
        return len(self.order()) < len(self.succ)

    def cycles(self) -> list[tuple[list[str], list[str]]]:
        """Each group of nodes that can all reach each other, with a shortest cycle through its first node."""
        left = self.succ.keys() - self.order()
        out = []
        while left:
            start = min(left)
            group = self.distances(start).keys() & self.distances(start, reverse=True).keys()
            left -= group
            if len(group) > 1 or start in self.succ[start]:
                out.append((sorted(group), self._cycle_through(start)))
        return out

    def _cycle_through(self, start: str) -> list[str]:
        parent: dict[str, str | None] = {start: None}
        queue = deque([start])
        while queue:
            n = queue.popleft()
            if start in self.succ[n]:
                path: list[str] = []
                step: str | None = n
                while step is not None:
                    path.append(step)
                    step = parent[step]
                return path[::-1]
            for m in sorted(self.succ[n]):
                if m not in parent:
                    parent[m] = n
                    queue.append(m)
        raise ValueError(f"{start} is not on a cycle")

from hypothesis import given
from hypothesis import strategies as st

from wutt.graph import Graph

NAMES = "abcdefgh"
EDGES = st.lists(st.tuples(st.sampled_from(NAMES), st.sampled_from(NAMES)), max_size=16)


def graph(edges) -> Graph:
    g = Graph()
    g.add_nodes_from(NAMES)
    for a, b in edges:
        g.add_edge(a, b)
    return g


def test_order_goes_by_name_where_there_is_a_choice():
    assert graph(["ca", "cb", "bd"]).order() == ["c", "a", "b", "d", "e", "f", "g", "h"]
    assert graph(["ab", "ba", "bc"]).order() == ["d", "e", "f", "g", "h"]   # c comes after a cycle


def test_cycles():
    assert graph(["ab", "bc", "ca", "ac", "cd"]).cycles() == [(["a", "b", "c"], ["a", "c"])]   # the shortest one
    assert graph(["bb", "cd", "dc", "bc"]).cycles() == [(["b"], ["b"]), (["c", "d"], ["c", "d"])]
    assert graph(["ab", "bc", "ac"]).cycles() == []


@given(EDGES)
def test_a_graph_has_an_order_or_a_cycle(edges):
    g = graph(edges)
    order, cycles = g.order(), g.cycles()
    assert all(order.index(a) < order.index(b) for a, b in edges if b in order)
    assert (len(order) == len(NAMES)) == (not cycles) == (not g.has_cycle())
    for group, cycle in cycles:
        assert cycle[0] == group[0] and set(cycle) <= set(group) and len(set(cycle)) == len(cycle)
        assert all((a, b) in g.edges for a, b in zip(cycle, [*cycle[1:], cycle[0]], strict=True))

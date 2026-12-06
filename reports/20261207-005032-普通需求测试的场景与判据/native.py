"""Build ordinary function-test controls from public APIs and independent contracts."""

from itertools import permutations, product
import json
import statistics
import sys

from collections import Counter
import heapq
import networkx as nx


GRAPHS = {
    "chain": ([1, 2, 3, 4], [(1, 2), (2, 3), (3, 4)]),
    "fork": ([1, 2, 3, 4], [(1, 2), (1, 3), (2, 4), (3, 4)]),
    "diamond_reverse": ([4, 3, 2, 1], [(1, 2), (1, 3), (2, 4), (3, 4)]),
    "empty_edges": ([3, 1, 2], []),
    "different_priority": ([1, 2, 3, 4], [(2, 1), (1, 4), (3, 4)]),
    "cycle": ([3, 1, 2], [(1, 2), (2, 1)]),
}
QUANTILE_DATA = {"distinct": [0, 4, 8], "uneven": [0, 1, 8, 13], "equal": [3, 3, 3, 3],
                 "two_values": [0, 4], "one_value": [7]}
HEAPS = {"mixed": [5, 1, 4, 2], "duplicates": [4, 2, 4, 1, 2],
         "descending": [5, 4, 3, 2, 1], "already_heap": [1, 4, 2, 5, 3]}


def outcome(value=None, rejected=False):
    return {"value": value, "rejected": rejected}


def graph_rows():
    for name, (nodes, edges) in GRAPHS.items():
        graph = nx.DiGraph()
        graph.add_nodes_from(nodes)
        graph.add_edges_from(edges)
        legal = []
        for sequence in permutations(nodes):
            if all(sequence.index(a) < sequence.index(b) for a, b in edges):
                legal.append(list(sequence))
        try:
            real = list(nx.topological_sort(graph))
        except nx.NetworkXUnfeasible:
            real = None
        assert (real in legal) if legal else real is None
        if legal:
            alternative_graph = nx.DiGraph()
            alternative_graph.add_nodes_from(reversed(nodes))
            alternative_graph.add_edges_from(reversed(edges))
            alternative = list(nx.topological_sort(alternative_graph))
            assert alternative in legal
            observations = [real] if alternative == real else [real, alternative]
            positive = [outcome(seq) for seq in observations + [seq for seq in legal if seq not in observations]]
            controls = {"missing_node": outcome(real[:-1]), "ignores_dependency": outcome(real[::-1])}
            if controls["ignores_dependency"]["value"] in legal:
                del controls["ignores_dependency"]
        else:
            observations = [None]
            positive = [outcome(rejected=True)]
            controls = {"accepts_cycle": outcome([])}
        yield {"task": "topo", "input": {"graph": name}, "nodes": nodes, "edges": edges,
               "positive": positive, "negative": controls, "observations": len(observations)}

        for direction in ("ascending", "descending"):
            key = (lambda n: n) if direction == "ascending" else (lambda n: -n)
            try:
                chosen = list(nx.lexicographical_topological_sort(graph, key=key))
            except nx.NetworkXUnfeasible:
                assert not legal
                chosen = None
            if chosen is not None:
                expected = min(legal, key=lambda order: list(map(key, order)))
                assert chosen == expected
                ignores = list(nx.lexicographical_topological_sort(graph))
                global_order = sorted(nodes, key=key)
                pos = [outcome(chosen)]
                neg = {label: outcome(value) for label, value in (
                    ("ignores_key", ignores), ("ignores_dependency", global_order)) if value != chosen}
            else:
                pos, neg = [outcome(rejected=True)], {"accepts_cycle": outcome([])}
            yield {"task": "lex", "input": {"graph": name, "direction": direction}, "nodes": nodes,
                   "edges": edges, "positive": pos, "negative": neg}


def quantiles_rows():
    for (name, values), method in product(QUANTILE_DATA.items(), ("inclusive", "exclusive")):
        observed = statistics.quantiles(values, n=4, method=method)
        swapped = statistics.quantiles(values, n=4, method="exclusive" if method == "inclusive" else "inclusive")
        controls = {"swaps_method": outcome(swapped)} if observed != swapped else {}
        if len(values) == 1:
            controls["rejects_single_value"] = outcome(rejected=True)
        yield {"task": "quantiles", "input": {"data": name, "method": method},
               "positive": [outcome(observed)], "negative": controls, "values": values}


def heap_valid(original, output):
    return Counter(output) == Counter(original) and all(
        output[(i - 1) // 2] <= output[i] for i in range(1, len(output))
    )


def heap_rows():
    for name, values in HEAPS.items():
        actual = values.copy()
        heapq.heapify(actual)
        alternative = []
        for item in values:
            heapq.heappush(alternative, item)
        assert heap_valid(values, actual) and heap_valid(values, alternative)
        observations = [actual] if alternative == actual else [actual, alternative]
        legal = sorted({seq for seq in permutations(values) if heap_valid(values, seq)})
        negative = {"drops_item": outcome(actual[:-1]),
                    "keeps_min_only": outcome([actual[0], *reversed(sorted(actual[1:]))])}
        assert not any(heap_valid(values, item["value"]) for item in negative.values())
        yield {"task": "heap", "input": {"data": name}, "values": values,
               "positive": [outcome(seq) for seq in observations +
                            [list(seq) for seq in legal if list(seq) not in observations]],
               "negative": negative, "observations": len(observations)}


if __name__ == "__main__":
    print(json.dumps({"python": sys.version.split()[0], "networkx": nx.__version__,
                      "rows": [*graph_rows(), *quantiles_rows(), *heap_rows()]}, indent=2))

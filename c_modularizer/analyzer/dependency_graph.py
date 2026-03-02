from __future__ import annotations

from typing import Dict, List

import networkx as nx

from parser.ast_parser import ParsedUnit


class DependencyGraphBuilder:
    def build(self, parsed: ParsedUnit) -> nx.DiGraph:
        graph = nx.DiGraph()
        for fn_name, fn in parsed.functions.items():
            graph.add_node(fn_name)
            for callee in fn.calls:
                if callee in parsed.functions:
                    graph.add_edge(fn_name, callee)
        return graph

    def to_dict(self, graph: nx.DiGraph) -> Dict[str, List[str]]:
        return {node: sorted(list(graph.successors(node))) for node in graph.nodes}

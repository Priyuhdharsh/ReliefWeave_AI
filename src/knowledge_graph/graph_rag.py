"""Graph RAG: retrieve connected facts from the knowledge graph for a question.

Steps: (1) find seed entities mentioned in the question, (2) spread outward a few
hops with a score that decays with distance, (3) keep the best-connected entities
and render their relationships as numbered, citable facts.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import networkx as nx

from src.knowledge_graph.builder import detect_categories, slugify

DEFAULT_HOPS = 2
DEFAULT_MAX_FACTS = 25
MAX_SEEDS = 6
MAX_NEIGHBORS_PER_NODE = 15
HOP_DECAY = 0.5
MIN_SEED_OVERLAP = 0.6

STOPWORDS = frozenset(
    "a an and are as at be by can do for from has have how in is it of on or that the "
    "there these this to was were what when where which who why will with near nearest "
    "available any all me my our us show list give find tell need needs".split()
)
GENERIC_LABEL_WORDS = frozenset("hospital shelter incident resource center centre camp relief".split())


@dataclass
class GraphContext:
    question: str
    seeds: list[dict] = field(default_factory=list)
    nodes: list[dict] = field(default_factory=list)
    facts: list[dict] = field(default_factory=list)
    passages: list[dict] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not self.seeds

    def to_text(self) -> str:
        """Numbered facts for an LLM prompt. Empty when nothing matched."""
        if self.is_empty:
            return ""
        lines = ["Entities:"]
        lines += [f"[{node['ref']}] {node['summary']}" for node in self.nodes]
        if self.facts:
            lines.append("Relationships:")
            lines += [f"[{fact['ref']}] {fact['text']}" for fact in self.facts]
        for passage in self.passages:
            lines.append(f"Passage from {passage['source']}: {passage['text']}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "seeds": self.seeds,
            "nodes": self.nodes,
            "facts": self.facts,
            "passages": self.passages,
            "context": self.to_text(),
        }


def _tokens(text: str) -> set[str]:
    return {t for t in slugify(text).split() if t not in STOPWORDS}


def _neighbors(graph: nx.MultiDiGraph, node: str):
    """Yield (neighbor, edge data, outgoing?) over both edge directions."""
    for _, target, data in graph.out_edges(node, data=True):
        yield target, data, True
    for source, _, data in graph.in_edges(node, data=True):
        yield source, data, False


def find_seeds(graph: nx.MultiDiGraph, question: str) -> dict[str, float]:
    """Entities mentioned in the question, with a match strength between 0 and 1."""
    query_tokens = _tokens(question)
    query_slug = f" {slugify(question)} "
    seeds: dict[str, float] = {}

    for category in detect_categories(question):
        if f"category:{category}" in graph:
            seeds[f"category:{category}"] = 1.0

    for node, data in graph.nodes(data=True):
        node_type = data.get("node_type")
        if node_type in ("category", "evidence"):
            continue
        if node_type == "location":
            key = node.split(":", 1)[1]
            if f" {key} " in query_slug:
                seeds[node] = 1.0
            continue
        if node_type == "incident":
            match = re.search(rf"\bincident\s*#?\s*{node.split(':', 1)[1]}\b", question, re.IGNORECASE)
            if match:
                seeds[node] = 1.0
                continue
            label_tokens = _tokens(data["label"].split(":", 1)[-1])
        else:
            label_tokens = _tokens(data["label"])
        distinctive = label_tokens - GENERIC_LABEL_WORDS
        if not distinctive:
            continue
        overlap = len(distinctive & query_tokens) / len(distinctive)
        if overlap >= MIN_SEED_OVERLAP:
            seeds[node] = max(seeds.get(node, 0.0), overlap)
    return seeds


def spread(graph: nx.MultiDiGraph, seeds: dict[str, float], hops: int) -> dict[str, float]:
    """Score every node within `hops` of a seed. Nearer and multi-seed nodes score higher."""
    scores: dict[str, float] = {}
    for seed, strength in seeds.items():
        frontier = {seed}
        visited = {seed}
        scores[seed] = scores.get(seed, 0.0) + strength
        for distance in range(1, hops + 1):
            reached: set[str] = set()
            for node in frontier:
                ranked = sorted(_neighbors(graph, node), key=lambda item: -item[1].get("weight", 0))
                for neighbor, data, _ in ranked[:MAX_NEIGHBORS_PER_NODE]:
                    if neighbor in visited:
                        continue
                    visited.add(neighbor)
                    reached.add(neighbor)
                    scores[neighbor] = scores.get(neighbor, 0.0) + strength * data.get("weight", 1.0) * HOP_DECAY**distance
            frontier = reached
    return scores


def _describe_edge(graph: nx.MultiDiGraph, source: str, target: str, data: dict) -> str:
    relation = data["relation"]
    if data.get("distance_km") is not None:
        relation += f" ({data['distance_km']} km)"
    return f"{graph.nodes[source]['label']} —{relation}→ {graph.nodes[target]['label']}"


def retrieve(
    graph: nx.MultiDiGraph,
    question: str,
    hops: int = DEFAULT_HOPS,
    max_facts: int = DEFAULT_MAX_FACTS,
    max_nodes: int = 15,
) -> GraphContext:
    """Collect the connected facts that are relevant to the question."""
    context = GraphContext(question=question)
    seeds = find_seeds(graph, question)
    if not seeds:
        return context

    scores = spread(graph, seeds, max(0, min(hops, 4)))
    ranked = sorted(scores, key=lambda node: (-scores[node], node))[:max_nodes]
    # Seeds always appear, even if the cap would drop them.
    for seed in seeds:
        if seed not in ranked:
            ranked.append(seed)
    keep = set(ranked)

    refs = {node: f"N{index}" for index, node in enumerate(ranked, start=1)}
    for node in ranked:
        data = graph.nodes[node]
        context.nodes.append({
            "ref": refs[node], "id": node, "type": data["node_type"], "label": data["label"],
            "summary": data["summary"], "score": round(scores[node], 3), "is_seed": node in seeds,
        })
    context.seeds = [
        {"id": node, "label": graph.nodes[node]["label"], "type": graph.nodes[node]["node_type"],
         "match": round(strength, 2)}
        for node, strength in sorted(seeds.items(), key=lambda item: -item[1])[:MAX_SEEDS * 2]
    ]

    edges = [
        (source, target, data)
        for source, target, data in graph.edges(data=True)
        if source in keep and target in keep
    ]
    edges.sort(key=lambda e: -((scores[e[0]] + scores[e[1]]) * e[2].get("weight", 1.0)))
    for index, (source, target, data) in enumerate(edges[:max_facts], start=1):
        context.facts.append({
            "ref": f"R{index}", "source": source, "target": target, "relation": data["relation"],
            "distance_km": data.get("distance_km"), "text": _describe_edge(graph, source, target, data),
        })

    for node in ranked:
        data = graph.nodes[node]
        if data["node_type"] == "document" and data.get("excerpt"):
            context.passages.append({"source": data["label"], "text": data["excerpt"]})
        if len(context.passages) >= 2:
            break
    return context

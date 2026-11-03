from collections import deque


class GraphError(Exception):
    pass


def _build(nodes, edges):
    adj = {n: [] for n in nodes}
    indeg = {n: 0 for n in nodes}
    for a, b in edges:
        if a not in adj or b not in adj:
            raise GraphError(f"Edge {a} -> {b} refers to an unknown skill")
        adj[a].append(b)
        indeg[b] += 1
    return adj, indeg


def topo_order(nodes, edges):
    """Kahn's algorithm. Raises GraphError if the prerequisite graph has a cycle."""
    nodes = list(nodes)
    adj, indeg = _build(nodes, edges)
    queue = deque(n for n in nodes if indeg[n] == 0)
    order = []
    while queue:
        n = queue.popleft()
        order.append(n)
        for m in adj[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                queue.append(m)
    if len(order) != len(nodes):
        stuck = [n for n in nodes if indeg[n] > 0]
        raise GraphError(f"The skill graph contains a cycle involving: {stuck[:6]}")
    return order


def layers(nodes, edges):
    """Longest-path depth: foundation skills are 0, skills needing them are 1, 2, ..."""
    nodes = list(nodes)
    adj, _ = _build(nodes, edges)
    depth = {n: 0 for n in nodes}
    for n in topo_order(nodes, edges):
        for m in adj[n]:
            depth[m] = max(depth[m], depth[n] + 1)
    return depth


def prerequisite_closure(skill, edges):
    """Every skill that must be learned before `skill` (iterative DFS over reversed edges)."""
    parents = {}
    for a, b in edges:
        parents.setdefault(b, []).append(a)
    seen, stack = set(), [skill]
    while stack:
        for p in parents.get(stack.pop(), []):
            if p not in seen:
                seen.add(p)
                stack.append(p)
    return seen

def descendant_closure(skill, edges):
    """Every skill that (directly or indirectly) depends on `skill` (iterative DFS)."""
    children = {}
    for a, b in edges:
        children.setdefault(a, []).append(b)
    seen, stack = set(), [skill]
    while stack:
        for c in children.get(stack.pop(), []):
            if c not in seen:
                seen.add(c)
                stack.append(c)
    return seen
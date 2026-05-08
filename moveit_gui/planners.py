from __future__ import annotations

import heapq
import math
from dataclasses import dataclass
from typing import Callable, Literal

import numpy as np

PlannerName = Literal["RRT", "RRTConnect", "PRM", "RRTStar"]

StateValidator = Callable[[np.ndarray], bool]


@dataclass
class PlanResult:
    success: bool
    waypoints: list[np.ndarray]
    message: str = ""


def _dist(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.linalg.norm(a - b))


def _interpolate(a: np.ndarray, b: np.ndarray, n: int) -> np.ndarray:
    t = np.linspace(0.0, 1.0, n, dtype=np.float64)[:, None]
    return (1 - t) * a + t * b


def densify_joint_path(path: list[np.ndarray], steps_per_seg: int = 16) -> list[np.ndarray]:
    if len(path) < 2:
        return [p.copy() for p in path]
    out: list[np.ndarray] = []
    for i in range(len(path) - 1):
        for q in _interpolate(path[i], path[i + 1], steps_per_seg):
            out.append(q.copy())
    out.append(path[-1].copy())
    return out


def edge_valid(a: np.ndarray, b: np.ndarray, valid: StateValidator, *, steps: int = 12) -> bool:
    for q in _interpolate(a, b, steps):
        if not valid(q):
            return False
    return True


def _steer(from_q: np.ndarray, to_q: np.ndarray, step: float) -> np.ndarray:
    d = to_q - from_q
    dn = float(np.linalg.norm(d))
    if dn < 1e-9:
        return from_q.copy()
    if dn <= step:
        return to_q.copy()
    return from_q + d * (step / dn)


def plan_rrt(
    start: np.ndarray,
    goal: np.ndarray,
    valid: StateValidator,
    bounds_lo: np.ndarray,
    bounds_hi: np.ndarray,
    *,
    max_iter: int = 5000,
    step: float = 0.15,
    goal_bias: float = 0.08,
    seed: int | None = None,
) -> PlanResult:
    rng = np.random.default_rng(seed)
    nodes: list[np.ndarray] = [start.copy()]
    parent: list[int] = [-1]

    if not valid(start):
        return PlanResult(False, [], "起始关节角与障碍碰撞")
    if not valid(goal):
        return PlanResult(False, [], "目标关节角与障碍碰撞")
    if edge_valid(start, goal, valid):
        return PlanResult(True, [start.copy(), goal.copy()])

    for _ in range(max_iter):
        if rng.random() < goal_bias:
            sample = goal
        else:
            sample = bounds_lo + rng.random(start.shape[0]) * (bounds_hi - bounds_lo)

        best_i = min(range(len(nodes)), key=lambda i: _dist(nodes[i], sample))
        new_q = _steer(nodes[best_i], sample, step)
        if _dist(new_q, nodes[best_i]) < 1e-6:
            continue
        if not edge_valid(nodes[best_i], new_q, valid):
            continue
        nodes.append(new_q)
        parent.append(best_i)
        if edge_valid(new_q, goal, valid):
            nodes.append(goal.copy())
            parent.append(len(nodes) - 2)
            path = [nodes[-1]]
            idx = parent[-1]
            while idx >= 0:
                path.append(nodes[idx])
                idx = parent[idx]
            path.reverse()
            return PlanResult(True, path)

    return PlanResult(False, [], "RRT：未找到路径（可增大迭代次数或步长）")


def plan_rrt_connect(
    start: np.ndarray,
    goal: np.ndarray,
    valid: StateValidator,
    bounds_lo: np.ndarray,
    bounds_hi: np.ndarray,
    *,
    max_iter: int = 4000,
    step: float = 0.15,
    seed: int | None = None,
) -> PlanResult:
    rng = np.random.default_rng(seed)
    ts: list[np.ndarray] = [start.copy()]
    ps: list[int] = [-1]
    tg: list[np.ndarray] = [goal.copy()]
    pg: list[int] = [-1]

    if not valid(start) or not valid(goal):
        return PlanResult(False, [], "起终点无效")

    def extend(tree: list[np.ndarray], parent: list[int], target: np.ndarray) -> np.ndarray | None:
        nearest_i = min(range(len(tree)), key=lambda i: _dist(tree[i], target))
        q_near = tree[nearest_i]
        q_new = _steer(q_near, target, step)
        if _dist(q_near, q_new) < 1e-6:
            return None
        if not edge_valid(q_near, q_new, valid):
            return None
        tree.append(q_new)
        parent.append(nearest_i)
        return q_new

    def connect(tree: list[np.ndarray], parent: list[int], q: np.ndarray) -> bool:
        while True:
            nearest_i = min(range(len(tree)), key=lambda i: _dist(tree[i], q))
            q_near = tree[nearest_i]
            q_new = _steer(q_near, q, step)
            if _dist(q_near, q_new) < 1e-6:
                return False
            if not edge_valid(q_near, q_new, valid):
                return False
            tree.append(q_new)
            parent.append(nearest_i)
            if _dist(q_new, q) <= step and edge_valid(q_new, q, valid):
                tree.append(q.copy())
                parent.append(len(tree) - 2)
                return True

    connected = False
    for _ in range(max_iter):
        sample = bounds_lo + rng.random(start.shape[0]) * (bounds_hi - bounds_lo)
        q_new = extend(ts, ps, sample)
        if q_new is not None and connect(tg, pg, q_new):
            connected = True
            break
        ts, tg, ps, pg = tg, ts, pg, ps

    if not connected:
        return PlanResult(False, [], "RRT-Connect：未连接两棵树")

    def chain_to_root(tree: list[np.ndarray], parent: list[int], leaf: int) -> list[np.ndarray]:
        seq: list[np.ndarray] = []
        i = leaf
        while i >= 0:
            seq.append(tree[i])
            i = parent[i]
        seq.reverse()
        return seq

    chain_ts = chain_to_root(ts, ps, len(ts) - 1)
    chain_tg = chain_to_root(tg, pg, len(tg) - 1)
    if _dist(chain_ts[0], start) < 1e-2:
        path_from_start = chain_ts
        path_from_goal = chain_tg
    else:
        path_from_start = chain_tg
        path_from_goal = chain_ts
    bridge_rev = list(reversed(path_from_goal))
    full = path_from_start + bridge_rev[1:]
    if _dist(full[0], start) > 1e-2:
        full.reverse()
    return PlanResult(True, full)


def plan_prm(
    start: np.ndarray,
    goal: np.ndarray,
    valid: StateValidator,
    bounds_lo: np.ndarray,
    bounds_hi: np.ndarray,
    *,
    n_samples: int = 400,
    radius: float = 0.35,
    seed: int | None = None,
) -> PlanResult:
    rng = np.random.default_rng(seed)
    if not valid(start) or not valid(goal):
        return PlanResult(False, [], "起终点无效")

    samples: list[np.ndarray] = [start.copy(), goal.copy()]
    for _ in range(n_samples):
        q = bounds_lo + rng.random(start.shape[0]) * (bounds_hi - bounds_lo)
        if valid(q):
            samples.append(q)

    n = len(samples)
    adj: list[list[tuple[int, float]]] = [[] for _ in range(n)]

    for i in range(n):
        dists = [(j, _dist(samples[i], samples[j])) for j in range(n) if j != i]
        dists.sort(key=lambda t: t[1])
        for j, d in dists:
            if d > radius:
                break
            if edge_valid(samples[i], samples[j], valid, steps=10):
                adj[i].append((j, d))
                adj[j].append((i, d))

    def dijkstra(src: int, dst: int) -> list[int] | None:
        dist = [math.inf] * n
        dist[src] = 0.0
        prev = [-1] * n
        pq: list[tuple[float, int]] = [(0.0, src)]
        while pq:
            d, u = heapq.heappop(pq)
            if u == dst:
                break
            if d > dist[u]:
                continue
            for v, w in adj[u]:
                nd = d + w
                if nd < dist[v]:
                    dist[v] = nd
                    prev[v] = u
                    heapq.heappush(pq, (nd, v))
        if math.isinf(dist[dst]):
            return None
        chain = [dst]
        while chain[-1] != src:
            chain.append(prev[chain[-1]])
        chain.reverse()
        return chain

    chain = dijkstra(0, 1)
    if chain is None:
        return PlanResult(False, [], "PRM：图中不可达，请增加采样数或连接半径")

    path: list[np.ndarray] = []
    for idx in chain:
        path.append(samples[idx].copy())
    return PlanResult(True, path)


def plan_rrt_star(
    start: np.ndarray,
    goal: np.ndarray,
    valid: StateValidator,
    bounds_lo: np.ndarray,
    bounds_hi: np.ndarray,
    *,
    max_iter: int = 6000,
    step: float = 0.12,
    rewire_radius: float = 0.45,
    goal_bias: float = 0.06,
    seed: int | None = None,
) -> PlanResult:
    rng = np.random.default_rng(seed)
    if not valid(start) or not valid(goal):
        return PlanResult(False, [], "起终点无效")

    nodes: list[np.ndarray] = [start.copy()]
    parent: list[int] = [-1]
    cost: list[float] = [0.0]

    def near_indices(q: np.ndarray) -> list[int]:
        idxs = [i for i in range(len(nodes)) if _dist(nodes[i], q) < rewire_radius]
        return idxs

    best_goal: int | None = None

    for _ in range(max_iter):
        if rng.random() < goal_bias:
            sample = goal
        else:
            sample = bounds_lo + rng.random(start.shape[0]) * (bounds_hi - bounds_lo)

        nearest_i = min(range(len(nodes)), key=lambda i: _dist(nodes[i], sample))
        new_q = _steer(nodes[nearest_i], sample, step)
        if _dist(new_q, nodes[nearest_i]) < 1e-6:
            continue
        if not edge_valid(nodes[nearest_i], new_q, valid):
            continue

        near = near_indices(new_q) + [nearest_i]
        best_parent = nearest_i
        best_cost = cost[nearest_i] + _dist(nodes[nearest_i], new_q)
        for j in near:
            if j == nearest_i:
                continue
            c = cost[j] + _dist(nodes[j], new_q)
            if c < best_cost and edge_valid(nodes[j], new_q, valid):
                best_cost = c
                best_parent = j

        nodes.append(new_q)
        parent.append(best_parent)
        cost.append(best_cost)
        new_idx = len(nodes) - 1

        if _dist(new_q, goal) < step * 1.5 and edge_valid(new_q, goal, valid):
            gi = len(nodes)
            nodes.append(goal.copy())
            parent.append(new_idx)
            cost.append(best_cost + _dist(new_q, goal))
            if best_goal is None or cost[gi] < cost[best_goal]:
                best_goal = gi

    if best_goal is None:
        return PlanResult(False, [], "RRT*：未到达目标区域")

    path = [nodes[best_goal]]
    idx = parent[best_goal]
    while idx >= 0:
        path.append(nodes[idx])
        idx = parent[idx]
    path.reverse()
    return PlanResult(True, path)


def run_planner(
    name: PlannerName,
    start: np.ndarray,
    goal: np.ndarray,
    valid: StateValidator,
    bounds_lo: np.ndarray,
    bounds_hi: np.ndarray,
    **kwargs,
) -> PlanResult:
    if name == "RRT":
        return plan_rrt(start, goal, valid, bounds_lo, bounds_hi, **kwargs)
    if name == "RRTConnect":
        return plan_rrt_connect(start, goal, valid, bounds_lo, bounds_hi, **kwargs)
    if name == "PRM":
        return plan_prm(start, goal, valid, bounds_lo, bounds_hi, **kwargs)
    if name == "RRTStar":
        return plan_rrt_star(start, goal, valid, bounds_lo, bounds_hi, **kwargs)
    raise ValueError(name)

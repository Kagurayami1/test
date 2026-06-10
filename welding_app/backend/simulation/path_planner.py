"""RRT-Connect 路径规划器。

实现双向快速探索随机树 (RRT-Connect) 算法，功能等同于 OMPL 中的
RRTConnect 规划器，在关节空间中进行无碰撞路径搜索。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, List, Optional

import numpy as np


@dataclass
class PlanningResult:
    """规划结果"""

    success: bool
    path: List[np.ndarray] = field(default_factory=list)
    planning_time: float = 0.0
    iterations: int = 0
    tree_size: int = 0
    message: str = ""


class _Node:
    __slots__ = ("config", "parent")

    def __init__(self, config: np.ndarray, parent: Optional[_Node] = None):
        self.config = config
        self.parent = parent


class RRTConnect:
    """双向 RRT-Connect 路径规划器。

    Parameters
    ----------
    collision_fn : callable
        接受 np.ndarray (关节角度) 返回 bool (True 表示碰撞) 的函数。
    joint_limits : np.ndarray, shape (n_dof, 2)
        每个关节的 [下限, 上限]。
    step_size : float
        树扩展步长 (弧度)。
    max_iterations : int
        最大迭代次数。
    goal_tolerance : float
        到达目标的角度容差 (弧度)。
    interp_resolution : float
        碰撞检测时路径段的插值分辨率 (弧度)。
    """

    def __init__(
        self,
        collision_fn: Callable[[np.ndarray], bool],
        joint_limits: np.ndarray,
        step_size: float = 0.15,
        max_iterations: int = 5000,
        goal_tolerance: float = 0.05,
        interp_resolution: float = 0.03,
    ) -> None:
        self.collision_fn = collision_fn
        self.limits = np.asarray(joint_limits)
        self.n_dof = len(self.limits)
        self.step_size = step_size
        self.max_iter = max_iterations
        self.goal_tol = goal_tolerance
        self.interp_res = interp_resolution

    # ------------------------------------------------------------------
    # 公开接口
    # ------------------------------------------------------------------

    def plan(
        self,
        start: np.ndarray,
        goal: np.ndarray,
        *,
        allow_start_collision: bool = False,
    ) -> PlanningResult:
        t0 = time.perf_counter()

        if not allow_start_collision and self.collision_fn(start):
            return PlanningResult(False, message="起始配置存在碰撞")
        if self.collision_fn(goal):
            return PlanningResult(False, message="目标配置存在碰撞")

        tree_a: List[_Node] = [_Node(start.copy())]
        tree_b: List[_Node] = [_Node(goal.copy())]
        swapped = False

        for it in range(self.max_iter):
            q_rand = self._sample()
            status_a, node_a = self._extend(tree_a, q_rand)
            if status_a == "trapped":
                tree_a, tree_b = tree_b, tree_a
                swapped = not swapped
                continue

            status_b, node_b = self._connect(tree_b, node_a.config)
            if status_b == "reached":
                raw = self._extract(node_a, node_b, tree_a, tree_b, start, swapped)
                path = self._smooth(raw, max_attempts=150)
                elapsed = time.perf_counter() - t0
                return PlanningResult(
                    True,
                    path,
                    elapsed,
                    it + 1,
                    len(tree_a) + len(tree_b),
                    f"规划成功 · {elapsed:.2f}s · {it+1} 迭代 · {len(path)} 路点",
                )

            tree_a, tree_b = tree_b, tree_a
            swapped = not swapped

        elapsed = time.perf_counter() - t0
        return PlanningResult(
            False,
            planning_time=elapsed,
            iterations=self.max_iter,
            tree_size=len(tree_a) + len(tree_b),
            message=f"达到最大迭代次数 ({self.max_iter})",
        )

    # ------------------------------------------------------------------
    # 内部方法
    # ------------------------------------------------------------------

    def _sample(self) -> np.ndarray:
        return np.random.uniform(self.limits[:, 0], self.limits[:, 1])

    def _nearest(self, tree: List[_Node], q: np.ndarray) -> _Node:
        best, best_d = tree[0], float("inf")
        for node in tree:
            d = np.linalg.norm(node.config - q)
            if d < best_d:
                best, best_d = node, d
        return best

    def _steer(self, q_from: np.ndarray, q_to: np.ndarray) -> np.ndarray:
        diff = q_to - q_from
        dist = np.linalg.norm(diff)
        if dist <= self.step_size:
            return q_to.copy()
        return q_from + diff / dist * self.step_size

    def _segment_valid(self, q1: np.ndarray, q2: np.ndarray) -> bool:
        dist = np.linalg.norm(q2 - q1)
        n = max(2, int(np.ceil(dist / self.interp_res)))
        for i in range(1, n + 1):
            q = q1 + (q2 - q1) * (i / n)
            if self.collision_fn(q):
                return False
        return True

    def _extend(self, tree: List[_Node], q_target: np.ndarray):
        near = self._nearest(tree, q_target)
        q_new = self._steer(near.config, q_target)
        if self._segment_valid(near.config, q_new):
            node = _Node(q_new, near)
            tree.append(node)
            if np.linalg.norm(q_new - q_target) < self.goal_tol:
                return "reached", node
            return "advanced", node
        return "trapped", None

    def _connect(self, tree: List[_Node], q_target: np.ndarray):
        last_node = None
        while True:
            status, node = self._extend(tree, q_target)
            if status == "reached":
                return "reached", node
            if status == "trapped":
                return "trapped", last_node
            last_node = node

    def _extract(
        self,
        node_a: _Node,
        node_b: _Node,
        tree_a: List[_Node],
        tree_b: List[_Node],
        start: np.ndarray,
        swapped: bool,
    ) -> List[np.ndarray]:
        seg_a: List[np.ndarray] = []
        n = node_a
        while n is not None:
            seg_a.append(n.config.copy())
            n = n.parent

        seg_b: List[np.ndarray] = []
        n = node_b
        while n is not None:
            seg_b.append(n.config.copy())
            n = n.parent

        a_root = tree_a[0].config
        if swapped:
            a_root = tree_b[0].config
            seg_a, seg_b = seg_b, seg_a

        if np.linalg.norm(a_root - start) < 1e-6:
            seg_a.reverse()
            return seg_a + seg_b
        else:
            seg_b.reverse()
            return seg_b + seg_a

    def _smooth(
        self, path: List[np.ndarray], max_attempts: int
    ) -> List[np.ndarray]:
        if len(path) <= 2:
            return path
        result = list(path)
        for _ in range(max_attempts):
            if len(result) <= 2:
                break
            i = np.random.randint(0, len(result) - 2)
            j = np.random.randint(i + 2, len(result))
            if self._segment_valid(result[i], result[j]):
                result = result[: i + 1] + result[j:]
        return result

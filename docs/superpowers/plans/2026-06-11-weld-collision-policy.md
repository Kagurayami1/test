# Weld Collision Policy Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move welding path collision handling from ad-hoc contact filters toward an explicit welding collision policy inspired by the ROS/MoveIt reference project.

**Architecture:** Keep MuJoCo/PySide as the runtime. Add a small pure-Python collision policy that classifies contacts by body/geom role, then call it from the existing MuJoCo contact scans in `robot_demo_pyside6.py`. Keep existing path and IK behavior unchanged unless the new policy gives the same or stricter collision decision.

**Tech Stack:** Python 3.11, NumPy, MuJoCo Python bindings, PySide6, pytest.

---

### Task 1: Add Pure Collision Policy

**Files:**
- Create: `welding_app/backend/simulation/weld_collision_policy.py`
- Create: `tests/test_weld_collision_policy.py`
- Modify: `welding_app/backend/simulation/robot_demo_pyside6.py`

- [x] **Step 1: Write failing tests**

Add tests for ignored scene contacts, hard tool-body/workpiece collisions, robot-body/workpiece collisions, and future allowed tool-tip/seam contact.

- [x] **Step 2: Verify red**

Run `python -m pytest tests/test_weld_collision_policy.py -q`; expected failure is `ModuleNotFoundError` before implementation.

- [x] **Step 3: Implement policy**

Create a focused module with `WeldContactInfo`, `WeldCollisionDecision`, and `classify_weld_contact`.

- [x] **Step 4: Integrate policy**

Replace the repeated collision filtering logic in `robot_demo_pyside6.py` with calls to the policy helper while preserving existing ignored-pair behavior.

- [x] **Step 5: Verify green**

Run focused collision/path tests.

### Task 2: Keep Reference-Project Safety Concepts Local

**Files:**
- Modify: `welding_app/backend/simulation/weld_motion_plan.py`
- Test: `tests/test_weld_motion_plan.py`

- [x] **Step 1: Add safe-point helper tests**

Lock the idea that approach/retreat points are generated along a torch standoff direction rather than blindly through the workpiece.

- [x] **Step 2: Implement only if needed**

If current `align_approach_retreat_with_weld_pose` already satisfies the test, keep it as-is and avoid extra code.

### Task 3: Verification

**Files:**
- Test suite only.

- [x] **Step 1: Run focused tests**

Run collision, pose, motion-plan, joint-planner, and weld preview tests.

- [x] **Step 2: Compile UI module**

Run `python -m py_compile welding_app/backend/simulation/robot_demo_pyside6.py`.

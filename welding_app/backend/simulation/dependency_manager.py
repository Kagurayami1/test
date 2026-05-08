"""依赖检测与自动安装模块。

该模块会在主程序导入第三方库之前运行，确保运行仿真所需的所有
Python 包都已安装且版本满足兼容性要求。若检测到缺失或版本过低，
会自动调用 pip 进行安装/升级。
"""

from __future__ import annotations

import importlib
import importlib.metadata as importlib_metadata
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, List


@dataclass
class PackageSpec:
    """描述单个依赖包的结构。"""

    package: str  # pip 包名
    import_name: str  # 导入名
    version_spec: str  # 版本要求表达式（如 '>=1.0.0' 或 '==3.1.4'）
    post_install_hook: Callable[[], None] | None = None


REQUIRED_PACKAGES: List[PackageSpec] = [
    PackageSpec("pip", "pip", ">=23.0"),
    PackageSpec("setuptools", "setuptools", ">=68.0"),
    PackageSpec("wheel", "wheel", ">=0.38"),
    PackageSpec("numpy", "numpy", ">=1.23"),
    PackageSpec("mujoco", "mujoco", ">=3.1.4"),
    PackageSpec("glfw", "glfw", ">=2.6.4"),
    PackageSpec("PyOpenGL", "OpenGL", ">=3.1.7"),
    PackageSpec("matplotlib", "matplotlib", ">=3.6"),
]


def _version_satisfies(dist_name: str, spec: str) -> bool:
    """判断安装的版本是否满足指定 spec。"""

    try:
        installed = importlib_metadata.version(dist_name)
    except importlib_metadata.PackageNotFoundError:
        return False

    if spec.startswith("=="):
        required = spec[2:]
        return installed == required
    if spec.startswith(">="):
        required = spec[2:]
        return tuple(map(int, installed.split("."))) >= tuple(
            map(int, required.split("."))
        )
    # 简单回退：若 spec 为空或格式不识别，则视为通过
    return True


def _install_package(pkg: PackageSpec) -> None:
    """通过 pip 安装/升级指定包。"""

    command = [
        sys.executable,
        "-m",
        "pip",
        "install",
        f"{pkg.package}{pkg.version_spec}",
    ]
    print(f"[DependencyManager] 安装/升级 {pkg.package}{pkg.version_spec} ...")
    subprocess.check_call(command)
    if pkg.post_install_hook:
        pkg.post_install_hook()


def ensure_dependencies() -> None:
    """确保所有依赖已满足。"""

    for pkg in REQUIRED_PACKAGES:
        try:
            module = importlib.import_module(pkg.import_name)
            del module  # 仅用于检测导入是否成功
        except ImportError:
            _install_package(pkg)
            continue

        if not _version_satisfies(pkg.package, pkg.version_spec):
            _install_package(pkg)


__all__ = ["ensure_dependencies", "REQUIRED_PACKAGES", "PackageSpec"]
# -*- coding: utf-8 -*-
"""
pyqt6 rezbuild.py - rez variants 기반 빌드
REZ 환경변수로 하드코딩 제거
PyQt6는 abi3 (stable ABI) wheel이므로 python-3 단일 variant 사용
"""
import os
import sys
import shutil
import subprocess
import glob


def run_cmd(cmd, cwd=None, env=None):
    """명령 실행"""
    print(f"[RUN] {cmd}  (cwd={cwd})")
    subprocess.run(
        ["bash", "-lc", cmd],
        cwd=cwd,
        check=True,
        env=env or os.environ.copy(),
    )


def clean_build_dir(path):
    """빌드 디렉토리 클린업 (*.rxt, variant.json 보존)"""
    if os.path.isdir(path):
        print(f"Cleaning build directory (preserving .rxt/.json): {path}")
        for item in os.listdir(path):
            if item.endswith(".rxt") or item == "variant.json":
                continue
            full = os.path.join(path, item)
            if os.path.isdir(full):
                shutil.rmtree(full)
            else:
                os.remove(full)


def clean_install_dir(path):
    """설치 디렉토리 제거"""
    if os.path.isdir(path):
        print(f"Removing install directory: {path}")
        shutil.rmtree(path)


def build(source_path, build_path, install_path, targets):
    version = os.environ.get("REZ_BUILD_PROJECT_VERSION")
    if not version:
        sys.exit("REZ_BUILD_PROJECT_VERSION not set")

    # ── Python executable (REZ_PYTHON_ROOT 활용) ──
    python_root = os.environ.get("REZ_PYTHON_ROOT", "")
    python_exe = os.path.join(python_root, "bin", "python3") if python_root else ""
    if not python_exe or not os.path.exists(python_exe):
        python_exe = shutil.which("python3") or sys.executable
        print(f"Warning: Rez Python not found, using: {python_exe}")
    else:
        print(f"Using Python: {python_exe}")

    # ── variant subpath ──
    variant_subpath = os.environ.get("REZ_BUILD_VARIANT_SUBPATH", "")

    # ── 빌드/설치 디렉토리 준비 ──
    clean_build_dir(build_path)
    os.makedirs(build_path, exist_ok=True)

    install_root = install_path
    if "install" in targets:
        install_root = f"/core/Linux/APPZ/packages/pyqt6/{version}/{variant_subpath}"
        clean_install_dir(install_root)
        os.makedirs(install_root, exist_ok=True)
        # 홈 packages 디렉토리도 삭제
        home_install = os.path.expanduser(f"~/packages/pyqt6/{version}/{variant_subpath}")
        clean_install_dir(home_install)

    # ── 빌드 환경 구성 ──
    build_env = os.environ.copy()
    build_env["PYTHON"] = python_exe
    build_env["PYTHON3"] = python_exe

    # ── wheelhouse 준비 ──
    wheelhouse = os.path.join(build_path, "wheelhouse")
    os.makedirs(wheelhouse, exist_ok=True)

    # ── wheel 만들기 (PyPI에서 다운로드) ──
    run_cmd(f"{python_exe} -m pip wheel PyQt6=={version} --no-deps -w \"{wheelhouse}\"", env=build_env)
    run_cmd(f"{python_exe} -m pip wheel tomli --no-deps --no-binary :all: -w \"{wheelhouse}\"", env=build_env)

    # ── PyQt6-sip: 여러 Python 버전의 wheel 다운로드 ──
    # PyQt6-sip은 cpython 버전별 .so를 포함하므로 각 버전 wheel을 따로 받음
    sip_wheelhouse = os.path.join(build_path, "sip_wheels")
    os.makedirs(sip_wheelhouse, exist_ok=True)
    supported_pythons = ["3.10", "3.11", "3.12", "3.13"]
    platforms = [
        "--platform", "manylinux_2_5_x86_64",
        "--platform", "manylinux1_x86_64",
        "--platform", "manylinux_2_17_x86_64",
        "--platform", "manylinux2014_x86_64",
        "--platform", "linux_x86_64",
    ]
    platform_args = " ".join(platforms)
    for pyver in supported_pythons:
        try:
            run_cmd(
                f"{python_exe} -m pip download PyQt6-sip --no-deps"
                f" --only-binary :all: --python-version {pyver}"
                f" {platform_args}"
                f" -d \"{sip_wheelhouse}\"",
                env=build_env,
            )
        except Exception as e:
            print(f"Warning: PyQt6-sip for Python {pyver} download failed: {e}")

    # ── wheel 찾기 ──
    whls = glob.glob(os.path.join(wheelhouse, "*.whl"))
    if not whls:
        raise RuntimeError("No wheel files found")
    sip_whls = glob.glob(os.path.join(sip_wheelhouse, "*.whl"))
    print(f"Built wheels: {whls}")
    print(f"PyQt6-sip wheels: {sip_whls}")

    # ── site-packages 풀기 (abi3이므로 python3 공통 경로) ──
    sp_dir = os.path.join(install_root, "lib", "python3", "site-packages")
    bin_dir = os.path.join(install_root, "bin")
    os.makedirs(sp_dir, exist_ok=True)
    os.makedirs(bin_dir, exist_ok=True)

    for w in whls:
        print(f"Installing wheel: {os.path.basename(w)}")
        run_cmd(f"{python_exe} -m zipfile -e \"{w}\" \"{sp_dir}\"", env=build_env)

    # ── PyQt6-sip wheels 풀기 (버전별 sip.cpython-3XX.so 설치) ──
    for w in sip_whls:
        print(f"Installing PyQt6-sip wheel: {os.path.basename(w)}")
        run_cmd(f"{python_exe} -m zipfile -e \"{w}\" \"{sp_dir}\"", env=build_env)

    # ── wheel .data/scripts 복사 ──
    for w in whls:
        base = os.path.splitext(os.path.basename(w))[0]
        data_scripts = os.path.join(sp_dir, base + ".data", "scripts")
        if os.path.isdir(data_scripts):
            for fname in os.listdir(data_scripts):
                src = os.path.join(data_scripts, fname)
                dst = os.path.join(bin_dir, fname)
                print(f"Copying script: {fname}")
                shutil.copy2(src, dst)
                os.chmod(dst, 0o755)

    # ── package.py 복사 (버전 루트에 1개) ──
    if "install" in targets:
        server_base = f"/core/Linux/APPZ/packages/pyqt6/{version}"
        os.makedirs(server_base, exist_ok=True)
        dst_pkg = os.path.join(server_base, "package.py")
        print(f"Copying package.py -> {dst_pkg}")
        shutil.copy(os.path.join(source_path, "package.py"), dst_pkg)

        # 빌드 마커
        marker = os.path.join(build_path, "build.rxt")
        print(f"Touching build marker: {marker}")
        open(marker, "a").close()

    print(f"pyqt6-{version} build/install complete: {install_root}")


if __name__ == "__main__":
    build(
        source_path  = os.environ["REZ_BUILD_SOURCE_PATH"],
        build_path   = os.environ["REZ_BUILD_PATH"],
        install_path = os.environ["REZ_BUILD_INSTALL_PATH"],
        targets      = sys.argv[1:]
    )

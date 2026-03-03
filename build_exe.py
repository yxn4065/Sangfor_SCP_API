# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : build_exe.py
# @Date : 2026/2/24
# @IDE : PyCharm(2025.1) Python3.9.13
# @Description : PyInstaller 打包脚本 - 将云主机数据管理工具打包为单个exe

import subprocess
import sys
import os

# ── 配置 ──────────────────────────────────────────────
VENV_DIR = "build_venv"                          # 干净的打包专用 venv
ICON_PATH = r"E:\PythonCode5\云主机数据获取及处理\favicon.ico"  # 程序图标
ENTRY = "云主机数据管理工具.py"
APP_NAME = "楚雄移动SCP云平台巡检处理工具v1.6.8"


def main():
    # 确保在项目目录下运行
    script_dir = os.path.dirname(os.path.abspath(__file__))
    os.chdir(script_dir)

    if not os.path.exists(ENTRY):
        print(f"错误: 找不到入口文件 {ENTRY}")
        sys.exit(1)

    # 使用 venv 中的 Python 调用 PyInstaller
    venv_python = os.path.join(script_dir, VENV_DIR, "Scripts", "python.exe")
    if not os.path.exists(venv_python):
        print(f"错误: 找不到 venv Python: {venv_python}")
        print("请先执行: python -m venv build_venv && build_venv\\Scripts\\pip install ...")
        sys.exit(1)

    print(f"使用 venv Python: {venv_python}")

    # 验证 PyInstaller 可用
    ret = subprocess.run([venv_python, "-c", "import PyInstaller; print(PyInstaller.__version__)"],
                         capture_output=True, text=True)
    if ret.returncode != 0:
        print("venv 中 PyInstaller 不可用，请检查依赖")
        sys.exit(1)
    print(f"PyInstaller 版本: {ret.stdout.strip()}")

    cmd = [
        venv_python, "-m", "PyInstaller",
        "--onefile",
        "--noconsole",
        f"--name={APP_NAME}",
        # 图标
        f"--icon={ICON_PATH}",
        # 隐式依赖
        "--hidden-import=openpyxl",
        "--hidden-import=pandas",
        "--hidden-import=requests",
        "--hidden-import=urllib3",
        "--hidden-import=charset_normalizer",
        "--hidden-import=certifi",
        "--hidden-import=docx",
        "--hidden-import=lxml",
        "--hidden-import=matplotlib",
        "--hidden-import=matplotlib.pyplot",
        "--hidden-import=matplotlib.backends.backend_agg",
        # 将依赖的项目模块打包进去
        f"--add-data=SCPAPI.py;.",
        f"--add-data=云主机数据清洗处理.py;.",
        f"--add-data=告警数据清洗处理.py;.",
        f"--add-data=env_check.py;.",
        f"--add-data=config.json;.",
        # 额外的 EC2 模块（SCPAPI 依赖）
        f"--add-data=EC2.py;.",
        # 排除不需要的大型模块以减小体积
        "--exclude-module=tkinter.test",
        "--exclude-module=pytest",
        "--exclude-module=IPython",
        "--exclude-module=notebook",
        "--exclude-module=scipy",
        "--exclude-module=PyQt5",
        "--exclude-module=PyQt6",
        "--exclude-module=PySide2",
        "--exclude-module=PySide6",
        "--exclude-module=wx",
        "--exclude-module=gi",
        "--exclude-module=cairo",
        "--exclude-module=gtk",
        "--exclude-module=matplotlib.backends.backend_qt5agg",
        "--exclude-module=matplotlib.backends.backend_qt5",
        "--exclude-module=matplotlib.backends.backend_gtk3agg",
        "--exclude-module=matplotlib.backends.backend_gtk3",
        "--exclude-module=matplotlib.backends.backend_wxagg",
        "--exclude-module=matplotlib.backends.backend_wx",
        "--exclude-module=matplotlib.backends.backend_tkagg",
        # 清理上次构建
        "--clean",
        "-y",
        ENTRY,
    ]

    print("=" * 60)
    print("开始打包...")
    print(f"命令: {' '.join(cmd)}")
    print("=" * 60)

    result = subprocess.run(cmd)

    if result.returncode == 0:
        exe_path = os.path.join("dist", "云主机数据管理工具.exe")
        if os.path.exists(exe_path):
            size_mb = os.path.getsize(exe_path) / (1024 * 1024)
            print("=" * 60)
            print(f"打包成功!")
            print(f"输出文件: {os.path.abspath(exe_path)}")
            print(f"文件大小: {size_mb:.1f} MB")
            print("=" * 60)
        else:
            print("打包命令执行完成，但未找到输出文件")
    else:
        print(f"打包失败，返回码: {result.returncode}")
        sys.exit(1)


if __name__ == '__main__':
    main()

# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : env_check.py
# @Date : 2026/2/9 15:39 
# @IDE : PyCharm(2025.1) Python3.9.13

import os
import sys
import json
import socket
import subprocess
import platform
import tempfile
from typing import Tuple, Optional, List, Callable
from dataclasses import dataclass
from enum import Enum


class CheckStatus(Enum):
    """检查状态枚举"""
    PASS = "通过"
    FAIL = "失败"
    WARNING = "警告"
    SKIP = "跳过"


@dataclass
class CheckResult:
    """检查结果数据类"""
    name: str
    status: CheckStatus
    message: str
    detail: Optional[str] = None

    def __str__(self):
        status_icon = {
            CheckStatus.PASS: "✓",
            CheckStatus.FAIL: "✗",
            CheckStatus.WARNING: "⚠",
            CheckStatus.SKIP: "-"
        }
        icon = status_icon.get(self.status, "?")
        result = f"[{icon}] {self.name}: {self.status.value}"
        if self.message:
            result += f" - {self.message}"
        if self.detail:
            result += f"\n    详情: {self.detail}"
        return result


class EnvironmentChecker:
    """环境配置检查器"""

    # 默认SCP服务器配置
    DEFAULT_HOST = "10.32.8.79"
    DEFAULT_PORT = 4430

    # 必需的依赖包列表
    REQUIRED_PACKAGES = [
        ('requests', 'HTTP请求库'),
        ('urllib3', 'URL处理库'),
        ('pandas', '数据处理库'),
        ('openpyxl', 'Excel读写库'),
        ('docx', 'Word文档库(python-docx)'),
        ('matplotlib', '图表生成库'),
    ]

    # SSL VPN相关提示
    VPN_REMINDER = """
╔══════════════════════════════════════════════════════════════════╗
║                    SSL VPN 连接提醒                              ║
╠══════════════════════════════════════════════════════════════════╣
║  无法连接到 SCP 服务器 {host}:{port}                             ║
║                                                                  ║
║  可能原因：                                                      ║
║  1. SSL VPN 未连接                                               ║
║  2. SSL VPN 已连接但路由配置不正确                               ║
║  3. 网络防火墙阻挡                                               ║
║  4. SCP 服务器未运行                                             ║
║                                                                  ║
║  解决步骤：                                                      ║
║  1. 请检查 SSL VPN 客户端是否已连接                              ║
║  2. 确认 VPN 分配的内网网段包含 {host}                           ║
║  3. 尝试在浏览器访问 https://{host}:{port}                       ║
║  4. 联系网络管理员确认路由配置                                   ║
╚══════════════════════════════════════════════════════════════════╝
"""

    def __init__(self, host: str = None, port: int = None, config_path: str = None):
        """
        初始化环境检查器
        :param host: SCP服务器地址
        :param port: SCP服务器端口
        :param config_path: 配置文件路径
        """
        self.config_path = config_path
        self.config = {}
        
        # 尝试从配置文件读取
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
            except:
                pass
        
        # 优先使用参数，其次配置文件，最后默认值
        self.host = host or self.config.get('host', self.DEFAULT_HOST)
        self.port = port or self.config.get('port', self.DEFAULT_PORT)
        
        self.results: List[CheckResult] = []
        self.system = platform.system().lower()
        self.app_dir = os.path.dirname(os.path.abspath(__file__))

    def _ping_host(self, host: str, count: int = 2, timeout: int = 2) -> Tuple[bool, str]:
        """
        使用系统ping命令检查主机连通性
        """
        try:
            if self.system == "windows":
                cmd = ["ping", "-n", str(count), "-w", str(timeout * 1000), host]
            else:
                cmd = ["ping", "-c", str(count), "-W", str(timeout), host]

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding='utf-8',
                errors='ignore',
                timeout=timeout * count + 5
            )

            success = result.returncode == 0
            if success:
                return True, "主机可达"
            else:
                return False, "主机不可达"

        except subprocess.TimeoutExpired:
            return False, "Ping超时"
        except Exception as e:
            return False, f"Ping执行异常: {str(e)}"

    def _check_tcp_port(self, host: str, port: int, timeout: int = 5) -> Tuple[bool, str]:
        """
        检查TCP端口是否开放
        """
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(timeout)
            result = sock.connect_ex((host, port))
            sock.close()

            if result == 0:
                return True, f"端口 {port} 开放"
            else:
                return False, f"端口 {port} 未开放 (错误码: {result})"

        except socket.gaierror:
            return False, f"无法解析主机名 {host}"
        except socket.timeout:
            return False, f"连接超时 ({timeout}秒)"
        except Exception as e:
            return False, f"连接异常: {str(e)}"

    def check_python_version(self) -> CheckResult:
        """检查Python版本"""
        version = sys.version_info
        version_str = f"{version.major}.{version.minor}.{version.micro}"

        if version.major >= 3 and version.minor >= 8:
            status = CheckStatus.PASS
            message = f"Python {version_str}"
        else:
            status = CheckStatus.WARNING
            message = f"Python {version_str} 版本过低，建议升级至3.8+"

        return CheckResult(
            name="Python版本",
            status=status,
            message=message
        )

    def check_required_packages(self) -> CheckResult:
        """检查必要的Python包"""
        missing = []
        installed = []

        for package, desc in self.REQUIRED_PACKAGES:
            try:
                __import__(package)
                installed.append(package)
            except ImportError:
                missing.append(f"{package}({desc})")

        if not missing:
            return CheckResult(
                name="依赖包检查",
                status=CheckStatus.PASS,
                message=f"已安装 {len(installed)} 个依赖包"
            )
        else:
            return CheckResult(
                name="依赖包检查",
                status=CheckStatus.FAIL,
                message=f"缺少 {len(missing)} 个依赖包",
                detail=f"缺失: {', '.join(missing)}"
            )

    def check_config_file(self) -> CheckResult:
        """检查配置文件"""
        if not self.config_path:
            config_path = os.path.join(self.app_dir, 'config.json')
        else:
            config_path = self.config_path
        
        if not os.path.exists(config_path):
            return CheckResult(
                name="配置文件",
                status=CheckStatus.WARNING,
                message="config.json 不存在",
                detail="首次使用请在界面中配置API参数"
            )
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            required_keys = ['host', 'port', 'access_key', 'secret_key']
            missing_keys = [k for k in required_keys if not config.get(k)]
            
            if missing_keys:
                return CheckResult(
                    name="配置文件",
                    status=CheckStatus.WARNING,
                    message="配置不完整",
                    detail=f"缺少配置项: {', '.join(missing_keys)}"
                )
            
            return CheckResult(
                name="配置文件",
                status=CheckStatus.PASS,
                message="配置文件有效"
            )
            
        except json.JSONDecodeError:
            return CheckResult(
                name="配置文件",
                status=CheckStatus.FAIL,
                message="配置文件格式错误",
                detail="config.json 不是有效的JSON格式"
            )
        except Exception as e:
            return CheckResult(
                name="配置文件",
                status=CheckStatus.FAIL,
                message="读取配置文件失败",
                detail=str(e)
            )

    def check_file_permissions(self) -> CheckResult:
        """检查文件系统读写权限"""
        test_file = None
        try:
            # 测试在应用目录写入文件
            test_file = os.path.join(self.app_dir, '.env_check_test')
            with open(test_file, 'w', encoding='utf-8') as f:
                f.write('test')
            
            # 测试读取
            with open(test_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 测试删除
            os.remove(test_file)
            
            return CheckResult(
                name="文件读写权限",
                status=CheckStatus.PASS,
                message="应用目录可读写"
            )
            
        except PermissionError:
            return CheckResult(
                name="文件读写权限",
                status=CheckStatus.FAIL,
                message="应用目录无写入权限",
                detail="请检查文件夹权限或以管理员身份运行"
            )
        except Exception as e:
            return CheckResult(
                name="文件读写权限",
                status=CheckStatus.WARNING,
                message="权限检查异常",
                detail=str(e)
            )
        finally:
            if test_file and os.path.exists(test_file):
                try:
                    os.remove(test_file)
                except:
                    pass

    def check_temp_directory(self) -> CheckResult:
        """检查临时目录"""
        try:
            temp_dir = tempfile.gettempdir()
            test_file = os.path.join(temp_dir, '.env_check_temp_test')
            
            with open(test_file, 'w') as f:
                f.write('test')
            os.remove(test_file)
            
            return CheckResult(
                name="临时目录",
                status=CheckStatus.PASS,
                message=f"临时目录可用"
            )
        except Exception as e:
            return CheckResult(
                name="临时目录",
                status=CheckStatus.WARNING,
                message="临时目录可能不可用",
                detail=str(e)
            )

    def check_network_connectivity(self) -> CheckResult:
        """检查网络连通性（ICMP Ping）"""
        success, detail = self._ping_host(self.host)

        if success:
            return CheckResult(
                name="网络连通性(ICMP)",
                status=CheckStatus.PASS,
                message=f"可以ping通 {self.host}",
                detail=detail
            )
        else:
            return CheckResult(
                name="网络连通性(ICMP)",
                status=CheckStatus.FAIL,
                message=f"无法ping通 {self.host}",
                detail=detail
            )

    def check_scp_port(self) -> CheckResult:
        """检查SCP服务端口连通性"""
        success, detail = self._check_tcp_port(self.host, self.port)

        if success:
            return CheckResult(
                name="SCP服务端口(TCP)",
                status=CheckStatus.PASS,
                message=f"可连接 {self.host}:{self.port}",
                detail=detail
            )
        else:
            return CheckResult(
                name="SCP服务端口(TCP)",
                status=CheckStatus.FAIL,
                message=f"无法连接 {self.host}:{self.port}",
                detail=detail
            )

    def run_all_checks(self, verbose: bool = True, 
                       progress_callback: Callable[[str, int, int], None] = None,
                       skip_network: bool = False) -> Tuple[bool, List[CheckResult]]:
        """
        运行所有检查
        :param verbose: 是否打印详细信息
        :param progress_callback: 进度回调 callback(check_name, current, total)
        :param skip_network: 是否跳过网络检查
        :return: (是否所有关键检查都通过, 检查结果列表)
        """
        self.results = []
        
        checks = [
            ("Python版本", self.check_python_version),
            ("依赖包", self.check_required_packages),
            ("配置文件", self.check_config_file),
            ("文件权限", self.check_file_permissions),
            ("临时目录", self.check_temp_directory),
        ]
        
        if not skip_network:
            checks.extend([
                ("网络连通性", self.check_network_connectivity),
                ("SCP服务端口", self.check_scp_port),
            ])
        
        total = len(checks)
        
        if verbose:
            print("=" * 50)
            print("环境初始化检查")
            print("=" * 50)

        for idx, (name, check_func) in enumerate(checks):
            if progress_callback:
                progress_callback(name, idx + 1, total)
            
            if verbose:
                print(f"正在检查: {name}...")
            
            result = check_func()
            self.results.append(result)
            
            if verbose:
                print(f"  {result}")

        # 判断关键检查是否通过
        critical_failed = False
        for result in self.results:
            if result.status == CheckStatus.FAIL:
                if result.name in ["依赖包检查", "文件读写权限", "SCP服务端口(TCP)"]:
                    critical_failed = True
                    break

        if verbose:
            print("\n" + "=" * 50)
            if critical_failed:
                print("✗ 环境检查未通过，部分功能可能无法正常使用")
            else:
                print("✓ 环境检查通过")
            print("=" * 50)

        return not critical_failed, self.results

    def get_summary(self) -> dict:
        """获取检查结果摘要"""
        summary = {
            'total': len(self.results),
            'passed': 0,
            'failed': 0,
            'warnings': 0,
            'skipped': 0,
            'details': []
        }
        
        for result in self.results:
            if result.status == CheckStatus.PASS:
                summary['passed'] += 1
            elif result.status == CheckStatus.FAIL:
                summary['failed'] += 1
            elif result.status == CheckStatus.WARNING:
                summary['warnings'] += 1
            else:
                summary['skipped'] += 1
            
            summary['details'].append({
                'name': result.name,
                'status': result.status.value,
                'message': result.message,
                'detail': result.detail
            })
        
        return summary


def check_environment(host: str = None,
                      port: int = None,
                      config_path: str = None,
                      exit_on_fail: bool = False,
                      skip_network: bool = False) -> Tuple[bool, List[CheckResult]]:
    """
    便捷函数：检查环境配置
    :param host: SCP服务器地址
    :param port: SCP服务器端口
    :param config_path: 配置文件路径
    :param exit_on_fail: 检查失败时是否退出程序
    :param skip_network: 是否跳过网络检查
    :return: (是否检查通过, 检查结果列表)
    """
    checker = EnvironmentChecker(host=host, port=port, config_path=config_path)
    passed, results = checker.run_all_checks(skip_network=skip_network)

    if not passed and exit_on_fail:
        print("\n程序退出：环境检查未通过")
        sys.exit(1)

    return passed, results


def run_gui_check(parent=None, config_path: str = None, 
                  skip_network: bool = False) -> Tuple[bool, str, bool, bool]:
    """
    GUI友好的环境检查（带进度对话框，实时显示结果）
    :param parent: 父窗口
    :param config_path: 配置文件路径
    :param skip_network: 是否跳过网络检查
    :return: (是否通过, 结果摘要文本, 网络是否失败, 是否应自动测试连接)
    """
    # 先检查配置文件是否存在且有有效的host
    config_exists = False
    config_has_host = False
    if config_path:
        check_config_path = config_path
    else:
        check_config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
    
    if os.path.exists(check_config_path):
        try:
            with open(check_config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            config_exists = True
            if config.get('host') and config.get('port'):
                config_has_host = True
        except:
            pass
    
    # 如果没有配置文件或没有host配置，自动跳过网络检查
    actual_skip_network = skip_network or not config_has_host
    
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        passed, results = check_environment(config_path=config_path, skip_network=actual_skip_network)
        summary = "\n".join([str(r) for r in results])
        return passed, summary, False, False
    
    # 创建进度对话框
    dialog = tk.Toplevel(parent) if parent else tk.Tk()
    dialog.title("环境初始化检查")
    dialog.geometry("450x350")
    dialog.resizable(False, False)
    
    # 居中显示
    dialog.update_idletasks()
    width = dialog.winfo_width()
    height = dialog.winfo_height()
    x = (dialog.winfo_screenwidth() // 2) - (width // 2)
    y = (dialog.winfo_screenheight() // 2) - (height // 2)
    dialog.geometry(f'{width}x{height}+{x}+{y}')
    
    # 禁止关闭
    dialog.protocol("WM_DELETE_WINDOW", lambda: None)
    
    # UI 元素
    ttk.Label(dialog, text="正在进行环境初始化检查...", font=('微软雅黑', 11, 'bold')).pack(pady=10)
    
    # 检查项列表框架
    list_frame = ttk.Frame(dialog)
    list_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=5)
    
    # 存储检查项标签
    check_labels = {}
    check_items = [
        ("python", "Python版本"),
        ("packages", "依赖包检查"),
        ("config", "配置文件"),
        ("permission", "文件读写权限"),
        ("temp", "临时目录"),
    ]
    if not actual_skip_network:
        check_items.extend([
            ("network", "网络连通性"),
            ("scp_port", "SCP服务端口"),
        ])
    
    for key, name in check_items:
        row = ttk.Frame(list_frame)
        row.pack(fill=tk.X, pady=3)
        
        status_label = ttk.Label(row, text="○", width=3, font=('微软雅黑', 12))
        status_label.pack(side=tk.LEFT)
        
        name_label = ttk.Label(row, text=name, font=('微软雅黑', 10))
        name_label.pack(side=tk.LEFT, padx=5)
        
        msg_label = ttk.Label(row, text="等待检查...", font=('微软雅黑', 9), foreground='gray')
        msg_label.pack(side=tk.RIGHT)
        
        check_labels[key] = (status_label, msg_label)
    
    # 分隔线
    ttk.Separator(dialog, orient='horizontal').pack(fill=tk.X, padx=20, pady=10)
    
    # 结果标签
    result_var = tk.StringVar(value="")
    result_label = ttk.Label(dialog, textvariable=result_var, font=('微软雅黑', 11, 'bold'))
    result_label.pack(pady=5)
    
    # 存储结果
    check_result = {'passed': False, 'summary': '', 'network_failed': False, 'network_passed': False}
    
    def update_check_status(key, status, message):
        """更新检查项状态"""
        if key in check_labels:
            status_label, msg_label = check_labels[key]
            if status == CheckStatus.PASS:
                status_label.config(text="✓", foreground='green')
                msg_label.config(text=message, foreground='green')
            elif status == CheckStatus.FAIL:
                status_label.config(text="✗", foreground='red')
                msg_label.config(text=message, foreground='red')
            elif status == CheckStatus.WARNING:
                status_label.config(text="⚠", foreground='orange')
                msg_label.config(text=message, foreground='orange')
            else:
                status_label.config(text="-", foreground='gray')
                msg_label.config(text=message, foreground='gray')
            dialog.update()
    
    def run_checks():
        checker = EnvironmentChecker(config_path=check_config_path)
        results = []
        
        # 检查映射
        check_map = [
            ("python", checker.check_python_version),
            ("packages", checker.check_required_packages),
            ("config", checker.check_config_file),
            ("permission", checker.check_file_permissions),
            ("temp", checker.check_temp_directory),
        ]
        if not actual_skip_network:
            check_map.extend([
                ("network", checker.check_network_connectivity),
                ("scp_port", checker.check_scp_port),
            ])
        
        for key, check_func in check_map:
            # 更新为"检查中"
            if key in check_labels:
                status_label, msg_label = check_labels[key]
                status_label.config(text="◎", foreground='blue')
                msg_label.config(text="检查中...", foreground='blue')
                dialog.update()
            
            # 执行检查
            import time
            time.sleep(0.2)  # 短暂延迟，让用户看到进度
            result = check_func()
            results.append(result)
            
            # 更新结果
            update_check_status(key, result.status, result.message)
            
            # 检查网络结果
            if key == "scp_port":
                if result.status == CheckStatus.PASS:
                    check_result['network_passed'] = True
                elif result.status == CheckStatus.FAIL:
                    check_result['network_failed'] = True
        
        # 生成摘要
        summary_lines = []
        passed = True
        for r in results:
            icon = {"通过": "✓", "失败": "✗", "警告": "⚠", "跳过": "-"}.get(r.status.value, "?")
            summary_lines.append(f"[{icon}] {r.name}: {r.message}")
            if r.status == CheckStatus.FAIL:
                if r.name in ["依赖包检查", "文件读写权限"]:
                    passed = False
        
        check_result['passed'] = passed
        check_result['summary'] = "\n".join(summary_lines)
        
        # 更新最终结果
        if passed:
            result_var.set("✓ 环境检查通过")
            result_label.config(foreground='green')
        else:
            result_var.set("✗ 环境检查未通过")
            result_label.config(foreground='red')
        
        # 延迟关闭
        dialog.after(500 if passed else 2000, dialog.destroy)
    
    # 延迟执行检查
    dialog.after(300, run_checks)
    
    # 等待对话框关闭
    if parent:
        dialog.transient(parent)
        dialog.grab_set()
        parent.wait_window(dialog)
    else:
        dialog.mainloop()
    
    # 返回: (环境检查通过, 摘要, 网络失败, 网络通过且应自动测试连接)
    auto_test = check_result.get('network_passed', False) and check_result['passed']
    return check_result['passed'], check_result['summary'], check_result.get('network_failed', False), auto_test


# ==================== 命令行运行支持 ====================

if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='环境检查工具')
    parser.add_argument('--host', default=None, help='SCP服务器地址')
    parser.add_argument('--port', type=int, default=None, help='SCP服务器端口')
    parser.add_argument('--config', default='config.json', help='配置文件路径')
    parser.add_argument('--skip-network', action='store_true', help='跳过网络检查')
    parser.add_argument('--gui', action='store_true', help='使用GUI对话框')

    args = parser.parse_args()

    if args.gui:
        passed, summary = run_gui_check(config_path=args.config, skip_network=args.skip_network)
        print(summary)
        sys.exit(0 if passed else 1)
    else:
        passed, results = check_environment(
            host=args.host, 
            port=args.port,
            config_path=args.config,
            skip_network=args.skip_network
        )
        sys.exit(0 if passed else 1)

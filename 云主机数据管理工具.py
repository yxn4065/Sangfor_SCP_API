# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : 云主机数据管理工具.py
# @Date : 2026/2/24
# @IDE : PyCharm(2025.1) Python3.9.13
# @Description : 云主机数据管理GUI工具 - 集成API获取、数据清洗、多维度导出

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import queue
import json
import os
import sys
import importlib
from datetime import datetime, timedelta

import pandas as pd

# 导入项目模块
from SCPAPI import SCPAPIClient
from env_check import run_gui_check, check_environment

# 中文模块名需要 importlib 导入
_cleaner = importlib.import_module('云主机数据清洗处理')
flatten_server = _cleaner.flatten_server
COLUMN_NAME_MAP = _cleaner.COLUMN_NAME_MAP
apply_value_mappings = _cleaner.apply_value_mappings
add_tenant_classification = _cleaner.add_tenant_classification
post_process = _cleaner.post_process

# 导入告警数据清洗处理模块
_alarm_cleaner = importlib.import_module('告警数据清洗处理')
process_alarm_data = _alarm_cleaner.process_alarm_data
filter_today_alarms = _alarm_cleaner.filter_today_alarms
filter_alarms_by_range = _alarm_cleaner.filter_alarms_by_range
TIME_RANGE_MAP = _alarm_cleaner.TIME_RANGE_MAP
get_alarm_statistics = _alarm_cleaner.get_alarm_statistics
export_to_excel = _alarm_cleaner.export_to_excel
generate_daily_report = _alarm_cleaner.generate_daily_report

VERSION = "1.6.8"
CONFIG_FILE = "config.json"

# 强制归入默认分组的规则（根据需要配置）
# 格式说明：
#   'ips': ['10.0.0.']       - 仅按IP前缀匹配
#   'names': ['test-vm']     - 仅按名称包含匹配
#   'combined': [{'name': 'xxx', 'ip': 'yyy'}]  - 名称+IP组合匹配
DEFAULT_GROUP_RULES = {
    'ips': [],
    'names': [],
    'combined': []
}

# 租户分类规则（根据需要配置）
# 格式说明：
#   'project_mapping': {'原租户名': '目标租户名'}  - 所属租户直接映射
#   'path_contains': {'关键字': '目标租户名'}     - 分组路径包含匹配
#   'name_contains': {'关键字': '目标租户名'}     - 云主机名称包含匹配（针对admin租户）
TENANT_RULES = {
    'project_mapping': {},
    'path_contains': {},
    'name_contains': {}
}

# 精简列
SIMPLIFIED_COLUMNS = [
    '云主机名称', 'IP地址', '状态', 'CPU总核数', '内存(GB)',
    '存储(GB)', 'CPU使用率', '内存使用率', '存储使用率',
    '操作系统发行版', '租户', '分组路径',
]

DEFAULT_CONFIG = {
    "host": "10.32.8.79",
    "port": 4430,
    "access_key": "",
    "secret_key": "",
    "region": "cn-south-1",
    "service": "open-api",
    "ec2_role": "admin",
    "app_title": "",  # 工具标题，为空时使用默认
}


class VMManagerGUI:
    def __init__(self):
        self.root = tk.Tk()

        # 先加载配置以获取自定义工具标题
        self.config = DEFAULT_CONFIG.copy()
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    saved = json.load(f)
                self.config.update(saved)
            except Exception:
                pass

        # 使用配置中的工具标题，如果为空则使用默认
        app_title = self.config.get("app_title", "").strip()
        if app_title:
            self.root.title(f"{app_title} v{VERSION}")
        else:
            self.root.title(f"深信服云SCP云主机API数据提取及处理工具 v{VERSION}")

        self.root.geometry("900x700")
        self.root.minsize(800, 700)

        self.log_queue = queue.Queue()
        self.vm_data = None  # 处理后的全量 DataFrame
        self.vm_data_full = None  # 处理后但未移除空列的 DataFrame
        self.alarm_data = None  # 告警数据 DataFrame（过滤后）
        self.alarm_data_all = None  # 告警数据 DataFrame（全部）
        self.alarm_data_raw = None  # 原始告警数据
        self.is_busy = False
        self.connection_verified = False  # 连接验证状态

        self._setup_ui()
        self._load_config()
        self._check_queue()
        self.log("程序启动完成")

    # ── UI 构建 ───────────────────────────────────────────

    def _setup_ui(self):
        # 主容器 - 使用 Canvas+Scrollbar 实现整体可滚动
        main_frame = ttk.Frame(self.root, padding=8)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # === API配置区 ===
        cfg_frame = ttk.LabelFrame(main_frame, text="API配置", padding=6)
        cfg_frame.pack(fill=tk.X, pady=(0, 4))

        row1 = ttk.Frame(cfg_frame)
        row1.pack(fill=tk.X, pady=2)
        ttk.Label(row1, text="SCP访问地址:").pack(side=tk.LEFT)
        self.entry_host = ttk.Entry(row1, width=20)
        self.entry_host.pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(row1, text="端口:").pack(side=tk.LEFT)
        self.entry_port = ttk.Entry(row1, width=8)
        self.entry_port.pack(side=tk.LEFT, padx=(2, 10))

        row2 = ttk.Frame(cfg_frame)
        row2.pack(fill=tk.X, pady=2)
        ttk.Label(row2, text="Access Key:").pack(side=tk.LEFT)
        self.entry_ak = ttk.Entry(row2, width=28, show="*")
        self.entry_ak.pack(side=tk.LEFT, padx=(2, 10))
        ttk.Label(row2, text="Secret Key:").pack(side=tk.LEFT)
        self.entry_sk = ttk.Entry(row2, width=28, show="*")
        self.entry_sk.pack(side=tk.LEFT, padx=(2, 0))

        row3 = ttk.Frame(cfg_frame)
        row3.pack(fill=tk.X, pady=(4, 0))
        self.btn_save_cfg = ttk.Button(row3, text="保存配置", command=self._save_config)
        self.btn_save_cfg.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_show_key = ttk.Button(row3, text="显示密钥", command=self._toggle_key_visibility)
        self.btn_show_key.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_test = ttk.Button(row3, text="测试连接", command=self._test_connection)
        self.btn_test.pack(side=tk.LEFT, padx=(0, 15))
        self.label_conn_status = ttk.Label(row3, text="连接状态: 未验证", foreground='gray')
        self.label_conn_status.pack(side=tk.LEFT)
        self._key_visible = False

        # === 数据操作区 ===
        fetch_frame = ttk.LabelFrame(main_frame, text="数据获取", padding=6)
        fetch_frame.pack(fill=tk.X, pady=(0, 4))

        fetch_row1 = ttk.Frame(fetch_frame)
        fetch_row1.pack(fill=tk.X)
        self.btn_fetch = ttk.Button(fetch_row1, text="获取云主机数据", command=self._fetch_data)
        self.btn_fetch.pack(side=tk.LEFT, padx=(0, 10))
        self.label_status = ttk.Label(fetch_row1, text="状态: 未获取")
        self.label_status.pack(side=tk.LEFT, padx=(0, 10))
        self.label_count = ttk.Label(fetch_row1, text="数量: --")
        self.label_count.pack(side=tk.LEFT, padx=(0, 10))
        self.label_time = ttk.Label(fetch_row1, text="")
        self.label_time.pack(side=tk.LEFT, padx=(0, 30))

        # 告警时间范围选择
        ttk.Label(fetch_row1, text="告警范围:").pack(side=tk.LEFT, padx=(0, 3))
        self.combo_alarm_range = ttk.Combobox(fetch_row1, width=10, state='readonly',
                                              values=list(TIME_RANGE_MAP.keys()))
        self.combo_alarm_range.current(0)  # 默认选择"最近7天"
        self.combo_alarm_range.pack(side=tk.LEFT, padx=(0, 10))

        self.btn_fetch_alarm = ttk.Button(fetch_row1, text="获取告警信息", command=self._fetch_alarm)
        self.btn_fetch_alarm.pack(side=tk.LEFT, padx=(0, 10))
        self.label_alarm_status = ttk.Label(fetch_row1, text="告警状态: 未获取")
        self.label_alarm_status.pack(side=tk.LEFT, padx=(0, 10))
        self.label_alarm_count = ttk.Label(fetch_row1, text="告警数: --")
        self.label_alarm_count.pack(side=tk.LEFT)

        # === 数据导出区 ===
        export_frame = ttk.LabelFrame(main_frame, text="数据导出", padding=6)
        export_frame.pack(fill=tk.X, pady=(0, 4))

        export_row1 = ttk.Frame(export_frame)
        export_row1.pack(fill=tk.X, pady=2)
        self.btn_export_all = ttk.Button(export_row1, text="导出全部云主机信息", command=self._export_all)
        self.btn_export_all.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_export_simple = tk.Button(export_row1, text="导出必要云主机信息",
                                           command=self._export_simplified,
                                           fg="blue", font=("Microsoft YaHei", 9))
        self.btn_export_simple.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_export_alarm = ttk.Button(export_row1, text="仅导出告警云主机信息", command=self._export_alarm)
        self.btn_export_alarm.pack(side=tk.LEFT)

        export_row2 = ttk.Frame(export_frame)
        export_row2.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(export_row2, text="按租户导出:").pack(side=tk.LEFT)
        self.combo_tenant = ttk.Combobox(export_row2, width=25, state="readonly")
        self.combo_tenant.pack(side=tk.LEFT, padx=(4, 6))
        self.btn_export_tenant = ttk.Button(export_row2, text="按租户导出", command=self._export_by_tenant)
        self.btn_export_tenant.pack(side=tk.LEFT, padx=(0, 20))
        self.btn_stats = ttk.Button(export_row2, text="生成所有租户资源统计", command=self._generate_stats)
        self.btn_stats.pack(side=tk.LEFT)

        # 初始禁用导出按钮
        for btn in (self.btn_export_all, self.btn_export_simple,
                    self.btn_export_alarm, self.btn_export_tenant, self.btn_stats):
            btn.config(state=tk.DISABLED)

        # === 告警管理区 ===
        alarm_frame = ttk.LabelFrame(main_frame, text="告警管理", padding=6)
        alarm_frame.pack(fill=tk.X, pady=(0, 4))

        alarm_row1 = ttk.Frame(alarm_frame)
        alarm_row1.pack(fill=tk.X, pady=2)
        self.btn_export_alarm_today = ttk.Button(alarm_row1, text="导出今日告警", command=self._export_alarm_today)
        self.btn_export_alarm_today.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_export_alarm_all = ttk.Button(alarm_row1, text="导出全部告警", command=self._export_alarm_all)
        self.btn_export_alarm_all.pack(side=tk.LEFT, padx=(0, 6))
        self.btn_daily_report = tk.Button(alarm_row1, text="生成每日巡检报告(Word)",
                                          command=self._generate_daily_report,
                                          fg="blue", font=("Microsoft YaHei", 9))
        self.btn_daily_report.pack(side=tk.LEFT)

        # 初始禁用告警按钮
        for btn in (self.btn_export_alarm_today, self.btn_export_alarm_all, self.btn_daily_report):
            btn.config(state=tk.DISABLED)

        # === 日志区 ===
        log_frame = ttk.LabelFrame(main_frame, text="处理日志", padding=6)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 0))

        self.text_log = scrolledtext.ScrolledText(log_frame, height=12, state=tk.DISABLED,
                                                  wrap=tk.WORD, font=("Consolas", 9))
        self.text_log.pack(fill=tk.BOTH, expand=True)

        log_btn_row = ttk.Frame(log_frame)
        log_btn_row.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(log_btn_row, text="清空日志", command=self._clear_log).pack(side=tk.RIGHT)

        # === 底部状态栏 ===
        status_bar = ttk.Frame(main_frame)
        status_bar.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(status_bar, text=f"作者: Xenon Young | 版本: {VERSION} | 邮箱: yangxuenan001@139.com",
                  foreground="gray").pack(side=tk.LEFT)

    # ── 配置管理 ──────────────────────────────────────────

    def _load_config(self):
        global DEFAULT_GROUP_RULES, TENANT_RULES
        config = DEFAULT_CONFIG.copy()
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                    saved = json.load(f)
                config.update(saved)
                self.log("已加载配置文件")
                
                # 加载自定义规则（如果存在）
                if 'default_group_rules' in saved:
                    DEFAULT_GROUP_RULES = saved['default_group_rules']
                    self.log("已加载自定义默认分组规则")
                if 'tenant_rules' in saved:
                    TENANT_RULES = saved['tenant_rules']
                    self.log("已加载自定义租户分类规则")
            except Exception as e:
                self.log(f"加载配置失败: {e}")

        # 更新实例配置
        self.config.update(config)

        self.entry_host.delete(0, tk.END)
        self.entry_host.insert(0, config.get("host", ""))
        self.entry_port.delete(0, tk.END)
        self.entry_port.insert(0, str(config.get("port", 4430)))
        self.entry_ak.delete(0, tk.END)
        self.entry_ak.insert(0, config.get("access_key", ""))
        self.entry_sk.delete(0, tk.END)
        self.entry_sk.insert(0, config.get("secret_key", ""))

    def _save_config(self):
        config = self._get_full_config()
        try:
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            self.log("配置已保存")
        except Exception as e:
            self.log(f"保存配置失败: {e}")

    def _get_config(self) -> dict:
        """获取API连接配置（不含app_title）"""
        return {
            "host": self.entry_host.get().strip(),
            "port": int(self.entry_port.get().strip() or 4430),
            "access_key": self.entry_ak.get().strip(),
            "secret_key": self.entry_sk.get().strip(),
            "region": DEFAULT_CONFIG["region"],
            "service": DEFAULT_CONFIG["service"],
            "ec2_role": DEFAULT_CONFIG["ec2_role"],
        }

    def _get_full_config(self) -> dict:
        """获取完整配置（含app_title，用于保存）"""
        config = self._get_config()
        if "app_title" in self.config:
            config["app_title"] = self.config["app_title"]
        return config

    def _toggle_key_visibility(self):
        self._key_visible = not self._key_visible
        show = "" if self._key_visible else "*"
        self.entry_ak.config(show=show)
        self.entry_sk.config(show=show)
        self.btn_show_key.config(text="隐藏密钥" if self._key_visible else "显示密钥")

    # ── 测试连接 ──────────────────────────────────────────

    def _test_connection(self):
        if self.is_busy:
            return
        config = self._get_config()
        if not config["host"] or not config["access_key"]:
            messagebox.showwarning("提示", "请先填写API配置信息")
            return
        self._set_busy(True)
        self.log("正在测试连接...")
        threading.Thread(target=self._test_connection_worker, args=(config,), daemon=True).start()

    def _test_connection_worker(self, config):
        try:
            client = SCPAPIClient(**config)
            result = client.get_scp_version()
            version = result['data']['build_version']
            self.log(f"连接成功! 平台版本: {version}")
            self.connection_verified = True
            self.log_queue.put(("CONNECTION_OK",))
        except Exception as e:
            self.log(f"连接失败: {e}")
            self.connection_verified = False
            self.log_queue.put(("CONNECTION_FAIL",))
        finally:
            self._set_busy(False)

    # ── 数据获取 ──────────────────────────────────────────

    def _fetch_data(self):
        if self.is_busy:
            return
        config = self._get_config()
        if not config["host"] or not config["access_key"]:
            messagebox.showwarning("提示", "请先填写API配置信息")
            return
        if not self.connection_verified:
            messagebox.showwarning("提示", "请先点击「测试连接」验证网络连接")
            return
        self._set_busy(True)
        self.label_status.config(text="状态: 获取中...")
        self.log("=" * 50)
        self.log("开始获取云主机数据...")
        threading.Thread(target=self._fetch_data_worker, args=(config,), daemon=True).start()

    def _fetch_data_worker(self, config):
        try:
            # 1. API调用
            self.log("正在调用SCP API...")
            client = SCPAPIClient(**config)
            raw = client.get_servers(page_size=1000)
            total = raw['data']['total_size']
            self.log(f"API返回 {total} 台云主机数据")

            # 2. 保存JSON缓存
            cache_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'servers_cloud.json')
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(raw, f, indent=2, ensure_ascii=False)
            self.log("已缓存到 servers_cloud.json")

            # 3. 数据处理
            servers = raw['data']['data']
            self.log("正在展平嵌套字段...")
            flat_list = [flatten_server(s) for s in servers]
            df = pd.DataFrame(flat_list)
            self.log(f"展平完成: {len(df)} 行 x {len(df.columns)} 列")

            self.log("正在替换列名为中文...")
            df = df.rename(columns=COLUMN_NAME_MAP)

            self.log("正在转换字段值...")
            df = apply_value_mappings(df)

            self.log("正在添加租户分类...")
            df = add_tenant_classification(df, tenant_rules=TENANT_RULES)

            self.log("正在后处理...")
            df = post_process(df, default_group_rules=DEFAULT_GROUP_RULES)

            # 调整列顺序
            priority_cols = [
                '租户', '云主机名称', 'IP地址', '实际IP地址', '状态', '电源状态',
                'CPU总核数', '内存(GB)', '存储(GB)', '磁盘总容量(GB)',
                'CPU使用率', '内存使用率', '存储使用率',
                '操作系统发行版', '资源池', '物理主机名称', '分组路径',
                '所属租户', '分组名称', '分组名称路径',
                '创建时间', '开机时长', '网络类型', '网络详情',
                '云主机类型', '描述',
            ]
            existing_priority = [c for c in priority_cols if c in df.columns]
            remaining = [c for c in df.columns if c not in existing_priority]
            df = df[existing_priority + remaining]

            # 保留全量
            self.vm_data_full = df.copy()

            # 移除全为空的列
            cols_to_drop = []
            for col in df.columns:
                vals = df[col].dropna()
                if len(vals) == 0:
                    cols_to_drop.append(col)
                elif vals.apply(lambda x: str(x).strip() in ('', '0', '0.0')).all():
                    cols_to_drop.append(col)
            if cols_to_drop:
                df = df.drop(columns=cols_to_drop)
                self.log(f"移除 {len(cols_to_drop)} 列全空列")

            self.vm_data = df

            # 更新租户列表
            tenants = sorted(df['租户'].unique().tolist())
            self.log(f"数据处理完成! 共 {len(df)} 台, {len(df.columns)} 列, {len(tenants)} 个租户")

            # 通过队列通知主线程更新UI
            self.log_queue.put(("FETCH_DONE", total, tenants))

        except Exception as e:
            self.log(f"获取数据失败: {e}")
            self.log_queue.put(("FETCH_FAIL",))
        finally:
            self._set_busy(False)

    # ── 导出功能 ──────────────────────────────────────────

    def _export_all(self):
        if self.vm_data is None:
            return
        self._run_export("全部信息", self.vm_data)

    def _export_simplified(self):
        if self.vm_data is None:
            return
        cols = [c for c in SIMPLIFIED_COLUMNS if c in self.vm_data.columns]
        df = self.vm_data[cols].copy()
        self._run_export("精简信息", df)

    def _export_alarm(self):
        if self.vm_data is None:
            return
        df = self.vm_data[self.vm_data['告警状态'] == '是'].copy()
        if df.empty:
            messagebox.showinfo("提示", "当前无告警云主机")
            return
        # 保留基本信息 + 告警信息列
        alarm_cols = ['云主机名称', 'IP地址', '状态', 'CPU总核数', '内存(GB)',
                      '存储(GB)', '操作系统发行版', '资源池', '租户',
                      '告警状态', '告警信息']
        keep = [c for c in alarm_cols if c in df.columns]
        df = df[keep]
        self._run_export("-告警主机", df)

    def _export_by_tenant(self):
        if self.vm_data is None:
            return
        tenant = self.combo_tenant.get()
        if not tenant:
            messagebox.showwarning("提示", "请先选择租户")
            return
        if tenant == "全部":
            df = self.vm_data.copy()
        else:
            df = self.vm_data[self.vm_data['租户'] == tenant].copy()
        if df.empty:
            messagebox.showinfo("提示", f"租户 [{tenant}] 无数据")
            return
        self._run_export(f"租户-{tenant}", df)

    def _run_export(self, label: str, df: pd.DataFrame):
        if self.is_busy:
            return
        timestamp = datetime.now().strftime('%Y%m%d')
        default_name = f"云主机{label}_{timestamp}.xlsx"
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel文件", "*.xlsx")],
            initialfile=default_name,
        )
        if not filepath:
            return
        self._set_busy(True)
        self.log(f"正在导出 [{label}] ...")
        threading.Thread(target=self._export_worker, args=(df, filepath, label), daemon=True).start()

    def _export_worker(self, df: pd.DataFrame, filepath: str, label: str):
        try:
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name='云主机信息')
                ws = writer.sheets['云主机信息']
                # 自动列宽
                for col_idx, col in enumerate(df.columns, 1):
                    max_len = len(str(col))
                    for val in df[col].head(50):
                        val_len = len(str(val)) if pd.notna(val) else 0
                        if val_len > max_len:
                            max_len = val_len
                    width = min(max_len * 1.2 + 2, 80)
                    ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = width

            self.log(f"导出完成: {filepath} ({len(df)} 条)")
            self.log_queue.put(("EXPORT_DONE", filepath))
        except PermissionError:
            self.log(f"导出失败: 文件被占用，请关闭后重试")
        except Exception as e:
            self.log(f"导出失败: {e}")
        finally:
            self._set_busy(False)

    # ── 租户资源统计 ──────────────────────────────────────

    def _generate_stats(self):
        if self.vm_data is None or self.is_busy:
            return
        timestamp = datetime.now().strftime('%Y%m%d')
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel文件", "*.xlsx")],
            initialfile=f"租户资源统计_{timestamp}.xlsx",
        )
        if not filepath:
            return
        self._set_busy(True)
        self.log("正在生成租户资源统计...")
        threading.Thread(target=self._stats_worker, args=(filepath,), daemon=True).start()

    def _stats_worker(self, filepath: str):
        try:
            df = self.vm_data

            # 基础统计
            stats = df.groupby('租户').agg(
                云主机数=('云主机名称', 'count'),
                运行中=('状态', lambda x: (x == '运行中').sum()),
                已关机=('状态', lambda x: (x == '已关机').sum()),
                告警中=('状态', lambda x: (x == '告警').sum()),
                CPU总核数=('CPU总核数', 'sum'),
                **{'内存总量(GB)': ('内存(GB)', 'sum')},
                **{'存储总量(GB)': ('存储(GB)', 'sum')},
                告警数=('告警状态', lambda x: (x == '是').sum()),
            ).reset_index()

            # 按磁盘类型统计存储（如果磁盘类型列存在）
            if '磁盘类型' in df.columns and '存储(GB)' in df.columns:
                for dtype in ['SSD', 'SAS']:
                    col_gb = f'{dtype}存储(GB)'
                    col_tb = f'{dtype}存储(TB)'
                    sub = df[df['磁盘类型'] == dtype].groupby('租户')['存储(GB)'].sum().reset_index()
                    sub = sub.rename(columns={'存储(GB)': col_gb})
                    stats = stats.merge(sub, on='租户', how='left')
                    stats[col_gb] = stats[col_gb].fillna(0).round(1)
                    stats[col_tb] = (stats[col_gb] / 1024).round(2)

            # 存储总量TB
            stats['存储总量(TB)'] = (stats['存储总量(GB)'] / 1024).round(2)
            # 内存总量TB
            stats['内存总量(TB)'] = (stats['内存总量(GB)'] / 1024).round(2)

            # 添加汇总行
            sum_cols = {}
            for col in stats.columns:
                if col == '租户':
                    sum_cols[col] = '合计'
                else:
                    sum_cols[col] = stats[col].sum()
            # TB 列重新计算（避免精度累积）
            for col in sum_cols:
                if '(TB)' in col and col != '租户':
                    gb_col = col.replace('(TB)', '(GB)')
                    if gb_col in sum_cols:
                        sum_cols[col] = round(sum_cols[gb_col] / 1024, 2)

            total_row = pd.DataFrame([sum_cols])
            stats = pd.concat([stats, total_row], ignore_index=True)

            # 整理列顺序
            col_order = ['租户', '云主机数', '运行中', '已关机', '告警中',
                         'CPU总核数', '内存总量(GB)', '内存总量(TB)',
                         '存储总量(GB)', '存储总量(TB)']
            for dtype in ['SSD', 'SAS']:
                for unit in ['(GB)', '(TB)']:
                    c = f'{dtype}存储{unit}'
                    if c in stats.columns:
                        col_order.append(c)
            col_order.append('告警数')
            col_order = [c for c in col_order if c in stats.columns]
            stats = stats[col_order]

            # 打印到日志
            self.log("-" * 50)
            self.log("租户资源统计:")
            for _, row in stats.iterrows():
                tenant = row['租户']
                ssd_info = ""
                sas_info = ""
                if 'SSD存储(GB)' in row:
                    ssd_info = f" SSD:{row['SSD存储(GB)']:.0f}GB"
                if 'SAS存储(GB)' in row:
                    sas_info = f" SAS:{row['SAS存储(GB)']:.0f}GB"
                self.log(f"  {tenant}: {int(row['云主机数'])}台 | "
                         f"CPU:{int(row['CPU总核数'])}核 | "
                         f"内存:{row['内存总量(GB)']:.0f}GB | "
                         f"存储:{row['存储总量(GB)']:.0f}GB({row['存储总量(TB)']:.2f}TB)"
                         f"{ssd_info}{sas_info}")
            self.log("-" * 50)

            # 导出
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                stats.to_excel(writer, index=False, sheet_name='租户资源统计')
                ws = writer.sheets['租户资源统计']
                for col_idx, col in enumerate(stats.columns, 1):
                    max_len = max(len(str(col)), stats[col].astype(str).str.len().max())
                    ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = min(max_len * 1.3 + 2,
                                                                                                   30)

            self.log(f"统计报表已导出: {filepath}")
            self.log_queue.put(("EXPORT_DONE", filepath))
        except Exception as e:
            self.log(f"生成统计失败: {e}")
        finally:
            self._set_busy(False)

    # ── 告警功能 ──────────────────────────────────────────

    def _fetch_alarm(self):
        if self.is_busy:
            return
        config = self._get_config()
        if not config["host"] or not config["access_key"]:
            messagebox.showwarning("提示", "请先填写API配置信息")
            return
        if not self.connection_verified:
            messagebox.showwarning("提示", "请先点击「测试连接」验证网络连接")
            return
        self._set_busy(True)
        self.label_alarm_status.config(text="告警状态: 获取中...")
        self.log("=" * 50)
        self.log("开始获取告警信息...")
        threading.Thread(target=self._fetch_alarm_worker, args=(config,), daemon=True).start()

    def _fetch_alarm_worker(self, config):
        try:
            # 获取当前选择的时间范围
            time_range = self.combo_alarm_range.get()
            self.log(f"正在调用告警API（范围: {time_range}）...")
            client = SCPAPIClient(**config)

            # 根据时间范围决定获取策略
            # 注意: API 限制 page_size 最大为 1000
            # 根据时间范围获取不同页数，平衡速度和数据完整性
            page_map = {
                '最近7天': 1,  # 3页 ≈ 3000条
                '最近半个月': 3,  # 5页 ≈ 5000条
                '最近一个月': 5,  # 10页 ≈ 10000条
                '最近三个月': 10,  # 20页 ≈ 20000条
                '全部': 100,  # 100页 ≈ 10万条
            }
            max_pages = page_map.get(time_range, 3)

            if max_pages == 100:
                # "全部"时分页获取所有数据
                self.log("正在获取全部告警数据（分页获取）...")
            else:
                # 其他时间范围获取指定页数
                self.log(f"正在获取告警数据（范围: {time_range}，约{max_pages}页，将本地过滤）...")

            def progress_callback(current, total):
                self.log(f"  已获取 {current}/{total} 条...")

            raw = client.get_all_alarms(page_size=1000, max_pages=max_pages, callback=progress_callback)

            # 检查 API 返回是否为空
            if raw is None:
                self.log("API返回为空，请检查网络连接或API权限")
                self.log_queue.put(("ALARM_FAIL",))
                return

            total = raw['data']['total_size']
            alarms = raw['data']['data']
            self.log(f"告警数据获取完成，共 {len(alarms)} 条 (总数: {total})")

            # 保存原始数据
            cache_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'alarms_cloud.json')
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(raw, f, indent=2, ensure_ascii=False)
            self.log("已缓存到 alarms_cloud.json")

            # 使用告警数据清洗模块处理数据
            self.log("正在处理告警数据...")
            df = process_alarm_data(alarms)

            # 保存获取的全部数据
            self.alarm_data_all = df.copy()
            self.alarm_data_raw = alarms

            # 根据时间范围过滤
            df_filtered = filter_alarms_by_range(df, time_range)
            self.alarm_data = df_filtered
            self.log(f"按 {time_range} 过滤后: {len(df_filtered)} 条")

            # 获取统计信息
            stats = get_alarm_statistics(df_filtered)
            self.log(f"告警处理完成! 范围内 {stats['total']} 条, 今日 {stats['today']} 条")
            if stats['today_by_level']:
                level_str = ', '.join([f"{k}:{v}" for k, v in stats['today_by_level'].items()])
                self.log(f"今日告警级别分布: {level_str}")

            self.log_queue.put(("ALARM_DONE", len(df_filtered), time_range))

        except Exception as e:
            self.log(f"获取告警失败: {e}")
            self.log_queue.put(("ALARM_FAIL",))
        finally:
            self._set_busy(False)

    def _export_alarm_today(self):
        if self.alarm_data is None:
            return
        df = filter_today_alarms(self.alarm_data)
        if df.empty:
            messagebox.showinfo("提示", "今日无告警记录")
            return
        today = datetime.now().strftime('%Y%m%d')
        self._run_alarm_export(f"今日告警_{today}", df)

    def _export_alarm_all(self):
        if self.alarm_data is None:
            return
        self._run_alarm_export("全部告警", self.alarm_data)

    def _run_alarm_export(self, label: str, df: pd.DataFrame):
        if self.is_busy:
            return
        timestamp = datetime.now().strftime('%Y%m%d')
        default_name = f"{label}_{timestamp}.xlsx"
        filepath = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel文件", "*.xlsx")],
            initialfile=default_name,
        )
        if not filepath:
            return
        self._set_busy(True)
        self.log(f"正在导出 [{label}] ...")
        threading.Thread(target=self._alarm_export_worker, args=(df, filepath, label), daemon=True).start()

    def _alarm_export_worker(self, df: pd.DataFrame, filepath: str, label: str):
        try:
            # 使用告警模块的导出函数
            success = export_to_excel(df, filepath)
            if success:
                self.log(f"导出完成: {filepath} ({len(df)} 条)")
                self.log_queue.put(("EXPORT_DONE", filepath))
            else:
                self.log("导出失败")
        except PermissionError:
            self.log(f"导出失败: 文件被占用，请关闭后重试")
        except Exception as e:
            self.log(f"导出失败: {e}")
        finally:
            self._set_busy(False)

    def _generate_daily_report(self):
        if self.alarm_data is None or self.is_busy:
            return
        timestamp = datetime.now().strftime('%Y%m%d')
        filepath = filedialog.asksaveasfilename(
            defaultextension=".docx",
            filetypes=[("Word文档", "*.docx")],
            initialfile=f"每日巡检报告_{timestamp}.docx",
        )
        if not filepath:
            return
        self._set_busy(True)
        time_range = self.combo_alarm_range.get()
        self.log(f"正在生成巡检报告（{time_range}）...")
        threading.Thread(target=self._daily_report_worker, args=(filepath, time_range), daemon=True).start()

    def _daily_report_worker(self, filepath: str, time_range: str):
        try:
            # 使用告警模块的报告生成函数，传递时间范围
            success = generate_daily_report(self.alarm_data, filepath, time_range_option=time_range)
            if success:
                self.log(f"巡检报告已生成: {filepath}")
                self.log_queue.put(("EXPORT_DONE", filepath))
            else:
                self.log("生成报告失败")
        except Exception as e:
            self.log(f"生成报告失败: {e}")
        finally:
            self._set_busy(False)

    # ── 日志系统 ──────────────────────────────────────────

    def log(self, msg: str):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_queue.put(("LOG", f"[{timestamp}] {msg}"))

    def _check_queue(self):
        while not self.log_queue.empty():
            item = self.log_queue.get_nowait()
            if item[0] == "LOG":
                self.text_log.config(state=tk.NORMAL)
                self.text_log.insert(tk.END, item[1] + "\n")
                self.text_log.see(tk.END)
                self.text_log.config(state=tk.DISABLED)
            elif item[0] == "FETCH_DONE":
                total, tenants = item[1], item[2]
                self.label_status.config(text="状态: 已获取")
                self.label_count.config(text=f"数量: {total}")
                self.label_time.config(text=f"时间: {datetime.now().strftime('%H:%M:%S')}")
                # 刷新租户下拉
                self.combo_tenant['values'] = ['全部'] + tenants
                self.combo_tenant.current(0)
                # 启用导出按钮
                for btn in (self.btn_export_all, self.btn_export_simple,
                            self.btn_export_alarm, self.btn_export_tenant, self.btn_stats):
                    btn.config(state=tk.NORMAL)
            elif item[0] == "FETCH_FAIL":
                self.label_status.config(text="状态: 获取失败")
            elif item[0] == "ALARM_DONE":
                total = item[1]
                time_range = item[2] if len(item) > 2 else ""
                self.label_alarm_status.config(text=f"告警状态: 已获取({time_range})")
                self.label_alarm_count.config(text=f"告警数: {total}")
                # 启用告警按钮
                for btn in (self.btn_export_alarm_today, self.btn_export_alarm_all, self.btn_daily_report):
                    btn.config(state=tk.NORMAL)
            elif item[0] == "ALARM_FAIL":
                self.label_alarm_status.config(text="告警状态: 获取失败")
            elif item[0] == "CONNECTION_OK":
                self.label_conn_status.config(text="连接状态: ✓ 已连接", foreground='green')
            elif item[0] == "CONNECTION_FAIL":
                self.label_conn_status.config(text="连接状态: ✗ 未连接", foreground='red')
            elif item[0] == "EXPORT_DONE":
                filepath = item[1]
                if messagebox.askyesno("导出完成", f"文件已导出:\n{filepath}\n\n是否打开文件?"):
                    os.startfile(filepath)

        self.root.after(100, self._check_queue)

    def _clear_log(self):
        self.text_log.config(state=tk.NORMAL)
        self.text_log.delete(1.0, tk.END)
        self.text_log.config(state=tk.DISABLED)

    # ── 辅助方法 ──────────────────────────────────────────

    def _set_busy(self, busy: bool):
        self.is_busy = busy

    def run(self):
        self.root.mainloop()


if __name__ == '__main__':
    # 启动时进行环境初始化检查（包含网络检查）
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')
    result = run_gui_check(config_path=config_path, skip_network=False)

    # run_gui_check 返回 (passed, summary, network_failed, auto_test)
    if len(result) == 4:
        passed, summary, network_failed, auto_test = result
    elif len(result) == 3:
        passed, summary, network_failed = result
        auto_test = False
    else:
        passed, summary = result
        network_failed = False
        auto_test = False

    if not passed:
        root = tk.Tk()
        root.withdraw()

        if network_failed:
            # 网络检查失败，提示用户检查 VPN，但仍允许进入主界面
            messagebox.showwarning(
                "网络连接失败",
                "无法连接到 SCP 服务器！\n\n"
                "请检查 SSL VPN 是否已连接。\n\n"
                "您仍可进入主界面，但在获取数据前\n"
                "请先点击「测试连接」按钮验证网络。"
            )
        else:
            # 其他检查失败，显示警告
            messagebox.showwarning(
                "环境检查警告",
                "环境检查未完全通过，部分功能可能受限。\n\n" + summary
            )
        root.destroy()

    # 启动主程序（无论检查是否通过都进入）
    app = VMManagerGUI()
    
    # 如果初始检查通过且网络检查通过，自动执行测试连接
    if auto_test:
        app.root.after(500, app._test_connection)
    
    app.run()

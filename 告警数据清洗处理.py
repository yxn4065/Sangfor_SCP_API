# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : 告警数据清洗处理.py
# @Date : 2026/2/25
# @IDE : PyCharm(2025.1) Python3.9.13
# @Description : 告警数据清洗处理模块 - 告警数据的加载、清洗、转换、导出

import json
import os
import tempfile
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Dict, List

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

# 配置 matplotlib 中文字体
plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False


# ==================== 常量定义 ====================

# 时间范围映射（选项 -> 天数）
TIME_RANGE_MAP = {
    '最近7天': 7,
    '最近半个月': 15,
    '最近一个月': 30,
    '最近三个月': 90,
    '最近一年': 365,
    '全部': None,
}

# 告警级别映射
ALARM_LEVEL_MAP = {
    'emergency': '紧急',
    'critical': '严重',
    'major': '重要',
    'minor': '次要',
    'informational': '提示',
    'warning': '警告',
}

# 告警对象类型映射
ALARM_OBJECT_TYPE_MAP = {
    'vm': '云主机',
    'host': '物理主机',
    'storage': '存储',
    'network': '网络',
    'cluster': '集群',
}

# 告警列名映射
ALARM_COLUMN_MAP = {
    'id': '告警ID',
    'title': '告警标题',
    'description': '告警描述',
    'level': '告警级别',
    'start_time': '告警时间',
    'object_type': '对象类型',
    'object_id': '对象ID',
    'object_name': '对象名称',
    'project_id': '租户ID',
    'az_id': '资源池ID',
    'unread_id': '未读ID',
}


# ==================== 数据加载 ====================

def load_alarm_data(json_path: str) -> Optional[List[Dict]]:
    """
    从JSON文件加载告警数据
    :param json_path: JSON文件路径
    :return: 告警数据列表
    """
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        return raw['data']['data']
    except Exception as e:
        print(f"加载告警数据失败: {e}")
        return None


# ==================== 数据清洗 ====================

def process_alarm_data(alarms: List[Dict]) -> pd.DataFrame:
    """
    处理告警数据：清洗、转换、映射
    :param alarms: 原始告警数据列表
    :return: 处理后的 DataFrame
    """
    if not alarms:
        return pd.DataFrame()
    
    df = pd.DataFrame(alarms)
    
    # 重命名列
    df = df.rename(columns=ALARM_COLUMN_MAP)
    
    # 转换告警级别
    if '告警级别' in df.columns:
        df['告警级别'] = df['告警级别'].map(ALARM_LEVEL_MAP).fillna(df['告警级别'])
    
    # 转换对象类型
    if '对象类型' in df.columns:
        df['对象类型'] = df['对象类型'].map(ALARM_OBJECT_TYPE_MAP).fillna(df['对象类型'])
    
    # 转换时间格式
    if '告警时间' in df.columns:
        df['告警时间'] = pd.to_datetime(df['告警时间'], errors='coerce')
    
    # 按时间降序排序
    df = df.sort_values(by='告警时间', ascending=False, ignore_index=True)
    
    return df


def filter_today_alarms(df: pd.DataFrame) -> pd.DataFrame:
    """
    筛选今日告警
    :param df: 告警 DataFrame
    :return: 今日告警 DataFrame
    """
    if df.empty or '告警时间' not in df.columns:
        return pd.DataFrame()
    
    today = datetime.now().date()
    return df[df['告警时间'].dt.date == today].copy()


def filter_recent_alarms(df: pd.DataFrame, days: int = 1) -> pd.DataFrame:
    """
    筛选最近N天的告警
    :param df: 告警 DataFrame
    :param days: 天数
    :return: 筛选后的 DataFrame
    """
    if df.empty or '告警时间' not in df.columns:
        return pd.DataFrame()
    
    cutoff = datetime.now() - timedelta(days=days)
    return df[df['告警时间'] >= cutoff].copy()


def filter_alarms_by_range(df: pd.DataFrame, range_option: str) -> pd.DataFrame:
    """
    根据时间范围选项筛选告警
    :param df: 告警 DataFrame
    :param range_option: 时间范围选项（如 '最近7天', '全部'）
    :return: 筛选后的 DataFrame
    """
    if df.empty:
        return pd.DataFrame()
    
    days = TIME_RANGE_MAP.get(range_option)
    if days is None:  # "全部" 选项
        return df.copy()
    
    return filter_recent_alarms(df, days)


# ==================== 统计分析 ====================

def get_alarm_statistics(df: pd.DataFrame) -> Dict:
    """
    获取告警统计信息
    :param df: 告警 DataFrame
    :return: 统计信息字典
    """
    if df.empty:
        return {
            'total': 0,
            'today': 0,
            'by_level': {},
            'by_type': {},
            'top_objects': [],
        }
    
    today = datetime.now().date()
    today_df = df[df['告警时间'].dt.date == today] if '告警时间' in df.columns else pd.DataFrame()
    
    stats = {
        'total': len(df),
        'today': len(today_df),
        'by_level': df['告警级别'].value_counts().to_dict() if '告警级别' in df.columns else {},
        'by_type': df['对象类型'].value_counts().to_dict() if '对象类型' in df.columns else {},
        'top_objects': df['对象名称'].value_counts().head(10).to_dict() if '对象名称' in df.columns else {},
    }
    
    # 今日统计
    if not today_df.empty:
        stats['today_by_level'] = today_df['告警级别'].value_counts().to_dict() if '告警级别' in today_df.columns else {}
        stats['today_by_type'] = today_df['对象类型'].value_counts().to_dict() if '对象类型' in today_df.columns else {}
        stats['today_top_objects'] = today_df['对象名称'].value_counts().head(10).to_dict() if '对象名称' in today_df.columns else {}
    else:
        stats['today_by_level'] = {}
        stats['today_by_type'] = {}
        stats['today_top_objects'] = {}
    
    return stats


def get_trend_data(df: pd.DataFrame, days: int = 7) -> List[tuple]:
    """
    获取最近N天的告警趋势数据
    :param df: 告警 DataFrame
    :param days: 天数
    :return: [(日期字符串, 告警数量), ...]
    """
    if df.empty or '告警时间' not in df.columns:
        return []
    
    today = datetime.now().date()
    trend = []
    
    for i in range(days):
        day = today - timedelta(days=i)
        count = len(df[df['告警时间'].dt.date == day])
        trend.append((day.strftime('%m-%d'), count))
    
    return list(reversed(trend))


# ==================== 图表生成 ====================

# 告警级别颜色方案
LEVEL_COLORS = {
    '紧急': '#D32F2F',
    '严重': '#F57C00',
    '重要': '#FBC02D',
    '次要': '#388E3C',
    '提示': '#1976D2',
    '警告': '#9C27B0',
}


def generate_trend_chart(df: pd.DataFrame, filepath: str, days: int = 7) -> bool:
    """
    生成告警趋势折线图
    :param df: 告警 DataFrame
    :param filepath: 图片保存路径
    :param days: 显示天数
    :return: 是否成功
    """
    try:
        trend_data = get_trend_data(df, days=days)
        if not trend_data:
            return False
        
        dates = [item[0] for item in trend_data]
        counts = [item[1] for item in trend_data]
        
        fig, ax = plt.subplots(figsize=(8, 4))
        ax.plot(dates, counts, marker='o', linewidth=2, markersize=6, color='#1976D2')
        ax.fill_between(dates, counts, alpha=0.3, color='#1976D2')
        
        ax.set_title(f'近{days}天告警趋势', fontsize=14, fontweight='bold')
        ax.set_xlabel('日期', fontsize=10)
        ax.set_ylabel('告警数量', fontsize=10)
        ax.grid(True, linestyle='--', alpha=0.7)
        
        # 在数据点上显示数值
        for i, (x, y) in enumerate(zip(dates, counts)):
            ax.annotate(str(y), (x, y), textcoords="offset points", 
                       xytext=(0, 8), ha='center', fontsize=9)
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=100, bbox_inches='tight')
        plt.close()
        return True
    except Exception as e:
        print(f"生成趋势图失败: {e}")
        return False


def generate_level_pie_chart(df: pd.DataFrame, filepath: str) -> bool:
    """
    生成告警级别饼图
    :param df: 告警 DataFrame
    :param filepath: 图片保存路径
    :return: 是否成功
    """
    try:
        if df.empty or '告警级别' not in df.columns:
            return False
        
        level_counts = df['告警级别'].value_counts()
        if level_counts.empty:
            return False
        
        labels = level_counts.index.tolist()
        sizes = level_counts.values.tolist()
        colors = [LEVEL_COLORS.get(label, '#757575') for label in labels]
        
        fig, ax = plt.subplots(figsize=(6, 6))
        wedges, texts, autotexts = ax.pie(
            sizes, labels=labels, colors=colors,
            autopct=lambda pct: f'{pct:.1f}%\n({int(pct/100*sum(sizes))}条)',
            startangle=90, textprops={'fontsize': 10}
        )
        
        ax.set_title('告警级别分布', fontsize=14, fontweight='bold')
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=100, bbox_inches='tight')
        plt.close()
        return True
    except Exception as e:
        print(f"生成级别饼图失败: {e}")
        return False


def generate_type_bar_chart(df: pd.DataFrame, filepath: str) -> bool:
    """
    生成告警类型柱状图
    :param df: 告警 DataFrame
    :param filepath: 图片保存路径
    :return: 是否成功
    """
    try:
        if df.empty or '对象类型' not in df.columns:
            return False
        
        type_counts = df['对象类型'].value_counts()
        if type_counts.empty:
            return False
        
        labels = type_counts.index.tolist()
        values = type_counts.values.tolist()
        
        fig, ax = plt.subplots(figsize=(8, 5))
        bars = ax.bar(labels, values, color='#26A69A', edgecolor='#00796B', linewidth=1.5)
        
        ax.set_title('告警类型分布', fontsize=14, fontweight='bold')
        ax.set_xlabel('对象类型', fontsize=10)
        ax.set_ylabel('告警数量', fontsize=10)
        ax.grid(True, axis='y', linestyle='--', alpha=0.7)
        
        # 在柱状图上显示数值
        for bar, val in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                   str(val), ha='center', va='bottom', fontsize=10)
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=100, bbox_inches='tight')
        plt.close()
        return True
    except Exception as e:
        print(f"生成类型柱状图失败: {e}")
        return False


def generate_top_objects_chart(df: pd.DataFrame, filepath: str, top_n: int = 10) -> bool:
    """
    生成高频告警对象TOP10横向柱状图
    :param df: 告警 DataFrame
    :param filepath: 图片保存路径
    :param top_n: 显示前N个对象
    :return: 是否成功
    """
    try:
        if df.empty or '对象名称' not in df.columns:
            return False
        
        obj_counts = df['对象名称'].value_counts().head(top_n)
        if obj_counts.empty:
            return False
        
        labels = obj_counts.index.tolist()[::-1]  # 翻转顺序，最多的在上面
        values = obj_counts.values.tolist()[::-1]
        
        # 截断过长的标签
        labels = [l[:20] + '...' if len(str(l)) > 20 else str(l) for l in labels]
        
        fig, ax = plt.subplots(figsize=(8, 6))
        bars = ax.barh(labels, values, color='#FF7043', edgecolor='#E64A19', linewidth=1.5)
        
        ax.set_title(f'高频告警对象 TOP{top_n}', fontsize=14, fontweight='bold')
        ax.set_xlabel('告警次数', fontsize=10)
        ax.grid(True, axis='x', linestyle='--', alpha=0.7)
        
        # 在柱状图上显示数值
        for bar, val in zip(bars, values):
            ax.text(bar.get_width() + 0.3, bar.get_y() + bar.get_height()/2,
                   str(val), ha='left', va='center', fontsize=10)
        
        plt.tight_layout()
        plt.savefig(filepath, dpi=100, bbox_inches='tight')
        plt.close()
        return True
    except Exception as e:
        print(f"生成TOP对象图失败: {e}")
        return False


# ==================== 导出功能 ====================

def export_to_excel(df: pd.DataFrame, filepath: str, sheet_name: str = '告警信息') -> bool:
    """
    导出告警数据到Excel
    :param df: 告警 DataFrame
    :param filepath: 输出文件路径
    :param sheet_name: 工作表名称
    :return: 是否成功
    """
    try:
        df_export = df.copy()
        
        # 格式化时间列
        if '告警时间' in df_export.columns:
            df_export['告警时间'] = df_export['告警时间'].dt.strftime('%Y-%m-%d %H:%M:%S')
        
        with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
            df_export.to_excel(writer, index=False, sheet_name=sheet_name)
            ws = writer.sheets[sheet_name]
            
            # 自动列宽
            for col_idx, col in enumerate(df_export.columns, 1):
                max_len = len(str(col))
                for val in df_export[col].head(50):
                    val_len = len(str(val)) if pd.notna(val) else 0
                    if val_len > max_len:
                        max_len = val_len
                width = min(max_len * 1.2 + 2, 80)
                ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = width
        
        return True
    except Exception as e:
        print(f"导出Excel失败: {e}")
        return False


def generate_daily_report(df: pd.DataFrame, filepath: str, time_range_option: str = '最近7天') -> bool:
    """
    生成巡检报告（Word格式）
    :param df: 告警 DataFrame
    :param filepath: 输出文件路径
    :param time_range_option: 时间范围选项
    :return: 是否成功
    """
    try:
        doc = Document()
        
        # 根据时间范围调整标题
        if time_range_option == '最近7天':
            title_text = '云平台每日巡检报告'
        else:
            title_text = f'云平台告警巡检报告（{time_range_option}）'
        
        title = doc.add_heading(title_text, 0)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        # 报告日期
        report_date = datetime.now().strftime('%Y年%m月%d日')
        date_para = doc.add_paragraph(f'报告日期：{report_date}')
        date_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        
        doc.add_paragraph()
        
        # 获取统计数据
        stats = get_alarm_statistics(df)
        df_today = filter_today_alarms(df)
        
        # 获取时间范围天数
        range_days = TIME_RANGE_MAP.get(time_range_option, 7)
        
        # 1. 概述
        doc.add_heading('一、巡检概述', level=1)
        
        overview = doc.add_paragraph()
        overview.add_run(f'本次巡检时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}\n')
        overview.add_run(f'数据范围：{time_range_option}\n')
        overview.add_run(f'范围内告警总数：{stats["total"]} 条\n')
        overview.add_run(f'今日告警：{stats["today"]} 条\n')
        
        if stats['today_by_level']:
            overview.add_run(f'今日告警级别分布：')
            for level, count in stats['today_by_level'].items():
                overview.add_run(f'{level} {count}条  ')
        
        doc.add_paragraph()
        
        # 生成图表并插入
        temp_dir = tempfile.gettempdir()
        chart_files = []
        
        # 趋势图
        trend_chart_path = os.path.join(temp_dir, f'alarm_trend_{datetime.now().strftime("%Y%m%d%H%M%S")}.png')
        chart_days = range_days if range_days and range_days <= 30 else 7
        if generate_trend_chart(df, trend_chart_path, days=chart_days):
            doc.add_paragraph(f'近{chart_days}天告警趋势：')
            doc.add_picture(trend_chart_path, width=Inches(5.5))
            chart_files.append(trend_chart_path)
            doc.add_paragraph()
        
        # 级别饼图
        level_chart_path = os.path.join(temp_dir, f'alarm_level_{datetime.now().strftime("%Y%m%d%H%M%S")}.png')
        if generate_level_pie_chart(df, level_chart_path):
            doc.add_picture(level_chart_path, width=Inches(4.5))
            chart_files.append(level_chart_path)
            doc.add_paragraph()
        
        # 类型柱状图
        type_chart_path = os.path.join(temp_dir, f'alarm_type_{datetime.now().strftime("%Y%m%d%H%M%S")}.png')
        if generate_type_bar_chart(df, type_chart_path):
            doc.add_picture(type_chart_path, width=Inches(5.5))
            chart_files.append(type_chart_path)
            doc.add_paragraph()
        
        # 2. 告警详情
        doc.add_heading('二、告警详情', level=1)
        
        if df.empty:
            doc.add_paragraph('无告警记录。')
        else:
            # 按对象类型分组
            if '对象类型' in df.columns:
                for obj_type in df['对象类型'].unique():
                    type_df = df[df['对象类型'] == obj_type]
                    doc.add_heading(f'{obj_type}告警 ({len(type_df)}条)', level=2)
                    
                    # 创建表格
                    table = doc.add_table(rows=1, cols=4)
                    table.style = 'Table Grid'
                    header_cells = table.rows[0].cells
                    header_cells[0].text = '告警时间'
                    header_cells[1].text = '对象名称'
                    header_cells[2].text = '告警级别'
                    header_cells[3].text = '告警描述'
                    
                    # 填充数据（最多显示20条）
                    for _, row in type_df.head(20).iterrows():
                        row_cells = table.add_row().cells
                        if pd.notna(row.get('告警时间')):
                            row_cells[0].text = row['告警时间'].strftime('%Y-%m-%d %H:%M:%S')
                        else:
                            row_cells[0].text = ''
                        row_cells[1].text = str(row.get('对象名称', ''))
                        row_cells[2].text = str(row.get('告警级别', ''))
                        desc = str(row.get('告警描述', ''))
                        row_cells[3].text = desc[:50] + '...' if len(desc) > 50 else desc
                    
                    if len(type_df) > 20:
                        doc.add_paragraph(f'（仅显示前20条，共{len(type_df)}条）')
                    
                    doc.add_paragraph()
        
        # 3. 告警趋势表格
        doc.add_heading('三、告警趋势数据', level=1)
        
        trend_data = get_trend_data(df, days=chart_days)
        if trend_data:
            cols = min(len(trend_data), 7)
            trend_table = doc.add_table(rows=2, cols=cols)
            trend_table.style = 'Table Grid'
            for idx, (day_str, count) in enumerate(trend_data[-cols:]):
                trend_table.rows[0].cells[idx].text = day_str
                trend_table.rows[1].cells[idx].text = str(count)
        
        doc.add_paragraph()
        
        # 4. 高频告警对象
        doc.add_heading('四、高频告警对象 TOP10', level=1)
        
        # TOP10图表
        top_chart_path = os.path.join(temp_dir, f'alarm_top_{datetime.now().strftime("%Y%m%d%H%M%S")}.png')
        if generate_top_objects_chart(df, top_chart_path, top_n=10):
            doc.add_picture(top_chart_path, width=Inches(5.5))
            chart_files.append(top_chart_path)
            doc.add_paragraph()
        
        # TOP10表格
        if stats['top_objects']:
            top_table = doc.add_table(rows=1, cols=3)
            top_table.style = 'Table Grid'
            top_table.rows[0].cells[0].text = '排名'
            top_table.rows[0].cells[1].text = '对象名称'
            top_table.rows[0].cells[2].text = '告警次数'
            
            for rank, (obj_name, count) in enumerate(stats['top_objects'].items(), 1):
                row_cells = top_table.add_row().cells
                row_cells[0].text = str(rank)
                row_cells[1].text = str(obj_name)
                row_cells[2].text = str(count)
        else:
            doc.add_paragraph('无告警记录。')
        
        doc.add_paragraph()
        
        # 5. 巡检结论
        doc.add_heading('五、巡检结论', level=1)
        
        total_count = stats['total']
        today_count = stats['today']
        
        # 5.1 总体评估
        doc.add_heading('5.1 总体评估', level=2)
        overall = doc.add_paragraph()
        
        if total_count == 0:
            overall.add_run(f'{time_range_option}云平台运行状态：').bold = True
            overall.add_run('优秀\n')
            overall.add_run('数据范围内云平台运行正常，无告警发生，系统稳定可靠。')
        else:
            # 根据告警密度评估
            avg_per_day = total_count / range_days if range_days else total_count
            if avg_per_day < 2:
                status = '良好'
                status_desc = '告警频率较低，系统整体运行平稳。'
            elif avg_per_day < 5:
                status = '一般'
                status_desc = '告警频率适中，需关注异常对象。'
            elif avg_per_day < 10:
                status = '需关注'
                status_desc = '告警频率较高，建议加强监控和排查。'
            else:
                status = '需重视'
                status_desc = '告警频率过高，建议立即排查并优化系统配置。'
            
            overall.add_run(f'{time_range_option}云平台运行状态：').bold = True
            overall.add_run(f'{status}\n')
            overall.add_run(f'告警总数：{total_count} 条')
            if range_days:
                overall.add_run(f'（日均 {avg_per_day:.1f} 条）')
            overall.add_run(f'\n今日告警：{today_count} 条\n')
            overall.add_run(status_desc)
        
        doc.add_paragraph()
        
        # 5.2 告警级别分析
        doc.add_heading('5.2 告警级别分析', level=2)
        level_para = doc.add_paragraph()
        
        if stats['by_level']:
            # 统计各级别数量
            emergency = stats['by_level'].get('紧急', 0)
            critical = stats['by_level'].get('严重', 0)
            major = stats['by_level'].get('重要', 0)
            minor = stats['by_level'].get('次要', 0)
            warning = stats['by_level'].get('警告', 0)
            info = stats['by_level'].get('提示', 0)
            
            high_priority = emergency + critical
            
            level_para.add_run('级别分布：')
            level_list = []
            for level, count in stats['by_level'].items():
                level_list.append(f'{level} {count}条')
            level_para.add_run('、'.join(level_list) + '\n\n')
            
            if high_priority > 0:
                level_para.add_run('⚠ 重点提示：').bold = True
                level_para.add_run(f'范围内存在 {high_priority} 条高优先级告警')
                if emergency > 0:
                    level_para.add_run(f'（含 {emergency} 条紧急告警）')
                level_para.add_run('，建议立即排查处理。\n\n')
            else:
                level_para.add_run('✓ 级别评估：').bold = True
                level_para.add_run('无紧急/严重级别告警，告警整体影响可控。\n\n')
            
            # 今日高级别告警
            if stats.get('today_by_level'):
                today_high = stats['today_by_level'].get('紧急', 0) + stats['today_by_level'].get('严重', 0)
                if today_high > 0:
                    level_para.add_run('今日高优先级告警：').bold = True
                    level_para.add_run(f'{today_high} 条，需优先处理。\n')
        else:
            level_para.add_run('无告警级别数据。')
        
        doc.add_paragraph()
        
        # 5.3 告警类型分析
        doc.add_heading('5.3 告警类型分析', level=2)
        type_para = doc.add_paragraph()
        
        if stats['by_type']:
            type_para.add_run('对象类型分布：')
            type_list = [f'{t} {c}条' for t, c in stats['by_type'].items()]
            type_para.add_run('、'.join(type_list) + '\n\n')
            
            # 分析主要告警来源
            top_type = max(stats['by_type'].items(), key=lambda x: x[1])
            type_para.add_run('主要告警来源：').bold = True
            type_para.add_run(f'{top_type[0]}（占比 {top_type[1]/total_count*100:.1f}%）\n\n')
            
            # 类型专项建议
            type_suggestions = {
                '云主机': '建议检查云主机资源使用率、网络连接状态及业务服务运行情况。',
                '物理主机': '建议检查物理服务器硬件状态、电源、散热及存储阵列状态。',
                '存储': '建议检查存储容量、I/O性能及存储阵列健康状态。',
                '网络': '建议检查网络设备连通性、带宽使用及防火墙策略。',
                '集群': '建议检查集群负载均衡、节点状态及资源调度策略。',
            }
            for obj_type, suggestion in type_suggestions.items():
                if obj_type in stats['by_type']:
                    type_para.add_run(f'{obj_type}建议：{suggestion}\n')
        else:
            type_para.add_run('无告警类型数据。')
        
        doc.add_paragraph()
        
        # 5.4 高频告警对象
        doc.add_heading('5.4 高频告警对象分析', level=2)
        top_para = doc.add_paragraph()
        
        if stats['top_objects']:
            top_3 = list(stats['top_objects'].items())[:3]
            top_para.add_run('TOP3 高频告警对象：\n')
            for rank, (obj_name, count) in enumerate(top_3, 1):
                top_para.add_run(f'  {rank}. {obj_name}：{count} 次\n')
            
            # 判断是否需要重点关注
            top_count = top_3[0][1] if top_3 else 0
            if top_count >= 5:
                top_para.add_run('\n⚠ 重点关注：').bold = True
                top_para.add_run(f'"{top_3[0][0]}" 告警频次较高（{top_count}次），建议深入排查根因。')
            elif top_count >= 3:
                top_para.add_run('\n提示：部分对象告警重复出现，建议关注并优化配置。')
        else:
            top_para.add_run('无高频告警对象数据。')
        
        doc.add_paragraph()
        
        # 5.5 趋势分析
        doc.add_heading('5.5 趋势分析', level=2)
        trend_para = doc.add_paragraph()
        
        if trend_data and len(trend_data) >= 2:
            recent_days = trend_data[-min(3, len(trend_data)):]
            recent_avg = sum(c for _, c in recent_days) / len(recent_days)
            
            if len(trend_data) >= 4:
                earlier_days = trend_data[:-3]
                earlier_avg = sum(c for _, c in earlier_days) / len(earlier_days) if earlier_days else 0
                
                if recent_avg > earlier_avg * 1.5 and earlier_avg > 0:
                    trend_para.add_run('趋势判断：').bold = True
                    trend_para.add_run('告警呈上升趋势\n')
                    trend_para.add_run(f'近期日均告警（{recent_avg:.1f}条）较前期（{earlier_avg:.1f}条）增长明显，建议排查新增问题来源。\n')
                elif recent_avg < earlier_avg * 0.7 and earlier_avg > 0:
                    trend_para.add_run('趋势判断：').bold = True
                    trend_para.add_run('告警呈下降趋势\n')
                    trend_para.add_run(f'近期日均告警（{recent_avg:.1f}条）较前期（{earlier_avg:.1f}条）有所下降，运维措施效果良好。\n')
                else:
                    trend_para.add_run('趋势判断：').bold = True
                    trend_para.add_run('告警趋于平稳\n')
                    trend_para.add_run(f'近期日均告警约 {recent_avg:.1f} 条，整体保持稳定。\n')
            else:
                trend_para.add_run(f'近期日均告警：{recent_avg:.1f} 条\n')
        else:
            trend_para.add_run('数据不足以进行趋势分析。\n')
        
        doc.add_paragraph()
        
        # 5.6 综合建议
        doc.add_heading('5.6 综合建议', level=2)
        suggest_para = doc.add_paragraph()
        
        suggestions = []
        
        if total_count == 0:
            suggestions.append('✓ 系统运行正常，建议继续保持日常监控。')
        else:
            if stats['by_level'].get('紧急', 0) > 0 or stats['by_level'].get('严重', 0) > 0:
                suggestions.append('1. 优先处理紧急/严重级别告警，确保核心业务稳定。')
            
            if stats['top_objects']:
                top_obj = list(stats['top_objects'].keys())[0]
                suggestions.append(f'2. 重点关注高频告警对象 "{top_obj}"，排查重复告警根因。')
            
            if stats['by_type']:
                top_type = max(stats['by_type'].items(), key=lambda x: x[1])[0]
                suggestions.append(f'3. 针对 {top_type} 类告警制定专项排查计划。')
            
            if today_count > total_count * 0.3:
                suggestions.append('4. 今日告警占比较高，建议即时跟进处理。')
            
            suggestions.append('5. 建议定期检查告警阈值配置，避免无效告警干扰。')
            suggestions.append('6. 持续关注系统资源使用趋势，提前预警潜在风险。')
        
        suggest_para.add_run('\n'.join(suggestions))
        
        # 签名
        doc.add_paragraph()
        doc.add_paragraph()
        sign = doc.add_paragraph('巡检人：____________    日期：____________')
        sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        
        # 保存
        doc.save(filepath)
        
        # 清理临时图表文件
        for chart_file in chart_files:
            try:
                if os.path.exists(chart_file):
                    os.remove(chart_file)
            except:
                pass
        
        return True
        
    except Exception as e:
        print(f"生成报告失败: {e}")
        return False


# ==================== 主函数（测试用） ====================

def main():
    """测试入口"""
    print("告警数据清洗处理模块")
    print("=" * 50)
    
    # 加载数据
    alarms = load_alarm_data('alarms_cloud.json')
    if alarms:
        print(f"加载 {len(alarms)} 条告警数据")
        
        # 处理数据
        df = process_alarm_data(alarms)
        print(f"处理后 {len(df)} 行 x {len(df.columns)} 列")
        
        # 统计
        stats = get_alarm_statistics(df)
        print(f"总告警: {stats['total']}, 今日: {stats['today']}")
        print(f"级别分布: {stats['by_level']}")
        
        # 导出测试
        # export_to_excel(df, 'test_alarms.xlsx')
        # generate_daily_report(df, 'test_report.docx')


if __name__ == '__main__':
    main()

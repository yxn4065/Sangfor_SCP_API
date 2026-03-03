# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : 云主机数据清洗处理.py
# @Date : 2026/2/24
# @IDE : PyCharm(2025.1) Python3.9.13
# @Description : 读取servers_cloud.json，清洗处理云主机数据，导出为Excel

import json
import pandas as pd
from datetime import datetime


def load_server_data(json_path: str) -> list:
    """加载JSON数据，返回云主机列表"""
    with open(json_path, 'r', encoding='utf-8') as f:
        raw = json.load(f)
    servers = raw['data']['data']
    print(f"共加载 {len(servers)} 台云主机数据")
    return servers


def flatten_server(server: dict) -> dict:
    """将单台云主机的嵌套字段展平为扁平字典"""
    flat = {}

    # --- 基础字段 ---
    flat['id'] = server.get('id', '')
    flat['name'] = server.get('name', '')
    flat['vm_id'] = server.get('vm_id', '')
    flat['vmtype'] = server.get('vmtype', '')
    flat['detail_vmtype'] = server.get('detail_vmtype', '')
    flat['type'] = server.get('type', '')
    flat['status'] = server.get('status', '')
    flat['power_state'] = server.get('power_state', '')
    flat['is_stopped'] = server.get('is_stopped', 0)
    flat['description'] = server.get('description', '')
    flat['created_at'] = server.get('created_at', '')
    flat['uptime'] = server.get('uptime', 0)
    flat['shutdown_duration'] = server.get('shutdown_duration', 0)
    flat['expire_time'] = server.get('expire_time', '')
    flat['location'] = server.get('location', 0)
    flat['instant_vm'] = server.get('instant_vm', '')
    flat['encrypted'] = server.get('encrypted', 0)
    flat['has_gpu'] = server.get('has_gpu', 0)

    # --- 租户/用户/分组 ---
    flat['project_id'] = server.get('project_id', '')
    flat['project_name'] = server.get('project_name', '')
    flat['user_id'] = server.get('user_id', '')
    flat['user_name'] = server.get('user_name', '')
    flat['group_id'] = server.get('group_id', '')
    flat['group_name'] = server.get('group_name', '')
    flat['group_id_path'] = server.get('group_id_path', '')
    flat['group_name_path'] = server.get('group_name_path', '')

    # --- 资源池/物理主机 ---
    flat['az_id'] = server.get('az_id', '')
    flat['az_name'] = server.get('az_name', '')
    flat['host_id'] = server.get('host_id', '')
    flat['host_name'] = server.get('host_name', '')
    flat['dh_id'] = server.get('dh_id', '')
    flat['dh_name'] = server.get('dh_name', '')

    # --- CPU ---
    flat['cores'] = server.get('cores', 0)
    flat['sockets'] = server.get('sockets', 0)
    flat['cores_per_socket'] = server.get('cores_per_socket', 0)
    flat['mhz'] = server.get('mhz', 0)
    flat['cpu_reserve'] = server.get('cpu_reserve', 0)
    cpu_status = server.get('cpu_status', {})
    flat['cpu_total_mhz'] = cpu_status.get('total_mhz', 0)
    flat['cpu_used_mhz'] = cpu_status.get('used_mhz', 0)
    flat['cpu_ratio'] = cpu_status.get('ratio', 0)

    # --- 内存 ---
    flat['memory_gb'] = server.get('memory_gb', 0)
    flat['memory_mb'] = server.get('memory_mb', 0)
    flat['mem_used_physical'] = server.get('mem_used_physical', 0)
    mem_status = server.get('memory_status', {})
    flat['mem_total_mb'] = mem_status.get('total_mb', 0)
    flat['mem_total_gb'] = mem_status.get('total_gb', 0)
    flat['mem_used_mb'] = mem_status.get('used_mb', 0)
    flat['mem_used_gb'] = mem_status.get('used_gb', 0)
    flat['mem_ratio'] = mem_status.get('ratio', 0)

    # --- 存储 ---
    flat['storage_mb'] = server.get('storage_mb', 0)
    flat['storage_id'] = server.get('storage_id', '')
    flat['storage_name'] = server.get('storage_name', '')
    flat['storage_tag_id'] = server.get('storage_tag_id', '')
    flat['storage_policy_id'] = server.get('storage_policy_id', '')
    flat['disk_used_physical'] = server.get('disk_used_physical', 0)
    flat['disk_used_logical'] = server.get('disk_used_logical', 0)
    stor_status = server.get('storage_status', {})
    flat['stor_total_mb'] = stor_status.get('total_mb', 0)
    flat['stor_used_mb'] = stor_status.get('used_mb', 0)
    flat['stor_file_size_mb'] = stor_status.get('storage_file_size_mb', 0)
    flat['stor_ratio'] = stor_status.get('ratio', 0)

    # --- 磁盘明细 ---
    disks = server.get('disks', [])
    flat['disk_count'] = len(disks)
    flat['disk_total_gb'] = round(sum(d.get('size_gb', 0) for d in disks), 2)
    disk_details = []
    for d in disks:
        detail = f"{d.get('id', '')}:{d.get('size_gb', 0)}GB({d.get('storage_name', '')})"
        disk_details.append(detail)
    flat['disk_details'] = '; '.join(disk_details)

    # --- 操作系统 ---
    flat['os_type'] = server.get('os_type', '')
    flat['os_name'] = server.get('os_name', '')
    flat['os_abbr'] = server.get('os_abbr', '')
    flat['os_distribution'] = server.get('os_distribution', '')
    flat['os_installed'] = server.get('os_installed', 0)
    flat['guest_hostname'] = server.get('guest_hostname', '')
    os_option = server.get('os_option', {})
    flat['os_arch'] = os_option.get('arch', '')
    flat['os_kernel'] = os_option.get('kernel_name', '')
    flat['os_distro_name'] = os_option.get('distribution_name', '')

    # --- 网络 ---
    networks = server.get('networks', [])
    ips = server.get('ips', [])
    real_ips = server.get('real_ips', [])
    flat['ips'] = '、'.join(ips) if ips else ''
    flat['real_ips'] = '、'.join(real_ips) if real_ips else ''
    flat['network_type'] = '、'.join(server.get('network_type', []))
    flat['network_count'] = len(networks)

    # 展平每个网卡信息
    net_details = []
    for n in networks:
        parts = []
        if n.get('ip_address'):
            parts.append(n['ip_address'])
        if n.get('name'):
            parts.append(n['name'])
        if n.get('vpc_name'):
            parts.append(f"VPC:{n['vpc_name']}")
        if n.get('subnet_name'):
            parts.append(f"子网:{n['subnet_name']}")
        net_details.append(' | '.join(parts))
    flat['network_details'] = '; '.join(net_details)

    # 网络状态
    net_status = server.get('network_status', {})
    flat['net_read_bitps'] = net_status.get('read_speed_bitps', 0)
    flat['net_write_bitps'] = net_status.get('write_speed_bitps', 0)

    # --- IO状态 ---
    io_status = server.get('io_status', {})
    flat['io_read_byteps'] = io_status.get('read_speed_byteps', 0)
    flat['io_write_byteps'] = io_status.get('write_speed_byteps', 0)
    flat['io_read_iops'] = io_status.get('read_iops', 0)
    flat['io_write_iops'] = io_status.get('write_iops', 0)

    # --- 镜像/模板 ---
    flat['image_id'] = server.get('image_id', '')
    flat['image_name'] = server.get('image_name', '')
    flat['template_id'] = server.get('template_id', '')

    # --- 弹性IP ---
    fip = server.get('floatingip', {})
    flat['floating_ip'] = fip.get('floating_ip_address', '')
    flat['fip_bandwidth'] = fip.get('bandwidth', 0)
    flat['fip_line_type'] = fip.get('line_type', '')
    flat['fip_bind_status'] = fip.get('bind_status', '')
    flat['fip_sharedbandwidth'] = fip.get('sharedbandwidth_name', '')

    # --- 备份 ---
    flat['backup_policy_enable'] = server.get('backup_policy_enable', 0)
    flat['backup_file_count'] = server.get('backup_file_count', 0)
    flat['latest_backup_time'] = server.get('latest_backup_time', '')
    flat['backup_storage_name'] = server.get('backup_storage_name', '')

    # --- 告警 ---
    alarm = server.get('alarm', {})
    flat['alarm_status'] = alarm.get('alarm', 0)
    alarm_infos = alarm.get('alarm_info', [])
    if alarm_infos:
        SEVERITY_MAP = {'p1': '紧急', 'p2': '重要', 'p3': '次要', 'p4': '提示'}
        details = []
        for a in alarm_infos:
            severity = SEVERITY_MAP.get(a.get('severity_level', ''), a.get('severity_level', ''))
            title = a.get('title', '')
            desc = a.get('description', '').replace('\n', ' ')
            begin = a.get('begin_time', '')
            end = a.get('end_time', '')
            status = a.get('status', '')
            cluster = a.get('cluster_name', '')
            time_str = begin
            if end:
                time_str += ' ~ ' + end
            detail = f"[{severity}] {title} | {desc} | 时间:{time_str} | 状态:{status} | 集群:{cluster}"
            details.append(detail)
        flat['alarm_info'] = '\n'.join(details)
    else:
        flat['alarm_info'] = ''

    warning = server.get('warning', {})
    flat['warning_status'] = warning.get('warning', 0)
    flat['warning_info'] = warning.get('warning_info', '')
    flat['warning_type'] = warning.get('warning_type', '')

    # --- 高级参数 ---
    adv = server.get('advance_param', {})
    flat['balloon_memory'] = adv.get('balloon_memory', 0)
    flat['onboot'] = adv.get('onboot', 0)
    flat['schedopt'] = adv.get('schedopt', 0)
    flat['abnormal_recovery'] = adv.get('abnormal_recovery', 0)

    # --- 容灾 ---
    flat['in_protection'] = server.get('in_protection', 0)
    flat['protection_id'] = server.get('protection_id', '')
    flat['protection_name'] = server.get('protection_name', '')
    flat['protection_type'] = server.get('protection_type', '')
    flat['protection_enable'] = server.get('protection_enable', '')

    # --- GPU ---
    gpu_status = server.get('gpu_status', {})
    flat['gpu_count'] = gpu_status.get('graphics_count', 0)
    flat['gpu_mem_total'] = gpu_status.get('graphics_mem_total', 0)
    flat['gpu_mem_used'] = gpu_status.get('graphics_mem_used', 0)
    flat['gpu_mem_ratio'] = gpu_status.get('graphics_mem_ratio', 0)
    flat['gpu_ratio'] = gpu_status.get('graphics_ratio', 0)

    # --- 加密 ---
    cipher = server.get('cipher', {})
    flat['cipher_alg'] = cipher.get('alg', '')
    flat['cipher_type'] = cipher.get('type', '')
    flat['cipher_mode'] = cipher.get('mode', '')

    # --- 兼容性 ---
    flat['vm_compatibility_mode'] = server.get('vm_compatibility_mode', 0)
    flat['support_vm_compat_upg'] = server.get('support_vm_compatibility_upg', 0)
    vm_compat = server.get('vm_compatibility_version', {})
    flat['vmx_version'] = vm_compat.get('vmx_version', '')

    # --- 性能优化工具 ---
    flat['vtool_installed'] = server.get('vtool_installed', 0)

    # --- 标签 ---
    tags = server.get('tags', [])
    if tags:
        flat['tags'] = '; '.join(t.get('name', '') for t in tags)
    else:
        flat['tags'] = ''

    # --- 调度策略 ---
    sp = server.get('schedule_policies', [])
    if sp:
        flat['schedule_policies'] = str(sp)
    else:
        flat['schedule_policies'] = ''

    # --- 配额 ---
    quotas = server.get('quotas', [])
    if quotas:
        flat['quotas'] = str(quotas)
    else:
        flat['quotas'] = ''

    # --- 串口/PCIE ---
    serials = server.get('serials', [])
    flat['serials'] = str(serials) if serials else ''
    pcis = server.get('pcis', [])
    flat['pcis'] = str(pcis) if pcis else ''

    # --- 资源预留策略 ---
    rrp = server.get('resource_reserve_policies', [])
    flat['resource_reserve_policies'] = str(rrp) if rrp else ''

    # --- IOlog ---
    iolog = server.get('iolog', [])
    flat['iolog'] = str(iolog) if iolog else ''

    # --- keypair ---
    kp = server.get('keypair')
    flat['keypair'] = str(kp) if kp else ''

    return flat


# === 字段中文映射（基于API文档 4.11.2.2.7） ===
COLUMN_NAME_MAP = {
    'id': '云主机ID',
    'name': '云主机名称',
    'vm_id': '转换前云主机ID',
    'vmtype': '云主机类型',
    'detail_vmtype': '云主机详细类型',
    'type': '平台类型',
    'status': '状态',
    'power_state': '电源状态',
    'is_stopped': '是否已关机',
    'description': '描述',
    'created_at': '创建时间',
    'uptime': '开机时长(s)',
    'shutdown_duration': '关机时长(s)',
    'expire_time': '到期时间',
    'location': '是否固定运行位置',
    'instant_vm': '是否正在快速恢复',
    'encrypted': '是否加密',
    'has_gpu': '是否GPU云主机',
    # 租户/用户/分组
    'project_id': '租户ID',
    'project_name': '所属租户',
    'user_id': '子账户ID',
    'user_name': '子账户名称',
    'group_id': '分组ID',
    'group_name': '分组名称',
    'group_id_path': '分组ID路径',
    'group_name_path': '分组名称路径',
    # 资源池/物理主机
    'az_id': '资源池ID',
    'az_name': '资源池',
    'host_id': '物理主机ID',
    'host_name': '物理主机名称',
    'dh_id': '调度域ID',
    'dh_name': '调度域名称',
    # CPU
    'cores': 'CPU总核数',
    'sockets': 'CPU插槽数',
    'cores_per_socket': '每插槽核数',
    'mhz': 'CPU总频率(MHz)',
    'cpu_reserve': 'CPU预留',
    'cpu_total_mhz': 'CPU总量(MHz)',
    'cpu_used_mhz': 'CPU已用(MHz)',
    'cpu_ratio': 'CPU使用率',
    # 内存
    'memory_gb': '内存(GB)',
    'memory_mb': '内存(MB)',
    'mem_used_physical': '实际使用内存(MB)',
    'mem_total_mb': '内存总量(MB)',
    'mem_total_gb': '内存总量(GB)',
    'mem_used_mb': '内存已用(MB)',
    'mem_used_gb': '内存已用(GB)',
    'mem_ratio': '内存使用率',
    # 存储
    'storage_mb': '存储(MB)',
    'storage_id': '系统盘存储ID',
    'storage_name': '系统盘存储名称',
    'storage_tag_id': '存储标签ID',
    'storage_policy_id': '存储策略ID',
    'disk_used_physical': '实际使用物理空间(MB)',
    'disk_used_logical': '实际使用逻辑空间(MB)',
    'stor_total_mb': '存储总量(MB)',
    'stor_used_mb': '存储已用(MB)',
    'stor_file_size_mb': '存储文件大小(MB)',
    'stor_ratio': '存储使用率',
    # 磁盘明细
    'disk_count': '磁盘数量',
    'disk_total_gb': '磁盘总容量(GB)',
    'disk_details': '磁盘明细',
    # 操作系统
    'os_type': '操作系统类型',
    'os_name': '操作系统名称',
    'os_abbr': '操作系统缩写',
    'os_distribution': '操作系统发行版',
    'os_installed': '是否已安装操作系统',
    'guest_hostname': '主机名(Hostname)',
    'os_arch': '系统架构',
    'os_kernel': '内核类型',
    'os_distro_name': '发行版名称',
    # 网络
    'ips': 'IP地址',
    'real_ips': '实际IP地址',
    'network_type': '网络类型',
    'network_count': '网卡数量',
    'network_details': '网络详情',
    'net_read_bitps': '网络读速率(bit/s)',
    'net_write_bitps': '网络写速率(bit/s)',
    # IO
    'io_read_byteps': 'IO读速率(byte/s)',
    'io_write_byteps': 'IO写速率(byte/s)',
    'io_read_iops': 'IO读次数(次/s)',
    'io_write_iops': 'IO写次数(次/s)',
    # 镜像/模板
    'image_id': '镜像ID',
    'image_name': '镜像名称',
    'template_id': '模板ID',
    # 弹性IP
    'floating_ip': '弹性IP地址',
    'fip_bandwidth': '弹性IP带宽',
    'fip_line_type': '弹性IP线路类型',
    'fip_bind_status': '弹性IP绑定状态',
    'fip_sharedbandwidth': '共享带宽名称',
    # 备份
    'backup_policy_enable': '自动备份',
    'backup_file_count': '备份文件数',
    'latest_backup_time': '最后备份时间',
    'backup_storage_name': '备份位置',
    # 告警
    'alarm_status': '告警状态',
    'alarm_info': '告警信息',
    'warning_status': '警告状态',
    'warning_info': '警告信息',
    'warning_type': '警告类型',
    # 高级参数
    'balloon_memory': '内存回收机制',
    'onboot': '开机自启动',
    'schedopt': '是否重要虚拟机',
    'abnormal_recovery': '异常自动重启',
    # 容灾
    'in_protection': '是否加入容灾',
    'protection_id': '容灾计划ID',
    'protection_name': '容灾计划名称',
    'protection_type': '容灾计划类型',
    'protection_enable': '容灾启用状态',
    # GPU
    'gpu_count': 'GPU数量',
    'gpu_mem_total': 'GPU显存总量',
    'gpu_mem_used': 'GPU显存已用',
    'gpu_mem_ratio': 'GPU显存使用率',
    'gpu_ratio': 'GPU使用率',
    # 加密
    'cipher_alg': '加密算法',
    'cipher_type': '加密类型',
    'cipher_mode': '加密模式',
    # 兼容性
    'vm_compatibility_mode': '兼容模式',
    'support_vm_compat_upg': '是否需升级兼容性',
    'vmx_version': 'VMX版本',
    # 性能优化工具
    'vtool_installed': '性能优化工具',
    # 标签/调度/配额等
    'tags': '标签',
    'schedule_policies': '调度策略',
    'quotas': '动态配额',
    'serials': '串口信息',
    'pcis': 'PCIE设备',
    'resource_reserve_policies': '资源预留策略',
    'iolog': 'IOlog',
    'keypair': '密钥对',
}


# === 值映射表 ===
STATUS_MAP = {
    'running': '运行中',
    'stopped': '已关机',
    'suspended': '已暂停',
    'paused': '已暂停',
    'error': '错误',
    'migrating': '迁移中',
    'creating': '创建中',
    'deleting': '删除中',
    'rebuilding': '重建中',
    'unknown': '未知',
}

POWER_STATE_MAP = {
    'on': '开机',
    'off': '关机',
    'suspended': '暂停',
}

VMTYPE_MAP = {
    'vm': '云主机',
    'derive': '派生云主机',
    'template': '模板',
}

BOOL_MAP = {0: '否', 1: '是'}

VTOOL_MAP = {
    1: '已安装',
    0: '未安装',
    -1: '安装失败',
    -2: '不支持安装',
}

OS_INSTALLED_MAP = {
    0: '未安装',
    1: '已安装',
    2: '已安装',
    4: '已安装',
}


def apply_value_mappings(df: pd.DataFrame) -> pd.DataFrame:
    """对特定列应用值映射，将英文/数字转为中文可读内容"""
    # 状态
    if '状态' in df.columns:
        df['状态'] = df['状态'].map(STATUS_MAP).fillna(df['状态'])
    # 电源状态
    if '电源状态' in df.columns:
        df['电源状态'] = df['电源状态'].map(POWER_STATE_MAP).fillna(df['电源状态'])
    # 云主机类型
    if '云主机类型' in df.columns:
        df['云主机类型'] = df['云主机类型'].map(VMTYPE_MAP).fillna(df['云主机类型'])
    # 布尔值列
    bool_cols = ['是否已关机', '是否固定运行位置', '是否加密', '是否GPU云主机',
                 '自动备份', '告警状态', '警告状态', '内存回收机制',
                 '开机自启动', '是否重要虚拟机', '异常自动重启', '是否加入容灾',
                 '兼容模式', '是否需升级兼容性', 'CPU预留']
    for col in bool_cols:
        if col in df.columns:
            df[col] = df[col].map(BOOL_MAP).fillna(df[col])
    # 性能优化工具
    if '性能优化工具' in df.columns:
        df['性能优化工具'] = df['性能优化工具'].map(VTOOL_MAP).fillna(df['性能优化工具'])
    # 操作系统安装状态
    if '是否已安装操作系统' in df.columns:
        df['是否已安装操作系统'] = df['是否已安装操作系统'].map(OS_INSTALLED_MAP).fillna(df['是否已安装操作系统'])
    # 使用率列：转为百分比显示
    ratio_cols = ['CPU使用率', '内存使用率', '存储使用率']
    for col in ratio_cols:
        if col in df.columns:
            df[col] = df[col].apply(lambda x: round(x * 100, 1) if isinstance(x, (int, float)) else x)
    return df


def add_tenant_classification(df: pd.DataFrame, tenant_rules: dict = None) -> pd.DataFrame:
    """根据所属租户和分组名称路径添加租户分类列
    
    Args:
        df: 云主机数据DataFrame
        tenant_rules: 租户分类规则（可选），格式：
            {
                'project_mapping': {        # 所属租户直接映射
                    '原租户名': '目标租户名',
                },
                'path_contains': {          # 分组路径包含匹配
                    '关键字': '目标租户名',
                },
                'name_contains': {          # 云主机名称包含匹配（针对admin租户）
                    '关键字': '目标租户名',
                }
            }
    """
    # 先用所属租户(project_name)做初始分类
    df['租户'] = df['所属租户']

    # 合并分组路径用于匹配
    match_col = df['所属租户'].fillna('') + '/' + df['分组名称路径'].fillna('') + '/' + df['分组名称'].fillna('')

    if tenant_rules:
        # === 基于用户配置的分类规则 ===
        
        # 1. 基于所属租户(project_name)的直接映射
        project_mapping = tenant_rules.get('project_mapping', {})
        for src, dst in project_mapping.items():
            df.loc[df['所属租户'] == src, '租户'] = dst

        # 2. 基于分组名称路径(group_name_path)的包含匹配
        gnp = df['分组名称路径'].fillna('')
        path_contains = tenant_rules.get('path_contains', {})
        for keyword, tenant in path_contains.items():
            df.loc[gnp.str.contains(keyword, na=False), '租户'] = tenant

        # 3. 也检查分组名称(group_name)
        gn = df['分组名称'].fillna('')
        for keyword, tenant in path_contains.items():
            df.loc[gn.str.contains(keyword, na=False), '租户'] = tenant

        # 4. admin租户下的云主机：基于名称关键字二次匹配
        is_admin = df['所属租户'] == 'admin'
        vm_name = df['云主机名称'].fillna('')
        name_contains = tenant_rules.get('name_contains', {})
        for keyword, tenant in name_contains.items():
            df.loc[is_admin & vm_name.str.contains(keyword, na=False), '租户'] = tenant

    # 其余仍为admin的 -> 默认分组
    df.loc[df['租户'] == 'admin', '租户'] = '默认分组'

    return df


def format_uptime(seconds) -> str:
    """将秒数转为可读时长"""
    if not seconds or seconds == 0:
        return ''
    days = int(seconds) // 86400
    hours = (int(seconds) % 86400) // 3600
    return f"{days}天{hours}小时"


def post_process(df: pd.DataFrame, default_group_rules: dict = None) -> pd.DataFrame:
    """后处理：格式化、排序等

    Args:
        df: 云主机数据DataFrame
        default_group_rules: 强制归入默认分组的规则，格式：
            {
                'ips': ['192.168.1.1', '10.0.0.'],     # 仅按IP匹配（精确或前缀）
                'names': ['test-', 'temp'],            # 仅按名称匹配（包含匹配）
                'combined': [                          # 名称+IP组合精确匹配（两者都要满足）
                    {'name': 'server1', 'ip': '192.168.1.1'},
                    {'name': 'myvm', 'ip': '10.0.0.5'},
                ]
            }
    """
    # 操作系统发行版为空时填入"64位"
    if '操作系统发行版' in df.columns:
        df['操作系统发行版'] = df['操作系统发行版'].fillna('64位')
        df['操作系统发行版'] = df['操作系统发行版'].replace('', '64位')

    # 开机时长格式化
    if '开机时长(s)' in df.columns:
        df['开机时长'] = df['开机时长(s)'].apply(format_uptime)
    if '关机时长(s)' in df.columns:
        df['关机时长'] = df['关机时长(s)'].apply(format_uptime)

    # 存储容量转换为GB
    if '存储(MB)' in df.columns:
        df['存储(GB)'] = (df['存储(MB)'] / 1024).round(1)

    # 磁盘类型判断：根据系统盘存储名称区分 SAS / SSD
    SAS_STORAGE_NAMES = ['Beifen', 'Jisuan', '虚拟存储卷3']
    if '系统盘存储名称' in df.columns:
        df['磁盘类型'] = df['系统盘存储名称'].apply(
            lambda x: 'SAS' if str(x) in SAS_STORAGE_NAMES else 'SSD'
        )

    # === 构建强制默认分组的索引 ===
    force_default_mask = pd.Series([False] * len(df), index=df.index)
    if default_group_rules:
        vm_names = df['云主机名称'].fillna('') if '云主机名称' in df.columns else pd.Series([''] * len(df))
        vm_ips = df['IP地址'].fillna('') if 'IP地址' in df.columns else pd.Series([''] * len(df))

        # 1. 仅按IP匹配（适用于IP唯一的情况）
        ip_rules = default_group_rules.get('ips', [])
        for ip_pattern in ip_rules:
            force_default_mask |= vm_ips.str.contains(ip_pattern, na=False, regex=False)

        # 2. 仅按名称匹配（适用于名称唯一的情况）
        name_rules = default_group_rules.get('names', [])
        for name_pattern in name_rules:
            force_default_mask |= vm_names.str.contains(name_pattern, na=False, regex=False)

        # 3. 名称+IP组合精确匹配（适用于IP或名称有重复的情况）
        combined_rules = default_group_rules.get('combined', [])
        for rule in combined_rules:
            name_pattern = rule.get('name', '')
            ip_pattern = rule.get('ip', '')
            if name_pattern and ip_pattern:
                # 两个条件都要满足
                name_match = vm_names.str.contains(name_pattern, na=False, regex=False)
                ip_match = vm_ips.str.contains(ip_pattern, na=False, regex=False)
                force_default_mask |= (name_match & ip_match)
            elif name_pattern:
                force_default_mask |= vm_names.str.contains(name_pattern, na=False, regex=False)
            elif ip_pattern:
                force_default_mask |= vm_ips.str.contains(ip_pattern, na=False, regex=False)

        # 将匹配的云主机"租户"列也设为"默认分组"
        if '租户' in df.columns:
            df.loc[force_default_mask, '租户'] = '默认分组'

    # === 生成分组路径列 ===
    # 规则：
    # 1. 若匹配强制默认分组规则 -> 资源池 + "/默认分组"
    # 2. 若"分组名称路径"不为空 -> 资源池 + "/" + 分组名称路径
    # 3. 若"分组名称路径"为空且"所属租户"为admin -> 资源池 + "/默认分组"
    # 4. 若"分组名称路径"为空且"所属租户"不为admin -> 资源池 + "/租户云主机/" + 租户
    def build_group_path(row, force_default):
        az = str(row.get('资源池', '') or '')
        gnp = str(row.get('分组名称路径', '') or '').strip()
        tenant = str(row.get('所属租户', '') or '')
        tenant_cls = str(row.get('租户', '') or '')

        # 强制归入默认分组
        if force_default:
            return f"{az}/默认分组"

        if gnp:
            # 分组名称路径不为空
            return f"{az}/{gnp}"
        elif tenant == 'admin':
            # admin租户且分组路径为空 -> 默认分组
            return f"{az}/默认分组"
        else:
            # 其他租户且分组路径为空 -> 租户云主机/租户名
            return f"{az}/租户云主机/{tenant_cls}"

    if '资源池' in df.columns:
        df['分组路径'] = df.apply(lambda row: build_group_path(row, force_default_mask.loc[row.name]), axis=1)

    # 按租户排序
    df = df.sort_values(by=['租户', '云主机名称'], ignore_index=True)

    return df


def main():
    print("=" * 60)
    print("云主机数据清洗处理工具")
    print("=" * 60)

    # 1. 加载数据
    servers = load_server_data('servers_cloud.json')

    # 2. 展平所有云主机数据
    print("正在展平嵌套字段...")
    flat_list = [flatten_server(s) for s in servers]
    df = pd.DataFrame(flat_list)
    print(f"展平完成，共 {len(df)} 行 x {len(df.columns)} 列")

    # 3. 列名替换为中文
    print("正在替换列名为中文...")
    df = df.rename(columns=COLUMN_NAME_MAP)

    # 4. 应用值映射
    print("正在转换字段值为中文...")
    df = apply_value_mappings(df)

    # 5. 添加租户分类
    print("正在添加租户分类...")
    df = add_tenant_classification(df)

    # 6. 后处理
    print("正在进行后处理...")
    # 按照IP和名称强制归入默认分组
    rules = {
        'ips': ['10.32.8.'],  # 仅IP匹配
        'names': ['RMYY-WEBSVR1_827修复_克隆', 'RMYY-WEBSVR2_克隆'],  # 仅名称匹配
        'combined': [   # 组合匹配（两者都要满足）
            {'name': '临时跳板机', 'ip': '10.217.198.249'},
            {'name': '临时跳板机', 'ip': '192.168.0.50'},
        ]
    }
    df = post_process(df, default_group_rules=rules)
    # df = post_process(df)

    # 6.5 移除全为空/全为默认值的列
    print("正在移除全为空的列...")
    cols_to_drop = []
    for col in df.columns:
        vals = df[col].dropna()
        if len(vals) == 0:
            cols_to_drop.append(col)
        elif vals.apply(lambda x: str(x).strip() in ('', '0', '0.0')).all():
            cols_to_drop.append(col)
    if cols_to_drop:
        print(f"  移除 {len(cols_to_drop)} 列: {cols_to_drop}")
        df = df.drop(columns=cols_to_drop)

    # 7. 调整列顺序（重要列放前面）
    priority_cols = [
        '云主机名称', 'IP地址', '实际IP地址', '状态', '电源状态',
        'CPU总核数', '内存(GB)', '存储(GB)', '磁盘总容量(GB)',
        'CPU使用率', '内存使用率', '存储使用率',
        '操作系统发行版', '资源池', '物理主机名称', '租户', '分组路径',
        '所属租户', '分组名称', '分组名称路径',
        '创建时间', '开机时长', '网络类型', '网络详情',
        '云主机类型', '描述',
    ]
    # 确保priority_cols中的列都存在
    existing_priority = [c for c in priority_cols if c in df.columns]
    remaining = [c for c in df.columns if c not in existing_priority]
    final_cols = existing_priority + remaining
    df = df[final_cols]

    # 8. 输出到Excel
    timestamp = datetime.now().strftime('%Y%m%d')
    output_file = f'云主机全部信息_{timestamp}.xlsx'
    print(f"正在导出到 {output_file} ...")

    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='云主机信息')

        # 自动调整列宽
        ws = writer.sheets['云主机信息']
        for col_idx, col in enumerate(df.columns, 1):
            # 计算列宽：取列名和数据中最长值
            max_len = len(str(col))
            for val in df[col].head(50):
                val_len = len(str(val)) if pd.notna(val) else 0
                if val_len > max_len:
                    max_len = val_len
            # 限制最大列宽，中文字符宽度约为英文的1.5倍
            adjusted_width = min(max_len * 1.2 + 2, 60)
            ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = adjusted_width

    print(f"\n处理完成！共导出 {len(df)} 条记录到 {output_file}")
    print(f"租户分类统计：")
    print(df['租户'].value_counts().to_string())


if __name__ == '__main__':
    main()

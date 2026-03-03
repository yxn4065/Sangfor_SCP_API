# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : SCPAPI.py
# @Date : 2026/2/9 11:46 
# @IDE : PyCharm(2025.1) Python3.9.13

import requests
import json
from EC2 import AWS4Signer
from typing import Dict, Optional, Any, List
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class SCPAPIClient:
    """SCP平台API客户端 - 使用独立的签名器"""

    def __init__(self,
                 access_key: str,
                 secret_key: str,
                 host: str,
                 port: int = 4430,
                 region: str = 'cn-south-1',
                 service: str = 'open-api',
                 ec2_role: str = 'admin',
                 api_version: str = '20180725'):
        """
        初始化SCP API客户端
        :param access_key: 访问密钥
        :param secret_key: 安全密钥
        :param host: SCP主机IP
        :param port: SCP端口（默认4430）
        :param region: 区域（默认cn-south-1）
        :param service: 服务名（默认open-api）
        :param ec2_role: EC2角色（默认admin）
        :param api_version: API版本（默认20180725，可选20210725、20240725）
        """
        self.host = host
        self.port = port
        self.ec2_role = ec2_role
        self.api_version = api_version

        # 初始化签名器（复用）
        self.signer = AWS4Signer(
            access_key=access_key,
            secret_key=secret_key,
            region=region,
            service=service
        )

    def _make_request(self,
                      method: str,
                      endpoint: str,
                      query_params: Optional[Dict] = None,
                      body: Optional[Dict] = None,
                      use_ec2_role: bool = False,
                      timeout: int = 30) -> Optional[Dict]:
        """
        发送HTTP请求
        :param method: HTTP方法
        :param endpoint: API端点（如/janus/20180725/tasks）
        :param query_params: URL查询参数
        :param body: 请求体（POST/PUT时使用）
        :param use_ec2_role: 是否添加ec2_role头
        :param timeout: 超时时间（秒）
        :return: JSON响应数据或None
        """
        # 构建基础URL
        base_url = f"https://{self.host}:{self.port}{endpoint}"

        # 准备请求体
        payload = json.dumps(body) if body else ''

        # 使用签名器生成请求头（核心：查询参数不参与签名）
        headers = self.signer.sign_request(
            method=method,
            uri_path=endpoint,
            query_params=query_params,  # 传入但不参与签名
            payload=payload
        )

        # 添加ec2_role头（操作日志需要）
        if use_ec2_role:
            headers['ec2_role'] = self.ec2_role

        try:
            response = requests.request(
                method=method,
                url=base_url,
                headers=headers,
                params=query_params,
                data=payload if payload else None,
                verify=False,
                timeout=timeout
            )
            # 打印请求信息
            print(f"[{method}] {response.request.url}")
            print(f"Status: {response.status_code}")

            if response.status_code == 200:
                return response.json()
            else:
                print(f"Error: {response.text[:500]}")
                return None

        except requests.exceptions.RequestException as e:
            print(f"Request Exception: {e}")
            return None

    # ==================== 4.2系统管理 ====================
    def get_scp_version(self) -> Optional[Dict]:
        """4.2.6查询SCP版本信息"""
        return self._make_request('GET', f'/janus/{self.api_version}/system/version')

    # ==================== 4.3.平台资源管理 ====================
    def get_azs_list(self):
        """4.3.2 查询资源池列表/janus/20180725/azs"""
        return self._make_request('GET', f'/janus/20200725/azs')

    def get_azs_detail(self, az_id: str):
        """4.3.3 查询资源池详情/janus/20180725/azs/{az_id}"""
        return self._make_request('GET', f'/janus/{self.api_version}/azs/{az_id}')

    def get_scp_summary(self):
        """4.3.5 查询SCP概要信息/janus/20180725/overview"""
        return self._make_request('GET', f'/janus/{self.api_version}/overview')

    def get_host_ports(self, host_id: str):
        """4.3.6 查询物理主机网口列表/janus/20180725/hosts/{host_id}/interfaces"""
        return self._make_request('GET', f'/janus/{self.api_version}/hosts/{host_id}/interfaces')

    def get_version_and_cluster(self):
        """4.3.12 获取当前版本和集群信息/janus/20180725/platform"""
        return self._make_request('GET', f'/janus/{self.api_version}/platform')

    def get_services(self):
        """4.3.15 查询服务数据中心列表/janus/20180725/services"""
        return self._make_request('GET', f'/janus/{self.api_version}/services')

    def get_license_summary(self):
        """4.3.16 查询平台授权池信息/janus/20180725/licenses/summary"""
        return self._make_request('GET', f'/janus/{self.api_version}/licenses/summary')

    def get_hosts(self, **kwargs) -> Optional[Dict]:
        """4.3.17 查询物理主机列表/janus/20180725/hosts"""
        return self._make_request('GET', f'/janus/{self.api_version}/hosts', query_params=kwargs)

    # ==================== 4.4 集群管理 ====================
    def get_cluster_license_summary(self, cluster_id: str):
        """4.4.2 获取集群授权/janus/20180725/licenses/clusters/{cluster_id}/summary"""
        return self._make_request('GET', f'/janus/{self.api_version}/licenses/clusters/{cluster_id}/summary')

    def get_cluster_password(self, cluster_id: str):
        """4.4.3 获取加密后的集群密码/janus/20180725/clusters/{cluster_id}/password"""
        return self._make_request('GET', f'/janus/{self.api_version}/clusters/{cluster_id}/password')

    def get_clusters(self, **kwargs) -> Optional[Dict]:
        """获取集群列表"""
        return self._make_request('GET', f'/janus/20210725/clusters', query_params=kwargs)

    def get_cluster_detail(self, cluster_id: str) -> Optional[Dict]:
        """获取集群详情"""
        return self._make_request('GET', f'/janus/20190725/clusters/{cluster_id}')

    # ==================== 4.5 一致性组管理====================
    def get_consistency_group_summary(self):
        """4.5.7 获取一致性组摘要信息 /janus/20180725/consistency-groups/summary"""
        return self._make_request('GET', f'/janus/{self.api_version}/consistency-groups/summary')

    # ==================== 4.6 租户管理 ====================
    def get_project_detail(self, project_id: str):
        """4.6.2 查询租户详情/janus/20180725/projects/{project_id}"""
        return self._make_request('GET', f'/janus/{self.api_version}/projects/{project_id}')

    def get_projects(self, **kwargs) -> Optional[Dict]:
        """获取租户列表"""
        return self._make_request('GET', f'/janus/20190725/projects', query_params=kwargs)

    # ==================== 4.7 用户管理 ====================
    def get_user_detail(self, user_id: str):
        """4.7.1.获取用户详情/janus/20180725/users/{user_id}"""
        return self._make_request('GET', f'/janus/{self.api_version}/users/{user_id}')

    def get_users(self,
                  role_id: Optional[str] = None,
                  real_name: Optional[str] = None,
                  name: Optional[str] = None,
                  enabled: Optional[int] = None,
                  **kwargs) -> Optional[Dict]:
        """
        4.7.2 获取用户列表(20190725版本)
        :param role_id: 角色ID过滤
        :param real_name: 登录名（模糊查询）
        :param name: 用户名（模糊查询）
        :param enabled: 是否启用（0=禁用，1=启用）
        :return: 用户列表数据
        """
        params = {}
        if role_id:
            params['role_id'] = role_id
        if real_name:
            params['real_name'] = real_name
        if name:
            params['name'] = name
        if enabled is not None:
            params['enabled'] = enabled
        params.update(kwargs)

        return self._make_request(
            'GET',
            '/janus/20180725/users',
            query_params=params if params else None,
            use_ec2_role=True
        )

    # ==================== 4.8 操作日志 ====================
    def get_task_detail(self, task_id: str) -> Optional[Dict]:
        """4.8.3获取单条操作日志详情"""
        return self._make_request('GET', f'/janus/20180725/tasks/{task_id}', use_ec2_role=True)

    def get_tasks(self,
                  user_id: Optional[str] = None,
                  page_size: Optional[int] = None,
                  page_num: Optional[int] = None,
                  start_time: Optional[str] = None,
                  end_time: Optional[str] = None,
                  **kwargs) -> Optional[Dict]:
        """
        4.8.5 获取操作日志列表
        :param user_id: 用户ID过滤
        :param page_size: 每页条数（建议100-1000）
        :param page_num: 页码（从0开始）
        :param start_time: 开始时间（格式：2024-01-01 00:00:00）
        :param end_time: 结束时间
        :return: 操作日志数据
        """
        params = {}
        if user_id:
            params['user_id'] = user_id
        if page_size:
            params['page_size'] = page_size
        if page_num is not None:
            params['page_num'] = page_num
        if start_time:
            params['start_time'] = start_time
        if end_time:
            params['end_time'] = end_time
        params.update(kwargs)

        return self._make_request('GET', '/janus/20180725/tasks',
                                  query_params=params if params else None,
                                  use_ec2_role=True  # 操作日志需要ec2_role头
                                  )

    # ==================== 4.9 角色管理 ====================
    def get_roles(self,
                  project_id: Optional[str] = None,
                  page_size: Optional[int] = None,
                  page_num: Optional[int] = None,
                  keywords: Optional[str] = None,
                  role_type: Optional[str] = None,
                  in_use: Optional[int] = None,
                  **kwargs) -> Optional[Dict]:
        """
        获取角色列表
        :param project_id: 租户ID过滤
        :param page_size: 每页条数
        :param page_num: 页码（从0开始）
        :param keywords: 角色名称关键字搜索
        :param role_type: 角色类型过滤
        :param in_use: 是否在被使用（0=否，1=是）
        :return: 角色列表数据
        """
        params = {}
        if project_id:
            params['project_id'] = project_id
        if page_size:
            params['page_size'] = page_size
        if page_num is not None:
            params['page_num'] = page_num
        if keywords:
            params['keywords'] = keywords
        if role_type:
            params['type'] = role_type
        if in_use is not None:
            params['in_use'] = in_use
        params.update(kwargs)

        return self._make_request(
            'GET',
            '/janus/20180725/roles',
            query_params=params if params else None,
            use_ec2_role=True  # 角色管理需要管理员权限
        )

    # ==================== 4.10 配额管理 ====================
    def get_quotas(self, **kwargs) -> Optional[Dict]:
        """获取配额项列表"""
        return self._make_request('GET', f'/janus/{self.api_version}/quotas', query_params=kwargs)

    # ==================== 4.11 云主机相关接口 ====================
    def get_servers(self, **kwargs) -> Optional[Dict]:
        """4.11.2.2.6.获取云主机列表信息(20240725版本)"""
        endpoint = f'/janus/20240725/servers'
        return self._make_request('GET', endpoint, query_params=kwargs)

    def get_server_detail(self, server_id: str) -> Optional[Dict]:
        """4.11.2.3.5.获取云主机配置信息(20240725版本)"""
        return self._make_request('GET', f'/janus/20240725/servers/{server_id}')

    def get_server_snapshots(self, server_id: str, **kwargs) -> Optional[Dict]:
        """ 4.11.4.8.查询云主机快照列表/janus/20210725/servers/{server_id}/snapshots"""
        return self._make_request('GET', f'/janus/20210725/servers/{server_id}/snapshots', query_params=kwargs)

    def get_server_backups(self, server_id: str, **kwargs) -> Optional[Dict]:
        """4.11.5.2.查询云主机备份列表/janus/20180725/servers/{server_id}/backups"""
        return self._make_request('GET', f'/janus/20180725/servers/{server_id}/backups', query_params=kwargs)

    def get_server_groups(self, **kwargs) -> Optional[Dict]:
        """4.11.6.3.查询云主机分组列表/janus/20180725/server-groups"""
        return self._make_request('GET', f'/janus/20180725/server-groups', query_params=kwargs)

    def get_server_cbt_changed_areas(self, server_id: str, **kwargs) -> Optional[Dict]:
        """4.11.8.1.获取云主机磁盘CBT差量位图/janus/20180725/servers/{server_id}/cbt/changed-areas"""
        return self._make_request('GET', f'/janus/20180725/servers/{server_id}/cbt/changed-areas', query_params=kwargs)

    def get_server_cbt_status(self, server_id: str, **kwargs) -> Optional[Dict]:
        """4.11.8.3.获取云主机CBT信息/janus/20180725/servers/{server_id}/cbt/status"""
        return self._make_request('GET', f'/janus/20180725/servers/{server_id}/cbt/status', query_params=kwargs)

    def get_server_tags(self, **kwargs) -> Optional[Dict]:
        """4.11.9.3.查询云主机标签列表/janus/20180725/servers/tags"""
        return self._make_request('GET', f'/janus/20180725/servers/tags', query_params=kwargs)

    # ==================== 4.12 快照管理 ====================
    def get_snapshot_policies(self, **kwargs) -> Optional[Dict]:
        """4.12.2.获取定时快照策略列表/janus/20180725/snapshots/policies"""
        return self._make_request('GET', f'/janus/20180725/snapshots/policies', query_params=kwargs)

    # ==================== 4.13 镜像管理 ====================
    def get_images(self, **kwargs) -> Optional[Dict]:
        """4.13.3.查询镜像列表/janus/20200725/images"""
        return self._make_request('GET', f'/janus/20200725/images', query_params=kwargs)

    def get_service_images(self, **kwargs) -> Optional[Dict]:
        """4.13.4.查询服务镜像列表/janus/20180725/service-images"""
        return self._make_request('GET', f'/janus/20180725/service-images', query_params=kwargs)

    def get_vnetdev_images(self, **kwargs) -> Optional[Dict]:
        """4.13.5.查询虚拟网络设备镜像列表/janus/20180725/vnetdev-images"""
        return self._make_request('GET', f'/janus/20180725/vnetdev-images', query_params=kwargs)

    def get_base_images(self, **kwargs) -> Optional[Dict]:
        """4.13.11.查询基础镜像列表/janus/20180725/base-images"""
        return self._make_request('GET', f'/janus/20180725/base-images', query_params=kwargs)

    # ==================== 4.15 存储管理 ====================
    def get_storages_tags(self, **kwargs) -> Optional[Dict]:
        """4.15.2.获取存储标签列表/janus/20180725/storages/tags"""
        return self._make_request('GET', f'/janus/20180725/storages/tags', query_params=kwargs)

    def get_storages_physical_disks(self, **kwargs) -> Optional[Dict]:
        """4.15.3.获取物理磁盘列表/janus/20180725/storages/physical-disks"""
        return self._make_request('GET', f'/janus/20180725/storages/physical-disks', query_params=kwargs)

    def get_storages_servers(self, **kwargs) -> Optional[Dict]:
        """4.15.7.查询存储服务器列表(20240725版本)/janus/20240725/storages/servers"""
        return self._make_request('GET', f'/janus/20240725/storages/servers', query_params=kwargs)

    def get_storages(self, **kwargs) -> Optional[Dict]:
        """4.15.15.3.查询存储列表(20200725版本)/janus/20200725/storages"""
        return self._make_request('GET', f'/janus/20200725/storages', query_params=kwargs)

    # ==================== 4.16 网络管理 ====================
    def get_vpcs(self, **kwargs) -> Optional[Dict]:
        """4.16.2.1.查询 VPC 列表/janus/20180725/vpcs"""
        return self._make_request('GET', f'/janus/20180725/vpcs', query_params=kwargs)

    def get_vpc_portmaps(self, vpc_id: str, **kwargs) -> Optional[Dict]:
        """4.16.2.2.获取VPC网络端口映射列表/janus/20180725/vpcs/{vpc_id}/portmaps"""
        return self._make_request('GET', f'/janus/20180725/vpcs/{vpc_id}/portmaps', query_params=kwargs)

    def get_subnets(self, **kwargs) -> Optional[Dict]:
        """4.16.3.1.查询子网列表/janus/20180725/subnets"""
        return self._make_request('GET', f'/janus/20180725/subnets', query_params=kwargs)

    def get_subnet_detail(self, subnet_id: str) -> Optional[Dict]:
        """4.16.3.2.查询子网信息/janus/20180725/subnets/{subnet_id}"""
        return self._make_request('GET', f'/janus/20180725/subnets/{subnet_id}')

    def get_dfw_policies(self, **kwargs) -> Optional[Dict]:
        """4.16.4.3.查询分布式防火墙策略列表/janus/20180725/dfw-policies"""
        return self._make_request('GET', f'/janus/20180725/dfw-policies', query_params=kwargs)

    def get_dfw_vm_groups(self, **kwargs) -> Optional[Dict]:
        """4.16.4.7.查看 DFW 虚拟机组列表/janus/20200725/dfw/vm-groups"""
        return self._make_request('GET', f'/janus/20200725/dfw/vm-groups', query_params=kwargs)

    def get_virtualips(self, **kwargs) -> Optional[Dict]:
        """4.16.5.4.查询虚拟IP列表/janus/20180725/virtualips"""
        return self._make_request('GET', f'/janus/20180725/virtualips', query_params=kwargs)

    def get_ports(self, **kwargs) -> Optional[Dict]:
        """4.16.6.1.查询端口列表/janus/20180725/ports 20190725"""
        return self._make_request('GET', f'/janus/20180725/ports', query_params=kwargs)

    def get_linetypes(self, **kwargs) -> Optional[Dict]:
        """4.16.7.1.查询线路类型列表/janus/20180725/linetypes"""
        return self._make_request('GET', f'/janus/20180725/linetypes', query_params=kwargs)

    def get_floatingippools(self, **kwargs) -> Optional[Dict]:
        """4.16.8.1.查询弹性 IP 池列表/janus/20180725/floatingippools"""
        return self._make_request('GET', f'/janus/20180725/floatingippools', query_params=kwargs)

    def get_floatingippool_subnets(self, floatingip_pool_id: str, **kwargs) -> Optional[Dict]:
        """4.16.8.6.查询弹性 IP 池子网列表/janus/20180725/floatingippools/{floatingip_pool_id}/subnets"""
        return self._make_request('GET', f'/janus/20180725/floatingippools/{floatingip_pool_id}/subnets',
                                  query_params=kwargs)

    def get_floatingip(self, floatingip_id: str) -> Optional[Dict]:
        """4.16.9.1.查询弹性 IP/janus/20180725/floatingips/{floatingip_id}"""
        return self._make_request('GET', f'/janus/20180725/floatingips/{floatingip_id}')

    def get_floatingips(self, **kwargs) -> Optional[Dict]:
        """4.16.9.7.查询弹性IP列表/janus/20180725/floatingips"""
        return self._make_request('GET', f'/janus/20180725/floatingips', query_params=kwargs)

    def get_vnetdev(self, vnetdev_id: str) -> Optional[Dict]:
        """4.16.10.1.查询网络设备信息/janus/20180725/vnetdev/{vnetdev_id}"""
        return self._make_request('GET', f'/janus/20180725/vnetdev/{vnetdev_id}')

    def get_vnetdev_sso(self, nfv_id: str) -> Optional[Dict]:
        """4.16.10.9.获取单点登录配置信息 /janus/20180725/vnetdev/{nfv_id}/sso"""
        return self._make_request('GET', f'/janus/20180725/vnetdev/{nfv_id}/sso')

    def get_vnetdev_nfvs(self, **kwargs) -> Optional[Dict]:
        """4.16.10.10.查询nfv设备列表/janus/20180725/vnetdev/nfvs"""
        return self._make_request('GET', f'/janus/20180725/vnetdev/nfvs', query_params=kwargs)

    def get_public_services(self, **kwargs) -> Optional[Dict]:
        """4.16.11.1.查询公共服务列表 /janus/20180725/public-services"""
        return self._make_request('GET', f'/janus/20180725/public-services', query_params=kwargs)

    def get_public_service_bindings(self, publicservice_id: str, **kwargs) -> Optional[Dict]:
        """4.16.11.4.查询公共服务绑定关系列表 /janus/20180725/public- services/{publicservice_id}/bindings"""
        return self._make_request('GET', f'/janus/20180725/public- services/{publicservice_id}/bindings',
                                  query_params=kwargs)

    def get_privatelines(self, **kwargs) -> Optional[Dict]:
        """4.16.13.4.查询企业专线列表 /janus/20180725/network/privatelines"""
        return self._make_request('GET', f'/janus/20180725/network/privatelines', query_params=kwargs)

    def get_virtual_interfaces(self, **kwargs) -> Optional[Dict]:
        """4.16.14.1.查询虚拟接口列表 /janus/20180725/network/virtual_interfaces"""
        return self._make_request('GET', f'/janus/20180725/network/virtual_interfaces', query_params=kwargs)

    def get_dnat_maps(self, **kwargs) -> Optional[Dict]:
        """4.16.15.5.查询端口映射列表 /janus/20180725/dnat_maps"""
        return self._make_request('GET', f'/janus/20180725/dnat_maps', query_params=kwargs)

    def get_classic_routers(self, **kwargs) -> Optional[Dict]:
        """4.16.16.1.1.查询经典网络路由器列表 /janus/20180725/classic-routers"""
        return self._make_request('GET', f'/janus/20180725/classic-routers', query_params=kwargs)

    def get_classic_bvswitches(self, **kwargs) -> Optional[Dict]:
        """4.16.16.2.2.查询经典网络物理出口列表 /janus/20190725/classic-bvswitches"""
        return self._make_request('GET', f'/janus/20190725/classic-bvswitches', query_params=kwargs)

    def get_classic_dvswitches(self, **kwargs) -> Optional[Dict]:
        """4.16.16.3.1.查询经典网络交换机列表 /janus/20180725/classic-dvswitches"""
        return self._make_request('GET', f'/janus/20180725/classic-dvswitches', query_params=kwargs)

    def get_classic_router_sroutes(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.4.5.查询经典网络路由器静态路由列表 /janus/20180725/classic- routers/{router_id}/sroutes"""
        return self._make_request('GET', f'/janus/20180725/classic- routers/{router_id}/sroutes', query_params=kwargs)

    def get_classic_router_acls(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.5.3.查询经典网络路由器访问控制列表 /janus/20180725/classic-routers/{router_id}/acls"""
        return self._make_request('GET', f'/janus/20180725/classic-routers/{router_id}/acls', query_params=kwargs)

    def get_classic_router_acl_services(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.6.1.查询经典网络路由器访问控制服务列表 /janus/20180725/classic-routers/{router_id}/acl- services"""
        return self._make_request('GET', f'/janus/20180725/classic-routers/{router_id}/acl- services',
                                  query_params=kwargs)

    def get_classic_router_dnats(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.7.1.查询经典网络路由器DNAT策略列表 /janus/20180725/classic- routers/{router_id}/dnats"""
        return self._make_request('GET', f'/janus/20180725/classic- routers/{router_id}/dnats', query_params=kwargs)

    def get_classic_router_snats(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.8.3.查询经典网络路由器SNAT策略列表 /janus/20180725/classic- routers/{router_id}/snats"""
        return self._make_request('GET', f'/janus/20180725/classic- routers/{router_id}/snats', query_params=kwargs)

    def get_classic_router_dhcps(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.9.3.查询经典网络路由器DHCP地址池列表 /janus/20180725/classic- routers/{router_id}/dhcps"""
        return self._make_request('GET', f'/janus/20180725/classic- routers/{router_id}/dhcps', query_params=kwargs)

    def get_classic_router_dhcp_ipmacs(self, router_id: str, dhcp_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.10.1.查询经典网络路由器DHCP-IPMAC绑定配置列表 /janus/20180725/classic- routers/{router_id}/dhcps/{dhcp_id}/ipmacs"""
        return self._make_request('GET', f'/janus/20180725/classic- routers/{router_id}/dhcps/{dhcp_id}/ipmacs',
                                  query_params=kwargs)

    def get_classic_router_ports(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.11.3.查询经典网络路由器网口列表 /janus/20180725/classic-routers/{router_id}/ports"""
        return self._make_request('GET', f'/janus/20180725/classic-routers/{router_id}/ports', query_params=kwargs)

    def get_classic_router_ports_vlans(self, router_id: str, **kwargs) -> Optional[Dict]:
        """4.16.16.12.3.查询经典网络路由器vlan子网口列表 /janus/20180725/classic- routers/{router_id}/ports/vlans"""
        return self._make_request('GET', f'/janus/20180725/classic- routers/{router_id}/ports/vlans',
                                  query_params=kwargs)

    def get_vpc_acl_services(self, vpc_id: str, **kwargs) -> Optional[Dict]:
        """4.16.17.2.查询VPC网络访问控制服务列表 /janus/20180725/vpcs/{vpc_id}/acl-services"""
        return self._make_request('GET', f'/janus/20180725/vpcs/{vpc_id}/acl-services', query_params=kwargs)

    def get_vpc_acls(self, vpc_id: str, **kwargs) -> Optional[Dict]:
        """4.16.17.3.查询VPC网络访问控制列表 /janus/20180725/vpcs/{vpc_id}/acls"""
        return self._make_request('GET', f'/janus/20180725/vpcs/{vpc_id}/acls', query_params=kwargs)

    def get_vswitches(self, **kwargs) -> Optional[Dict]:
        """4.16.18.3.查询虚拟交换机列表 /janus/20221230/vswitches"""
        return self._make_request('GET', f'/janus/20221230/vswitches', query_params=kwargs)

    def get_vswitch_vlangroups(self, vs_id: str, **kwargs) -> Optional[Dict]:
        """4.16.18.8.查询端口组列表 /janus/20221230/vswitches/{vs_id}/vlangroups"""
        return self._make_request('GET', f'/janus/20221230/vswitches/{vs_id}/vlangroups', query_params=kwargs)

    # ==================== 4.17 卷管理 ====================
    def get_volumes(self, **kwargs) -> Optional[Dict]:
        """4.17.2.查询卷列表/janus/20180725/volumes"""
        return self._make_request('GET', f'/janus/20180725/volumes', query_params=kwargs)

    # ==================== 4.18 调度策略管理 ====================
    def get_schedule_policies(self, **kwargs) -> Optional[Dict]:
        """4.18.1.查询调度策略列表/janus/20180725/schedule-policies"""
        return self._make_request('GET', f'/janus/20180725/schedule-policies', query_params=kwargs)

    # ==================== 4.19调度组管理 ====================
    def get_schedule_groups(self, **kwargs) -> Optional[Dict]:
        """4.19.3.查询调度组列表/janus/20180725/schedule-groups"""
        return self._make_request('GET', f'/janus/20180725/schedule-groups', query_params=kwargs)

    # ==================== 4.20 备份策略管理 ====================
    def get_backup_policies(self, **kwargs) -> Optional[Dict]:
        """4.20.2.查询备份策略列表/janus/20180725/backup-policies"""
        return self._make_request('GET', f'/janus/20180725/backup-policies', query_params=kwargs)

    # ==================== 4.21 告警管理 ====================
    def get_alarms(self, **kwargs) -> Optional[Dict]:
        """4.21.2.查询告警信息列表/janus/20180725/alarms"""
        return self._make_request('GET', f'/janus/20180725/alarms', query_params=kwargs)

    def get_all_alarms(self, page_size: int = 1000, max_pages: int = 100, callback=None) -> Optional[Dict]:
        """
        分页获取全部告警信息
        :param page_size: 每页数量，最大1000
        :param max_pages: 最大页数限制，防止无限循环
        :param callback: 回调函数，用于报告进度 callback(current_count, total_count)
        :return: 合并后的告警数据字典
        """
        all_alarms = []
        page_num = 0
        total_size = 0
        
        for _ in range(max_pages):
            params = {'page_size': page_size, 'page_num': page_num}
            result = self._make_request('GET', '/janus/20180725/alarms', query_params=params)
            
            if result is None:
                break
                
            if total_size == 0:
                total_size = result['data']['total_size']
            
            alarms = result['data']['data']
            all_alarms.extend(alarms)
            
            # 报告进度
            if callback:
                callback(len(all_alarms), total_size)
            
            # 检查是否还有下一页
            next_page = result['data'].get('next_page_num', '')
            if not next_page or next_page == '':
                break
            
            page_num = int(next_page)
        
        # 返回合并后的数据结构
        return {
            'message': '',
            'code': 0,
            'data': {
                'total_size': total_size,
                'page_num': 0,
                'next_page_num': '',
                'data': all_alarms
            }
        }

    def get_alarm_records(self, **kwargs) -> Optional[Dict]:
        """4.21.3.告警记录管理/janus/20190725/alarms"""
        return self._make_request('GET', f'/janus/20190725/alarms', query_params=kwargs)

    def get_alarm_histories(self, **kwargs) -> Optional[Dict]:
        """4.21.3.5.查询历史告警记录列表/janus/20190725/alarm-histories"""
        return self._make_request('GET', f'/janus/20190725/alarm-histories', query_params=kwargs)

    def get_alarm_notifications(self, **kwargs) -> Optional[Dict]:
        """4.21.4.1.查询告警通知策略列表/janus/20180725/alarm-notifications"""
        return self._make_request('GET', f'/janus/20180725/alarm-notifications', query_params=kwargs)

    def get_alarm_policies(self, **kwargs) -> Optional[Dict]:
        """4.21.5.1.查询告警策略列表/janus/20180725/alarm-policies"""
        return self._make_request('GET', f'/janus/20180725/alarm-policies', query_params=kwargs)

    def get_alarm_metrics(self, **kwargs) -> Optional[Dict]:
        """4.21.6.1.查询告警指标列表/janus/20180725/alarm-metrics"""
        return self._make_request('GET', f'/janus/20180725/alarm-metrics', query_params=kwargs)

    def get_alarm_metrics_groups(self, **kwargs) -> Optional[Dict]:
        """4.21.6.2.查询告警指标分组列表/janus/20180725/alarm-metrics/groups"""
        return self._make_request('GET', f'/janus/20180725/alarm-metrics/groups', query_params=kwargs)

    # ==================== 4.22 监控管理 ====================
    def get_metrics(self, object_id: str, **kwargs) -> Optional[Dict]:
        """4.22.2.查询监控数据信息/janus/20180725/metrics/{object_id} 支持20190725"""
        return self._make_request('GET', f'/janus/20180725/metrics/{object_id}', query_params=kwargs)

    # ==================== 4.26 自定义属性管理 ====================
    def get_custom_attributes(self, **kwargs) -> Optional[Dict]:
        """4.26.11.查询自定义属性列表(2019) /janus/20190725/custom-attributes"""
        return self._make_request('GET', f'/janus/20190725/custom-attributes', query_params=kwargs)

    # ==================== 4.29 高级服务管理 ====================
    def get_services_(self, **kwargs) -> Optional[Dict]:
        """4.29.1.查询高级服务列表 /janus/20180725/services"""
        return self._make_request('GET', f'/janus/20180725/services', query_params=kwargs)

    # ==================== 4.30 异地容灾 ====================
    def get_protections(self, **kwargs) -> Optional[Dict]:
        """4.30.2.1.查询容灾策略列表 /janus/20240725/protections"""
        return self._make_request('GET', f'/janus/20240725/protections', query_params=kwargs)

    # ==================== 4.31 补丁管理 ====================
    # 4.31.3.获取补丁升级配置列表 /janus/20240725/patches/upgrade-configs
    def get_patches_upgrade_configs(self, **kwargs) -> Optional[Dict]:
        """4.31.3.获取补丁升级配置列表 /janus/20240725/patches/upgrade-configs"""
        return self._make_request('GET', f'/janus/20240725/patches/upgrade-configs', query_params=kwargs)

    # 4.31.4.获取补丁包列表 /janus/20240725/patches/packages
    def get_patches_packages(self, **kwargs) -> Optional[Dict]:
        """4.31.4.获取补丁包列表 /janus/20240725/patches/packages"""
        return self._make_request('GET', f'/janus/20240725/patches/packages', query_params=kwargs)

    # 4.31.5.查询连通性探测 /janus/20240725/patches/actions/network-connection
    def get_patches_actions_network_connection(self, **kwargs) -> Optional[Dict]:
        """4.31.5.查询连通性探测 /janus/20240725/patches/actions/network-connection"""
        return self._make_request('GET', f'/janus/20240725/patches/actions/network-connection', query_params=kwargs)


# ==================== 使用示例 ====================
def example():
    """使用示例"""
    CONFIG = {
        "access_key": "13d0a43b11e5461d854ffbe8ab06ba89",
        "secret_key": "fb1ae69f437f4d88b4d8d68ebf2c54e7",
        "host": "10.32.8.79",
        "port": 4430,
        "region": "cn-south-1",
        "service": "open-api",
        "ec2_role": "admin"
    }

    # 配置SCP客户端的API接口
    print("正在通过API接口获取信息...")
    client = SCPAPIClient(**CONFIG)

    # 查询平台版本信息
    version_info = client.get_scp_version()
    # print(version_info)
    # 输出日期+当前平台版本信息
    print(f"{datetime.now()}: {version_info['data']['build_version']}")


if __name__ == '__main__':
    example()

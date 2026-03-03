# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : 云主机全部信息获取.py
# @Date : 2026/2/24 17:50 
# @IDE : PyCharm(2025.1) Python3.9.13


from datetime import datetime
from SCPAPI import SCPAPIClient
import json

# 配置信息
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

# 获取所有云主机信息
vm_list = client.get_servers(page_size=1000)
if vm_list:
    print(f"成功获取云主机数据：{vm_list['data']['total_size']} 台")
else:
    print("失败：获取云主机信息失败")

# 保存云主机信息到文件
with open('servers_cloud.json', 'w', encoding='utf-8') as f:
    json.dump(vm_list, f, indent=2, ensure_ascii=False)
print("已保存云主机信息到文件：servers_cloud.json")

# 全部告警信息获取
alarm_list = client.get_alarms()
if alarm_list:
    print(f"成功获取告警数据：{alarm_list['data']['total_size']} 条")
else:
    print("失败：获取告警信息失败")

# 保存告警信息到文件
with open('alarms_cloud.json', 'w', encoding='utf-8') as f:
    json.dump(alarm_list, f, indent=2, ensure_ascii=False)
print("已保存告警信息到文件：alarms_cloud.json")

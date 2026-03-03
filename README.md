# SCP Cloud VM Manager

深信服超融合云平台（SCP）云主机数据采集与管理工具。

## 功能特性

- **云主机数据采集**：通过 SCP Open API 获取云主机完整信息
- **告警信息采集**：获取云主机告警数据，支持时间范围筛选
- **数据清洗处理**：自动进行字段映射、值转换、租户分类
- **多格式导出**：
  - Excel 全量/精简数据导出
  - 租户资源统计报表（含磁盘类型分类）
  - 告警云主机信息导出
  - 每日巡检报告（Word 格式，含图表）
- **GUI 界面**：基于 tkinter 的图形化操作界面
- **环境检查**：启动时自动检测运行环境和网络连通性

## 系统要求

- Python 3.9+
- Windows / Linux / macOS

## 安装

1. 克隆仓库：
```bash
git clone https://github.com/your-username/scp-cloud-vm-manager.git
cd scp-cloud-vm-manager
```

2. 安装依赖：
```bash
pip install -r requirements.txt
```

3. 配置连接信息：
```bash
cp config.json.example config.json
# 编辑 config.json，填入你的 SCP 平台连接信息
```

## 配置说明

编辑 `config.json` 文件：

```json
{
  "host": "your-scp-host-ip",      // SCP 平台 IP 地址
  "port": 4430,                     // API 端口（默认 4430）
  "access_key": "your-access-key",  // Access Key
  "secret_key": "your-secret-key",  // Secret Key
  "region": "cn-south-1",           // 区域（一般不需要修改）
  "service": "open-api",            // 服务名（一般不需要修改）
  "ec2_role": "admin",              // 角色（一般不需要修改）
  "app_title": "云主机管理工具"      // 窗口标题（可选）
}
```

### 获取 API 密钥

1. 登录 SCP 管理控制台
2. 进入「系统管理」→「API 密钥管理」
3. 创建新的 Access Key / Secret Key

### 高级配置（可选）

#### 租户分类规则

如需自定义租户分类逻辑，可在 `config.json` 中添加 `tenant_rules`：

```json
{
  "tenant_rules": {
    "project_mapping": {
      "原租户名": "目标租户名"
    },
    "path_contains": {
      "分组路径关键字": "目标租户名"
    },
    "name_contains": {
      "云主机名称关键字": "目标租户名"
    }
  }
}
```

#### 默认分组规则

如需将特定云主机强制归入默认分组：

```json
{
  "default_group_rules": {
    "ips": ["10.0.0."],
    "names": ["test-vm"],
    "combined": [
      {"name": "临时跳板机", "ip": "192.168.1.1"}
    ]
  }
}
```

## 使用方法

### GUI 模式

```bash
python 云主机数据管理工具.py
```

### 命令行模式

```bash
# 仅获取云主机数据（保存为 JSON）
python 云主机全部信息获取.py

# 数据清洗并导出 Excel
python 云主机精简信息导出.py
```

## 项目结构

```
├── 云主机数据管理工具.py    # GUI 主程序
├── 云主机数据清洗处理.py    # 数据清洗模块
├── 告警数据清洗处理.py      # 告警数据处理模块
├── SCPAPI.py               # SCP API 客户端
├── EC2.py                  # AWS4 签名模块
├── env_check.py            # 环境检查模块
├── config.json.example     # 配置文件模板
├── requirements.txt        # Python 依赖
└── build_exe.py           # PyInstaller 打包脚本
```

## 打包为可执行文件

```bash
# 创建虚拟环境
python -m venv build_venv
build_venv\Scripts\pip install -r requirements.txt
build_venv\Scripts\pip install pyinstaller

# 执行打包
python build_exe.py
```

生成的 exe 文件位于 `dist/` 目录。

## API 兼容性

本工具基于深信服 SCP 平台 Open API 开发，已测试兼容：
- API 版本：20180725 / 20210725 / 20240725
- SCP 平台版本：6.x / 7.x

## 许可证

MIT License

## 致谢

- [深信服](https://www.sangfor.com.cn/) - SCP 超融合云平台
- 参考文档：SCP Open API 开发指南

## 贡献

欢迎提交 Issue 和 Pull Request！

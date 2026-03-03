# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : E2C.py
# @Date : 2026/1/8 16:49 
# @IDE : PyCharm(2024.3) Python3.9.13

import datetime
import hashlib
import hmac
import json
import requests
import urllib3
from typing import Dict, Optional, Any

# 禁用urllib3的安全警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class AWS4Signer:
    """
    AWS4签名工具类 - 可独立使用 用于生成AWS EC2 API请求的签名。
    遵循AWS Signature Version 4标准，但查询参数不参与签名（SCP特殊实现）
    """

    def __init__(self, access_key: str, secret_key: str, region: str = 'cn-south-1',
                 service: str = 'open-api'):
        """
        初始化签名器
        :param access_key: 访问密钥
        :param secret_key: 安全密钥
        :param region: 区域（默认cn-south-1）
        :param service: 服务名（默认open-api）
        """
        self.access_key = access_key
        self.secret_key = secret_key
        self.region = region
        self.service = service
        self.algorithm = 'AWS4-HMAC-SHA256'

    def _sign(self, key: bytes, msg: str) -> bytes:
        """HMAC-SHA256签名"""
        return hmac.new(key, msg.encode('utf-8'), hashlib.sha256).digest()

    def _get_signature_key(self, date_stamp: str) -> bytes:
        """
        获取派生签名密钥
        流程：AWS4 + SecretKey → Date → Region → Service → aws4_request
        """
        k_date = self._sign((b"AWS4" + self.secret_key.encode('utf-8')), date_stamp)
        k_region = self._sign(k_date, self.region)
        k_service = self._sign(k_region, self.service)
        k_signing = self._sign(k_service, "aws4_request")
        return k_signing

    def generate_auth_header(self, method: str, uri_path: str, amz_date: str,
                             date_stamp: str, payload: str = '') -> str:
        """
        生成Authorization请求头
        :param method: HTTP方法（GET/POST/PUT/DELETE）
        :param uri_path: URI路径（如/janus/20180725/tasks）
        :param amz_date: X-Amz-Date值（格式：20260203T120000Z）
        :param date_stamp: 日期戳（格式：20260203）
        :param payload: 请求体（GET请求为空字符串）
        :return: Authorization头字符串
        """
        # 1. 构建Canonical Request
        canonical_uri = uri_path
        canonical_querystring = ''  # SCP特殊：查询参数不参与签名
        canonical_headers = f'x-amz-date:{amz_date}\n'
        signed_headers = 'path;x-amz-date'

        # 计算payload哈希（空body也有哈希值）
        payload_hash = hashlib.sha256(payload.encode('utf-8')).hexdigest()

        canonical_request = '\n'.join([
            method.upper(),
            canonical_uri,
            canonical_querystring,
            canonical_headers,
            signed_headers,
            payload_hash
        ])

        # 2. 构建String to Sign
        credential_scope = f"{date_stamp}/{self.region}/{self.service}/aws4_request"
        string_to_sign = '\n'.join([
            self.algorithm,
            amz_date,
            credential_scope,
            hashlib.sha256(canonical_request.encode('utf-8')).hexdigest()
        ])

        # 3. 计算签名
        signing_key = self._get_signature_key(date_stamp)
        signature = hmac.new(signing_key, string_to_sign.encode('utf-8'), hashlib.sha256).hexdigest()

        # 4. 构建Authorization头
        auth_header = (
            f"{self.algorithm} "
            f"Credential={self.access_key}/{credential_scope}, "
            f"SignedHeaders={signed_headers}, "
            f"Signature={signature}"
        )

        return auth_header

    def sign_request(self,
                     method: str,
                     uri_path: str,
                     query_params: Optional[Dict] = None,
                     payload: str = '') -> Dict[str, str]:
        """
        完整的请求签名 - 返回所有必要的请求头
        :return: 包含Authorization和X-Amz-Date的字典
        """
        # 生成时间戳
        t = datetime.datetime.now(datetime.timezone.utc)
        amz_date = t.strftime('%Y%m%dT%H%M%SZ')
        date_stamp = t.strftime('%Y%m%d')

        # 生成签名
        auth_header = self.generate_auth_header(
            method=method,
            uri_path=uri_path,
            amz_date=amz_date,
            date_stamp=date_stamp,
            payload=payload
        )

        return {
            'Authorization': auth_header,
            'X-Amz-Date': amz_date,
            'Content-Type': 'application/json'
        }

if __name__ == '__main__':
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

    signer = AWS4Signer(
        access_key=CONFIG['access_key'],
        secret_key=CONFIG['secret_key'],
        region=CONFIG['region'],
        service=CONFIG['service']
    )

    # 手动签名请求
    headers = signer.sign_request('GET', '/janus/public-key')
    print(f"Generated Headers:")
    print(f"  Authorization: {headers['Authorization'][:60]}...")
    print(f"  X-Amz-Date: {headers['X-Amz-Date']}")

    # 发送请求
    base_url = f"https://{CONFIG['host']}:{CONFIG['port']}/janus/public-key"
    response = requests.get(base_url, headers=headers, verify=False)
    if response.status_code == 200:
        print(f"请求成功！Status: {response.status_code}")

    print(f"Response: {json.dumps(response.json(), indent=2)}")

# coding=utf-8
# @Author : Xenon(yxn4066@gmail.com)
# @File : 云主机精简信息导出.py
# @Date : 2026/2/24
# @IDE : PyCharm(2025.1) Python3.9.13
# @Description : 从全量Excel中提取精简列，导出为新的Excel

import pandas as pd
from datetime import datetime


def main():
    source_file = '云主机全部信息_20260224.xlsx'
    print(f"正在读取 {source_file} ...")
    df = pd.read_excel(source_file)

    # 精简列
    columns = [
        '租户',
        '云主机名称',
        'IP地址',
        '状态',
        'CPU总核数',
        '内存(GB)',
        '磁盘总大小(GB)',
        'CPU使用率',
        '内存使用率',
        '存储使用率',
        '操作系统发行版',
        '资源池',
        '所属租户',
        '告警状态',
        '告警信息',
    ]

    df_out = df[columns].copy()

    # 输出
    timestamp = datetime.now().strftime('%Y%m%d')
    output_file = f'云主机精简信息_{timestamp}.xlsx'
    print(f"正在导出到 {output_file} ...")

    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        df_out.to_excel(writer, index=False, sheet_name='云主机信息')

        ws = writer.sheets['云主机信息']
        for col_idx, col in enumerate(df_out.columns, 1):
            max_len = len(str(col))
            for val in df_out[col].head(50):
                val_len = len(str(val)) if pd.notna(val) else 0
                if val_len > max_len:
                    max_len = val_len
            adjusted_width = min(max_len * 1.2 + 2, 80)
            ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = adjusted_width

    print(f"完成！共导出 {len(df_out)} 条记录，{len(columns)} 列")


if __name__ == '__main__':
    main()

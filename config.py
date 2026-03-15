"""
配置模块 - 麻将牌数据
"""

# 牌类型
TILES: list[str] = []
TILES.extend([f'w{i}' for i in range(1, 10)] * 4)  # 万
TILES.extend([f'b{i}' for i in range(1, 10)] * 4)  # 筒
TILES.extend([f's{i}' for i in range(1, 10)] * 4)  # 条
TILES.extend(['dong', 'nan', 'xi', 'bei'] * 4)    # 东南西北
TILES.extend(['zhong', 'fa', 'bai'] * 4)          # 中发白

TILE_NAMES: dict[str, str] = {
    'w1': '一万', 'w2': '二万', 'w3': '三万', 'w4': '四万', 'w5': '五万',
    'w6': '六万', 'w7': '七万', 'w8': '八万', 'w9': '九万',
    'b1': '一筒', 'b2': '二筒', 'b3': '三筒', 'b4': '四筒', 'b5': '五筒',
    'b6': '六筒', 'b7': '七筒', 'b8': '八筒', 'b9': '九筒',
    's1': '一条', 's2': '二条', 's3': '三条', 's4': '四条', 's5': '五条',
    's6': '六条', 's7': '七条', 's8': '八条', 's9': '九条',
    'dong': '东', 'nan': '南', 'xi': '西', 'bei': '北',
    'zhong': '中', 'fa': '发', 'bai': '白'
}

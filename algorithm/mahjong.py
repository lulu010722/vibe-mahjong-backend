"""
麻将胡牌算法模块
"""


def sort_tiles(tiles: list[str]) -> list[str]:
    """排序麻将牌"""
    # 排序顺序：万 < 筒 < 条 < 风 < 箭
    order = {'w': 0, 'b': 1, 's': 2, 'dong': 3, 'nan': 4, 'xi': 5, 'bei': 6, 'zhong': 7, 'fa': 8, 'bai': 9}
    
    def tile_key(tile: str) -> tuple:
        if tile[0] in 'wbs':
            suit = tile[0]
            num = int(tile[1:])
        else:
            suit = tile
            num = 0
        return (order.get(suit, 10), num)
    
    return sorted(tiles, key=tile_key)


def check_hu(tiles: list[str]) -> bool:
    """
    检查是否胡牌
    胡牌条件：3n+2 形式（n可以是0-4）
    - 4个顺子或刻子
    - 1个对子
    """
    if len(tiles) != 14:
        return False
    
    tiles = sort_tiles(tiles)
    
    # 检查七对子（特殊牌型）
    if _check_qi_duizi(tiles):
        return True
    
    # 检查普通胡牌（3n+2）
    return _check_normal_hu(tiles)


def _check_qi_duizi(tiles: list[str]) -> bool:
    """检查七对子"""
    counts = {}
    for tile in tiles:
        counts[tile] = counts.get(tile, 0) + 1
    
    # 必须是7个对子（即4个刻子+1个对子，或者7个对子）
    pairs = sum(1 for c in counts.values() if c >= 2)
    return pairs >= 7


def _check_normal_hu(tiles: list[str]) -> bool:
    """检查普通胡牌（3n+2形式）"""
    # 尝试每个可能的雀头（对子）
    counts = {}
    for tile in tiles:
        counts[tile] = counts.get(tile, 0) + 1
    
    # 找到所有可能的对子
    que_tou_options = [tile for tile, count in counts.items() if count >= 2]
    
    for que_tou in que_tou_options:
        # 移除一个对子
        temp_tiles = tiles.copy()
        temp_tiles.remove(que_tou)
        temp_tiles.remove(que_tou)
        
        # 检查剩余的牌是否可以组成4个顺子/刻子
        if _check_menzi(temp_tiles):
            return True
    
    return False


def _check_menzi(tiles: list[str]) -> bool:
    """检查是否能组成4个面子（顺子或刻子）"""
    if len(tiles) != 12:
        return False
    
    tiles = sort_tiles(tiles)
    
    # 使用递归尝试匹配
    return _match_menzi(tiles)


def _match_menzi(tiles: list[str]) -> bool:
    """递归匹配面子"""
    if len(tiles) == 0:
        return True
    
    # 取第一张牌
    first = tiles[0]
    
    # 尝试作为刻子（3张相同牌）
    if tiles.count(first) >= 3:
        temp = tiles.copy()
        temp.remove(first)
        temp.remove(first)
        temp.remove(first)
        if _match_menzi(temp):
            return True
    
    # 尝试作为顺子（万/筒/条）
    if first[0] in 'wbs':
        num = int(first[1:])
        # 可能的顺子组合
        # 123, 234, 456, 567, 678, 789
        for offset in range(3):
            if num + offset > 9 - offset:
                break
            suit = first[0]
            t1 = f"{suit}{num + offset}"
            t2 = f"{suit}{num + offset + 1}"
            t3 = f"{suit}{num + offset + 2}"
            
            if t1 in tiles and t2 in tiles and t3 in tiles:
                temp = tiles.copy()
                temp.remove(t1)
                temp.remove(t2)
                temp.remove(t3)
                if _match_menzi(temp):
                    return True
    
    return False


def check_peng(tiles: list[str], last_tile: str) -> bool:
    """检查是否可以碰"""
    return tiles.count(last_tile) >= 2


def check_gang(tiles: list[str], last_tile: str) -> bool:
    """检查是否可以杠"""
    # 明杠：手牌中有3张相同的牌
    # 暗杠：手牌中有4张相同的牌（这个需要在游戏过程中判断）
    return tiles.count(last_tile) >= 3


def check_ting(tiles: list[str]) -> list[str]:
    """
    检查听牌后可以胡的牌
    返回可以胡的牌列表
    """
    if len(tiles) != 13:
        return []
    
    # 尝试加入每张牌，看是否能胡
    all_tiles = ['w1', 'w2', 'w3', 'w4', 'w5', 'w6', 'w7', 'w8', 'w9',
                 'b1', 'b2', 'b3', 'b4', 'b5', 'b6', 'b7', 'b8', 'b9',
                 's1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9',
                 'dong', 'nan', 'xi', 'bei', 'zhong', 'fa', 'bai']
    
    hu_tiles = []
    for tile in all_tiles:
        temp = tiles.copy()
        temp.append(tile)
        if check_hu(temp):
            hu_tiles.append(tile)
    
    return hu_tiles


def get_hu_type(tiles: list[str]) -> dict:
    """
    获取胡牌类型和基本番数
    返回格式: {type: str, fans: int, description: str}
    """
    tiles = sort_tiles(tiles)
    result = {'type': '普通胡', 'fans': 1, 'description': ''}
    
    # 检查七对子
    if _check_qi_duizi(tiles):
        result['type'] = '七对子'
        result['fans'] = 2
        result['description'] = '7个对子'
        return result
    
    # 检查混一色
    if _check_hun_yi_se(tiles):
        result['type'] = '混一色'
        result['fans'] = 3
        result['description'] = '只有一种花色+字牌'
        return result
    
    # 检查清一色
    if _check_qing_yi_se(tiles):
        result['type'] = '清一色'
        result['fans'] = 6
        result['description'] = '只有一种花色'
        return result
    
    return result


def _check_hun_yi_se(tiles: list[str]) -> bool:
    """检查混一色"""
    suits = set()
    honors = set()
    
    for tile in tiles:
        if tile[0] in 'wbs':
            suits.add(tile[0])
        else:
            honors.add(tile)
    
    # 只有一种花色 + 有字牌
    return len(suits) == 1 and len(honors) > 0


def _check_qing_yi_se(tiles: list[str]) -> bool:
    """检查清一色"""
    suits = set()
    
    for tile in tiles:
        if tile[0] in 'wbs':
            suits.add(tile[0])
        else:
            return False
    
    return len(suits) == 1

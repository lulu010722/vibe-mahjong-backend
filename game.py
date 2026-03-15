"""
游戏逻辑模块
"""
import random
from config import TILES

# 房间数据存储
rooms = {}


def shuffle_tiles():
    """洗牌"""
    tiles = TILES.copy()
    random.shuffle(tiles)
    return tiles


def init_game(room):
    """初始化游戏"""
    tiles = shuffle_tiles()
    room['all_tiles'] = tiles
    room['deposited_tiles'] = []  # 打出的牌
    room['peng_tiles'] = {}       # 碰的牌 {sid: [tiles]}
    room['gang_tiles'] = {}       # 杠的牌
    room['last_action'] = None    # 上一次动作

    # 每人发13张牌，留最后一张给庄家
    for i, player in enumerate(room['players']):
        hand = tiles[i*13:(i+1)*13]
        hand.sort()
        room['player_hands'][player['sid']] = hand

    # 庄家多摸一张
    room['current_player'] = 0
    room['zhuangjia'] = 0  # 庄家索引

    # 庄家摸第一张牌
    zhuang_sid = room['players'][0]['sid']
    zhuang_hand = room['player_hands'][zhuang_sid]
    zhuang_hand.append(tiles[52])
    zhuang_hand.sort()
    room['player_hands'][zhuang_sid] = zhuang_hand

    room['draw_index'] = 53  # 下一张摸牌位置
    room['game_status'] = 'playing'
    room['action_queue'] = []  # 可以做的动作


def check_hu(hand):
    """检查是否胡牌（简化版）"""
    if len(hand) != 14:
        return False

    # 简单检查：是否有对子
    counts = {}
    for tile in hand:
        counts[tile] = counts.get(tile, 0) + 1

    # 至少有2个相同的牌做对子
    return any(c >= 2 for c in counts.values())


def create_room(room_id, max_players=4):
    """创建房间"""
    rooms[room_id] = {
        'players': [],
        'max_players': max_players,
        'player_hands': {},
        'game_status': 'waiting',
        'ai_players': []
    }
    return rooms[room_id]


def get_room(room_id):
    """获取房间"""
    return rooms.get(room_id)


def add_player_to_room(room, player):
    """添加玩家到房间"""
    room['players'].append(player)


def remove_player_from_room(room, sid):
    """从房间移除玩家"""
    room['players'] = [p for p in room['players'] if p['sid'] != sid]


def is_room_full(room):
    """检查房间是否已满"""
    return len(room['players']) >= room['max_players']


def is_player_in_room(room, sid):
    """检查玩家是否已在房间中"""
    return any(p['sid'] == sid for p in room['players'])

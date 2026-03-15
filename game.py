"""
游戏逻辑模块
"""
import random
from typing import TypedDict

from config import TILES
from algorithm.mahjong import check_hu, check_peng, check_gang, get_hu_type, check_ting


class Player(TypedDict):
    sid: str
    name: str
    ready: bool


class Room:
    """房间类"""
    players: list[Player]
    max_players: int
    player_hands: dict[str, list[str]]
    game_status: str
    ai_players: list[str]
    all_tiles: list[str]
    deposited_tiles: list[str]
    peng_tiles: dict[str, list[str]]
    gang_tiles: dict[str, list[str]]
    last_action: str | None
    current_player: int
    zhuangjia: int
    draw_index: int
    action_queue: list[str]


# 房间存储
rooms: dict[str, Room] = {}


def shuffle_tiles() -> list[str]:
    """洗牌"""
    tiles = TILES.copy()
    random.shuffle(tiles)
    return tiles


def init_game(room: Room) -> None:
    """初始化游戏"""
    tiles = shuffle_tiles()
    room['all_tiles'] = tiles
    room['deposited_tiles'] = []
    room['peng_tiles'] = {}
    room['gang_tiles'] = {}
    room['last_action'] = None

    # 每人发13张牌
    for i, player in enumerate(room['players']):
        hand = tiles[i*13:(i+1)*13]
        hand.sort()
        room['player_hands'][player['sid']] = hand

    # 庄家多摸一张
    room['current_player'] = 0
    room['zhuangjia'] = 0

    zhuang_sid = room['players'][0]['sid']
    zhuang_hand = room['player_hands'][zhuang_sid]
    zhuang_hand.append(tiles[52])
    zhuang_hand.sort()
    room['player_hands'][zhuang_sid] = zhuang_hand

    room['draw_index'] = 53
    room['game_status'] = 'playing'
    room['action_queue'] = []


def check_hu(hand: list[str]) -> bool:
    """检查是否胡牌（简化版）"""
    if len(hand) != 14:
        return False

    counts: dict[str, int] = {}
    for tile in hand:
        counts[tile] = counts.get(tile, 0) + 1

    return any(c >= 2 for c in counts.values())


def create_room(room_id: str, max_players: int = 4) -> Room:
    """创建房间"""
    room: Room = {
        'players': [],
        'max_players': max_players,
        'player_hands': {},
        'game_status': 'waiting',
        'ai_players': [],
        'all_tiles': [],
        'deposited_tiles': [],
        'peng_tiles': {},
        'gang_tiles': {},
        'last_action': None,
        'current_player': 0,
        'zhuangjia': 0,
        'draw_index': 0,
        'action_queue': []
    }
    rooms[room_id] = room
    return room


def get_room(room_id: str) -> Room | None:
    """获取房间"""
    return rooms.get(room_id)


def add_player_to_room(room: Room, player: Player) -> None:
    """添加玩家到房间"""
    room['players'].append(player)


def remove_player_from_room(room: Room, sid: str) -> None:
    """从房间移除玩家"""
    room['players'] = [p for p in room['players'] if p['sid'] != sid]


def is_room_full(room: Room) -> bool:
    """检查房间是否已满"""
    return len(room['players']) >= room['max_players']


def is_player_in_room(room: Room, sid: str) -> bool:
    """检查玩家是否已在房间中"""
    return any(p['sid'] == sid for p in room['players'])

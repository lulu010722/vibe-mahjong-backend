"""
Socket 事件处理模块
"""
from flask import Request, request
from flask_socketio import SocketIO, emit, join_room

from game import (
    Room,
    rooms,
    create_room,
    get_room,
    add_player_to_room,
    remove_player_from_room,
    is_room_full,
    is_player_in_room,
    init_game,
)
from algorithm.mahjong import check_hu, check_peng, check_gang, get_hu_type
import logging

logger = logging.getLogger(__name__)


def register_handlers(socketio: SocketIO) -> None:
    """注册所有Socket事件处理器"""

    @socketio.on('connect')
    def handle_connect() -> None:
        logger.info(f"客户端连接: {request.sid}")
        emit('connected', {'status': 'ok'})

    @socketio.on('disconnect')
    def handle_disconnect() -> None:
        logger.info(f"客户端断开: {request.sid}")
        disconnected_room_id = None
        
        for room_id, room in rooms.items():
            # 检查该玩家是否在这个房间
            player_in_room = any(p['sid'] == request.sid for p in room['players'])
            if not player_in_room:
                continue
                
            disconnected_player_name = None
            for p in room['players']:
                if p['sid'] == request.sid:
                    disconnected_player_name = p['name']
                    break
            
            # 从房间移除玩家
            remove_player_from_room(room, request.sid)
            disconnected_room_id = room_id
            
            if room['players']:
                emit('player_left', {
                    'players': [p['name'] for p in room['players']],
                    'disconnected': disconnected_player_name
                }, room=room_id)
                
                # 如果游戏正在进行中
                if room.get('game_status') == 'playing':
                    # 检查剩余玩家数量
                    remaining_players = len(room['players'])
                    
                    if remaining_players < 2:
                        # 玩家不足，游戏结束
                        room['game_status'] = 'ended'
                        emit('game_over', {
                            'message': f'玩家 {disconnected_player_name} 断开，游戏结束！'
                        }, room=room_id)
                    else:
                        # 通知其他玩家有人断开了
                        emit('player_disconnected', {
                            'player': disconnected_player_name,
                            'remaining': remaining_players,
                            'message': f'玩家 {disconnected_player_name} 已断开连接'
                        }, room=room_id)
                        
                        # 如果断开的玩家是当前出牌者，切换到下一个玩家
                        if 'current_player' in room:
                            old_idx = room.get('current_player', 0)
                            if old_idx >= len(room['players']):
                                room['current_player'] = 0
                            
                            # 通知下一个玩家
                            next_player = room['players'][room['current_player']]
                            emit('your_turn', {
                                'action': 'mo',
                                'message': '上家已断开，请摸牌继续'
                            }, room=next_player['sid'])
        
        if disconnected_room_id:
            logger.info(f"玩家断开房间 {disconnected_room_id}")

    @socketio.on('join_room')
    def handle_join_room(data: dict) -> None:
        room_id: str = data.get('room_id', '')
        player_name: str = data.get('player_name', f'玩家{request.sid[:4]}')
        
        logger.info(f"收到加入房间请求: room_id={room_id}, player_name={player_name}, sid={request.sid}")

        room = get_room(room_id)

        if room and is_player_in_room(room, request.sid):
            emit('already_in_room', {'message': '你已经在房间里了'})
            return

        join_room(room_id)

        if not room:
            room = create_room(room_id)

        if is_room_full(room):
            emit('room_full', {'message': '房间已满'})
            return

        player: dict = {'sid': request.sid, 'name': player_name, 'ready': False}
        add_player_to_room(room, player)

        # 广播给房间所有人，包括自己
        emit('player_joined', {
            'player': player_name,
            'players': [p['name'] for p in room['players']],
            'player_count': len(room['players'])
        }, room=room_id)

        logger.info(f"玩家 {player_name} 加入房间 {room_id}")

    @socketio.on('player_ready')
    def handle_player_ready(data: dict) -> None:
        room_id: str = data.get('room_id', '')
        room = get_room(room_id)
        if not room:
            return

        for p in room['players']:
            if p['sid'] == request.sid:
                p['ready'] = True
                break

        all_ready = all(p['ready'] for p in room['players'])
        players_count = len(room['players'])

        emit('player_ready_status', {
            'players': [p['name'] for p in room['players']],
            'ready': [p['ready'] for p in room['players']],
            'can_start': all_ready and players_count >= 2
        }, room=room_id)

        if all_ready and players_count >= 2:
            _start_game(socketio, room_id)

    def _start_game(socketio: SocketIO, room_id: str) -> None:
        """开始游戏"""
        room = get_room(room_id)
        if not room:
            return

        num_players = len(room['players'])
        init_game(room)

        for i, player in enumerate(room['players']):
            hand = room['player_hands'][player['sid']]
            emit('game_start', {
                'tiles': hand,
                'player_index': i,
                'total_players': num_players,
                'zhuangjia': room['zhuangjia'],
                'message': f"游戏开始！你是{'庄家' if i == room['zhuangjia'] else '闲家'}"
            }, room=player['sid'])

        current_player = room['players'][room['current_player']]
        emit('your_turn', {
            'action': 'mo',
            'message': '请摸牌'
        }, room=current_player['sid'])

        logger.info(f"房间 {room_id} 游戏开始")

    @socketio.on('player_action')
    def handle_player_action(data: dict) -> None:
        room_id: str = data.get('room_id', '')
        action: str = data.get('action', '')
        tile: str | None = data.get('tile')

        room = get_room(room_id)
        if not room:
            return

        player_sid = request.sid
        player_idx = next(
            (i for i, p in enumerate(room['players']) if p['sid'] == player_sid),
            -1
        )

        if player_idx != room['current_player']:
            emit('error', {'message': '还没轮到你'})
            return

        player_name = room['players'][player_idx]['name']
        hand = room['player_hands'][player_sid]

        if action == 'mo':
            _handle_mo(socketio, room, player_sid, hand)
        elif action == 'chu':
            _handle_chu(socketio, room, player_idx, player_name, player_sid, hand, tile, room_id)
        elif action == 'peng':
            _handle_peng(socketio, room, player_name, player_sid, hand, room_id)
        elif action == 'gang':
            _handle_gang(socketio, room, player_name, player_sid, hand, room_id)
        elif action == 'hu':
            _handle_hu(socketio, room, player_name, tile, room_id)

    def _handle_mo(socketio: SocketIO, room: Room, player_sid: str, hand: list[str]) -> None:
        """处理摸牌"""
        if room['draw_index'] >= len(room['all_tiles']):
            emit('game_over', {'message': '流局，牌摸完了'})
            room['game_status'] = 'ended'
            return

        new_tile = room['all_tiles'][room['draw_index']]
        room['draw_index'] += 1
        hand.append(new_tile)
        hand.sort()
        room['player_hands'][player_sid] = hand

        emit('mo_tile', {
            'tile': new_tile,
            'remaining': len(room['all_tiles']) - room['draw_index']
        }, room=player_sid)

        if check_hu(hand):
            emit('can_action', {
                'actions': ['hu', 'chu'],
                'message': '你可以胡牌或出牌'
            }, room=player_sid)
        else:
            emit('can_action', {
                'actions': ['chu'],
                'message': '请出牌'
            }, room=player_sid)

    def _handle_chu(
        socketio: SocketIO,
        room: Room,
        player_idx: int,
        player_name: str,
        player_sid: str,
        hand: list[str],
        tile: str | None,
        room_id: str
    ) -> None:
        """处理出牌"""
        if tile and tile in hand:
            hand.remove(tile)
            room['deposited_tiles'].append(tile)
            room['player_hands'][player_sid] = hand

            emit('chu_tile', {
                'player': player_name,
                'tile': tile
            }, room=room_id)

            next_player_idx = (player_idx + 1) % len(room['players'])
            room['current_player'] = next_player_idx

            next_player = room['players'][next_player_idx]
            emit('your_turn', {
                'action': 'mo',
                'message': '请摸牌'
            }, room=next_player['sid'])

    def _handle_peng(
        socketio: SocketIO,
        room: Room,
        player_name: str,
        player_sid: str,
        hand: list[str],
        room_id: str
    ) -> None:
        """处理碰牌"""
        last_tile = room['deposited_tiles'][-1] if room['deposited_tiles'] else None
        if last_tile and hand.count(last_tile) >= 2:
            hand.remove(last_tile)
            hand.remove(last_tile)

            if player_sid not in room['peng_tiles']:
                room['peng_tiles'][player_sid] = []
            room['peng_tiles'][player_sid].append(last_tile)

            emit('peng_tile', {
                'player': player_name,
                'tile': last_tile
            }, room=room_id)

            emit('can_action', {
                'actions': ['chu'],
                'message': '请出牌'
            }, room=player_sid)

    def _handle_gang(
        socketio: SocketIO,
        room: Room,
        player_name: str,
        player_sid: str,
        hand: list[str],
        room_id: str
    ) -> None:
        """处理杠牌"""
        last_tile = room['deposited_tiles'][-1] if room['deposited_tiles'] else None
        if last_tile and hand.count(last_tile) >= 3:
            for _ in range(3):
                hand.remove(last_tile)

            if player_sid not in room['gang_tiles']:
                room['gang_tiles'][player_sid] = []
            room['gang_tiles'][player_sid].append(last_tile)

            emit('gang_tile', {
                'player': player_name,
                'tile': last_tile
            }, room=room_id)

            new_tile = room['all_tiles'][room['draw_index']]
            room['draw_index'] += 1
            hand.append(new_tile)
            hand.sort()

            emit('gang_mo', {'tile': new_tile}, room=player_sid)

    def _handle_hu(
        socketio: SocketIO,
        room: Room,
        player_name: str,
        tile: str | None,
        room_id: str
    ) -> None:
        """处理胡牌"""
        emit('hu_tile', {
            'player': player_name,
            'tile': tile
        }, room=room_id)

        emit('game_over', {
            'winner': player_name,
            'message': f'{player_name} 胡了！'
        }, room=room_id)

        room['game_status'] = 'ended'

    @socketio.on('leave_room')
    def handle_leave_room(data: dict) -> None:
        room_id: str = data.get('room_id', '')
        room = get_room(room_id)
        if room:
            remove_player_from_room(room, request.sid)
            emit('player_left', {
                'players': [p['name'] for p in room['players']]
            }, room=room_id)

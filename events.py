"""
Socket 事件处理模块
"""
from flask import request
from flask_socketio import emit, join_room
from game import (
    rooms, create_room, get_room, add_player_to_room,
    remove_player_from_room, is_room_full, is_player_in_room,
    init_game, check_hu
)
import logging

logger = logging.getLogger(__name__)


def register_handlers(socketio):
    """注册所有Socket事件处理器"""

    @socketio.on('connect')
    def handle_connect():
        logger.info(f"客户端连接: {request.sid}")
        emit('connected', {'status': 'ok'})

    @socketio.on('disconnect')
    def handle_disconnect():
        logger.info(f"客户端断开: {request.sid}")
        for room_id, room in rooms.items():
            remove_player_from_room(room, request.sid)
            if room['players']:
                emit('player_left', {
                    'players': [p['name'] for p in room['players']]
                }, room=room_id)

    @socketio.on('join_room')
    def handle_join_room(data):
        room_id = data.get('room_id')
        player_name = data.get('player_name', f'玩家{request.sid[:4]}')

        room = get_room(room_id)

        # 检查是否已在房间中
        if room and is_player_in_room(room, request.sid):
            emit('already_in_room', {'message': '你已经在房间里了'})
            return

        join_room(room_id)

        # 创建新房间（如果不存在）
        if not room:
            room = create_room(room_id)

        # 检查房间是否已满
        if is_room_full(room):
            emit('room_full', {'message': '房间已满'})
            return

        # 添加玩家
        player = {'sid': request.sid, 'name': player_name, 'ready': False}
        add_player_to_room(room, player)

        emit('player_joined', {
            'player': player_name,
            'players': [p['name'] for p in room['players']],
            'player_count': len(room['players'])
        }, room=room_id)

        logger.info(f"玩家 {player_name} 加入房间 {room_id}")

    @socketio.on('player_ready')
    def handle_player_ready(data):
        room_id = data.get('room_id')
        room = get_room(room_id)
        if not room:
            return

        # 标记玩家准备好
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

        # 满足条件则开始游戏
        if all_ready and players_count >= 2:
            _start_game(socketio, room_id)

    def _start_game(socketio, room_id):
        """开始游戏"""
        room = get_room(room_id)
        if not room:
            return

        num_players = len(room['players'])
        init_game(room)

        # 通知所有玩家游戏开始
        for i, player in enumerate(room['players']):
            hand = room['player_hands'][player['sid']]
            emit('game_start', {
                'tiles': hand,
                'player_index': i,
                'total_players': num_players,
                'zhuangjia': room['zhuangjia'],
                'message': f"游戏开始！你是{'庄家' if i == room['zhuangjia'] else '闲家'}"
            }, room=player['sid'])

        # 通知当前玩家摸牌
        current_player = room['players'][room['current_player']]
        emit('your_turn', {
            'action': 'mo',
            'message': '请摸牌'
        }, room=current_player['sid'])

        logger.info(f"房间 {room_id} 游戏开始")

    @socketio.on('player_action')
    def handle_player_action(data):
        room_id = data.get('room_id')
        action = data.get('action')
        tile = data.get('tile')

        room = get_room(room_id)
        if not room:
            return

        player_sid = request.sid
        player_idx = next((i for i, p in enumerate(room['players']) if p['sid'] == player_sid), -1)

        # 检查是否轮到该玩家
        if player_idx != room['current_player']:
            emit('error', {'message': '还没轮到你'})
            return

        player_name = room['players'][player_idx]['name']
        hand = room['player_hands'][player_sid]

        if action == 'mo':
            _handle_mo(socketio, room, player_sid, hand)

        elif action == 'chu':
            _handle_chu(socketio, room, player_idx, player_name, player_sid, hand, tile, data)

        elif action == 'peng':
            _handle_peng(socketio, room, player_name, player_sid, hand, data)

        elif action == 'gang':
            _handle_gang(socketio, room, player_name, player_sid, hand, data)

        elif action == 'hu':
            _handle_hu(socketio, room, player_name, tile, data)

    def _handle_mo(socketio, room, player_sid, hand):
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

        # 检查是否可以胡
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

    def _handle_chu(socketio, room, player_idx, player_name, player_sid, hand, tile, data):
        """处理出牌"""
        if tile and tile in hand:
            hand.remove(tile)
            room['deposited_tiles'].append(tile)
            room['player_hands'][player_sid] = hand

            room_id = data.get('room_id')
            emit('chu_tile', {
                'player': player_name,
                'tile': tile
            }, room=room_id)

            # 下一个玩家
            next_player_idx = (player_idx + 1) % len(room['players'])
            room['current_player'] = next_player_idx

            next_player = room['players'][next_player_idx]
            emit('your_turn', {
                'action': 'mo',
                'message': '请摸牌'
            }, room=next_player['sid'])

    def _handle_peng(socketio, room, player_name, player_sid, hand, data):
        """处理碰牌"""
        last_tile = room['deposited_tiles'][-1] if room['deposited_tiles'] else None
        if last_tile and hand.count(last_tile) >= 2:
            hand.remove(last_tile)
            hand.remove(last_tile)

            if player_sid not in room['peng_tiles']:
                room['peng_tiles'][player_sid] = []
            room['peng_tiles'][player_sid].append(last_tile)

            room_id = data.get('room_id')
            emit('peng_tile', {
                'player': player_name,
                'tile': last_tile
            }, room=room_id)

            emit('can_action', {
                'actions': ['chu'],
                'message': '请出牌'
            }, room=player_sid)

    def _handle_gang(socketio, room, player_name, player_sid, hand, data):
        """处理杠牌"""
        last_tile = room['deposited_tiles'][-1] if room['deposited_tiles'] else None
        if last_tile and hand.count(last_tile) >= 3:
            for _ in range(3):
                hand.remove(last_tile)

            if player_sid not in room['gang_tiles']:
                room['gang_tiles'][player_sid] = []
            room['gang_tiles'][player_sid].append(last_tile)

            room_id = data.get('room_id')
            emit('gang_tile', {
                'player': player_name,
                'tile': last_tile
            }, room=room_id)

            # 杠完摸一张
            new_tile = room['all_tiles'][room['draw_index']]
            room['draw_index'] += 1
            hand.append(new_tile)
            hand.sort()

            emit('gang_mo', {'tile': new_tile}, room=player_sid)

    def _handle_hu(socketio, room, player_name, tile, data):
        """处理胡牌"""
        room_id = data.get('room_id')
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
    def handle_leave_room(data):
        room_id = data.get('room_id')
        room = get_room(room_id)
        if room:
            remove_player_from_room(room, request.sid)
            emit('player_left', {
                'players': [p['name'] for p in room['players']]
            }, room=room_id)

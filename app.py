"""
沧县麻将 - 后端 Flask + WebSocket 服务器
完整游戏逻辑
"""
from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room
import socket
import random
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'cangxian-mahjong-secret-key-2024'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

rooms = {}

# 沧县麻将牌 - 136张
TILES = []
TILES.extend([f'w{i}' for i in range(1, 10)] * 4)  # 万
TILES.extend([f'b{i}' for i in range(1, 10)] * 4)  # 筒
TILES.extend([f's{i}' for i in range(1, 10)] * 4)  # 条
TILES.extend(['dong', 'nan', 'xi', 'bei'] * 4)    # 东南西北
TILES.extend(['zhong', 'fa', 'bai'] * 4)          # 中发白

TILE_NAMES = {
    'w1': '一万', 'w2': '二万', 'w3': '三万', 'w4': '四万', 'w5': '五万',
    'w6': '六万', 'w7': '七万', 'w8': '八万', 'w9': '九万',
    'b1': '一筒', 'b2': '二筒', 'b3': '三筒', 'b4': '四筒', 'b5': '五筒',
    'b6': '六筒', 'b7': '七筒', 'b8': '八筒', 'b9': '九筒',
    's1': '一条', 's2': '二条', 's3': '三条', 's4': '四条', 's5': '五条',
    's6': '六条', 's7': '七条', 's8': '八条', 's9': '九条',
    'dong': '东', 'nan': '南', 'xi': '西', 'bei': '北',
    'zhong': '中', 'fa': '发', 'bai': '白'
}

def get_local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def shuffle_tiles():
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

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get-ip')
def get_ip():
    return {'ip': f'{get_local_ip()}:5000'}

@socketio.on('connect')
def handle_connect():
    logger.info(f"客户端连接: {request.sid}")
    emit('connected', {'status': 'ok'})

@socketio.on('disconnect')
def handle_disconnect():
    logger.info(f"客户端断开: {request.sid}")
    for room_id, room in rooms.items():
        rooms[room_id]['players'] = [p for p in room['players'] if p['sid'] != request.sid]
        if rooms[room_id]['players']:
            emit('player_left', {'players': [p['name'] for p in rooms[room_id]['players']]}, room=room_id)

@socketio.on('join_room')
def handle_join_room(data):
    room_id = data.get('room_id')
    player_name = data.get('player_name', f'玩家{request.sid[:4]}')
    
    if room_id in rooms:
        for p in rooms[room_id]['players']:
            if p['sid'] == request.sid:
                emit('already_in_room', {'message': '你已经在房间里了'})
                return
    
    join_room(room_id)
    
    if room_id not in rooms:
        rooms[room_id] = {
            'players': [],
            'max_players': 4,
            'player_hands': {},
            'game_status': 'waiting',
            'ai_players': []
        }
    
    if len(rooms[room_id]['players']) >= 4:
        emit('room_full', {'message': '房间已满'})
        return
    
    player = {'sid': request.sid, 'name': player_name, 'ready': False}
    rooms[room_id]['players'].append(player)
    
    emit('player_joined', {
        'player': player_name,
        'players': [p['name'] for p in rooms[room_id]['players']],
        'player_count': len(rooms[room_id]['players'])
    }, room=room_id)
    
    logger.info(f"玩家 {player_name} 加入房间 {room_id}")

@socketio.on('player_ready')
def handle_player_ready(data):
    room_id = data.get('room_id')
    if room_id not in rooms:
        return
    
    for p in rooms[room_id]['players']:
        if p['sid'] == request.sid:
            p['ready'] = True
            break
    
    all_ready = all(p['ready'] for p in rooms[room_id]['players'])
    players_count = len(rooms[room_id]['players'])
    
    emit('player_ready_status', {
        'players': [p['name'] for p in rooms[room_id]['players']],
        'ready': [p['ready'] for p in rooms[room_id]['players']],
        'can_start': all_ready and players_count >= 2
    }, room=room_id)
    
    if all_ready and players_count >= 2:
        start_game(room_id)

def start_game(room_id):
    """开始游戏"""
    room = rooms[room_id]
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
    
    if room_id not in rooms:
        return
    
    room = rooms[room_id]
    player_sid = request.sid
    player_idx = next((i for i, p in enumerate(room['players']) if p['sid'] == player_sid), -1)
    
    if player_idx != room['current_player']:
        emit('error', {'message': '还没轮到你'})
        return
    
    player_name = room['players'][player_idx]['name']
    hand = room['player_hands'][player_sid]
    
    if action == 'mo':
        # 摸牌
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
    
    elif action == 'chu':
        if tile and tile in hand:
            hand.remove(tile)
            room['deposited_tiles'].append(tile)
            room['player_hands'][player_sid] = hand
            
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
    
    elif action == 'peng':
        # 碰
        last_tile = room['deposited_tiles'][-1] if room['deposited_tiles'] else None
        if last_tile and hand.count(last_tile) >= 2:
            # 移除两张相同的牌
            hand.remove(last_tile)
            hand.remove(last_tile)
            
            if player_sid not in room['peng_tiles']:
                room['peng_tiles'][player_sid] = []
            room['peng_tiles'][player_sid].append(last_tile)
            
            emit('peng_tile', {
                'player': player_name,
                'tile': last_tile
            }, room=room_id)
            
            # 碰完后可以出牌
            emit('can_action', {
                'actions': ['chu'],
                'message': '请出牌'
            }, room=player_sid)
    
    elif action == 'gang':
        # 杠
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
            
            # 杠完摸一张
            new_tile = room['all_tiles'][room['draw_index']]
            room['draw_index'] += 1
            hand.append(new_tile)
            hand.sort()
            
            emit('gang_mo', {'tile': new_tile}, room=player_sid)
    
    elif action == 'hu':
        # 胡
        emit('hu_tile', {
            'player': player_name,
            'tile': tile
        }, room=room_id)
        
        emit('game_over', {
            'winner': player_name,
            'message': f'{player_name} 胡了！'
        }, room=room_id)
        
        room['game_status'] = 'ended'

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

@socketio.on('leave_room')
def handle_leave_room(data):
    room_id = data.get('room_id')
    if room_id in rooms:
        rooms[room_id]['players'] = [p for p in rooms[room_id]['players'] if p['sid'] != request.sid]
        emit('player_left', {'players': [p['name'] for p in rooms[room_id]['players']]}, room=room_id)

if __name__ == '__main__':
    local_ip = get_local_ip()
    print(f"\n🎱 沧县麻将服务器启动!")
    print(f"   本地访问: http://localhost:5000")
    print(f"   局域网访问: http://{local_ip}:5000")
    print(f"\n🀄 4个玩家准备后自动开始游戏\n")
    
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)

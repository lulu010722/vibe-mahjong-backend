"""
沧县麻将 - 后端入口
"""
import socket
from flask import Flask
from flask_socketio import SocketIO
from events import register_handlers
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Flask 应用
app = Flask(__name__)
app.config['SECRET_KEY'] = 'cangxian-mahjong-secret-key-2024'

# SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# 注册事件处理器
register_handlers(socketio)


def get_local_ip() -> str:
    """获取本机局域网IP"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except Exception:
        ip = '127.0.0.1'
    finally:
        s.close()
    return ip


if __name__ == '__main__':
    local_ip = get_local_ip()
    print(f"\n🎱 沧县麻将服务器启动!")
    print(f"   WebSocket: ws://localhost:5000")
    print(f"   局域网: ws://{local_ip}:5000")
    print(f"\n🀄 4个玩家准备后自动开始游戏\n")

    socketio.run(app, host='0.0.0.0', port=5000, debug=True)

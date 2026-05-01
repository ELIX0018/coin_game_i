from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
import random
import time
import threading
import uuid
import eventlet

eventlet.monkey_patch()

app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = 'coin_game_secret_key'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

ROOMS = {}
ACTIVE_SIDS = {}

PLAYER_COLORS = [
    '#FF6B6B',
    '#4ECDC4',
    '#45B7D1',
    '#96CEB4',
    '#FFEAA7',
    '#DDA0DD',
    '#98D8C8',
    '#F7DC6F'
]

class Game:
    def __init__(self, room_id):
        self.room_id = room_id
        self.players = {}
        self.walls = set()
        self.coins = set()
        self.game_started = False
        self.game_ended = False
        self.game_duration = 60
        self.start_time = None
        self.grid_size = 20
        self.color_index = 0
        self.initialize_walls()

    def initialize_walls(self):
        total_blocks = self.grid_size * self.grid_size
        wall_count = int(total_blocks * 0.2)
        
        while len(self.walls) < wall_count:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            if (x, y) != (0, 0) and (x, y) != (self.grid_size - 1, self.grid_size - 1):
                self.walls.add((x, y))

    def spawn_coin(self):
        if len(self.coins) >= 5:
            return
        
        attempts = 0
        while attempts < 100:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            pos = (x, y)
            if pos not in self.walls and pos not in self.coins:
                player_positions = [(p['x'], p['y']) for p in self.players.values()]
                if pos not in player_positions:
                    self.coins.add(pos)
                    return
            attempts += 1

    def add_player(self, sid, name):
        if self.game_started:
            return None
        
        if len(self.players) >= 8:
            return None
        
        color = PLAYER_COLORS[self.color_index % len(PLAYER_COLORS)]
        self.color_index += 1
        
        start_positions = [
            (1, 1),
            (self.grid_size - 2, 1),
            (1, self.grid_size - 2),
            (self.grid_size - 2, self.grid_size - 2),
            (0, self.grid_size - 1),
            (self.grid_size - 1, 0),
            (self.grid_size - 1, self.grid_size - 1),
            (0, 0)
        ]
        
        player_x, player_y = 0, 0
        for pos in start_positions:
            if pos not in self.walls:
                player_x, player_y = pos
                break
        
        self.players[sid] = {
            'name': name,
            'color': color,
            'x': player_x,
            'y': player_y,
            'score': 0
        }
        
        return self.players[sid]

    def remove_player(self, sid):
        if sid in self.players:
            del self.players[sid]

    def move_player(self, sid, direction):
        if not self.game_started or self.game_ended:
            return False
        
        if sid not in self.players:
            return False
        
        player = self.players[sid]
        new_x, new_y = player['x'], player['y']
        
        if direction == 'up':
            new_y -= 1
        elif direction == 'down':
            new_y += 1
        elif direction == 'left':
            new_x -= 1
        elif direction == 'right':
            new_x += 1
        
        if 0 <= new_x < self.grid_size and 0 <= new_y < self.grid_size:
            if (new_x, new_y) not in self.walls:
                player['x'] = new_x
                player['y'] = new_y
                
                coin_pos = (new_x, new_y)
                if coin_pos in self.coins:
                    self.coins.remove(coin_pos)
                    player['score'] += 1
                
                return True
        return False

    def get_game_state(self):
        return {
            'players': self.players,
            'walls': list(self.walls),
            'coins': list(self.coins),
            'game_started': self.game_started,
            'game_ended': self.game_ended,
            'grid_size': self.grid_size,
            'start_time': self.start_time,
            'game_duration': self.game_duration
        }

@socketio.on('create_room')
def handle_create_room(data):
    room_id = str(uuid.uuid4())[:6]
    while room_id in ROOMS:
        room_id = str(uuid.uuid4())[:6]
    
    ROOMS[room_id] = Game(room_id)
    emit('room_created', {'room_id': room_id})

@socketio.on('join_room')
def handle_join_room(data):
    room_id = data.get('room_id')
    player_name = data.get('name', 'Player')
    
    if room_id not in ROOMS:
        emit('error', {'message': 'Room not found'})
        return
    
    game = ROOMS[room_id]
    
    if game.game_started:
        emit('error', {'message': 'Game already started'})
        return
    
    if len(game.players) >= 8:
        emit('error', {'message': 'Room is full'})
        return
    
    player = game.add_player(request.sid, player_name)
    if player is None:
        emit('error', {'message': 'Failed to join room'})
        return
    
    ACTIVE_SIDS[request.sid] = room_id
    join_room(room_id)
    
    emit('joined_room', {
        'room_id': room_id,
        'player': player,
        'game_state': game.get_game_state()
    })
    
    emit('player_joined', {
        'player': player,
        'player_sid': request.sid
    }, room=room_id)

@socketio.on('start_game')
def handle_start_game(data):
    room_id = data.get('room_id')
    
    if room_id not in ROOMS:
        emit('error', {'message': 'Room not found'})
        return
    
    game = ROOMS[room_id]
    
    if game.game_started:
        emit('error', {'message': 'Game already started'})
        return
    
    if len(game.players) < 1:
        emit('error', {'message': 'Need at least 1 player'})
        return
    
    game.game_started = True
    game.start_time = time.time()
    
    for _ in range(3):
        game.spawn_coin()
    
    emit('game_started', game.get_game_state(), room=room_id)
    
    socketio.start_background_task(target=game_timer, room_id=room_id)
    socketio.start_background_task(target=coin_spawner, room_id=room_id)

def game_timer(room_id):
    if room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    elapsed = 0
    
    while elapsed < game.game_duration and room_id in ROOMS:
        time.sleep(1)
        elapsed = int(time.time() - game.start_time)
        
        if elapsed >= game.game_duration:
            break
    
    if room_id in ROOMS:
        game.game_ended = True
        socketio.emit('game_ended', game.get_game_state(), room=room_id)

def coin_spawner(room_id):
    if room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    
    while game.game_started and not game.game_ended and room_id in ROOMS:
        time.sleep(3)
        if room_id in ROOMS and game.game_started and not game.game_ended:
            game.spawn_coin()
            socketio.emit('game_state_update', game.get_game_state(), room=room_id)

@socketio.on('move')
def handle_move(data):
    direction = data.get('direction')
    room_id = ACTIVE_SIDS.get(request.sid)
    
    if not room_id or room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    
    if game.move_player(request.sid, direction):
        emit('game_state_update', game.get_game_state(), room=room_id)

@socketio.on('get_game_state')
def handle_get_game_state():
    room_id = ACTIVE_SIDS.get(request.sid)
    
    if not room_id or room_id not in ROOMS:
        emit('error', {'message': 'Not in a room'})
        return
    
    game = ROOMS[room_id]
    emit('game_state_update', game.get_game_state())

@socketio.on('disconnect')
def handle_disconnect():
    room_id = ACTIVE_SIDS.get(request.sid)
    
    if room_id and room_id in ROOMS:
        game = ROOMS[room_id]
        leaving_player = game.players.get(request.sid)
        game.remove_player(request.sid)
        del ACTIVE_SIDS[request.sid]
        leave_room(room_id)
        
        if leaving_player:
            emit('player_left', {
                'player_sid': request.sid,
                'player': leaving_player
            }, room=room_id)
        
        if len(game.players) == 0:
            del ROOMS[room_id]

@socketio.on('leave_room')
def handle_leave_room():
    room_id = ACTIVE_SIDS.get(request.sid)
    
    if room_id and room_id in ROOMS:
        game = ROOMS[room_id]
        leaving_player = game.players.get(request.sid)
        game.remove_player(request.sid)
        del ACTIVE_SIDS[request.sid]
        leave_room(room_id)
        
        if leaving_player:
            emit('player_left', {
                'player_sid': request.sid,
                'player': leaving_player
            }, room=room_id)
        
        emit('left_room')
        
        if len(game.players) == 0:
            del ROOMS[room_id]

@app.route('/')
def index():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    print('Starting Coin Game Server on http://localhost:5000')
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)

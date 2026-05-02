from flask import Flask, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
import random
import time
import threading
import uuid
import qrcode
import io
import base64
import json
import os

MAPS_DIR = os.path.join(os.path.dirname(__file__), 'maps')
os.makedirs(MAPS_DIR, exist_ok=True)

app = Flask(__name__)
CORS(app)
app.config['SECRET_KEY'] = 'coin_game_secret_key'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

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
    def __init__(self, room_id, config=None):
        self.room_id = room_id
        self.config = config or {}
        self.players = {}
        self.walls = set()
        self.traps = set()
        self.coins = set()
        self.magnet_item = None
        self.magnet_spawn_count = 0
        self.game_started = False
        self.game_ended = False
        self.game_duration = self.config.get('game_duration', 60)
        self.start_time = None
        self.grid_size = self.config.get('grid_size', 20)
        self.wall_ratio = self.config.get('wall_ratio', 0.2)
        self.trap_ratio = self.config.get('trap_ratio', 0.05)
        self.custom_map_data = self.config.get('custom_map', None)
        self.color_index = 0
        
        if self.custom_map_data:
            self.initialize_from_custom_map()
        else:
            self.initialize_walls()
            self.initialize_traps()
    
    def initialize_from_custom_map(self):
        map_data = self.custom_map_data
        self.grid_size = map_data.get('grid_size', 20)
        self.walls = set()
        self.traps = set()
        
        walls_list = map_data.get('walls', [])
        for wall in walls_list:
            self.walls.add((wall[0], wall[1]))
        
        traps_list = map_data.get('traps', [])
        for trap in traps_list:
            self.traps.add((trap[0], trap[1]))

    def get_player_start_positions(self):
        return [
            (1, 1),
            (self.grid_size - 2, 1),
            (1, self.grid_size - 2),
            (self.grid_size - 2, self.grid_size - 2),
            (0, self.grid_size - 1),
            (self.grid_size - 1, 0),
            (self.grid_size - 1, self.grid_size - 1),
            (0, 0)
        ]
    
    def get_custom_start_positions(self):
        if self.custom_map_data:
            spawns = self.custom_map_data.get('spawns', [])
            if spawns and len(spawns) > 0:
                return [(s[0], s[1]) for s in spawns]
        return self.get_player_start_positions()

    def initialize_walls(self):
        total_blocks = self.grid_size * self.grid_size
        wall_count = int(total_blocks * self.wall_ratio)
        
        while len(self.walls) < wall_count:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            if (x, y) != (0, 0) and (x, y) != (self.grid_size - 1, self.grid_size - 1):
                self.walls.add((x, y))

    def initialize_traps(self):
        total_blocks = self.grid_size * self.grid_size
        trap_count = int(total_blocks * self.trap_ratio)
        
        while len(self.traps) < trap_count:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            pos = (x, y)
            if pos not in self.walls and pos != (0, 0) and pos != (self.grid_size - 1, self.grid_size - 1):
                self.traps.add(pos)

    def spawn_coin(self):
        if len(self.coins) >= 5:
            return
        
        attempts = 0
        while attempts < 100:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            pos = (x, y)
            if pos not in self.walls and pos not in self.coins and pos not in self.traps:
                player_positions = [(p['x'], p['y']) for p in self.players.values()]
                if pos not in player_positions:
                    if self.magnet_item and pos == self.magnet_item:
                        attempts += 1
                        continue
                    self.coins.add(pos)
                    return
            attempts += 1

    def spawn_magnet(self):
        if self.magnet_spawn_count >= 2:
            return
        if self.magnet_item is not None:
            return
        
        attempts = 0
        while attempts < 100:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            pos = (x, y)
            if pos not in self.walls and pos not in self.coins and pos not in self.traps:
                player_positions = [(p['x'], p['y']) for p in self.players.values()]
                if pos not in player_positions:
                    self.magnet_item = pos
                    self.magnet_spawn_count += 1
                    return
            attempts += 1

    def add_player(self, sid, name):
        if self.game_started:
            return None
        
        if len(self.players) >= 8:
            return None
        
        player_order = self.color_index
        color = PLAYER_COLORS[player_order % len(PLAYER_COLORS)]
        self.color_index += 1
        
        start_positions = self.get_custom_start_positions()
        
        occupied_positions = set()
        for player in self.players.values():
            occupied_positions.add((player['x'], player['y']))
        
        player_x, player_y = 0, 0
        found = False
        
        if player_order < len(start_positions):
            preferred_pos = start_positions[player_order]
            if preferred_pos not in self.walls and preferred_pos not in occupied_positions:
                player_x, player_y = preferred_pos
                found = True
        
        if not found:
            for pos in start_positions:
                if pos not in self.walls and pos not in occupied_positions:
                    player_x, player_y = pos
                    found = True
                    break
        
        if not found:
            for x in range(self.grid_size):
                for y in range(self.grid_size):
                    pos = (x, y)
                    if pos not in self.walls and pos not in occupied_positions:
                        player_x, player_y = pos
                        found = True
                        break
                if found:
                    break
        
        self.players[sid] = {
            'name': name,
            'color': color,
            'x': player_x,
            'y': player_y,
            'score': 0,
            'stuck_until': 0,
            'has_magnet': False,
            'magnet_active_until': 0
        }
        
        return self.players[sid]

    def remove_player(self, sid):
        if sid in self.players:
            del self.players[sid]

    def is_player_stuck(self, sid):
        if sid not in self.players:
            return False
        player = self.players[sid]
        return time.time() < player.get('stuck_until', 0)

    def is_magnet_active(self, sid):
        if sid not in self.players:
            return False
        player = self.players[sid]
        return time.time() < player.get('magnet_active_until', 0)

    def attract_coins(self, sid):
        if sid not in self.players:
            return
        
        player = self.players[sid]
        px, py = player['x'], player['y']
        
        coins_to_remove = []
        for coin_pos in list(self.coins):
            cx, cy = coin_pos
            if abs(cx - px) <= 1 and abs(cy - py) <= 1:
                coins_to_remove.append(coin_pos)
        
        for coin_pos in coins_to_remove:
            self.coins.remove(coin_pos)
            player['score'] += 1

    def move_player(self, sid, direction):
        if not self.game_started or self.game_ended:
            return False
        
        if sid not in self.players:
            return False
        
        if self.is_player_stuck(sid):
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
                
                trap_pos = (new_x, new_y)
                if trap_pos in self.traps:
                    player['stuck_until'] = time.time() + 5
                    self.traps.remove(trap_pos)
                
                if self.magnet_item and (new_x, new_y) == self.magnet_item:
                    player['has_magnet'] = True
                    self.magnet_item = None
                
                if self.is_magnet_active(sid):
                    self.attract_coins(sid)
                
                return True
        return False

    def use_magnet(self, sid):
        if not self.game_started or self.game_ended:
            return False
        
        if sid not in self.players:
            return False
        
        player = self.players[sid]
        if not player.get('has_magnet', False):
            return False
        
        if self.is_magnet_active(sid):
            return False
        
        player['has_magnet'] = False
        player['magnet_active_until'] = time.time() + 10
        
        self.attract_coins(sid)
        
        return True

    def reset_for_new_game(self):
        self.players = {}
        self.walls = set()
        self.traps = set()
        self.coins = set()
        self.magnet_item = None
        self.magnet_spawn_count = 0
        self.game_started = False
        self.game_ended = False
        self.start_time = None
        self.game_duration = self.config.get('game_duration', 60)
        self.grid_size = self.config.get('grid_size', 20)
        self.wall_ratio = self.config.get('wall_ratio', 0.2)
        self.trap_ratio = self.config.get('trap_ratio', 0.05)
        self.color_index = 0
        
        if self.custom_map_data:
            self.initialize_from_custom_map()
        else:
            self.initialize_walls()
            self.initialize_traps()

    def get_game_state(self):
        current_time = time.time()
        players_state = {}
        for sid, player in self.players.items():
            players_state[sid] = {
                'name': player['name'],
                'color': player['color'],
                'x': player['x'],
                'y': player['y'],
                'score': player['score'],
                'is_stuck': current_time < player.get('stuck_until', 0),
                'stuck_remaining': max(0, player.get('stuck_until', 0) - current_time),
                'has_magnet': player.get('has_magnet', False),
                'magnet_active': current_time < player.get('magnet_active_until', 0),
                'magnet_remaining': max(0, player.get('magnet_active_until', 0) - current_time)
            }
        
        return {
            'players': players_state,
            'walls': list(self.walls),
            'traps': list(self.traps),
            'coins': list(self.coins),
            'magnet_item': self.magnet_item,
            'magnet_spawn_count': self.magnet_spawn_count,
            'game_started': self.game_started,
            'game_ended': self.game_ended,
            'grid_size': self.grid_size,
            'wall_ratio': self.wall_ratio,
            'trap_ratio': self.trap_ratio,
            'start_time': self.start_time,
            'game_duration': self.game_duration,
            'config': self.config
        }

def generate_qr_code(room_id):
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4,
    )
    qr.add_data(room_id)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    
    return base64.b64encode(buffer.getvalue()).decode('utf-8')

def validate_map(map_data):
    grid_size = map_data.get('grid_size', 20)
    walls = set()
    for wall in map_data.get('walls', []):
        walls.add((wall[0], wall[1]))
    
    total_blocks = grid_size * grid_size
    wall_count = len(walls)
    wall_ratio = wall_count / total_blocks if total_blocks > 0 else 0
    
    warnings = []
    
    if wall_ratio > 0.4:
        warnings.append({
            'type': 'wall_ratio_exceeded',
            'message': f'墙壁占比超过40%（当前: {wall_ratio*100:.1f}%）',
            'ratio': wall_ratio
        })
    
    visited = set()
    directions = [(0, 1), (0, -1), (1, 0), (-1, 0)]
    regions = []
    
    for x in range(grid_size):
        for y in range(grid_size):
            pos = (x, y)
            if pos not in walls and pos not in visited:
                region = set()
                queue = [pos]
                visited.add(pos)
                region.add(pos)
                
                while queue:
                    cx, cy = queue.pop(0)
                    for dx, dy in directions:
                        nx, ny = cx + dx, cy + dy
                        if 0 <= nx < grid_size and 0 <= ny < grid_size:
                            npos = (nx, ny)
                            if npos not in walls and npos not in visited:
                                visited.add(npos)
                                region.add(npos)
                                queue.append(npos)
                
                regions.append(region)
    
    if len(regions) > 1:
        spawns = map_data.get('spawns', [])
        spawn_regions = set()
        
        for spawn in spawns:
            spawn_pos = (spawn[0], spawn[1])
            for i, region in enumerate(regions):
                if spawn_pos in region:
                    spawn_regions.add(i)
                    break
        
        if len(spawn_regions) > 1 or (len(spawns) == 0 and len(regions) > 1):
            warnings.append({
                'type': 'closed_loop_detected',
                'message': '检测到墙壁形成闭环，可能导致部分玩家无法通行',
                'region_count': len(regions)
            })
    
    return {
        'valid': True,
        'warnings': warnings
    }

def get_user_maps_file(user_id):
    user_file = os.path.join(MAPS_DIR, f'{user_id}.json')
    return user_file

def load_user_maps(user_id):
    user_file = get_user_maps_file(user_id)
    if os.path.exists(user_file):
        with open(user_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def save_user_maps(user_id, maps):
    user_file = get_user_maps_file(user_id)
    with open(user_file, 'w', encoding='utf-8') as f:
        json.dump(maps, f, ensure_ascii=False, indent=2)

@socketio.on('create_room')
def handle_create_room(data):
    room_id = str(uuid.uuid4())[:6]
    while room_id in ROOMS:
        room_id = str(uuid.uuid4())[:6]
    
    config = {
        'game_mode': data.get('game_mode', 'online'),
        'grid_size': int(data.get('grid_size', 20)),
        'wall_ratio': float(data.get('wall_ratio', 0.2)),
        'trap_ratio': float(data.get('trap_ratio', 0.05)),
        'game_duration': int(data.get('game_duration', 60))
    }
    
    custom_map = data.get('custom_map', None)
    if custom_map:
        config['custom_map'] = custom_map
        config['grid_size'] = custom_map.get('grid_size', 20)
    
    ROOMS[room_id] = Game(room_id, config)
    
    qr_code_base64 = generate_qr_code(room_id)
    
    emit('room_created', {
        'room_id': room_id,
        'config': config,
        'qr_code': qr_code_base64
    })

@socketio.on('join_room')
def handle_join_room(data):
    room_id = data.get('room_id')
    player_name = data.get('name', 'Player')
    
    if room_id not in ROOMS:
        emit('error', {'message': 'Room not found'})
        return
    
    game = ROOMS[room_id]
    
    if game.game_started and not game.game_ended:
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
    socketio.start_background_task(target=magnet_spawner, room_id=room_id)
    socketio.start_background_task(target=magnet_attraction_loop, room_id=room_id)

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

def magnet_spawner(room_id):
    if room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    
    spawn_times = []
    while len(spawn_times) < 2:
        spawn_time = random.randint(10, 50)
        if spawn_time not in spawn_times:
            spawn_times.append(spawn_time)
    
    spawn_times.sort()
    
    for spawn_time in spawn_times:
        if room_id not in ROOMS or not game.game_started or game.game_ended:
            return
        
        elapsed = int(time.time() - game.start_time)
        wait_time = max(0, spawn_time - elapsed)
        
        time.sleep(wait_time)
        
        if room_id in ROOMS and game.game_started and not game.game_ended:
            game.spawn_magnet()
            socketio.emit('game_state_update', game.get_game_state(), room=room_id)

def magnet_attraction_loop(room_id):
    if room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    
    while game.game_started and not game.game_ended and room_id in ROOMS:
        time.sleep(0.5)
        if room_id in ROOMS and game.game_started and not game.game_ended:
            need_update = False
            for sid in list(game.players.keys()):
                if game.is_magnet_active(sid):
                    game.attract_coins(sid)
                    need_update = True
            
            if need_update:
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

@socketio.on('use_magnet')
def handle_use_magnet():
    room_id = ACTIVE_SIDS.get(request.sid)
    
    if not room_id or room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    
    if game.use_magnet(request.sid):
        emit('game_state_update', game.get_game_state(), room=room_id)

@socketio.on('restart_game')
def handle_restart_game(data):
    room_id = data.get('room_id')
    
    if room_id not in ROOMS:
        emit('error', {'message': 'Room not found'})
        return
    
    game = ROOMS[room_id]
    
    if not game.game_ended:
        emit('error', {'message': 'Game not ended yet'})
        return
    
    players_backup = {}
    for sid, player in game.players.items():
        players_backup[sid] = {
            'name': player['name'],
            'color': player['color'],
            'sid': sid
        }
    
    game.reset_for_new_game()
    
    for sid, player_info in players_backup.items():
        color = player_info['color']
        name = player_info['name']
        
        start_positions = [
            (1, 1),
            (game.grid_size - 2, 1),
            (1, game.grid_size - 2),
            (game.grid_size - 2, game.grid_size - 2),
            (0, game.grid_size - 1),
            (game.grid_size - 1, 0),
            (game.grid_size - 1, game.grid_size - 1),
            (0, 0)
        ]
        
        player_x, player_y = 0, 0
        for pos in start_positions:
            if pos not in game.walls:
                player_x, player_y = pos
                break
        
        game.players[sid] = {
            'name': name,
            'color': color,
            'x': player_x,
            'y': player_y,
            'score': 0,
            'stuck_until': 0,
            'has_magnet': False,
            'magnet_active_until': 0
        }
    
    game.game_started = True
    game.start_time = time.time()
    
    for _ in range(3):
        game.spawn_coin()
    
    emit('game_restarted', game.get_game_state(), room=room_id)
    
    socketio.start_background_task(target=game_timer, room_id=room_id)
    socketio.start_background_task(target=coin_spawner, room_id=room_id)
    socketio.start_background_task(target=magnet_spawner, room_id=room_id)
    socketio.start_background_task(target=magnet_attraction_loop, room_id=room_id)

@socketio.on('get_game_state')
def handle_get_game_state():
    room_id = ACTIVE_SIDS.get(request.sid)
    
    if not room_id or room_id not in ROOMS:
        emit('error', {'message': 'Not in a room'})
        return
    
    game = ROOMS[room_id]
    emit('game_state_update', game.get_game_state())

@socketio.on('validate_map')
def handle_validate_map(data):
    map_data = data.get('map_data', {})
    validation = validate_map(map_data)
    emit('map_validation_result', validation)

@socketio.on('save_map')
def handle_save_map(data):
    user_id = data.get('user_id', 'guest')
    map_data = data.get('map_data', {})
    map_name = data.get('map_name', '未命名地图')
    
    maps = load_user_maps(user_id)
    
    map_id = str(uuid.uuid4())[:8]
    new_map = {
        'id': map_id,
        'name': map_name,
        'created_at': time.time(),
        'map_data': map_data
    }
    
    maps.append(new_map)
    save_user_maps(user_id, maps)
    
    emit('map_saved', {
        'success': True,
        'map_id': map_id,
        'map_name': map_name
    })

@socketio.on('list_maps')
def handle_list_maps(data):
    user_id = data.get('user_id', 'guest')
    maps = load_user_maps(user_id)
    
    formatted_maps = []
    for m in maps:
        formatted_maps.append({
            'id': m.get('id'),
            'name': m.get('name', '未命名地图'),
            'created_at': m.get('created_at'),
            'grid_size': m.get('map_data', {}).get('grid_size', 20)
        })
    
    emit('maps_list', {
        'maps': formatted_maps
    })

@socketio.on('load_map')
def handle_load_map(data):
    user_id = data.get('user_id', 'guest')
    map_id = data.get('map_id')
    
    maps = load_user_maps(user_id)
    
    for m in maps:
        if m.get('id') == map_id:
            emit('map_loaded', {
                'success': True,
                'map_data': m.get('map_data'),
                'map_name': m.get('name')
            })
            return
    
    emit('error', {'message': 'Map not found'})

@socketio.on('delete_map')
def handle_delete_map(data):
    user_id = data.get('user_id', 'guest')
    map_id = data.get('map_id')
    
    maps = load_user_maps(user_id)
    new_maps = [m for m in maps if m.get('id') != map_id]
    
    if len(new_maps) < len(maps):
        save_user_maps(user_id, new_maps)
        emit('map_deleted', {'success': True})
    else:
        emit('error', {'message': 'Map not found'})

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
        
        if len(game.players) == 0 and not game.game_ended:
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
        
        if len(game.players) == 0 and not game.game_ended:
            del ROOMS[room_id]

@app.route('/')
def index():
    return jsonify({'status': 'ok'})

if __name__ == '__main__':
    print('Starting Coin Game Server on http://localhost:5000')
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)

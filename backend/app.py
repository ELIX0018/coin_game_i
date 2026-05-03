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

GAME_MODE_CLASSIC = 'classic'
GAME_MODE_CHASE = 'chase'

ROLE_CHASER = 'chaser'
ROLE_SURVIVOR = 'survivor'

CHASER_INITIAL_FREEZE_SECONDS = 3
CHASER_BLOCK_STUCK_SECONDS = 3
SURVIVOR_MIN_COINS_TO_WIN = 8
CHASE_ROLE_RATIO = 1.0 / 2.0

class Game:
    def __init__(self, room_id, config=None):
        self.room_id = room_id
        self.config = config or {}
        self.players = {}
        self.walls = set()
        self.traps = set()
        self.blue_blocks = set()
        self.coins = set()
        self.magnet_item = None
        self.magnet_spawn_count = 0
        self.game_started = False
        self.game_ended = False
        self.winner = None
        self.game_mode_type = self.config.get('game_mode_type', GAME_MODE_CLASSIC)
        self.game_duration = self.config.get('game_duration', 60)
        self.start_time = None
        self.grid_size = self.config.get('grid_size', 20)
        self.wall_ratio = self.config.get('wall_ratio', 0.2)
        self.trap_ratio = self.config.get('trap_ratio', 0.05)
        self.blue_block_ratio = self.config.get('blue_block_ratio', 0.03)
        self.color_index = 0
        self.initialize_walls()
        if self.game_mode_type != GAME_MODE_CHASE:
            self.initialize_traps()
        if self.game_mode_type == GAME_MODE_CHASE:
            self.initialize_blue_blocks()

    def get_all_connected_regions(self):
        visited = set()
        regions = []
        directions = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        
        for x in range(self.grid_size):
            for y in range(self.grid_size):
                pos = (x, y)
                if pos not in self.walls and pos not in visited:
                    region = set()
                    queue = [pos]
                    visited.add(pos)
                    region.add(pos)
                    
                    while queue:
                        cx, cy = queue.pop(0)
                        for dx, dy in directions:
                            nx, ny = cx + dx, cy + dy
                            if 0 <= nx < self.grid_size and 0 <= ny < self.grid_size:
                                npos = (nx, ny)
                                if npos not in self.walls and npos not in visited:
                                    visited.add(npos)
                                    region.add(npos)
                                    queue.append(npos)
                    
                    regions.append(region)
        
        return regions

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

    def find_wall_to_remove(self, main_region, other_region):
        directions = [(0, 1), (0, -1), (1, 0), (-1, 0)]
        
        for pos in other_region:
            x, y = pos
            for dx, dy in directions:
                nx, ny = x + dx, y + dy
                if 0 <= nx < self.grid_size and 0 <= ny < self.grid_size:
                    wall_pos = (nx, ny)
                    if wall_pos in self.walls:
                        for dx2, dy2 in directions:
                            nx2, ny2 = nx + dx2, ny + dy2
                            if 0 <= nx2 < self.grid_size and 0 <= ny2 < self.grid_size:
                                if (nx2, ny2) in main_region:
                                    return wall_pos
        
        return None

    def ensure_single_region(self):
        start_positions = self.get_player_start_positions()
        
        for pos in start_positions:
            if pos in self.walls:
                self.walls.remove(pos)
        
        regions = self.get_all_connected_regions()
        
        if len(regions) <= 1:
            return True
        
        regions_with_starts = []
        for i, region in enumerate(regions):
            has_start = any(pos in region for pos in start_positions)
            if has_start:
                regions_with_starts.append((i, region))
        
        if not regions_with_starts:
            return False
        
        main_region_idx, main_region = regions_with_starts[0]
        
        for i, region in enumerate(regions):
            if i == main_region_idx:
                continue
            
            wall_to_remove = self.find_wall_to_remove(main_region, region)
            if wall_to_remove:
                self.walls.remove(wall_to_remove)
                main_region = main_region.union(region)
                main_region.add(wall_to_remove)
        
        return True

    def initialize_walls(self):
        total_blocks = self.grid_size * self.grid_size
        wall_count = int(total_blocks * self.wall_ratio)
        
        start_positions = self.get_player_start_positions()
        
        attempts = 0
        max_attempts = 50
        
        while attempts < max_attempts:
            self.walls = set()
            temp_walls = set()
            
            while len(temp_walls) < wall_count:
                x = random.randint(0, self.grid_size - 1)
                y = random.randint(0, self.grid_size - 1)
                pos = (x, y)
                if pos not in start_positions:
                    temp_walls.add(pos)
            
            self.walls = temp_walls.copy()
            
            if self.ensure_single_region():
                regions = self.get_all_connected_regions()
                if len(regions) == 1:
                    return
            
            attempts += 1
        
        self.walls = set()

    def initialize_traps(self):
        total_blocks = self.grid_size * self.grid_size
        trap_count = int(total_blocks * self.trap_ratio)
        
        while len(self.traps) < trap_count:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            pos = (x, y)
            if pos not in self.walls and pos != (0, 0) and pos != (self.grid_size - 1, self.grid_size - 1):
                self.traps.add(pos)

    def initialize_blue_blocks(self):
        total_blocks = self.grid_size * self.grid_size
        blue_block_count = int(total_blocks * self.blue_block_ratio)
        
        start_positions = self.get_player_start_positions()
        
        while len(self.blue_blocks) < blue_block_count:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            pos = (x, y)
            if (pos not in self.walls and 
                pos not in self.traps and 
                pos not in start_positions and
                pos != (0, 0) and 
                pos != (self.grid_size - 1, self.grid_size - 1)):
                self.blue_blocks.add(pos)

    def spawn_coin(self):
        if len(self.coins) >= 5:
            return
        
        attempts = 0
        while attempts < 100:
            x = random.randint(0, self.grid_size - 1)
            y = random.randint(0, self.grid_size - 1)
            pos = (x, y)
            if pos not in self.walls and pos not in self.coins and pos not in self.traps and pos not in self.blue_blocks:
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
            if pos not in self.walls and pos not in self.coins and pos not in self.traps and pos not in self.blue_blocks:
                player_positions = [(p['x'], p['y']) for p in self.players.values()]
                if pos not in player_positions:
                    self.magnet_item = pos
                    self.magnet_spawn_count += 1
                    return
            attempts += 1

    def assign_roles(self):
        player_sids = list(self.players.keys())
        random.shuffle(player_sids)
        
        total_players = len(player_sids)
        if total_players == 0:
            return
        
        chaser_count = max(1, int(total_players * CHASE_ROLE_RATIO))
        
        for i, sid in enumerate(player_sids):
            if i < chaser_count:
                self.players[sid]['role'] = ROLE_CHASER
                self.players[sid]['frozen_until'] = time.time() + CHASER_INITIAL_FREEZE_SECONDS
            else:
                self.players[sid]['role'] = ROLE_SURVIVOR
                self.players[sid]['caught'] = False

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
        
        occupied_positions = set()
        for player in self.players.values():
            occupied_positions.add((player['x'], player['y']))
        
        player_x, player_y = 0, 0
        found = False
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
            'magnet_active_until': 0,
            'role': None,
            'frozen_until': 0,
            'caught': False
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

    def is_player_frozen(self, sid):
        if sid not in self.players:
            return False
        player = self.players[sid]
        if player.get('role') == ROLE_CHASER:
            return time.time() < player.get('frozen_until', 0)
        return False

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

    def check_collision_with_other_players(self, sid, new_x, new_y):
        if self.game_mode_type != GAME_MODE_CHASE:
            return None
        
        player = self.players[sid]
        player_role = player.get('role')
        
        for other_sid, other_player in self.players.items():
            if other_sid == sid:
                continue
            
            if other_player['x'] == new_x and other_player['y'] == new_y:
                other_role = other_player.get('role')
                
                if player_role == ROLE_CHASER and other_role == ROLE_SURVIVOR:
                    if not other_player.get('caught', False):
                        return {'type': 'catch', 'target_sid': other_sid}
                
                if player_role == ROLE_SURVIVOR and other_role == ROLE_CHASER:
                    if not player.get('caught', False):
                        return {'type': 'caught', 'chaser_sid': other_sid}
        
        return None

    def move_player(self, sid, direction):
        if not self.game_started or self.game_ended:
            return False
        
        if sid not in self.players:
            return False
        
        if self.is_player_stuck(sid):
            return False
        
        if self.is_player_frozen(sid):
            return False
        
        player = self.players[sid]
        
        if self.game_mode_type == GAME_MODE_CHASE:
            if player.get('role') == ROLE_SURVIVOR and player.get('caught', False):
                return False
        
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
                collision_result = self.check_collision_with_other_players(sid, new_x, new_y)
                
                if collision_result:
                    if collision_result['type'] == 'catch':
                        target_sid = collision_result['target_sid']
                        self.players[target_sid]['caught'] = True
                        self.players[target_sid]['caught_by'] = sid
                    elif collision_result['type'] == 'caught':
                        self.players[sid]['caught'] = True
                        self.players[sid]['caught_by'] = collision_result['chaser_sid']
                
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
                
                blue_block_pos = (new_x, new_y)
                if self.game_mode_type == GAME_MODE_CHASE and blue_block_pos in self.blue_blocks:
                    if player.get('role') == ROLE_CHASER:
                        player['stuck_until'] = time.time() + CHASER_BLOCK_STUCK_SECONDS
                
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

    def check_chase_win_conditions(self):
        if self.game_mode_type != GAME_MODE_CHASE:
            return None
        
        survivors = [p for p in self.players.values() if p.get('role') == ROLE_SURVIVOR]
        chasers = [p for p in self.players.values() if p.get('role') == ROLE_CHASER]
        
        if not survivors or not chasers:
            return None
        
        all_survivors_caught = all(p.get('caught', False) for p in survivors)
        if all_survivors_caught:
            return ROLE_CHASER
        
        elapsed = int(time.time() - self.start_time)
        if elapsed >= self.game_duration:
            surviving_survivors = [p for p in survivors if not p.get('caught', False)]
            if any(p['score'] >= SURVIVOR_MIN_COINS_TO_WIN for p in surviving_survivors):
                return ROLE_SURVIVOR
            else:
                return ROLE_CHASER
        
        return None

    def reset_for_new_game(self):
        self.players = {}
        self.walls = set()
        self.traps = set()
        self.blue_blocks = set()
        self.coins = set()
        self.magnet_item = None
        self.magnet_spawn_count = 0
        self.game_started = False
        self.game_ended = False
        self.winner = None
        self.start_time = None
        self.game_duration = self.config.get('game_duration', 60)
        self.grid_size = self.config.get('grid_size', 20)
        self.wall_ratio = self.config.get('wall_ratio', 0.2)
        self.trap_ratio = self.config.get('trap_ratio', 0.05)
        self.blue_block_ratio = self.config.get('blue_block_ratio', 0.03)
        self.color_index = 0
        self.initialize_walls()
        if self.game_mode_type != GAME_MODE_CHASE:
            self.initialize_traps()
        if self.game_mode_type == GAME_MODE_CHASE:
            self.initialize_blue_blocks()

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
                'magnet_remaining': max(0, player.get('magnet_active_until', 0) - current_time),
                'role': player.get('role'),
                'is_frozen': current_time < player.get('frozen_until', 0),
                'frozen_remaining': max(0, player.get('frozen_until', 0) - current_time),
                'caught': player.get('caught', False),
                'caught_by': player.get('caught_by')
            }
        
        return {
            'players': players_state,
            'walls': list(self.walls),
            'traps': list(self.traps),
            'blue_blocks': list(self.blue_blocks),
            'coins': list(self.coins),
            'magnet_item': self.magnet_item,
            'magnet_spawn_count': self.magnet_spawn_count,
            'game_started': self.game_started,
            'game_ended': self.game_ended,
            'winner': self.winner,
            'game_mode_type': self.game_mode_type,
            'grid_size': self.grid_size,
            'wall_ratio': self.wall_ratio,
            'trap_ratio': self.trap_ratio,
            'blue_block_ratio': self.blue_block_ratio,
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

@socketio.on('create_room')
def handle_create_room(data):
    room_id = str(uuid.uuid4())[:6]
    while room_id in ROOMS:
        room_id = str(uuid.uuid4())[:6]
    
    config = {
        'game_mode': data.get('game_mode', 'online'),
        'game_mode_type': data.get('game_mode_type', GAME_MODE_CLASSIC),
        'grid_size': int(data.get('grid_size', 20)),
        'wall_ratio': float(data.get('wall_ratio', 0.2)),
        'trap_ratio': float(data.get('trap_ratio', 0.05)),
        'blue_block_ratio': float(data.get('blue_block_ratio', 0.03)),
        'game_duration': int(data.get('game_duration', 60))
    }
    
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
    
    if game.game_mode_type == GAME_MODE_CHASE:
        if len(game.players) < 2:
            emit('error', {'message': 'Chase mode requires at least 2 players'})
            return
        game.assign_roles()
    
    game.game_started = True
    game.start_time = time.time()
    
    for _ in range(3):
        game.spawn_coin()
    
    emit('game_started', game.get_game_state(), room=room_id)
    
    socketio.start_background_task(target=game_timer, room_id=room_id)
    socketio.start_background_task(target=coin_spawner, room_id=room_id)
    socketio.start_background_task(target=magnet_spawner, room_id=room_id)
    socketio.start_background_task(target=magnet_attraction_loop, room_id=room_id)
    if game.game_mode_type == GAME_MODE_CHASE:
        socketio.start_background_task(target=chase_win_checker, room_id=room_id)

def game_timer(room_id):
    if room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    elapsed = 0
    
    while elapsed < game.game_duration and room_id in ROOMS and not game.game_ended:
        time.sleep(1)
        elapsed = int(time.time() - game.start_time)
        
        if elapsed >= game.game_duration:
            break
    
    if room_id in ROOMS and not game.game_ended:
        if game.game_mode_type == GAME_MODE_CHASE:
            winner = game.check_chase_win_conditions()
            if winner:
                game.winner = winner
        game.game_ended = True
        socketio.emit('game_ended', game.get_game_state(), room=room_id)

def chase_win_checker(room_id):
    if room_id not in ROOMS:
        return
    
    game = ROOMS[room_id]
    
    while game.game_started and not game.game_ended and room_id in ROOMS:
        time.sleep(0.5)
        
        if room_id not in ROOMS or game.game_ended:
            return
        
        winner = game.check_chase_win_conditions()
        if winner:
            game.game_ended = True
            game.winner = winner
            socketio.emit('game_ended', game.get_game_state(), room=room_id)
            return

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
            'magnet_active_until': 0,
            'role': None,
            'frozen_until': 0,
            'caught': False
        }
    
    if game.game_mode_type == GAME_MODE_CHASE:
        game.assign_roles()
    
    game.game_started = True
    game.start_time = time.time()
    
    for _ in range(3):
        game.spawn_coin()
    
    emit('game_restarted', game.get_game_state(), room=room_id)
    
    socketio.start_background_task(target=game_timer, room_id=room_id)
    socketio.start_background_task(target=coin_spawner, room_id=room_id)
    socketio.start_background_task(target=magnet_spawner, room_id=room_id)
    socketio.start_background_task(target=magnet_attraction_loop, room_id=room_id)
    if game.game_mode_type == GAME_MODE_CHASE:
        socketio.start_background_task(target=chase_win_checker, room_id=room_id)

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

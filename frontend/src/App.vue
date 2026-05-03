<template>
  <div class="app">
    <div v-if="!inRoom" class="lobby">
      <h1>金币争夺游戏</h1>
      
      <div v-if="errorMessage" class="error">{{ errorMessage }}</div>
      
      <div class="form-group">
        <label>玩家名称：</label>
        <input 
          v-model="playerName" 
          type="text" 
          placeholder="输入你的名字"
          @keyup.enter="handleCreateRoom"
        />
      </div>
      
      <div class="toggle-options">
        <button 
          @click="showCreateOptions = !showCreateOptions" 
          class="btn btn-toggle"
        >
          {{ showCreateOptions ? '收起高级选项 ▲' : '展开高级选项 ▼' }}
        </button>
      </div>
      
      <div v-if="showCreateOptions" class="advanced-options">
        <div class="form-group">
          <label>游戏模式：</label>
          <div class="radio-group">
            <label class="radio-label">
              <input 
                type="radio" 
                v-model="gameMode" 
                value="online"
              />
              在线对战
            </label>
            <label class="radio-label">
              <input 
                type="radio" 
                v-model="gameMode" 
                value="local"
              />
              本地双人
            </label>
          </div>
        </div>
        
        <div class="form-group">
          <label>游戏类型：</label>
          <div class="radio-group">
            <label class="radio-label">
              <input 
                type="radio" 
                v-model="gameModeType" 
                value="classic"
              />
              经典模式
            </label>
            <label class="radio-label">
              <input 
                type="radio" 
                v-model="gameModeType" 
                value="chase"
              />
              追逐模式
            </label>
          </div>
        </div>
        
        <div v-if="gameModeType === 'chase'" class="form-group">
          <label>蓝色方块数量：</label>
          <select v-model="blueBlockRatio" class="select-input">
            <option :value="0.02">少 (2%)</option>
            <option :value="0.03">中 (3%)</option>
            <option :value="0.05">多 (5%)</option>
          </select>
        </div>
        
        <div v-if="gameMode === 'local'" class="form-group">
          <label>玩家2名称：</label>
          <input 
            v-model="player2Name" 
            type="text" 
            placeholder="输入玩家2的名字"
          />
        </div>
        
        <div class="form-group">
          <label>场地大小：</label>
          <select v-model="gridSize" class="select-input">
            <option :value="15">15×15 (小型)</option>
            <option :value="20">20×20 (标准)</option>
            <option :value="25">25×25 (大型)</option>
            <option :value="30">30×30 (超大)</option>
          </select>
        </div>
        
        <div class="form-group">
          <label>墙壁数量：</label>
          <select v-model="wallRatio" class="select-input">
            <option :value="0.1">少 (10%)</option>
            <option :value="0.2">中 (20%)</option>
            <option :value="0.3">多 (30%)</option>
            <option :value="0.4">很多 (40%)</option>
          </select>
        </div>
        
        <div class="form-group">
          <label>陷阱数量：</label>
          <select v-model="trapRatio" class="select-input">
            <option :value="0">无</option>
            <option :value="0.03">少 (3%)</option>
            <option :value="0.05">中 (5%)</option>
            <option :value="0.08">多 (8%)</option>
          </select>
        </div>
        
        <div class="form-group">
          <label>游戏时长：</label>
          <select v-model="gameDuration" class="select-input">
            <option :value="30">30秒</option>
            <option :value="60">60秒</option>
            <option :value="90">90秒</option>
            <option :value="120">120秒</option>
          </select>
        </div>
      </div>
      
      <div class="actions">
        <button @click="handleCreateRoom" class="btn btn-primary">
          创建房间
        </button>
        <span class="divider">或</span>
        <div class="join-room">
          <input 
            v-model="roomId" 
            type="text" 
            placeholder="输入房间号"
            maxlength="6"
          />
          <button @click="handleJoinRoom" class="btn btn-secondary">
            加入房间
          </button>
        </div>
      </div>
      
      <div class="instructions">
        <h3>游戏规则：</h3>
        <div v-if="gameModeType === 'classic'">
          <ul>
            <li>20×20 的像素块场地</li>
            <li>控制你的彩色像素块移动</li>
            <li>收集金色像素块获得分数</li>
            <li>灰色方块是墙壁，无法通过</li>
            <li><span style="color: #FF0000; font-weight: bold;">红色方块是陷阱，触碰后禁锢5秒</span></li>
            <li><span style="color: #4169E1; font-weight: bold;">蓝色方块是磁铁道具，按空格键使用</span></li>
            <li>60秒后得分最高者获胜</li>
          </ul>
        </div>
        <div v-else>
          <ul>
            <li>随机分配追逐者和生存者（比例1:2）</li>
            <li>追逐者：前3秒无法移动，需在1分钟内抓到所有生存者</li>
            <li>生存者：生存1分钟且收集至少8枚金币</li>
            <li><span style="color: #00BFFF; font-weight: bold;">天蓝色方块：生存者可通过，追逐者触碰被禁锢3秒</span></li>
            <li>灰色方块是墙壁，无法通过</li>
            <li><span style="color: #FF0000; font-weight: bold;">红色方块是陷阱，触碰后禁锢5秒</span></li>
          </ul>
        </div>
      </div>
    </div>
    
    <div v-else class="game-room">
      <div class="header">
        <div class="room-info">
          <span class="label">房间号：</span>
          <span class="value">{{ currentRoomId }}</span>
          <button @click="copyRoomId" class="btn btn-small">复制</button>
        </div>
        
        <div class="player-info">
          <span class="label">你：</span>
          <span class="player-name" :style="{ color: myColor }">{{ playerName }}</span>
          <span v-if="isChaseMode && myPlayerInfo && myPlayerInfo.role" class="role-badge" :class="myPlayerInfo.role">
            {{ myPlayerInfo.role === 'chaser' ? '追逐者' : '生存者' }}
          </span>
        </div>
        
        <div v-if="gameState.game_started && !gameState.game_ended" class="timer">
          <span class="label">剩余时间：</span>
          <span class="value">{{ remainingTime }}秒</span>
        </div>
      </div>
      
      <div v-if="!gameState.game_started" class="waiting-room">
        <h2>等待游戏开始...</h2>
        
        <div v-if="isChaseMode" class="mode-info">
          <div class="chase-mode-info">
            <span class="mode-badge chase">追逐模式</span>
            <p class="mode-hint">游戏将随机分配追逐者和生存者（比例1:2）</p>
          </div>
        </div>
        
        <div v-if="qrCodeData" class="qr-section">
          <h3>扫描二维码加入房间</h3>
          <div class="qr-container">
            <img :src="'data:image/png;base64,' + qrCodeData" alt="房间二维码" class="qr-image" />
          </div>
          <p class="qr-hint">房间号：{{ currentRoomId }}</p>
        </div>
        
        <div class="players-list">
          <h3>当前玩家 ({{ Object.keys(gameState.players).length }}/8)：</h3>
          <div class="player-item" v-for="(player, sid) in gameState.players" :key="sid">
            <div class="player-color" :style="{ backgroundColor: player.color }"></div>
            <span class="player-name">{{ player.name }}</span>
          </div>
        </div>
        <button @click="handleStartGame" class="btn btn-primary btn-large">
          开始游戏
        </button>
      </div>
      
      <div v-else-if="gameState.game_ended" class="game-over">
        <h2>游戏结束！</h2>
        
        <div v-if="isChaseMode && gameState.winner" class="winner-announcement">
          <div class="winner-badge" :class="gameState.winner">
            {{ gameState.winner === 'chaser' ? '追逐者获胜！' : '生存者获胜！' }}
          </div>
        </div>
        
        <div class="results">
          <h3>最终得分：</h3>
          <div class="result-item" v-for="(player, index) in sortedPlayers" :key="index">
            <span class="rank">#{{ index + 1 }}</span>
            <div class="player-color" :style="{ backgroundColor: player.color }"></div>
            <span class="player-name">{{ player.name }}</span>
            <span v-if="isChaseMode && player.role" class="role-badge-small" :class="player.role">
              {{ player.role === 'chaser' ? '追' : '生' }}
            </span>
            <span class="score">{{ player.score }} 分</span>
            <span v-if="isChaseMode && player.caught" class="caught-badge">已被抓</span>
          </div>
        </div>
        
        <div v-if="isChaseMode" class="chase-summary">
          <p>追逐者需要在1分钟内抓到所有生存者</p>
          <p>生存者需要生存1分钟且收集至少8枚金币</p>
        </div>
        
        <div class="actions">
          <button @click="handleRestartGame" class="btn btn-primary btn-large">
            继续游戏
          </button>
          <button @click="handleLeaveRoom" class="btn btn-secondary">
            离开房间
          </button>
        </div>
      </div>
      
      <div v-else class="game-playing">
        <div class="game-container">
          <div class="scoreboard">
            <h3>分数榜</h3>
            <div class="score-item" v-for="(player, sid) in gameState.players" :key="sid">
              <div class="player-color" :style="{ backgroundColor: player.color }"></div>
              <span class="player-name">{{ player.name }}</span>
              <span v-if="isChaseMode && player.role" class="role-badge-small" :class="player.role">
                {{ player.role === 'chaser' ? '追' : '生' }}
              </span>
              <span class="score">{{ player.score }}</span>
              <span v-if="player.is_stuck" class="status-icon stuck">🔒</span>
              <span v-else-if="isChaseMode && player.is_frozen" class="status-icon frozen">⏳</span>
              <span v-else-if="isChaseMode && player.caught" class="status-icon caught">💀</span>
              <span v-else-if="player.magnet_active" class="status-icon magnet-active">🧲</span>
              <span v-else-if="player.has_magnet" class="status-icon has-magnet">📦</span>
            </div>
            
            <div v-if="isChaseMode" class="chase-info-panel">
              <h4>追逐模式</h4>
              <div class="chase-stats">
                <div class="stat-row">
                  <span class="stat-label">追逐者：</span>
                  <span class="stat-value">{{ chaserCount }}人</span>
                </div>
                <div class="stat-row">
                  <span class="stat-label">生存者：</span>
                  <span class="stat-value">{{ survivorCount }}人 ({{ survivingCount }}存活)</span>
                </div>
                <div v-if="myPlayerInfo && myPlayerInfo.role === 'survivor'" class="stat-row">
                  <span class="stat-label">目标金币：</span>
                  <span class="stat-value" :class="{ 'goal-met': myPlayerInfo.score >= 8 }">
                    {{ myPlayerInfo.score }}/8
                  </span>
                </div>
              </div>
            </div>
          </div>
          
          <div class="game-board" :style="getBoardStyle()">
            <template v-for="y in gameState.grid_size" :key="'row-' + y">
              <div 
                class="cell"
                v-for="x in gameState.grid_size" 
                :key="'cell-' + y + '-' + x"
                :style="getCellStyle(x - 1, y - 1)"
              >
                <div v-if="isCoin(x - 1, y - 1)" class="coin"></div>
                <div v-else-if="isMagnetItem(x - 1, y - 1)" class="magnet-item"></div>
                <div v-else-if="getPlayerStuck(x - 1, y - 1)" class="stuck-indicator">🔒</div>
                <div v-else-if="getPlayerFrozen(x - 1, y - 1)" class="frozen-indicator">⏳</div>
                <div v-else-if="getPlayerCaught(x - 1, y - 1)" class="caught-indicator">💀</div>
                <div v-else-if="getPlayerMagnetActive(x - 1, y - 1)" class="magnet-indicator">🧲</div>
              </div>
            </template>
          </div>
          
          <div class="controls">
            <h3>操作说明</h3>
            
            <div v-if="gameState.config.game_mode === 'local'" class="local-controls">
              <div class="player-controls">
                <h4>玩家1 ({{ playerName }})</h4>
                <div class="key-binds">
                  <div class="key-row">
                    <div class="key">W</div>
                  </div>
                  <div class="key-row">
                    <div class="key">A</div>
                    <div class="key">S</div>
                    <div class="key">D</div>
                  </div>
                </div>
              </div>
              
              <div class="player-controls">
                <h4>玩家2 ({{ player2Name }})</h4>
                <div class="key-binds">
                  <div class="key-row">
                    <div class="key">↑</div>
                  </div>
                  <div class="key-row">
                    <div class="key">←</div>
                    <div class="key">↓</div>
                    <div class="key">→</div>
                  </div>
                </div>
              </div>
            </div>
            
            <div v-else class="online-controls">
              <div class="key-binds">
                <div class="key-row">
                  <div class="key">W</div>
                </div>
                <div class="key-row">
                  <div class="key">A</div>
                  <div class="key">S</div>
                  <div class="key">D</div>
                </div>
                <p class="hint">或使用方向键</p>
              </div>
            </div>
            
            <div class="magnet-control">
              <div class="key-row">
                <div class="key space-key">空格</div>
              </div>
              <p class="hint">使用磁铁道具</p>
              <div v-if="myPlayerInfo" class="magnet-status">
                <span v-if="myPlayerInfo.has_magnet" class="has-magnet-text">✅ 持有磁铁</span>
                <span v-else-if="myPlayerInfo.magnet_active" class="magnet-active-text">🧲 磁铁激活中 ({{ Math.ceil(myPlayerInfo.magnet_remaining) }}秒)</span>
                <span v-else class="no-magnet-text">❌ 无磁铁</span>
              </div>
              <div v-if="myPlayerInfo && myPlayerInfo.is_stuck" class="stuck-status">
                <span class="stuck-text">🔒 被禁锢中 ({{ Math.ceil(myPlayerInfo.stuck_remaining) }}秒)</span>
              </div>
              <div v-if="isChaseMode && myPlayerInfo && myPlayerInfo.is_frozen" class="frozen-status">
                <span class="frozen-text">⏳ 冻结中 ({{ Math.ceil(myPlayerInfo.frozen_remaining) }}秒)</span>
              </div>
              <div v-if="isChaseMode && myPlayerInfo && myPlayerInfo.caught" class="caught-status">
                <span class="caught-text">💀 已被抓住</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { io } from 'socket.io-client'

const socket = ref(null)
const socket2 = ref(null)
const playerName = ref('')
const player2Name = ref('玩家2')
const roomId = ref('')
const currentRoomId = ref('')
const inRoom = ref(false)
const errorMessage = ref('')
const myColor = ref('#FF6B6B')
const myColor2 = ref('#4ECDC4')
const mySid = ref(null)
const mySid2 = ref(null)
const remainingTime = ref(60)
const timerInterval = ref(null)
const qrCodeData = ref('')
const showCreateOptions = ref(false)

const gameMode = ref('online')
const gameModeType = ref('classic')
const gridSize = ref(20)
const wallRatio = ref(0.2)
const trapRatio = ref(0.05)
const blueBlockRatio = ref(0.03)
const gameDuration = ref(60)

const gameState = reactive({
  players: {},
  walls: [],
  traps: [],
  blue_blocks: [],
  coins: [],
  magnet_item: null,
  magnet_spawn_count: 0,
  game_started: false,
  game_ended: false,
  winner: null,
  game_mode_type: 'classic',
  grid_size: 20,
  wall_ratio: 0.2,
  trap_ratio: 0.05,
  blue_block_ratio: 0.03,
  start_time: null,
  game_duration: 60,
  config: {}
})

const isChaseMode = computed(() => {
  return gameState.game_mode_type === 'chase' || gameState.config?.game_mode_type === 'chase'
})

const chaserCount = computed(() => {
  return Object.values(gameState.players).filter(p => p.role === 'chaser').length
})

const survivorCount = computed(() => {
  return Object.values(gameState.players).filter(p => p.role === 'survivor').length
})

const survivingCount = computed(() => {
  return Object.values(gameState.players).filter(p => p.role === 'survivor' && !p.caught).length
})

const sortedPlayers = computed(() => {
  return Object.values(gameState.players)
    .map(p => ({ ...p }))
    .sort((a, b) => b.score - a.score)
})

const myPlayerInfo = computed(() => {
  if (!mySid.value || !gameState.players[mySid.value]) {
    return null
  }
  return gameState.players[mySid.value]
})

const setupSocket = (isSecondPlayer = false) => {
  const sock = io('http://localhost:5000', {
    transports: ['websocket', 'polling']
  })
  
  sock.on('connect', () => {
    console.log(`Connected to server ${isSecondPlayer ? '(Player 2)' : '(Player 1)'}`)
  })
  
  sock.on('disconnect', () => {
    console.log(`Disconnected from server ${isSecondPlayer ? '(Player 2)' : '(Player 1)'}`)
  })
  
  if (!isSecondPlayer) {
    sock.on('room_created', (data) => {
      currentRoomId.value = data.room_id
      roomId.value = data.room_id
      if (data.qr_code) {
        qrCodeData.value = data.qr_code
      }
      if (data.config) {
        gameMode.value = data.config.game_mode || 'online'
        gameModeType.value = data.config.game_mode_type || 'classic'
        gridSize.value = data.config.grid_size || 20
        wallRatio.value = data.config.wall_ratio || 0.2
        trapRatio.value = data.config.trap_ratio || 0.05
        blueBlockRatio.value = data.config.blue_block_ratio || 0.03
        gameDuration.value = data.config.game_duration || 60
      }
      joinCurrentRoom()
    })
  }
  
  sock.on('joined_room', (data) => {
    if (!isSecondPlayer) {
      currentRoomId.value = data.room_id
      inRoom.value = true
      errorMessage.value = ''
      mySid.value = sock.id
      
      if (data.player) {
        myColor.value = data.player.color
      }
      
      updateGameState(data.game_state)
      
      if (gameMode.value === 'local') {
        setTimeout(() => {
          socket2.value.emit('join_room', {
            room_id: currentRoomId.value,
            name: player2Name.value.trim()
          })
        }, 500)
      }
    } else {
      mySid2.value = sock.id
      if (data.player) {
        myColor2.value = data.player.color
      }
    }
  })
  
  sock.on('player_joined', (data) => {
    gameState.players[data.player_sid] = data.player
  })
  
  sock.on('player_left', (data) => {
    delete gameState.players[data.player_sid]
  })
  
  sock.on('game_started', (data) => {
    if (!isSecondPlayer) {
      updateGameState(data)
      startTimer()
    }
  })
  
  sock.on('game_state_update', (data) => {
    if (!isSecondPlayer) {
      console.log('Received game_state_update, game_ended:', data.game_ended)
      if (gameState.game_ended && !data.game_ended) {
        console.log('Ignoring game_state_update because game already ended')
        return
      }
      updateGameState(data)
    }
  })
  
  sock.on('game_ended', (data) => {
    if (!isSecondPlayer) {
      console.log('Received game_ended event:', data)
      updateGameState(data)
      stopTimer()
      console.log('Game ended, game_ended flag:', gameState.game_ended)
      console.log('Players:', gameState.players)
    }
  })
  
  sock.on('game_restarted', (data) => {
    if (!isSecondPlayer) {
      console.log('Received game_restarted event:', data)
      updateGameState(data)
      startTimer()
    }
  })
  
  sock.on('left_room', () => {
    if (!isSecondPlayer) {
      resetGame()
    }
  })
  
  sock.on('error', (data) => {
    if (!isSecondPlayer) {
      errorMessage.value = data.message
    }
  })
  
  return sock
}

const updateGameState = (state) => {
  console.log('Updating game state:', state)
  gameState.players = { ...state.players }
  gameState.walls = [...state.walls]
  gameState.traps = [...(state.traps || [])]
  gameState.blue_blocks = [...(state.blue_blocks || [])]
  gameState.coins = [...state.coins]
  gameState.magnet_item = state.magnet_item || null
  gameState.magnet_spawn_count = state.magnet_spawn_count || 0
  gameState.game_started = state.game_started
  gameState.game_ended = state.game_ended
  gameState.winner = state.winner || null
  gameState.game_mode_type = state.game_mode_type || 'classic'
  gameState.grid_size = state.grid_size
  gameState.wall_ratio = state.wall_ratio || 0.2
  gameState.trap_ratio = state.trap_ratio || 0.05
  gameState.blue_block_ratio = state.blue_block_ratio || 0.03
  gameState.start_time = state.start_time
  gameState.game_duration = state.game_duration
  gameState.config = state.config || {}
  console.log('Game state updated, game_ended:', gameState.game_ended)
}

const startTimer = () => {
  console.log('Starting timer, start_time:', gameState.start_time)
  stopTimer()
  
  if (!gameState.start_time) {
    console.warn('start_time is null, using current time as fallback')
    gameState.start_time = Date.now() / 1000
  }
  
  timerInterval.value = setInterval(() => {
    const currentTime = Date.now() / 1000
    const elapsed = Math.floor(currentTime - (gameState.start_time || currentTime))
    remainingTime.value = Math.max(0, gameState.game_duration - elapsed)
    
    if (remainingTime.value <= 0) {
      console.log('Timer reached 0, stopping timer')
      stopTimer()
    }
  }, 1000)
}

const stopTimer = () => {
  if (timerInterval.value) {
    clearInterval(timerInterval.value)
    timerInterval.value = null
  }
}

const resetGame = () => {
  inRoom.value = false
  currentRoomId.value = ''
  roomId.value = ''
  errorMessage.value = ''
  remainingTime.value = 60
  mySid.value = null
  mySid2.value = null
  qrCodeData.value = ''
  showCreateOptions.value = false
  stopTimer()
  
  gameMode.value = 'online'
  gameModeType.value = 'classic'
  gridSize.value = 20
  wallRatio.value = 0.2
  trapRatio.value = 0.05
  blueBlockRatio.value = 0.03
  gameDuration.value = 60
  
  gameState.players = {}
  gameState.walls = []
  gameState.traps = []
  gameState.blue_blocks = []
  gameState.coins = []
  gameState.magnet_item = null
  gameState.magnet_spawn_count = 0
  gameState.game_started = false
  gameState.game_ended = false
  gameState.winner = null
  gameState.game_mode_type = 'classic'
  gameState.grid_size = 20
  gameState.wall_ratio = 0.2
  gameState.trap_ratio = 0.05
  gameState.blue_block_ratio = 0.03
  gameState.game_duration = 60
  gameState.config = {}
}

const handleCreateRoom = () => {
  if (!playerName.value.trim()) {
    errorMessage.value = '请输入玩家名称'
    return
  }
  
  if (gameMode.value === 'local' && !player2Name.value.trim()) {
    errorMessage.value = '本地模式需要输入玩家2名称'
    return
  }
  
  socket.value.emit('create_room', {
    game_mode: gameMode.value,
    game_mode_type: gameModeType.value,
    grid_size: gridSize.value,
    wall_ratio: wallRatio.value,
    trap_ratio: trapRatio.value,
    blue_block_ratio: blueBlockRatio.value,
    game_duration: gameDuration.value
  })
}

const joinCurrentRoom = () => {
  if (!playerName.value.trim()) {
    errorMessage.value = '请输入玩家名称'
    return
  }
  socket.value.emit('join_room', {
    room_id: currentRoomId.value,
    name: playerName.value.trim()
  })
}

const handleJoinRoom = () => {
  if (!playerName.value.trim()) {
    errorMessage.value = '请输入玩家名称'
    return
  }
  if (!roomId.value.trim()) {
    errorMessage.value = '请输入房间号'
    return
  }
  socket.value.emit('join_room', {
    room_id: roomId.value.trim(),
    name: playerName.value.trim()
  })
}

const handleStartGame = () => {
  if (Object.keys(gameState.players).length < 1) {
    errorMessage.value = '需要至少1个玩家'
    return
  }
  socket.value.emit('start_game', {
    room_id: currentRoomId.value
  })
}

const handleRestartGame = () => {
  socket.value.emit('restart_game', {
    room_id: currentRoomId.value
  })
}

const handleLeaveRoom = () => {
  socket.value.emit('leave_room')
}

const copyRoomId = () => {
  navigator.clipboard.writeText(currentRoomId.value)
  alert('房间号已复制')
}

const isWall = (x, y) => {
  return gameState.walls.some(w => w[0] === x && w[1] === y)
}

const isTrap = (x, y) => {
  return gameState.traps.some(t => t[0] === x && t[1] === y)
}

const isBlueBlock = (x, y) => {
  return gameState.blue_blocks.some(b => b[0] === x && b[1] === y)
}

const isCoin = (x, y) => {
  return gameState.coins.some(c => c[0] === x && c[1] === y)
}

const isMagnetItem = (x, y) => {
  if (!gameState.magnet_item) return false
  return gameState.magnet_item[0] === x && gameState.magnet_item[1] === y
}

const getPlayerStuck = (x, y) => {
  for (const [sid, player] of Object.entries(gameState.players)) {
    if (player.x === x && player.y === y && player.is_stuck) {
      return true
    }
  }
  return false
}

const getPlayerFrozen = (x, y) => {
  for (const [sid, player] of Object.entries(gameState.players)) {
    if (player.x === x && player.y === y && player.is_frozen) {
      return true
    }
  }
  return false
}

const getPlayerCaught = (x, y) => {
  for (const [sid, player] of Object.entries(gameState.players)) {
    if (player.x === x && player.y === y && player.caught) {
      return true
    }
  }
  return false
}

const getPlayerMagnetActive = (x, y) => {
  for (const [sid, player] of Object.entries(gameState.players)) {
    if (player.x === x && player.y === y && player.magnet_active) {
      return true
    }
  }
  return false
}

const getCellColor = (x, y) => {
  for (const [sid, player] of Object.entries(gameState.players)) {
    if (player.x === x && player.y === y) {
      if (player.caught) {
        return '#444444'
      }
      if (player.is_stuck) {
        return '#888888'
      }
      if (player.is_frozen) {
        return '#AAAAAA'
      }
      return player.color
    }
  }
  
  if (isWall(x, y)) {
    return '#666666'
  }
  
  if (isTrap(x, y)) {
    return '#FF0000'
  }
  
  if (isBlueBlock(x, y)) {
    return '#00BFFF'
  }
  
  return '#FFFFFF'
}

const getCellSize = () => {
  const size = gameState.grid_size
  if (size <= 15) return 28
  if (size <= 20) return 24
  if (size <= 25) return 20
  return 16
}

const getBoardStyle = () => {
  const cellSize = getCellSize()
  const size = gameState.grid_size
  return {
    gridTemplateColumns: `repeat(${size}, ${cellSize}px)`,
    gridTemplateRows: `repeat(${size}, ${cellSize}px)`
  }
}

const getCellStyle = (x, y) => {
  const color = getCellColor(x, y)
  const cellSize = getCellSize()
  return {
    backgroundColor: color,
    width: `${cellSize}px`,
    height: `${cellSize}px`,
    borderRadius: '6px',
    border: '1px solid #ddd',
    boxSizing: 'border-box',
    position: 'relative'
  }
}

const handleKeyDown = (e) => {
  if (!inRoom.value || !gameState.game_started || gameState.game_ended) {
    return
  }
  
  if (e.key === ' ' || e.code === 'Space') {
    e.preventDefault()
    socket.value.emit('use_magnet')
    return
  }
  
  const isLocalMode = gameState.config.game_mode === 'local'
  
  if (isLocalMode) {
    const key = e.key.toLowerCase()
    
    if (['w', 'a', 's', 'd'].includes(key)) {
      let direction = null
      switch(key) {
        case 'w':
          direction = 'up'
          break
        case 's':
          direction = 'down'
          break
        case 'a':
          direction = 'left'
          break
        case 'd':
          direction = 'right'
          break
      }
      if (direction) {
        e.preventDefault()
        socket.value.emit('move', { direction })
      }
    }
    
    if (['arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(key)) {
      if (socket2.value) {
        let direction = null
        switch(key) {
          case 'arrowup':
            direction = 'up'
            break
          case 'arrowdown':
            direction = 'down'
            break
          case 'arrowleft':
            direction = 'left'
            break
          case 'arrowright':
            direction = 'right'
            break
        }
        if (direction) {
          e.preventDefault()
          socket2.value.emit('move', { direction })
        }
      }
    }
  } else {
    let direction = null
    
    switch(e.key.toLowerCase()) {
      case 'arrowup':
      case 'w':
        direction = 'up'
        e.preventDefault()
        break
      case 'arrowdown':
      case 's':
        direction = 'down'
        e.preventDefault()
        break
      case 'arrowleft':
      case 'a':
        direction = 'left'
        e.preventDefault()
        break
      case 'arrowright':
      case 'd':
        direction = 'right'
        e.preventDefault()
        break
    }
    
    if (direction) {
      socket.value.emit('move', { direction })
    }
  }
}

onMounted(() => {
  socket.value = setupSocket(false)
  socket2.value = setupSocket(true)
  window.addEventListener('keydown', handleKeyDown)
})

onUnmounted(() => {
  stopTimer()
  window.removeEventListener('keydown', handleKeyDown)
  if (socket.value) {
    socket.value.disconnect()
  }
  if (socket2.value) {
    socket2.value.disconnect()
  }
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  min-height: 100vh;
}

.app {
  min-height: 100vh;
  padding: 20px;
}

.lobby {
  max-width: 500px;
  margin: 0 auto;
  background: white;
  padding: 40px;
  border-radius: 16px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.lobby h1 {
  text-align: center;
  color: #333;
  margin-bottom: 30px;
  font-size: 2.5em;
}

.error {
  background: #ffebee;
  color: #c62828;
  padding: 12px;
  border-radius: 8px;
  margin-bottom: 20px;
  text-align: center;
}

.form-group {
  margin-bottom: 20px;
}

.form-group label {
  display: block;
  margin-bottom: 8px;
  color: #555;
  font-weight: 500;
}

.form-group input {
  width: 100%;
  padding: 12px;
  border: 2px solid #ddd;
  border-radius: 8px;
  font-size: 16px;
  transition: border-color 0.3s;
}

.form-group input:focus {
  outline: none;
  border-color: #667eea;
}

.actions {
  display: flex;
  flex-direction: column;
  gap: 20px;
  align-items: center;
}

.btn {
  padding: 12px 24px;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  cursor: pointer;
  transition: all 0.3s;
  font-weight: 500;
}

.btn-primary {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
}

.btn-primary:hover {
  transform: translateY(-2px);
  box-shadow: 0 5px 15px rgba(102, 126, 234, 0.4);
}

.btn-secondary {
  background: #f0f0f0;
  color: #333;
}

.btn-secondary:hover {
  background: #e0e0e0;
}

.btn-small {
  padding: 6px 12px;
  font-size: 14px;
}

.btn-large {
  padding: 16px 40px;
  font-size: 18px;
}

.divider {
  color: #999;
  font-size: 14px;
}

.join-room {
  display: flex;
  gap: 10px;
}

.join-room input {
  width: 150px;
  padding: 10px;
  border: 2px solid #ddd;
  border-radius: 8px;
  font-size: 16px;
  text-align: center;
}

.join-room input:focus {
  outline: none;
  border-color: #764ba2;
}

.instructions {
  margin-top: 40px;
  padding: 20px;
  background: #f8f9fa;
  border-radius: 12px;
}

.instructions h3 {
  color: #333;
  margin-bottom: 15px;
}

.instructions ul {
  list-style: none;
}

.instructions li {
  padding: 8px 0;
  color: #555;
  border-bottom: 1px solid #eee;
}

.instructions li:last-child {
  border-bottom: none;
}

.game-room {
  max-width: 1100px;
  margin: 0 auto;
  background: white;
  padding: 20px;
  border-radius: 16px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 15px 20px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 12px;
  margin-bottom: 20px;
  flex-wrap: wrap;
  gap: 10px;
}

.header .label {
  color: rgba(255, 255, 255, 0.8);
  font-size: 14px;
}

.header .value {
  color: white;
  font-weight: bold;
  font-size: 18px;
}

.header .player-name {
  font-weight: bold;
  font-size: 18px;
}

.role-badge {
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 14px;
  font-weight: bold;
  margin-left: 8px;
}

.role-badge.chaser {
  background: #FF4444;
  color: white;
}

.role-badge.survivor {
  background: #44AA44;
  color: white;
}

.role-badge-small {
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: bold;
  margin-right: 4px;
}

.role-badge-small.chaser {
  background: #FF4444;
  color: white;
}

.role-badge-small.survivor {
  background: #44AA44;
  color: white;
}

.timer .value {
  color: #FFD700;
  font-size: 24px;
}

.waiting-room, .game-over {
  text-align: center;
  padding: 20px;
}

.waiting-room h2, .game-over h2 {
  color: #333;
  margin-bottom: 20px;
  font-size: 2em;
}

.mode-info {
  margin-bottom: 20px;
}

.chase-mode-info {
  background: linear-gradient(135deg, #FF6B6B 0%, #4ECDC4 100%);
  padding: 15px 25px;
  border-radius: 12px;
  display: inline-block;
}

.mode-badge {
  padding: 8px 20px;
  border-radius: 25px;
  font-size: 18px;
  font-weight: bold;
  color: white;
}

.mode-badge.chase {
  background: rgba(0, 0, 0, 0.2);
}

.mode-hint {
  color: rgba(255, 255, 255, 0.9);
  margin-top: 8px;
  font-size: 14px;
}

.winner-announcement {
  margin-bottom: 30px;
}

.winner-badge {
  padding: 20px 50px;
  border-radius: 50px;
  font-size: 28px;
  font-weight: bold;
  color: white;
  display: inline-block;
  animation: pulse 1s ease-in-out infinite;
}

.winner-badge.chaser {
  background: linear-gradient(135deg, #FF4444 0%, #CC0000 100%);
}

.winner-badge.survivor {
  background: linear-gradient(135deg, #44AA44 0%, #228822 100%);
}

.caught-badge {
  background: #FF4444;
  color: white;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: bold;
}

.chase-summary {
  background: #f8f9fa;
  padding: 15px;
  border-radius: 8px;
  margin-bottom: 20px;
  color: #666;
  font-size: 14px;
}

.qr-section {
  margin-bottom: 30px;
  padding: 20px;
  background: #f8f9fa;
  border-radius: 12px;
}

.qr-section h3 {
  color: #555;
  margin-bottom: 15px;
}

.qr-container {
  display: inline-block;
  padding: 15px;
  background: white;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

.qr-image {
  width: 150px;
  height: 150px;
  display: block;
}

.qr-hint {
  margin-top: 10px;
  color: #777;
  font-size: 14px;
}

.players-list {
  margin-bottom: 30px;
}

.players-list h3 {
  color: #555;
  margin-bottom: 15px;
}

.player-item {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 10px 20px;
  background: #f8f9fa;
  border-radius: 8px;
  margin: 8px auto;
  max-width: 250px;
}

.player-color {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  border: 2px solid #ddd;
}

.player-name {
  font-weight: 500;
  color: #333;
}

.results {
  margin-bottom: 30px;
}

.results h3 {
  color: #555;
  margin-bottom: 20px;
}

.result-item {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 15px;
  padding: 15px 25px;
  background: #f8f9fa;
  border-radius: 8px;
  margin: 10px auto;
  max-width: 400px;
}

.result-item .rank {
  font-size: 24px;
  font-weight: bold;
  color: #667eea;
  width: 50px;
}

.result-item .score {
  font-size: 20px;
  font-weight: bold;
  color: #764ba2;
  margin-left: auto;
}

.game-playing {
  display: flex;
  justify-content: center;
}

.game-container {
  display: flex;
  gap: 20px;
  align-items: flex-start;
  flex-wrap: wrap;
  justify-content: center;
}

.scoreboard {
  background: #f8f9fa;
  padding: 20px;
  border-radius: 12px;
  min-width: 200px;
}

.scoreboard h3 {
  color: #333;
  margin-bottom: 15px;
  text-align: center;
}

.score-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: white;
  border-radius: 8px;
  margin-bottom: 8px;
  flex-wrap: wrap;
}

.score-item .score {
  margin-left: auto;
  font-weight: bold;
  color: #667eea;
  font-size: 18px;
}

.status-icon {
  font-size: 14px;
  margin-left: 4px;
}

.status-icon.stuck {
  animation: blink 0.5s infinite;
}

.status-icon.frozen {
  animation: blink 0.5s infinite;
}

.status-icon.caught {
  opacity: 0.5;
}

.status-icon.magnet-active {
  animation: pulse 0.5s infinite;
}

.chase-info-panel {
  margin-top: 20px;
  padding-top: 15px;
  border-top: 1px solid #ddd;
}

.chase-info-panel h4 {
  color: #555;
  margin-bottom: 10px;
  text-align: center;
  font-size: 14px;
}

.chase-stats {
  background: white;
  padding: 10px;
  border-radius: 8px;
}

.stat-row {
  display: flex;
  justify-content: space-between;
  padding: 4px 0;
  font-size: 13px;
}

.stat-label {
  color: #666;
}

.stat-value {
  color: #333;
  font-weight: bold;
}

.stat-value.goal-met {
  color: #28a745;
}

.game-board {
  display: grid;
  gap: 1px;
  background: #ddd;
  padding: 4px;
  border-radius: 8px;
}

.cell {
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.1s;
}

.coin {
  width: 16px;
  height: 16px;
  background: linear-gradient(135deg, #FFD700 0%, #FFA500 100%);
  border-radius: 50%;
  box-shadow: 0 2px 4px rgba(255, 215, 0, 0.5);
  animation: pulse 1s ease-in-out infinite;
}

.magnet-item {
  width: 16px;
  height: 16px;
  background: linear-gradient(135deg, #4169E1 0%, #1E90FF 100%);
  border-radius: 4px;
  box-shadow: 0 2px 4px rgba(65, 105, 225, 0.5);
  animation: pulse 1s ease-in-out infinite;
  position: relative;
}

.magnet-item::after {
  content: '🧲';
  position: absolute;
  font-size: 10px;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
}

.stuck-indicator, .magnet-indicator, .frozen-indicator, .caught-indicator {
  font-size: 12px;
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
}

@keyframes pulse {
  0%, 100% {
    transform: scale(1);
    box-shadow: 0 2px 4px rgba(255, 215, 0, 0.5);
  }
  50% {
    transform: scale(1.1);
    box-shadow: 0 4px 8px rgba(255, 215, 0, 0.7);
  }
}

@keyframes blink {
  0%, 100% {
    opacity: 1;
  }
  50% {
    opacity: 0.3;
  }
}

.controls {
  background: #f8f9fa;
  padding: 20px;
  border-radius: 12px;
  min-width: 180px;
}

.controls h3 {
  color: #333;
  margin-bottom: 15px;
  text-align: center;
}

.key-binds {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
}

.key-row {
  display: flex;
  gap: 5px;
}

.key {
  width: 40px;
  height: 40px;
  background: white;
  border: 2px solid #ddd;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: bold;
  color: #555;
}

.key.space-key {
  width: 100px;
}

.hint {
  margin-top: 15px;
  color: #999;
  font-size: 14px;
  text-align: center;
}

.magnet-control {
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px solid #ddd;
  text-align: center;
}

.magnet-status, .stuck-status, .frozen-status, .caught-status {
  margin-top: 10px;
  padding: 8px;
  border-radius: 6px;
}

.has-magnet-text {
  color: #28a745;
  font-weight: bold;
}

.magnet-active-text {
  color: #17a2b8;
  font-weight: bold;
  animation: pulse 0.5s infinite;
}

.no-magnet-text {
  color: #999;
}

.stuck-text {
  color: #dc3545;
  font-weight: bold;
  animation: blink 0.5s infinite;
}

.frozen-text {
  color: #fd7e14;
  font-weight: bold;
  animation: blink 0.5s infinite;
}

.caught-text {
  color: #666;
  font-weight: bold;
}

.toggle-options {
  margin-bottom: 15px;
  text-align: center;
}

.btn-toggle {
  background: transparent;
  border: none;
  color: #667eea;
  cursor: pointer;
  font-size: 14px;
  padding: 8px 16px;
  border-radius: 8px;
  transition: background 0.3s;
}

.btn-toggle:hover {
  background: #f0f0f0;
}

.advanced-options {
  background: #f8f9fa;
  padding: 20px;
  border-radius: 12px;
  margin-bottom: 20px;
}

.radio-group {
  display: flex;
  gap: 20px;
  margin-top: 8px;
  flex-wrap: wrap;
}

.radio-label {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  color: #555;
}

.radio-label input[type="radio"] {
  width: 18px;
  height: 18px;
  cursor: pointer;
}

.select-input {
  width: 100%;
  padding: 12px;
  border: 2px solid #ddd;
  border-radius: 8px;
  font-size: 16px;
  background: white;
  cursor: pointer;
  transition: border-color 0.3s;
}

.select-input:focus {
  outline: none;
  border-color: #667eea;
}

.local-controls {
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.player-controls {
  padding: 10px;
  background: white;
  border-radius: 8px;
}

.player-controls h4 {
  color: #555;
  margin-bottom: 10px;
  font-size: 14px;
}
</style>

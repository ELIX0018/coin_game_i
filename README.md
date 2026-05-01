# 金币争夺游戏

一个在线多人金币争夺游戏，使用 Python + Vue 技术栈开发。

## 游戏简介

在一个 20×20 的像素块场地中，玩家控制各自颜色的像素块移动，收集场地中的金币获取分数。60秒后，得分最高的玩家获胜！

### 游戏规则
- 20×20 的像素块场地，像素块边角圆润，默认为白色
- 每个玩家控制一个唯一颜色的像素块
- 使用 WASD 或方向键进行上下左右移动
- 金色像素块为"金币"，玩家移动到该色块上时金币消失，分数 +1
- 场地中随机生成 20% 方块数量的"墙壁"（灰色方块），玩家无法移动到该方块上
- 60秒后游戏结束，得分高的玩家获胜
- 支持多人同时游戏，游戏状态实时同步

## 技术栈

### 后端
- Python 3
- Flask
- Flask-SocketIO
- Eventlet

### 前端
- Vue 3
- Vite
- Socket.IO Client

## 项目结构

```
coin_game/
├── backend/              # Python 后端
│   ├── app.py           # 游戏服务器主文件
│   └── requirements.txt # Python 依赖
├── frontend/             # Vue 前端
│   ├── src/
│   │   ├── App.vue      # 主应用组件
│   │   └── main.js      # 应用入口
│   ├── index.html       # HTML 入口
│   ├── package.json     # Node 依赖
│   └── vite.config.js   # Vite 配置
├── .gitignore
└── README.md
```

## 安装和运行

### 前提条件
- Python 3.8+
- Node.js 16+ 和 npm

### 步骤 1：安装后端依赖

```bash
cd backend
pip install -r requirements.txt
```

### 步骤 2：安装前端依赖

```bash
cd frontend
npm install
```

### 步骤 3：启动后端服务器

```bash
cd backend
python app.py
```

后端服务器将运行在 `http://localhost:5000`

### 步骤 4：启动前端开发服务器

打开一个新的终端窗口：

```bash
cd frontend
npm run dev
```

前端开发服务器将运行在 `http://localhost:3000`

### 步骤 5：开始游戏

1. 在浏览器中打开 `http://localhost:3000`
2. 输入你的玩家名称
3. 点击"创建房间"创建一个新游戏房间
4. （可选）其他玩家可以输入房间号加入你的房间
5. 点击"开始游戏"开始金币争夺
6. 使用 WASD 或方向键控制你的像素块移动
7. 收集金币获取分数！

## 功能特性

### 房间系统
- 创建新房间，生成 6 位房间号
- 加入已存在的房间
- 复制房间号功能
- 最多支持 8 名玩家同时游戏

### 游戏系统
- 20×20 网格场地
- 20% 随机墙壁
- 金币定时生成（每 3 秒）
- 玩家碰撞检测（不能穿越墙壁）
- 金币收集和得分系统
- 60 秒倒计时
- 游戏结束后的得分排行

### 实时同步
- 所有玩家位置实时同步
- 分数实时更新
- 金币状态实时同步
- 玩家加入/离开实时通知

## 开发说明

### 后端 API (Socket.IO 事件)

#### 客户端发送的事件
- `create_room`: 创建新房间
- `join_room`: 加入房间，参数 `{ room_id, name }`
- `start_game`: 开始游戏，参数 `{ room_id }`
- `move`: 移动玩家，参数 `{ direction }` (up/down/left/right)
- `leave_room`: 离开房间
- `get_game_state`: 获取游戏状态

#### 服务端发送的事件
- `room_created`: 房间创建成功
- `joined_room`: 成功加入房间
- `player_joined`: 有新玩家加入房间
- `player_left`: 有玩家离开房间
- `game_started`: 游戏开始
- `game_state_update`: 游戏状态更新
- `game_ended`: 游戏结束
- `left_room`: 成功离开房间
- `error`: 错误消息

### 前端组件

- **App.vue**: 主应用组件，包含所有游戏逻辑和 UI
  - 大厅界面：创建/加入房间
  - 等待界面：显示玩家列表和开始按钮
  - 游戏界面：游戏地图、分数榜、控制说明
  - 结束界面：得分排行

## 注意事项

1. 确保后端和前端服务器都在运行
2. 多人游戏时，所有玩家需要连接到同一个后端服务器
3. 游戏状态完全在服务器端处理，客户端只负责显示和输入

## 未来扩展

- 添加音效和背景音乐
- 添加更多游戏模式
- 添加玩家自定义颜色
- 添加聊天室功能
- 添加游戏历史记录
- 添加 AI 玩家

## License

MIT License

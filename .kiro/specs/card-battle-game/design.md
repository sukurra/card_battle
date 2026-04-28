# 卡牌对战原型 v4 — 设计文档

## 一、项目概述

1v1 实时卡牌竞技对战游戏。双方玩家在固定赛场内自由移动，通过走位、出牌、
召唤生物、位移换位与资源运营压制对手，将对方生命值降为 0 即获胜。

- 引擎：Python + Pygame
- 视角：2D 俯视
- 操作：双人键盘（P1: WASD + Q/E/R/F/G，P2: 方向键 + 小键盘）
- 角色生命值：3000
- 赛场尺寸：900 × 600 px

---

## 二、核心玩法循环

```
移动（消耗步数）
  └→ 调整位置 / 躲避攻击 / 调整召唤落点
出牌（消耗费用）
  ├→ 红桃咒语：直伤 / 控制 / 爆发
  ├→ 黑桃生物：召唤 / 卡位 / 站场输出
  ├→ 方片装备：护盾 / 增益 / 资源强化
  └→ 梅花战术：位移 / 换位 / 陷阱 / 场地事件
资源回复（自动）
  ├→ 费用：每 3 秒 +1，上限 10
  └→ 步数：每 1.5 秒 +1，上限 25
终局压迫（120s 后）
  └→ 双方持续掉血，强制决战
```

---

## 三、系统架构总览

```
main.py          游戏入口、主循环、字体加载、事件分发
game.py          Game 类：状态管理、卡牌效果、碰撞检测、终局逻辑
player.py        Player / Minion / Projectile / Trap / Beacon 实体
cards.py         CardDef 数据类、CARD_DEFS 卡牌库、DEFAULT_DECK
ui.py            HUD 渲染（血量/费用/步数/手牌/伙伴槽/被动装置）
```

依赖方向（单向）：`main → game → player / cards`，`main → ui → cards`


---

## 四、模块设计

### cards.py

- `CardDef`：id / name / suit / cost / cast_time / combo_discount / field_discount
- `CARD_DEFS`：全局卡牌字典，key = card_id
- `COMPANION_DEFS`：伙伴卡字典
- `PASSIVE_DEFS`：被动装置字典
- `DEFAULT_DECK`：默认 10 张普通卡组

### player.py

| 类 | 职责 |
|---|---|
| `Player` | 玩家角色：移动、出牌、状态管理、受伤 |
| `Minion` | 召唤生物：AI 追击、攻击、血条渲染 |
| `Companion` | 伙伴单位：继承 Minion，含主动技能 |
| `Projectile` | 弹丸：方向移动、边界消亡 |
| `Trap` | 陷阱：触碰检测、定身效果 |
| `Beacon` | 信标：计时消亡、换位锚点 |
| `PassiveDevice` | 被动装置：触发条件、效果、已触发标记 |

### game.py

- `Game.reset()`：初始化所有实体与列表
- `Game.update(dt, events)`：主帧更新，顺序：资源 → 移动 → 施法 → 出牌 → 弹丸 → 陷阱 → 生物 → 信标 → 被动 → 终局 → 胜负
- `Game._apply_card_effect(card_id, caster)`：按 card_id 分发效果
- `Game._check_projectile_hits()`：弹丸 × 目标碰撞
- `Game._check_trap_hits()`：陷阱 × 玩家碰撞
- `Game._update_doom(dt)`：终局掉血三阶段

### ui.py

- `draw_hud(surface, game, font, font_small, arena_h)`：整体 HUD 入口
- `_draw_player_hud(...)`：单侧 HUD：HP / 护盾 / 费用 / 步数 / 手牌 / 伙伴槽 / 被动装置
- `draw_winner(surface, winner, font_big)`：胜负覆盖层


---

## 五、核心数据结构

### Player 关键属性

```python
# 基础
hp: float          # 当前生命，上限 3000
mana: float        # 当前费用，上限 10，开局 3
steps: float       # 当前步数，上限 25，开局 20

# 状态
shield: int        # 当前护盾值
shield_timer: float
slow_ratio: float  # 减速比例 0.0~1.0
slow_timer: float
burn_mark_timer: float   # 灼印剩余时间（>0 = 有灼印）
frozen_timer: float
hit_flash_timer: float

# 手牌 / 施法
hand: list[str]    # 最多 5 张 card_id
deck: list[str]    # 剩余牌库
casting: str|None  # 施法中的 card_id
cast_timer: float

# 伙伴系统
companion_slots: list[dict]   # 3 个槽，含 card_id / unlocked / used
active_companion: Companion|None
companion_cooldown: float     # 公共冷却倒计时

# 被动装置
passive_devices: list[PassiveDevice]   # 最多 5 个

# 减费状态
combo_count: int          # 本连段已出牌数
amplifier_timer: float    # 回路增幅器剩余时间
```

### CardDef

```python
id: str
name: str
suit: str          # ♥ ♠ ♦ ♣
cost: int          # 1 / 2 / 3
cast_time: float   # 0 = 瞬发
combo_discount: bool   # 连携减费
field_discount: bool   # 站场减费
```

### PassiveDevice

```python
id: str
name: str
triggered: bool
trigger_fn: Callable[[Player, Game], bool]   # 触发条件
effect_fn:  Callable[[Player, Game], None]   # 触发效果
```

---

## 六、系统交互关系

```
出牌流程
  KEYDOWN → Player.play_card(slot)
    ├→ 费用检查（含减费：连携 / 站场 / 增幅器）
    ├→ cast_time > 0 → 进入施法前摇
    └→ cast_time = 0 → 直接 Game._apply_card_effect()

施法完成
  Player.update_cast(dt) → 返回 card_id
    └→ Game._apply_card_effect(card_id, player)

伤害流程
  target.take_damage(amount, is_heart)
    ├→ 灼印检查（is_heart + burn_mark_timer > 0 → +60，消耗灼印）
    ├→ 护盾吸收
    └→ hp 扣减 → alive 判断

被动装置检查（每帧）
  for device in player.passive_devices:
    if not device.triggered and device.trigger_fn(player, game):
        device.effect_fn(player, game)
        device.triggered = True

伙伴召唤流程
  KEYDOWN (Z/X/C 或 KP7/8/9)
    ├→ 槽位已解锁 + 未使用 + 无场上伙伴 + 公共冷却=0
    └→ 生成 Companion → player.active_companion
  伙伴死亡 → companion_cooldown = 10.0

信标换位流程（♣10 预设王车）
  无信标 → 在当前位置放置 Beacon（8 秒）
  有信标 → 玩家坐标 ↔ 信标坐标，销毁信标
```

---

## 七、伙伴解锁时间表

| 槽位 | 解锁时间 | 按键 P1 | 按键 P2 |
|------|---------|---------|---------|
| 槽 1 | 20 秒   | Z       | KP7     |
| 槽 2 | 50 秒   | X       | KP8     |
| 槽 3 | 90 秒   | C       | KP9     |

场上同时最多 1 个伙伴；退场后公共冷却 10 秒。

---

## 八、终局压迫数值

| 触发时间 | 伤害 / 次 | 间隔 |
|---------|----------|------|
| 120 秒  | 80       | 6 秒 |
| 150 秒  | 120      | 5 秒 |
| 180 秒  | 180      | 4 秒 |

---

## 九、原型阶段实现优先级

| 优先级 | 系统 |
|--------|------|
| 高     | 状态系统（护盾 / 减速 / 灼印）、新卡牌池（10 张扩充）、信标 |
| 中     | 伙伴系统、被动装置系统 |
| 低     | 视觉反馈（闪白 / 脉冲 / 消散）、减费机制、构筑选择界面 |

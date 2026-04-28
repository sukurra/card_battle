# 实现计划

## 任务列表

- [x] 1. 移除按键触发的普通攻击逻辑
  - [x] 1.1 删除 `game.py` 中 `update()` 事件循环里 `pygame.K_v` 和 `pygame.K_KP0` 的按键监听分支
  - [x] 1.2 删除 `player.py` 中 `Player.__init__` 里的 `atk_cooldown`、`_atk_key` 属性初始化
  - [x] 1.3 删除 `player.py` 中 `update_resources()` 里的 `atk_cooldown` 倒计时逻辑
  - [x] 1.4 删除 `game.py` 中的 `ATK_COOLDOWN` 常量
  - 依赖：无

- [x] 2. 实现每帧自动攻击检测
  - [x] 2.1 在 `game.py` 的 `_do_basic_attack()` 方法中移除冷却判断（`if attacker.atk_cooldown > 0: return`）和冷却赋值（`attacker.atk_cooldown = ATK_COOLDOWN`）
  - [x] 2.2 在 `game.py` 的 `update()` 中，将 `_do_basic_attack` 改为每帧主动调用（替代原来的按键触发），在移动处理之后、弹丸更新之前调用 `self._do_basic_attack(self.p1)` 和 `self._do_basic_attack(self.p2)`
  - 依赖：任务 1

- [x] 3. 更新攻击范围视觉反馈
  - [x] 3.1 修改 `game.py` 的 `draw()` 方法，移除原来"冷却结束时才显示"的条件判断，改为始终渲染攻击范围圆圈
  - [x] 3.2 在渲染时检测范围内是否有敌方目标：有目标时用淡红色（255, 80, 80, 25），无目标时用白色（255, 255, 255, 18）
  - 依赖：任务 1

- [x] 4. 为咒语卡添加 `aoe` 属性
  - [x] 4.1 在 `cards.py` 的 `CardDef` 数据类中添加 `aoe: bool = False` 字段
  - [x] 4.2 将 `heart_5`（熔心爆点）的 `aoe` 设为 `True`，其余红桃咒语保持默认 `False`
  - 依赖：无

- [x] 5. 重构 `_deal_heart_dmg` 支持 AOE 模式
  - [x] 5.1 修改 `game.py` 中的 `_deal_heart_dmg(caster, target, amount)` 签名，增加 `aoe: bool = False` 参数
  - [x] 5.2 当 `aoe=True` 时，在对 `target`（敌方玩家）造成伤害后，遍历 `opponent.minions` 和 `opponent.active_companion` 各自造成相同伤害
  - [x] 5.3 修改 `heart_5` 的处理逻辑，改为调用 `self._deal_heart_dmg(caster, opponent, 220, aoe=True)`，删除原有的手动循环代码
  - 依赖：任务 4

- [x] 6. 验证反击棱镜与自动攻击的交互
  - [x] 6.1 确认 `_do_basic_attack` 中的反击棱镜触发逻辑（`counter_timer` 检测和 `_counter_pending` 设置）在自动触发模式下仍然正确工作
  - [x] 6.2 确认 `next_dmg_bonus` 的消耗逻辑在自动攻击中仍然生效
  - 依赖：任务 2

- [x] 7. 回归测试
  - [x] 7.1 运行 `card_battle/test_properties.py` 确认现有属性测试全部通过
  - [x] 7.2 手动验证：玩家靠近敌方生物时自动造成伤害，生物血量正确减少
  - [x] 7.3 手动验证：`heart_5` 施放后对手玩家和所有生物均受到 220 伤害
  - [x] 7.4 手动验证：其他红桃咒语（如 `heart_3`）只对对手玩家造成伤害，不影响生物
  - 依赖：任务 1、2、3、4、5、6

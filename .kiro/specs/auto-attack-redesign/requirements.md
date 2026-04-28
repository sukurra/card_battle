# 需求文档

## 简介

本功能对卡牌对战游戏的普通攻击机制进行重新设计，并调整咒语伤害范围逻辑。

核心变更有两点：
1. **普通攻击自动化**：将原来需要按键触发的普通攻击改为自动触发，玩家靠近敌方玩家或敌方生物（约 80px）时自动造成伤害，无冷却时间。主要目的是让玩家能主动打死召唤生物，避免生物持续对玩家造成伤害而玩家无法反击。
2. **咒语伤害模式区分**：红桃咒语区分"直接攻击对手"和"范围伤害"两种模式，范围伤害同时命中对手及其场上所有生物，直接攻击只命中对手本体。

---

## 词汇表

- **Auto_Attack_System**：自动攻击系统，负责检测距离并自动触发近战伤害
- **Player**：玩家角色实体，具有位置、生命值、碰撞半径等属性
- **Minion**：召唤生物，由玩家通过黑桃卡召唤，有独立生命值，会自动追击并攻击敌方玩家
- **Companion**：伙伴单位，继承自 Minion，通过伙伴槽召唤
- **Spell_System**：咒语系统，处理红桃卡的伤害分发逻辑
- **ATK_RANGE**：普通攻击触发距离，当前值为 80px
- **ATK_DAMAGE**：普通攻击单次伤害值
- **Direct_Spell**：直接攻击型咒语，只对敌方玩家本体造成伤害
- **AOE_Spell**：范围伤害型咒语，对敌方玩家及其所有场上生物（含伙伴）造成伤害
- **DMG_NORMAL**：普通伤害类型，用于普通攻击
- **DMG_HEART**：红桃咒语伤害类型

---

## 需求

### 需求 1：普通攻击自动触发

**用户故事：** 作为玩家，我希望靠近敌方目标时自动发起近战攻击，这样我可以专注于走位和出牌，而不需要额外按键来打死生物。

#### 验收标准

1. WHEN 玩家与敌方玩家的距离小于等于 ATK_RANGE，THE Auto_Attack_System SHALL 自动对敌方玩家造成 ATK_DAMAGE 点 DMG_NORMAL 伤害
2. WHEN 玩家与任意敌方 Minion 的距离小于等于 ATK_RANGE，THE Auto_Attack_System SHALL 自动对该 Minion 造成 ATK_DAMAGE 点 DMG_NORMAL 伤害
3. WHEN 玩家与敌方 Companion 的距离小于等于 ATK_RANGE，THE Auto_Attack_System SHALL 自动对该 Companion 造成 ATK_DAMAGE 点 DMG_NORMAL 伤害
4. THE Auto_Attack_System SHALL 在每帧更新时检测距离并触发攻击，不依赖任何按键输入
5. THE Auto_Attack_System SHALL 移除原有的按键触发逻辑（pygame.K_v 和 pygame.K_KP0）
6. WHEN 玩家同时处于敌方玩家和多个敌方 Minion 的攻击范围内，THE Auto_Attack_System SHALL 对所有处于范围内的目标各自独立造成伤害

### 需求 2：普通攻击无冷却

**用户故事：** 作为玩家，我希望普通攻击没有冷却时间，这样只要我保持在攻击范围内就能持续输出，让生物不能无限对我造成伤害。

#### 验收标准

1. THE Auto_Attack_System SHALL 在每次攻击后不设置任何冷却计时器
2. WHILE 玩家持续处于目标的 ATK_RANGE 范围内，THE Auto_Attack_System SHALL 每帧持续对目标造成伤害
3. THE Player SHALL 移除 atk_cooldown 属性及相关冷却逻辑
4. THE Auto_Attack_System SHALL 移除 ATK_COOLDOWN 常量

### 需求 3：普通攻击视觉反馈保留

**用户故事：** 作为玩家，我希望能看到攻击范围提示，这样我能判断自己是否处于攻击距离内。

#### 验收标准

1. THE Auto_Attack_System SHALL 始终在玩家周围渲染半径为 ATK_RANGE 的半透明攻击范围圆圈（不再依赖冷却状态显示）
2. WHEN 玩家处于攻击范围内有敌方目标，THE Auto_Attack_System SHALL 将范围圆圈颜色调整为更明显的提示色（如淡红色）
3. WHEN 玩家攻击范围内没有敌方目标，THE Auto_Attack_System SHALL 将范围圆圈显示为低透明度白色

### 需求 4：咒语伤害模式区分

**用户故事：** 作为游戏设计者，我希望红桃咒语明确区分"直接攻击对手"和"范围伤害"两种模式，这样每张牌的战术定位更清晰，玩家能做出有意义的选择。

#### 验收标准

1. THE Spell_System SHALL 为每张红桃咒语卡定义 `aoe` 属性（布尔值），标记该咒语是否为范围伤害
2. WHEN 一张 AOE_Spell 被施放，THE Spell_System SHALL 对敌方玩家造成指定伤害
3. WHEN 一张 AOE_Spell 被施放，THE Spell_System SHALL 同时对敌方所有存活 Minion 造成相同伤害
4. WHEN 一张 AOE_Spell 被施放且敌方 Companion 存活，THE Spell_System SHALL 同时对敌方 Companion 造成相同伤害
5. WHEN 一张 Direct_Spell 被施放，THE Spell_System SHALL 只对敌方玩家本体造成伤害，不影响敌方生物
6. THE Spell_System SHALL 提供统一的 `_deal_heart_dmg` 接口，接受 `aoe` 参数控制伤害模式
7. IF 一张咒语的 `aoe` 属性未定义，THEN THE Spell_System SHALL 默认按 Direct_Spell 处理

### 需求 5：现有 AOE 咒语迁移

**用户故事：** 作为开发者，我希望现有已实现 AOE 效果的咒语（如熔心爆点）迁移到新的统一接口，避免重复代码。

#### 验收标准

1. THE Spell_System SHALL 将 `heart_5`（熔心爆点）标记为 AOE_Spell，并通过统一接口处理其范围伤害
2. THE Spell_System SHALL 将其余红桃咒语（`fire_needle` 除外，它是弹丸型）标记为 Direct_Spell
3. WHEN `heart_5` 通过新接口施放，THE Spell_System SHALL 产生与原实现等价的伤害效果（对手 + 所有生物 + 伙伴各受 220 伤害）
4. THE Spell_System SHALL 移除 `heart_5` 原有的手动循环生物伤害代码，改用统一接口

### 需求 6：普通攻击与反击棱镜交互保留

**用户故事：** 作为玩家，我希望自动普通攻击仍然能触发反击棱镜等现有机制，这样装备的战术价值不受影响。

#### 验收标准

1. WHEN Auto_Attack_System 对持有反击棱镜（counter_timer > 0）的敌方玩家造成伤害，THE Auto_Attack_System SHALL 触发反击棱镜效果（设置 _counter_pending = True，清零 counter_timer）
2. THE Auto_Attack_System SHALL 保留对 next_dmg_bonus 的消耗逻辑（攻击时叠加并清零）

# Bugfix Requirements Document

## Introduction

`ui.py` 的 `_draw_player_hud()` 函数中引用了 `player.atk_cooldown` 属性，但 `Player` 类从未定义该字段。`atk_cooldown` 概念仅存在于 `Minion` / `Companion` 上，玩家本身没有普攻冷却机制。这是一次 UI 代码与 Player 模型不一致导致的字段残留，会在运行时抛出 `AttributeError`，使 HUD 无法正常渲染。修复方案是移除 HUD 中对 `player.atk_cooldown` 的读取，同时保留其余所有 HUD 元素的正常显示。

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN `_draw_player_hud()` 被调用且 `player` 为 `Player` 实例 THEN 系统抛出 `AttributeError: 'Player' object has no attribute 'atk_cooldown'`，HUD 渲染中断

1.2 WHEN HUD 尝试渲染普攻冷却文本行 THEN 系统因访问不存在的字段而崩溃，导致整帧画面无法完成绘制

### Expected Behavior (Correct)

2.1 WHEN `_draw_player_hud()` 被调用且 `player` 为 `Player` 实例 THEN 系统 SHALL 不访问 `player.atk_cooldown`，不抛出任何异常

2.2 WHEN HUD 渲染普攻区域 THEN 系统 SHALL 移除该冷却文本行（或以不依赖 `player.atk_cooldown` 的方式替代），使 HUD 正常完成渲染

### Unchanged Behavior (Regression Prevention)

3.1 WHEN HUD 渲染血量、费用、步数信息 THEN 系统 SHALL CONTINUE TO 正确显示这些字段

3.2 WHEN HUD 渲染手牌列表 THEN 系统 SHALL CONTINUE TO 正确显示所有手牌及其费用、花色、按键提示

3.3 WHEN HUD 渲染伙伴槽 THEN 系统 SHALL CONTINUE TO 正确显示已解锁/未解锁/已使用状态

3.4 WHEN HUD 渲染被动装置列表 THEN 系统 SHALL CONTINUE TO 正确显示所有被动装置名称及触发状态

3.5 WHEN HUD 渲染施法进度提示 THEN 系统 SHALL CONTINUE TO 在玩家施法时正确显示施法中文本

3.6 WHEN `Minion` 或 `Companion` 实例访问 `attack_cooldown` THEN 系统 SHALL CONTINUE TO 正常读写该字段，不受本次修复影响

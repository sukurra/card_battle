# HUD ATK Cooldown Field Fix — Bugfix Design

## Overview

`ui.py` 的 `_draw_player_hud()` 函数在渲染普攻冷却文本时访问了 `player.atk_cooldown`，但 `Player` 类从未定义该字段（`atk_cooldown` 仅存在于 `Minion`/`Companion`）。运行时会抛出 `AttributeError`，导致整帧 HUD 渲染中断。

修复方案：直接删除 `_draw_player_hud()` 中读取 `player.atk_cooldown` 的代码块（约 7 行），不引入任何新字段或替代逻辑。

## Glossary

- **Bug_Condition (C)**: `_draw_player_hud()` 被调用时执行到访问 `player.atk_cooldown` 的代码路径
- **Property (P)**: `_draw_player_hud()` 完整执行，不抛出任何异常，HUD 正常渲染
- **Preservation**: 除普攻冷却文本行外，其余所有 HUD 元素（血量、费用、步数、手牌、施法提示、伙伴槽、被动装置）的渲染行为保持不变
- **`_draw_player_hud()`**: `card_battle/ui.py` 中负责渲染单个玩家 HUD 的函数
- **`atk_cooldown`**: 仅在 `Minion`/`Companion` 上存在的攻击冷却计时器字段，`Player` 类从未定义

## Bug Details

### Bug Condition

当 `_draw_player_hud()` 执行到普攻冷却文本渲染块时，Python 解释器尝试读取 `player.atk_cooldown`，而 `Player` 实例没有该属性，立即抛出 `AttributeError`。

**Formal Specification:**
```
FUNCTION isBugCondition(player)
  INPUT: player — 传入 _draw_player_hud() 的对象
  OUTPUT: boolean

  RETURN NOT hasattr(player, 'atk_cooldown')
         AND _draw_player_hud 代码中存在 player.atk_cooldown 的访问
END FUNCTION
```

### Examples

- `_draw_player_hud(surface, game.p1, ...)` → `AttributeError: 'Player' object has no attribute 'atk_cooldown'`，HUD 渲染中断
- `_draw_player_hud(surface, game.p2, ...)` → 同上，P2 HUD 也无法渲染
- `Minion` 实例访问 `attack_cooldown` → 正常，不受影响（字段名也不同）
- 修复后调用 `_draw_player_hud(surface, game.p1, ...)` → 正常完成，无异常

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- 血量、护盾、费用条、步数条的渲染逻辑保持不变
- 手牌列表（花色、费用、牌名、按键提示）的渲染逻辑保持不变
- 施法进度提示（`player.casting`）的渲染逻辑保持不变
- 伙伴槽（已解锁/未解锁/已使用状态）的渲染逻辑保持不变
- 被动装置列表的渲染逻辑保持不变
- `Minion`/`Companion` 的 `attack_cooldown` 字段读写不受影响

**Scope:**
所有不涉及 `player.atk_cooldown` 访问的代码路径均不受本次修复影响。

## Hypothesized Root Cause

1. **字段残留**: 开发过程中曾计划为 `Player` 添加普攻冷却机制，HUD 代码提前写入了对应渲染逻辑，但最终 `Player` 类未实现该字段，形成悬空引用

2. **模型不一致**: `atk_cooldown` 概念仅在 `Minion`/`Companion` 中实现（字段名为 `attack_cooldown`），`Player` 的攻击机制与生物不同，不需要此字段

3. **缺少运行时验证**: HUD 渲染代码未使用 `hasattr()` 或 `getattr(..., default)` 做防御性访问，导致字段缺失直接崩溃

## Correctness Properties

Property 1: Bug Condition — HUD 渲染不访问不存在的字段

_For any_ `Player` 实例传入 `_draw_player_hud()`，修复后的函数 SHALL 完整执行而不抛出 `AttributeError`，HUD 正常渲染完成。

**Validates: Requirements 2.1, 2.2**

Property 2: Preservation — 其余 HUD 元素渲染行为不变

_For any_ `Player` 实例传入 `_draw_player_hud()`，修复后的函数 SHALL 对血量、费用、步数、手牌、施法提示、伙伴槽、被动装置的渲染结果与原函数（假设不崩溃）完全一致。

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6**

## Fix Implementation

### Changes Required

**File**: `card_battle/ui.py`

**Function**: `_draw_player_hud()`

**Specific Changes**:

1. **删除普攻冷却文本块**: 移除以下约 7 行代码：
   ```python
   # 普通攻击冷却提示
   atk_key = "V" if player.id == 1 else "KP0"
   if player.atk_cooldown > 0:
       atk_text = font_small.render(f"普攻 {atk_key} ({player.atk_cooldown:.1f}s)", True, (160, 160, 160))
   else:
       atk_text = font_small.render(f"普攻 {atk_key} [就绪]", True, (180, 220, 120))
   if align_left:
       surface.blit(atk_text, (x, y + card_h + 18))
   else:
       surface.blit(atk_text, (x - atk_text.get_width(), y + card_h + 18))
   ```

2. **不引入替代逻辑**: 无需添加任何新字段或替代渲染，直接删除即可

3. **不修改其他代码**: `Player`、`Minion`、`Companion` 类均无需改动

## Testing Strategy

### Validation Approach

两阶段策略：先在未修复代码上运行探索性测试，确认 bug 的根因；再验证修复后 HUD 正常渲染且其余行为不变。

### Exploratory Bug Condition Checking

**Goal**: 在未修复代码上触发 `AttributeError`，确认根因是 `player.atk_cooldown` 不存在。

**Test Plan**: 直接调用 `_draw_player_hud()`，传入 `Player` 实例，断言不抛出异常。在未修复代码上运行，预期失败并看到 `AttributeError`。

**Test Cases**:
1. **P1 HUD 渲染测试**: 调用 `_draw_player_hud(surface, p1, ...)` → 预期在未修复代码上抛出 `AttributeError`
2. **P2 HUD 渲染测试**: 调用 `_draw_player_hud(surface, p2, ...)` → 同上
3. **最小 Player 实例测试**: 使用最小化 `Player` 对象调用，确认错误来源是 `atk_cooldown` 而非其他字段
4. **hasattr 验证**: 断言 `hasattr(player, 'atk_cooldown') is False`，确认字段确实不存在

**Expected Counterexamples**:
- `AttributeError: 'Player' object has no attribute 'atk_cooldown'`
- 根因：`_draw_player_hud()` 第 ~100 行直接访问 `player.atk_cooldown`，无防御性检查

### Fix Checking

**Goal**: 验证修复后，所有 `Player` 实例传入 `_draw_player_hud()` 均不抛出异常。

**Pseudocode:**
```
FOR ALL player WHERE isBugCondition(player) DO
  result := _draw_player_hud_fixed(surface, player, ...)
  ASSERT no AttributeError raised
  ASSERT HUD rendering completed normally
END FOR
```

### Preservation Checking

**Goal**: 验证修复后，其余 HUD 元素的渲染调用序列与原函数一致。

**Pseudocode:**
```
FOR ALL player WHERE NOT isBugCondition(player) DO
  -- isBugCondition 为 false 意味着 player 有 atk_cooldown（如 Minion）
  -- 但实际上所有 Player 实例都满足 bug condition，
  -- 因此 preservation 通过检查其余渲染元素来验证
  calls_original := record_render_calls(_draw_player_hud_original, player)
  calls_fixed    := record_render_calls(_draw_player_hud_fixed, player)
  ASSERT calls_original - {atk_cooldown_lines} == calls_fixed
END FOR
```

**Testing Approach**: 使用 mock 记录 `surface.blit` 调用次数和参数，对比修复前后（跳过崩溃行）的渲染调用，确认其余元素完全一致。

**Test Cases**:
1. **血量/费用/步数渲染保留**: 验证修复后这三个条目的 `blit` 调用仍然存在
2. **手牌渲染保留**: 验证 5 张手牌的渲染调用数量和内容不变
3. **施法提示保留**: 在 `player.casting` 非空时，验证施法文本仍然渲染
4. **伙伴槽保留**: 验证 3 个伙伴槽的渲染调用不变
5. **被动装置保留**: 验证被动装置列表渲染不变

### Unit Tests

- 测试 `_draw_player_hud()` 对 `Player` 实例不抛出异常（修复后）
- 测试 `Player` 实例确实没有 `atk_cooldown` 属性
- 测试修复后 `surface.blit` 被调用（HUD 有内容渲染）

### Property-Based Tests

- 生成随机 `Player` 状态（随机血量、费用、步数、手牌），验证 `_draw_player_hud()` 始终不抛出异常
- 生成随机 `Player` 状态，验证 `blit` 调用次数在合理范围内（HUD 元素数量稳定）
- 验证对任意 `Player` 实例，`hasattr(player, 'atk_cooldown')` 始终为 `False`

### Integration Tests

- 测试完整 `draw_hud()` 调用（含 P1 + P2）不抛出异常
- 测试游戏主循环中 HUD 渲染帧不崩溃
- 测试 `Minion`/`Companion` 的 `attack_cooldown` 字段在修复后仍可正常读写

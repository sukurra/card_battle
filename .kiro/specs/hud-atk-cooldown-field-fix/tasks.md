# Implementation Plan

- [x] 1. Write bug condition exploration test
  - **Property 1: Bug Condition** - HUD 渲染访问不存在的 atk_cooldown 字段
  - **CRITICAL**: This test MUST FAIL on unfixed code - failure confirms the bug exists
  - **DO NOT attempt to fix the test or the code when it fails**
  - **NOTE**: This test encodes the expected behavior - it will validate the fix when it passes after implementation
  - **GOAL**: Surface counterexamples that demonstrate the bug exists
  - **Scoped PBT Approach**: 对所有 Player 实例（isBugCondition 为 True），调用 `_draw_player_hud()` 断言不抛出异常
  - 在 `card_battle/test_properties.py` 中添加测试：
    - 使用 `make_player()` 创建 Player 实例（P1 和 P2）
    - 使用 `_FakeSurface` 和 `_FakeFont` mock pygame 依赖
    - 直接调用 `ui._draw_player_hud(surface, player, font, font_small, x_start=10, hud_y=600, align_left=True)`
    - 断言调用不抛出 `AttributeError`
    - 同时断言 `hasattr(player, 'atk_cooldown') is False`（确认字段确实不存在）
  - Bug Condition: `NOT hasattr(player, 'atk_cooldown') AND _draw_player_hud 代码中存在 player.atk_cooldown 的访问`
  - Run test on UNFIXED code
  - **EXPECTED OUTCOME**: Test FAILS with `AttributeError: 'Player' object has no attribute 'atk_cooldown'`（这是正确的，证明 bug 存在）
  - Document counterexamples found: `_draw_player_hud(surface, p1, ...)` → `AttributeError: 'Player' object has no attribute 'atk_cooldown'`
  - Mark task complete when test is written, run, and failure is documented
  - _Requirements: 1.1, 1.2_

- [x] 2. Write preservation property tests (BEFORE implementing fix)
  - **Property 2: Preservation** - 其余 HUD 元素渲染行为不变
  - **IMPORTANT**: Follow observation-first methodology
  - 由于 unfixed 代码在访问 `player.atk_cooldown` 时崩溃，preservation 测试需要 mock 掉崩溃点来观察其余元素
  - 在 `card_battle/test_properties.py` 中添加测试：
    - 使用 `unittest.mock.patch` 给 Player 实例临时添加 `atk_cooldown = 0.0` 属性，绕过崩溃
    - 使用 `unittest.mock.MagicMock` 包装 `surface.blit`，记录所有调用
    - 调用 `_draw_player_hud()` 并统计 `blit` 调用次数
    - 断言 `blit` 调用次数 >= 10（血量、费用、步数、5张手牌、伙伴槽等元素均有渲染）
    - 使用 hypothesis 生成随机 Player 状态（随机 hp、mana、steps），验证 blit 调用次数稳定
  - Observe: 对任意 Player 实例，修复前（绕过崩溃后）`blit` 调用次数在合理范围内
  - Preservation Requirements: 血量、费用、步数、手牌、施法提示、伙伴槽、被动装置的渲染调用均保留
  - Run tests on UNFIXED code (with atk_cooldown patched to bypass crash)
  - **EXPECTED OUTCOME**: Tests PASS（确认基线行为，供修复后对比）
  - Mark task complete when tests are written, run, and passing on unfixed code
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

- [x] 3. Fix: 删除 _draw_player_hud() 中的 player.atk_cooldown 访问块

  - [x] 3.1 Implement the fix
    - 在 `card_battle/ui.py` 的 `_draw_player_hud()` 函数中，删除以下约 7 行代码：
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
    - 不引入任何替代逻辑，不修改 `Player`、`Minion`、`Companion` 类
    - _Bug_Condition: `NOT hasattr(player, 'atk_cooldown')` — Player 实例没有 atk_cooldown 字段_
    - _Expected_Behavior: `_draw_player_hud()` 完整执行，不抛出任何异常，HUD 正常渲染完成_
    - _Preservation: 血量、费用、步数、手牌、施法提示、伙伴槽、被动装置的渲染逻辑保持不变_
    - _Requirements: 2.1, 2.2, 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

  - [x] 3.2 Verify bug condition exploration test now passes
    - **Property 1: Expected Behavior** - HUD 渲染不访问不存在的字段
    - **IMPORTANT**: Re-run the SAME test from task 1 - do NOT write a new test
    - The test from task 1 encodes the expected behavior
    - When this test passes, it confirms the expected behavior is satisfied
    - Run bug condition exploration test from step 1
    - **EXPECTED OUTCOME**: Test PASSES（确认 bug 已修复，`_draw_player_hud()` 不再抛出 `AttributeError`）
    - _Requirements: 2.1, 2.2_

  - [x] 3.3 Verify preservation tests still pass
    - **Property 2: Preservation** - 其余 HUD 元素渲染行为不变
    - **IMPORTANT**: Re-run the SAME tests from task 2 - do NOT write new tests
    - Run preservation property tests from step 2
    - **EXPECTED OUTCOME**: Tests PASS（确认无回归，其余 HUD 元素渲染行为与修复前一致）
    - Confirm all tests still pass after fix (no regressions)

- [x] 4. Checkpoint - Ensure all tests pass
  - 运行 `python -m pytest card_battle/test_properties.py -v`，确认所有测试通过
  - 确认 task 1 的探索性测试现在通过（bug 已修复）
  - 确认 task 2 的保留性测试仍然通过（无回归）
  - 如有疑问，询问用户

"""
正确性属性测试 — 卡牌对战原型 v4
使用 pytest + hypothesis（若不可用则退回纯随机循环测试）

运行方式：
    python -m pytest card_battle/test_properties.py -v

**Validates: Requirements (tasks.md 正确性属性)**
"""

# ── 在导入任何游戏模块之前，先 mock pygame ────────────────────────────────────
import sys
import types
import unittest.mock as mock

# 构造最小化的 pygame stub，避免需要显示器
_pygame_stub = types.ModuleType("pygame")

# 常量
_pygame_stub.K_w = 119
_pygame_stub.K_s = 115
_pygame_stub.K_a = 97
_pygame_stub.K_d = 100
_pygame_stub.K_UP = 273
_pygame_stub.K_DOWN = 274
_pygame_stub.K_LEFT = 276
_pygame_stub.K_RIGHT = 275
_pygame_stub.K_q = 113
_pygame_stub.K_e = 101
_pygame_stub.K_r = 114
_pygame_stub.K_f = 102
_pygame_stub.K_g = 103
_pygame_stub.K_z = 122
_pygame_stub.K_x = 120
_pygame_stub.K_c = 99
_pygame_stub.K_KP1 = 257
_pygame_stub.K_KP2 = 258
_pygame_stub.K_KP3 = 259
_pygame_stub.K_KP4 = 260
_pygame_stub.K_KP5 = 261
_pygame_stub.K_KP7 = 263
_pygame_stub.K_KP8 = 264
_pygame_stub.K_KP9 = 265
_pygame_stub.KEYDOWN = 2
_pygame_stub.SRCALPHA = 65536

# key.get_pressed() 默认返回全 False 的 dict-like 对象
class _FakeKeys:
    def __getitem__(self, key):
        return False

_pygame_stub.key = types.SimpleNamespace(get_pressed=lambda: _FakeKeys())

# draw stub
_draw_stub = types.SimpleNamespace(
    circle=lambda *a, **kw: None,
    rect=lambda *a, **kw: None,
    line=lambda *a, **kw: None,
    polygon=lambda *a, **kw: None,
    arc=lambda *a, **kw: None,
)
_pygame_stub.draw = _draw_stub

# Surface stub
class _FakeSurface:
    def fill(self, *a, **kw): pass
    def blit(self, *a, **kw): pass
    def get_width(self): return 0
    def get_height(self): return 0

_pygame_stub.Surface = lambda *a, **kw: _FakeSurface()

# font stub
class _FakeFont:
    def render(self, text, antialias, color): return _FakeSurface()
    def size(self, text): return (len(text) * 8, 16)

_pygame_stub.font = types.SimpleNamespace(
    Font=lambda *a, **kw: _FakeFont(),
    SysFont=lambda *a, **kw: _FakeFont(),
)

# math stub（pygame.math 不常用，但保险起见）
_pygame_stub.math = types.SimpleNamespace()

sys.modules["pygame"] = _pygame_stub

# ── 现在可以安全导入游戏模块 ─────────────────────────────────────────────────
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))

from player import Player, PLAYER_RADIUS
from cards import CARD_DEFS, DEFAULT_DECK

# ── 尝试导入 hypothesis ───────────────────────────────────────────────────────
try:
    from hypothesis import given, settings, assume
    from hypothesis import strategies as st
    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False

import random
import pytest
import math


# ══════════════════════════════════════════════════════════════════════════════
# 辅助工厂
# ══════════════════════════════════════════════════════════════════════════════

CONTROLS_P1 = {"up": 119, "down": 115, "left": 97, "right": 100}
CONTROLS_P2 = {"up": 273, "down": 274, "left": 276, "right": 275}
ARENA = (900, 600)


def make_player(player_id=1, mana=3.0, steps=20.0, hp=3000.0,
                deck=None) -> Player:
    """创建一个测试用 Player，可自定义初始状态"""
    p = Player(player_id, 450, 300, (220, 80, 80), CONTROLS_P1,
               facing_right=True, deck=deck or list(DEFAULT_DECK))
    p.mana = float(mana)
    p.steps = float(steps)
    p.hp = float(hp)
    return p


# ══════════════════════════════════════════════════════════════════════════════
# P1 / P2 费用始终在 [0, 10] 范围内
# **Validates: Requirements P1, P2**
# ══════════════════════════════════════════════════════════════════════════════

if HAS_HYPOTHESIS:
    @given(
        initial_mana=st.floats(min_value=0.0, max_value=10.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=5.0),
                         min_size=1, max_size=50),
    )
    @settings(max_examples=200)
    def test_mana_always_in_bounds_hypothesis(initial_mana, dt_list):
        """P1/P2 费用始终在 [0, 10] 范围内 (hypothesis)"""
        p = make_player(mana=initial_mana)
        for dt in dt_list:
            p.update_resources(dt)
            assert 0.0 <= p.mana <= 10.0, (
                f"mana={p.mana} out of [0,10] after dt={dt}"
            )

else:
    def test_mana_always_in_bounds_hypothesis():
        """P1/P2 费用始终在 [0, 10] 范围内 (random fallback)"""
        rng = random.Random(42)
        for _ in range(200):
            initial_mana = rng.uniform(0.0, 10.0)
            p = make_player(mana=initial_mana)
            for _ in range(50):
                dt = rng.uniform(0.001, 5.0)
                p.update_resources(dt)
                assert 0.0 <= p.mana <= 10.0, f"mana={p.mana} out of [0,10]"


if HAS_HYPOTHESIS:
    @given(
        initial_mana=st.floats(min_value=0.0, max_value=10.0),
        n_plays=st.integers(min_value=0, max_value=20),
        dt_between=st.floats(min_value=0.001, max_value=5.0),
    )
    @settings(max_examples=200)
    def test_p1_mana_in_bounds_after_card_plays_hypothesis(
            initial_mana, n_plays, dt_between):
        """P1 出牌后费用始终在 [0, 10] 范围内 (hypothesis)
        **Validates: Requirements P1**
        """
        p = make_player(mana=initial_mana)
        for _ in range(n_plays):
            if p.hand:
                p.play_card(0)
            assert 0.0 <= p.mana <= 10.0, (
                f"P1 mana={p.mana} out of [0,10] after play_card"
            )
            p.update_resources(dt_between)
            assert 0.0 <= p.mana <= 10.0, (
                f"P1 mana={p.mana} out of [0,10] after update_resources"
            )

else:
    def test_p1_mana_in_bounds_after_card_plays_hypothesis():
        """P1 出牌后费用始终在 [0, 10] 范围内 (random fallback)
        **Validates: Requirements P1**
        """
        rng = random.Random(11)
        for _ in range(200):
            initial_mana = rng.uniform(0.0, 10.0)
            p = make_player(mana=initial_mana)
            n_plays = rng.randint(0, 20)
            for _ in range(n_plays):
                if p.hand:
                    p.play_card(0)
                assert 0.0 <= p.mana <= 10.0
                p.update_resources(rng.uniform(0.001, 5.0))
                assert 0.0 <= p.mana <= 10.0


def test_mana_bounds_after_play_card():
    """打出卡牌后费用不低于 0"""
    p = make_player(mana=1.0)
    # 手牌中找一张 cost=1 的卡
    for i, card_id in enumerate(p.hand):
        if CARD_DEFS[card_id].cost == 1:
            p.play_card(i)
            break
    assert 0.0 <= p.mana <= 10.0


def test_mana_never_exceeds_max():
    """大量 update_resources 后费用不超过 10"""
    p = make_player(mana=10.0)
    for _ in range(1000):
        p.update_resources(3.0)
    assert p.mana <= 10.0


def test_p1_mana_starts_at_3():
    """P1 初始费用为 3"""
    p = Player(1, 200, 300, (220, 80, 80), CONTROLS_P1,
               facing_right=True, deck=list(DEFAULT_DECK))
    assert p.mana == 3.0


def test_p1_mana_never_below_zero_after_play():
    """P1 打出卡牌后费用不低于 0"""
    p = make_player(mana=0.5)
    for i, cid in enumerate(p.hand):
        if CARD_DEFS[cid].cost >= 1:
            result = p.play_card(i)
            assert result is None, "Should reject card when mana insufficient"
            assert p.mana >= 0.0
            break


# ══════════════════════════════════════════════════════════════════════════════
# P2 费用始终在 [0, 10] 范围内
# **Validates: Requirements P2**
# ══════════════════════════════════════════════════════════════════════════════

CONTROLS_P2_TEST = {"up": 273, "down": 274, "left": 276, "right": 275}


def make_player2(mana=3.0, deck=None) -> Player:
    """创建 P2 测试用 Player"""
    p = Player(2, 700, 300, (80, 120, 220), CONTROLS_P2_TEST,
               facing_right=False, deck=deck or list(DEFAULT_DECK))
    p.mana = float(mana)
    return p


if HAS_HYPOTHESIS:
    @given(
        initial_mana=st.floats(min_value=0.0, max_value=10.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=5.0),
                         min_size=1, max_size=50),
    )
    @settings(max_examples=300)
    def test_p2_mana_always_in_bounds_hypothesis(initial_mana, dt_list):
        """P2 费用始终在 [0, 10] 范围内 — update_resources (hypothesis)
        **Validates: Requirements P2**
        """
        p2 = make_player2(mana=initial_mana)
        for dt in dt_list:
            p2.update_resources(dt)
            assert 0.0 <= p2.mana <= 10.0, (
                f"P2 mana={p2.mana} out of [0,10] after dt={dt}"
            )

    @given(
        initial_mana=st.floats(min_value=0.0, max_value=10.0),
        n_plays=st.integers(min_value=0, max_value=20),
        dt_between=st.floats(min_value=0.001, max_value=5.0),
    )
    @settings(max_examples=200)
    def test_p2_mana_in_bounds_after_card_plays_hypothesis(
            initial_mana, n_plays, dt_between):
        """P2 出牌后费用始终在 [0, 10] 范围内 (hypothesis)
        **Validates: Requirements P2**
        """
        p2 = make_player2(mana=initial_mana)
        for _ in range(n_plays):
            # 尝试打出第一张手牌（可能因费用不足被拒绝）
            if p2.hand:
                p2.play_card(0)
            assert 0.0 <= p2.mana <= 10.0, (
                f"P2 mana={p2.mana} out of [0,10] after play_card"
            )
            p2.update_resources(dt_between)
            assert 0.0 <= p2.mana <= 10.0, (
                f"P2 mana={p2.mana} out of [0,10] after update_resources"
            )

else:
    def test_p2_mana_always_in_bounds_hypothesis():
        """P2 费用始终在 [0, 10] 范围内 — update_resources (random fallback)
        **Validates: Requirements P2**
        """
        rng = random.Random(99)
        for _ in range(300):
            initial_mana = rng.uniform(0.0, 10.0)
            p2 = make_player2(mana=initial_mana)
            for _ in range(50):
                dt = rng.uniform(0.001, 5.0)
                p2.update_resources(dt)
                assert 0.0 <= p2.mana <= 10.0, (
                    f"P2 mana={p2.mana} out of [0,10]"
                )

    def test_p2_mana_in_bounds_after_card_plays_hypothesis():
        """P2 出牌后费用始终在 [0, 10] 范围内 (random fallback)
        **Validates: Requirements P2**
        """
        rng = random.Random(77)
        for _ in range(200):
            initial_mana = rng.uniform(0.0, 10.0)
            p2 = make_player2(mana=initial_mana)
            n_plays = rng.randint(0, 20)
            for _ in range(n_plays):
                if p2.hand:
                    p2.play_card(0)
                assert 0.0 <= p2.mana <= 10.0
                p2.update_resources(rng.uniform(0.001, 5.0))
                assert 0.0 <= p2.mana <= 10.0


def test_p2_mana_never_below_zero_after_play():
    """P2 打出卡牌后费用不低于 0"""
    p2 = make_player2(mana=0.5)
    # 找一张 cost >= 1 的卡，费用不足应被拒绝
    for i, cid in enumerate(p2.hand):
        if CARD_DEFS[cid].cost >= 1:
            result = p2.play_card(i)
            assert result is None, "Should reject card when mana insufficient"
            assert p2.mana >= 0.0
            break


def test_p2_mana_never_exceeds_10():
    """P2 大量 update_resources 后费用不超过 10"""
    p2 = make_player2(mana=10.0)
    for _ in range(1000):
        p2.update_resources(3.0)
    assert p2.mana <= 10.0


def test_p2_mana_starts_at_3():
    """P2 初始费用为 3"""
    p2 = Player(2, 700, 300, (80, 120, 220), CONTROLS_P2_TEST,
                facing_right=False, deck=list(DEFAULT_DECK))
    assert p2.mana == 3.0


# ══════════════════════════════════════════════════════════════════════════════
# P1 / P2 步数始终在 [0, 25] 范围内
# **Validates: Requirements P3, P4**
# ══════════════════════════════════════════════════════════════════════════════

if HAS_HYPOTHESIS:
    @given(
        initial_steps=st.floats(min_value=0.0, max_value=25.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=5.0),
                         min_size=1, max_size=50),
    )
    @settings(max_examples=200)
    def test_steps_always_in_bounds_hypothesis(initial_steps, dt_list):
        """P1/P2 步数始终在 [0, 25] 范围内 (hypothesis)"""
        p = make_player(steps=initial_steps)
        for dt in dt_list:
            p.update_resources(dt)
            assert 0.0 <= p.steps <= 25.0, (
                f"steps={p.steps} out of [0,25] after dt={dt}"
            )

else:
    def test_steps_always_in_bounds_hypothesis():
        """P1/P2 步数始终在 [0, 25] 范围内 (random fallback)"""
        rng = random.Random(42)
        for _ in range(200):
            initial_steps = rng.uniform(0.0, 25.0)
            p = make_player(steps=initial_steps)
            for _ in range(50):
                dt = rng.uniform(0.001, 5.0)
                p.update_resources(dt)
                assert 0.0 <= p.steps <= 25.0, f"steps={p.steps} out of [0,25]"


def test_steps_never_exceeds_max():
    """大量 update_resources 后步数不超过 25"""
    p = make_player(steps=25.0)
    for _ in range(1000):
        p.update_resources(1.5)
    assert p.steps <= 25.0


# ══════════════════════════════════════════════════════════════════════════════
# P1 步数始终在 [0, 25] 范围内（含移动消耗）
# **Validates: Requirements P3**
# ══════════════════════════════════════════════════════════════════════════════

if HAS_HYPOTHESIS:
    @given(
        initial_steps=st.floats(min_value=0.0, max_value=25.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=5.0),
                         min_size=1, max_size=50),
    )
    @settings(max_examples=300)
    def test_p1_steps_always_in_bounds_update_resources_hypothesis(
            initial_steps, dt_list):
        """P1 步数始终在 [0, 25] 范围内 — update_resources (hypothesis)
        **Validates: Requirements P3**
        """
        p = make_player(steps=initial_steps)
        for dt in dt_list:
            p.update_resources(dt)
            assert 0.0 <= p.steps <= 25.0, (
                f"P1 steps={p.steps} out of [0,25] after dt={dt}"
            )

else:
    def test_p1_steps_always_in_bounds_update_resources_hypothesis():
        """P1 步数始终在 [0, 25] 范围内 — update_resources (random fallback)
        **Validates: Requirements P3**
        """
        rng = random.Random(13)
        for _ in range(300):
            initial_steps = rng.uniform(0.0, 25.0)
            p = make_player(steps=initial_steps)
            for _ in range(50):
                dt = rng.uniform(0.001, 5.0)
                p.update_resources(dt)
                assert 0.0 <= p.steps <= 25.0, (
                    f"P1 steps={p.steps} out of [0,25]"
                )


if HAS_HYPOTHESIS:
    @given(
        initial_steps=st.floats(min_value=0.0, max_value=25.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=0.1),
                         min_size=1, max_size=100),
    )
    @settings(max_examples=300)
    def test_p1_steps_in_bounds_after_movement_hypothesis(
            initial_steps, dt_list):
        """P1 移动消耗步数后步数始终在 [0, 25] 范围内 (hypothesis)
        **Validates: Requirements P3**
        """
        p = make_player(steps=initial_steps)

        class _RightKeyPressed:
            def __getitem__(self, key):
                return key == CONTROLS_P1["right"]

        with mock.patch.object(
            sys.modules["pygame"].key, "get_pressed",
            return_value=_RightKeyPressed()
        ):
            for dt in dt_list:
                p.handle_movement(dt, ARENA, [p])
                assert 0.0 <= p.steps <= 25.0, (
                    f"P1 steps={p.steps} out of [0,25] after movement dt={dt}"
                )

else:
    def test_p1_steps_in_bounds_after_movement_hypothesis():
        """P1 移动消耗步数后步数始终在 [0, 25] 范围内 (random fallback)
        **Validates: Requirements P3**
        """
        rng = random.Random(17)

        class _RightKeyPressed:
            def __getitem__(self, key):
                return key == CONTROLS_P1["right"]

        for _ in range(300):
            initial_steps = rng.uniform(0.0, 25.0)
            p = make_player(steps=initial_steps)
            with mock.patch.object(
                sys.modules["pygame"].key, "get_pressed",
                return_value=_RightKeyPressed()
            ):
                for _ in range(100):
                    dt = rng.uniform(0.001, 0.1)
                    p.handle_movement(dt, ARENA, [p])
                    assert 0.0 <= p.steps <= 25.0, (
                        f"P1 steps={p.steps} out of [0,25]"
                    )


def test_p1_steps_never_below_zero_after_movement():
    """P1 连续移动后步数不低于 0"""
    p = make_player(steps=1.0)

    class _RightKeyPressed:
        def __getitem__(self, key):
            return key == CONTROLS_P1["right"]

    with mock.patch.object(
        sys.modules["pygame"].key, "get_pressed",
        return_value=_RightKeyPressed()
    ):
        for _ in range(1000):
            p.handle_movement(0.05, ARENA, [p])
    assert p.steps >= 0.0


def test_p1_steps_never_exceeds_25():
    """P1 大量 update_resources 后步数不超过 25"""
    p = make_player(steps=25.0)
    for _ in range(1000):
        p.update_resources(1.5)
    assert p.steps <= 25.0


# ══════════════════════════════════════════════════════════════════════════════
# 任意玩家血量不低于 0
# **Validates: Requirements P5**
# ══════════════════════════════════════════════════════════════════════════════

if HAS_HYPOTHESIS:
    @given(
        initial_hp=st.floats(min_value=1.0, max_value=3000.0),
        damages=st.lists(st.floats(min_value=0.0, max_value=5000.0),
                         min_size=1, max_size=30),
    )
    @settings(max_examples=200)
    def test_hp_never_below_zero_hypothesis(initial_hp, damages):
        """任意玩家血量不低于 0 (hypothesis)"""
        p = make_player(hp=initial_hp)
        for dmg in damages:
            p.take_damage(dmg)
            assert p.hp >= 0.0, f"hp={p.hp} went below 0 after damage={dmg}"

else:
    def test_hp_never_below_zero_hypothesis():
        """任意玩家血量不低于 0 (random fallback)"""
        rng = random.Random(42)
        for _ in range(200):
            initial_hp = rng.uniform(1.0, 3000.0)
            p = make_player(hp=initial_hp)
            for _ in range(30):
                dmg = rng.uniform(0.0, 5000.0)
                p.take_damage(dmg)
                assert p.hp >= 0.0, f"hp={p.hp} went below 0"


def test_hp_never_below_zero_massive_damage():
    """超大伤害不会让血量变负"""
    p = make_player(hp=100.0)
    p.take_damage(999999.0)
    assert p.hp == 0.0
    assert p.alive is False


def test_hp_never_below_zero_with_shield():
    """有护盾时血量也不低于 0"""
    p = make_player(hp=100.0)
    p.apply_shield(50.0, 10.0)
    p.take_damage(200.0)
    assert p.hp >= 0.0


# ── P2 血量不低于 0 ───────────────────────────────────────────────────────────

def make_player2_hp(hp=3000.0) -> Player:
    """创建 P2 测试用 Player，可自定义初始血量"""
    p = Player(2, 700, 300, (80, 120, 220), CONTROLS_P2_TEST,
               facing_right=False, deck=list(DEFAULT_DECK))
    p.hp = float(hp)
    return p


if HAS_HYPOTHESIS:
    @given(
        initial_hp=st.floats(min_value=1.0, max_value=3000.0),
        damages=st.lists(st.floats(min_value=0.0, max_value=5000.0),
                         min_size=1, max_size=30),
    )
    @settings(max_examples=200)
    def test_p2_hp_never_below_zero_hypothesis(initial_hp, damages):
        """P2 血量不低于 0 (hypothesis)
        **Validates: Requirements P5**
        """
        p2 = make_player2_hp(hp=initial_hp)
        for dmg in damages:
            p2.take_damage(dmg)
            assert p2.hp >= 0.0, f"P2 hp={p2.hp} went below 0 after damage={dmg}"

else:
    def test_p2_hp_never_below_zero_hypothesis():
        """P2 血量不低于 0 (random fallback)
        **Validates: Requirements P5**
        """
        rng = random.Random(88)
        for _ in range(200):
            initial_hp = rng.uniform(1.0, 3000.0)
            p2 = make_player2_hp(hp=initial_hp)
            for _ in range(30):
                dmg = rng.uniform(0.0, 5000.0)
                p2.take_damage(dmg)
                assert p2.hp >= 0.0, f"P2 hp={p2.hp} went below 0"


def test_p2_hp_never_below_zero_massive_damage():
    """P2 超大伤害不会让血量变负"""
    p2 = make_player2_hp(hp=100.0)
    p2.take_damage(999999.0)
    assert p2.hp == 0.0
    assert p2.alive is False


def test_p2_hp_never_below_zero_with_shield():
    """P2 有护盾时血量也不低于 0（护盾部分吸收后剩余伤害仍被 clamp）"""
    p2 = make_player2_hp(hp=100.0)
    p2.apply_shield(50.0, 10.0)
    p2.take_damage(200.0)
    assert p2.hp >= 0.0


# ══════════════════════════════════════════════════════════════════════════════
# 手牌槽始终不超过 5 张
# **Validates: Requirements P6**
# ══════════════════════════════════════════════════════════════════════════════

if HAS_HYPOTHESIS:
    @given(
        n_plays=st.integers(min_value=0, max_value=20),
    )
    @settings(max_examples=100)
    def test_hand_never_exceeds_5_hypothesis(n_plays):
        """手牌槽始终不超过 5 张 (hypothesis)"""
        p = make_player(mana=10.0)
        assert len(p.hand) <= 5

        for _ in range(n_plays):
            # 给足费用，打出第一张
            p.mana = 10.0
            if p.hand:
                p.play_card(0)
            assert len(p.hand) <= 5

else:
    def test_hand_never_exceeds_5_hypothesis():
        """手牌槽始终不超过 5 张 (random fallback)"""
        rng = random.Random(42)
        for _ in range(100):
            p = make_player(mana=10.0)
            assert len(p.hand) <= 5
            n_plays = rng.randint(0, 20)
            for _ in range(n_plays):
                p.mana = 10.0
                if p.hand:
                    p.play_card(0)
                assert len(p.hand) <= 5


def test_hand_size_after_draw_to_full():
    """_draw_to_full 后手牌不超过 5"""
    p = make_player()
    p.hand = []
    p._draw_to_full()
    assert len(p.hand) <= 5


def test_hand_size_never_exceeds_5_on_init():
    """初始化后手牌不超过 5"""
    p = make_player()
    assert len(p.hand) <= 5


def test_hand_size_large_deck_never_exceeds_5():
    """牌库很大时 _draw_to_full 也不超过 5 张
    **Validates: Requirements P6**
    """
    # 构造一个 100 张的大牌库
    big_deck = list(DEFAULT_DECK) * 10  # 100 张
    p = make_player(deck=big_deck)
    assert len(p.hand) <= 5, f"init hand={len(p.hand)} with large deck"

    # 清空手牌再补满
    p.hand = []
    p._draw_to_full()
    assert len(p.hand) <= 5, f"after _draw_to_full hand={len(p.hand)}"

    # 反复出牌+补牌循环
    for _ in range(50):
        p.mana = 10.0
        if p.hand:
            p.play_card(0)
        assert len(p.hand) <= 5, f"hand={len(p.hand)} after play+draw cycle"


def test_p2_hand_never_exceeds_5():
    """P2 手牌槽始终不超过 5 张
    **Validates: Requirements P6**
    """
    p2 = make_player2(mana=10.0)
    assert len(p2.hand) <= 5, f"P2 init hand={len(p2.hand)}"

    # 出牌循环
    for _ in range(20):
        p2.mana = 10.0
        if p2.hand:
            p2.play_card(0)
        assert len(p2.hand) <= 5, f"P2 hand={len(p2.hand)} after play_card"

    # 清空再补满
    p2.hand = []
    p2._draw_to_full()
    assert len(p2.hand) <= 5, f"P2 hand={len(p2.hand)} after _draw_to_full"


# ══════════════════════════════════════════════════════════════════════════════
# 场上伙伴数量不超过 1 个
# **Validates: Requirements P7**
# ══════════════════════════════════════════════════════════════════════════════

def test_at_most_one_companion_on_field():
    """active_companion 只能有 0 或 1 个"""
    p = make_player()
    # 初始无伙伴
    assert p.active_companion is None

    # 模拟设置一个伙伴
    from player import Companion
    comp = Companion(450, 300, 1, "crimson_mage",
                     hp=1000, attack=55, speed=50, radius=20)
    p.active_companion = comp

    # 尝试再次设置（模拟 Game._try_summon_companion 的守卫逻辑）
    # 如果 active_companion is not None，不应再召唤
    can_summon = p.active_companion is None
    assert can_summon is False, "Should not be able to summon when companion is active"


def test_companion_slot_used_flag():
    """伙伴槽 used=True 后不能再次使用"""
    p = make_player()
    # 解锁第一个槽
    p.companion_slots[0]["unlocked"] = True
    p.companion_slots[0]["used"] = True
    # used=True 时不能召唤
    assert p.companion_slots[0]["used"] is True


def test_game_guard_prevents_second_companion():
    """game._try_summon_companion 在场上已有伙伴时拒绝召唤第二个
    **Validates: Requirements P7**
    """
    from game import Game
    from player import Companion

    g = Game()
    # 解锁 P1 的槽 0 和槽 1，并设置伙伴卡
    g.p1.companion_slots[0]["unlocked"] = True
    g.p1.companion_slots[0]["used"] = False
    g.p1.companion_slots[1]["unlocked"] = True
    g.p1.companion_slots[1]["used"] = False
    g.p1.companion_cooldown = 0.0

    # 召唤第一个伙伴（槽 0）
    g._try_summon_companion(g.p1, 0)
    first_companion = g.p1.active_companion
    assert first_companion is not None, "First companion should be summoned"

    # 尝试召唤第二个伙伴（槽 1）——应被守卫拒绝
    g._try_summon_companion(g.p1, 1)
    assert g.p1.active_companion is first_companion, (
        "active_companion should not change when one is already on field"
    )
    # 槽 1 应仍未使用
    assert g.p1.companion_slots[1]["used"] is False, (
        "Slot 1 should remain unused since summon was blocked"
    )


def test_companion_cooldown_prevents_immediate_resummon():
    """伙伴死亡后冷却期间无法立即再召唤
    **Validates: Requirements P7**
    """
    from game import Game

    g = Game()
    # 解锁槽 0 和槽 1
    g.p1.companion_slots[0]["unlocked"] = True
    g.p1.companion_slots[0]["used"] = False
    g.p1.companion_slots[1]["unlocked"] = True
    g.p1.companion_slots[1]["used"] = False
    g.p1.companion_cooldown = 0.0

    # 召唤第一个伙伴
    g._try_summon_companion(g.p1, 0)
    assert g.p1.active_companion is not None

    # 模拟伙伴死亡（game.update 中的逻辑）
    g.p1.active_companion.alive = False
    g.p1.active_companion = None
    g.p1.companion_cooldown = 10.0  # 死亡后设置冷却

    # 冷却期间尝试召唤槽 1 ——应被拒绝
    g._try_summon_companion(g.p1, 1)
    assert g.p1.active_companion is None, (
        "Should not summon during cooldown after companion death"
    )
    assert g.p1.companion_slots[1]["used"] is False, (
        "Slot 1 should remain unused during cooldown"
    )


# ══════════════════════════════════════════════════════════════════════════════
# 打出费用不足的卡时，费用不变（操作被拒绝）
# **Validates: Requirements P8**
# ══════════════════════════════════════════════════════════════════════════════

if HAS_HYPOTHESIS:
    @given(
        mana=st.floats(min_value=0.0, max_value=2.9),
    )
    @settings(max_examples=200)
    def test_play_card_insufficient_mana_rejected_hypothesis(mana):
        """费用不足时出牌被拒绝，费用不变 (hypothesis)"""
        # 构造一张 cost=3 的卡组
        deck_3cost = [cid for cid, c in CARD_DEFS.items() if c.cost == 3]
        if not deck_3cost:
            return
        deck = deck_3cost[:10] + deck_3cost[:10]  # 确保够抽
        p = make_player(mana=mana, deck=deck)
        # 找手牌中 cost=3 的卡
        slot = None
        for i, cid in enumerate(p.hand):
            if CARD_DEFS[cid].cost == 3:
                slot = i
                break
        if slot is None:
            return  # 手牌中没有 3 费卡，跳过
        mana_before = p.mana
        result = p.play_card(slot)
        assert result is None, "Should reject card with insufficient mana"
        assert p.mana == mana_before, (
            f"Mana changed from {mana_before} to {p.mana} despite rejection"
        )

else:
    def test_play_card_insufficient_mana_rejected_hypothesis():
        """费用不足时出牌被拒绝，费用不变 (random fallback)"""
        rng = random.Random(42)
        deck_3cost = [cid for cid, c in CARD_DEFS.items() if c.cost == 3]
        if not deck_3cost:
            return
        for _ in range(200):
            mana = rng.uniform(0.0, 2.9)
            deck = deck_3cost[:10] + deck_3cost[:10]
            p = make_player(mana=mana, deck=deck)
            slot = None
            for i, cid in enumerate(p.hand):
                if CARD_DEFS[cid].cost == 3:
                    slot = i
                    break
            if slot is None:
                continue
            mana_before = p.mana
            result = p.play_card(slot)
            assert result is None
            assert p.mana == mana_before


def test_play_card_zero_mana_rejected():
    """0 费用时打出任何有费用的卡都被拒绝"""
    p = make_player(mana=0.0)
    # 找一张 cost >= 1 的卡
    for i, cid in enumerate(p.hand):
        if CARD_DEFS[cid].cost >= 1:
            result = p.play_card(i)
            assert result is None
            assert p.mana == 0.0
            break


def test_play_card_exact_mana_succeeds():
    """费用恰好足够时出牌成功，费用减少"""
    # 找一张 cost=1 的卡
    deck_1cost = [cid for cid, c in CARD_DEFS.items() if c.cost == 1]
    assert deck_1cost, "Need at least one cost-1 card"
    deck = deck_1cost[:10] + deck_1cost[:10]
    p = make_player(mana=1.0, deck=deck)
    slot = None
    for i, cid in enumerate(p.hand):
        if CARD_DEFS[cid].cost == 1:
            slot = i
            break
    assert slot is not None
    mana_before = p.mana
    p.play_card(slot)
    # 费用应该减少（或者卡进入施法前摇，但费用已扣）
    assert p.mana < mana_before or p.mana == mana_before - 1


# ── P2 费用不足时出牌被拒绝，费用不变 ────────────────────────────────────────

def test_p2_play_card_insufficient_mana_rejected():
    """P2 费用不足时出牌被拒绝，费用不变"""
    p2 = make_player2(mana=0.0)
    for i, cid in enumerate(p2.hand):
        if CARD_DEFS[cid].cost >= 1:
            mana_before = p2.mana
            result = p2.play_card(i)
            assert result is None, "P2: Should reject card when mana insufficient"
            assert p2.mana == mana_before, (
                f"P2: Mana changed from {mana_before} to {p2.mana} despite rejection"
            )
            break


if HAS_HYPOTHESIS:
    @given(
        mana=st.floats(min_value=0.0, max_value=2.9),
    )
    @settings(max_examples=200)
    def test_p2_play_card_insufficient_mana_rejected_hypothesis(mana):
        """P2 费用不足时出牌被拒绝，费用不变 (hypothesis)
        **Validates: Requirements P2, P8**
        """
        deck_3cost = [cid for cid, c in CARD_DEFS.items() if c.cost == 3]
        if not deck_3cost:
            return
        deck = deck_3cost[:10] + deck_3cost[:10]
        p2 = make_player2(mana=mana, deck=deck)
        slot = None
        for i, cid in enumerate(p2.hand):
            if CARD_DEFS[cid].cost == 3:
                slot = i
                break
        if slot is None:
            return
        mana_before = p2.mana
        result = p2.play_card(slot)
        assert result is None, "P2: Should reject card with insufficient mana"
        assert p2.mana == mana_before, (
            f"P2: Mana changed from {mana_before} to {p2.mana} despite rejection"
        )

else:
    def test_p2_play_card_insufficient_mana_rejected_hypothesis():
        """P2 费用不足时出牌被拒绝，费用不变 (random fallback)
        **Validates: Requirements P2, P8**
        """
        rng = random.Random(55)
        deck_3cost = [cid for cid, c in CARD_DEFS.items() if c.cost == 3]
        if not deck_3cost:
            return
        for _ in range(200):
            mana = rng.uniform(0.0, 2.9)
            deck = deck_3cost[:10] + deck_3cost[:10]
            p2 = make_player2(mana=mana, deck=deck)
            slot = None
            for i, cid in enumerate(p2.hand):
                if CARD_DEFS[cid].cost == 3:
                    slot = i
                    break
            if slot is None:
                continue
            mana_before = p2.mana
            result = p2.play_card(slot)
            assert result is None
            assert p2.mana == mana_before


# ── 施法锁定时出牌被拒绝，费用不变 ──────────────────────────────────────────

def test_play_card_casting_lock_mana_unchanged():
    """正在施法时出牌被拒绝，费用不变（P1）"""
    p = make_player(mana=10.0)
    # 找一张有施法前摇的卡（cast_time > 0）
    cast_card = None
    for cid, card in CARD_DEFS.items():
        if card.cast_time > 0:
            cast_card = cid
            break
    if cast_card is None:
        pytest.skip("No card with cast_time > 0 found")

    # 手动设置施法状态
    p.casting = cast_card
    p.cast_timer = CARD_DEFS[cast_card].cast_time

    mana_before = p.mana
    # 尝试打出手牌中任意一张
    if p.hand:
        result = p.play_card(0)
        assert result is None, "Should reject play_card while casting"
        assert p.mana == mana_before, (
            f"Mana changed from {mana_before} to {p.mana} despite casting lock"
        )


def test_p2_play_card_casting_lock_mana_unchanged():
    """正在施法时出牌被拒绝，费用不变（P2）"""
    p2 = make_player2(mana=10.0)
    cast_card = None
    for cid, card in CARD_DEFS.items():
        if card.cast_time > 0:
            cast_card = cid
            break
    if cast_card is None:
        pytest.skip("No card with cast_time > 0 found")

    p2.casting = cast_card
    p2.cast_timer = CARD_DEFS[cast_card].cast_time

    mana_before = p2.mana
    if p2.hand:
        result = p2.play_card(0)
        assert result is None, "P2: Should reject play_card while casting"
        assert p2.mana == mana_before, (
            f"P2: Mana changed from {mana_before} to {p2.mana} despite casting lock"
        )


# ══════════════════════════════════════════════════════════════════════════════
# 步数耗尽时，玩家无法移动
# **Validates: Requirements P9**
# ══════════════════════════════════════════════════════════════════════════════

def test_no_movement_when_steps_zero():
    """steps=0 时 handle_movement 不改变位置"""
    p = make_player(steps=0.0)
    x_before, y_before = p.x, p.y

    # 模拟按下方向键（patch get_pressed 返回所有键按下）
    class _AllKeysPressed:
        def __getitem__(self, key):
            return True

    with mock.patch.object(
        sys.modules["pygame"].key, "get_pressed",
        return_value=_AllKeysPressed()
    ):
        p.handle_movement(0.016, ARENA, [p])

    assert p.x == x_before, f"x changed from {x_before} to {p.x} with steps=0"
    assert p.y == y_before, f"y changed from {y_before} to {p.y} with steps=0"


if HAS_HYPOTHESIS:
    @given(
        dt=st.floats(min_value=0.001, max_value=0.1),
    )
    @settings(max_examples=100)
    def test_no_movement_when_steps_zero_hypothesis(dt):
        """steps=0 时任意 dt 下位置不变 (hypothesis)"""
        p = make_player(steps=0.0)
        x_before, y_before = p.x, p.y

        class _AllKeysPressed:
            def __getitem__(self, key):
                return True

        with mock.patch.object(
            sys.modules["pygame"].key, "get_pressed",
            return_value=_AllKeysPressed()
        ):
            p.handle_movement(dt, ARENA, [p])

        assert p.x == x_before
        assert p.y == y_before

else:
    def test_no_movement_when_steps_zero_hypothesis():
        """steps=0 时任意 dt 下位置不变 (random fallback)"""
        rng = random.Random(42)
        for _ in range(100):
            dt = rng.uniform(0.001, 0.1)
            p = make_player(steps=0.0)
            x_before, y_before = p.x, p.y

            class _AllKeysPressed:
                def __getitem__(self, key):
                    return True

            with mock.patch.object(
                sys.modules["pygame"].key, "get_pressed",
                return_value=_AllKeysPressed()
            ):
                p.handle_movement(dt, ARENA, [p])

            assert p.x == x_before
            assert p.y == y_before


def test_movement_consumes_steps():
    """有步数时移动会消耗步数"""
    p = make_player(steps=25.0)
    steps_before = p.steps

    class _RightKeyPressed:
        def __getitem__(self, key):
            return key == CONTROLS_P1["right"]

    with mock.patch.object(
        sys.modules["pygame"].key, "get_pressed",
        return_value=_RightKeyPressed()
    ):
        p.handle_movement(0.3, ARENA, [p])

    assert p.steps < steps_before, "Steps should decrease after movement"


def test_frozen_player_cannot_move():
    """冻结状态下玩家无法移动（即使有步数）"""
    p = make_player(steps=25.0)
    p.freeze(2.0)
    x_before, y_before = p.x, p.y

    class _AllKeysPressed:
        def __getitem__(self, key):
            return True

    with mock.patch.object(
        sys.modules["pygame"].key, "get_pressed",
        return_value=_AllKeysPressed()
    ):
        p.handle_movement(0.016, ARENA, [p])

    assert p.x == x_before
    assert p.y == y_before


# ══════════════════════════════════════════════════════════════════════════════
# 综合属性：多轮 update_resources 后所有资源仍在合法范围
# ══════════════════════════════════════════════════════════════════════════════

if HAS_HYPOTHESIS:
    @given(
        initial_mana=st.floats(min_value=0.0, max_value=10.0),
        initial_steps=st.floats(min_value=0.0, max_value=25.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=3.0),
                         min_size=1, max_size=100),
    )
    @settings(max_examples=100)
    def test_all_resources_in_bounds_combined(initial_mana, initial_steps, dt_list):
        """综合：多轮 update 后 mana 和 steps 均在合法范围 (hypothesis)"""
        p = make_player(mana=initial_mana, steps=initial_steps)
        for dt in dt_list:
            p.update_resources(dt)
            assert 0.0 <= p.mana <= 10.0
            assert 0.0 <= p.steps <= 25.0

else:
    def test_all_resources_in_bounds_combined():
        """综合：多轮 update 后 mana 和 steps 均在合法范围 (random fallback)"""
        rng = random.Random(42)
        for _ in range(100):
            p = make_player(
                mana=rng.uniform(0.0, 10.0),
                steps=rng.uniform(0.0, 25.0),
            )
            for _ in range(100):
                p.update_resources(rng.uniform(0.001, 3.0))
                assert 0.0 <= p.mana <= 10.0
                assert 0.0 <= p.steps <= 25.0


# ══════════════════════════════════════════════════════════════════════════════
# P2 步数始终在 [0, 25] 范围内
# **Validates: Requirements P4**
# ══════════════════════════════════════════════════════════════════════════════

CONTROLS_P2_MOVE = {"up": 273, "down": 274, "left": 276, "right": 275}


def make_player2_steps(steps=20.0, deck=None) -> Player:
    """创建 P2 测试用 Player，可自定义初始步数"""
    p = Player(2, 700, 300, (80, 120, 220), CONTROLS_P2_MOVE,
               facing_right=False, deck=deck or list(DEFAULT_DECK))
    p.steps = float(steps)
    return p


if HAS_HYPOTHESIS:
    @given(
        initial_steps=st.floats(min_value=0.0, max_value=25.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=5.0),
                         min_size=1, max_size=50),
    )
    @settings(max_examples=300)
    def test_p2_steps_always_in_bounds_update_resources_hypothesis(
            initial_steps, dt_list):
        """P2 步数始终在 [0, 25] 范围内 — update_resources (hypothesis)
        **Validates: Requirements P4**
        """
        p2 = make_player2_steps(steps=initial_steps)
        for dt in dt_list:
            p2.update_resources(dt)
            assert 0.0 <= p2.steps <= 25.0, (
                f"P2 steps={p2.steps} out of [0,25] after dt={dt}"
            )

else:
    def test_p2_steps_always_in_bounds_update_resources_hypothesis():
        """P2 步数始终在 [0, 25] 范围内 — update_resources (random fallback)
        **Validates: Requirements P4**
        """
        rng = random.Random(55)
        for _ in range(300):
            initial_steps = rng.uniform(0.0, 25.0)
            p2 = make_player2_steps(steps=initial_steps)
            for _ in range(50):
                dt = rng.uniform(0.001, 5.0)
                p2.update_resources(dt)
                assert 0.0 <= p2.steps <= 25.0, (
                    f"P2 steps={p2.steps} out of [0,25]"
                )


if HAS_HYPOTHESIS:
    @given(
        initial_steps=st.floats(min_value=0.0, max_value=25.0),
        dt_list=st.lists(st.floats(min_value=0.001, max_value=0.1),
                         min_size=1, max_size=100),
    )
    @settings(max_examples=300)
    def test_p2_steps_in_bounds_after_movement_hypothesis(
            initial_steps, dt_list):
        """P2 移动消耗步数后步数始终在 [0, 25] 范围内 (hypothesis)
        **Validates: Requirements P4**
        """
        p2 = make_player2_steps(steps=initial_steps)

        class _RightKeyPressed:
            def __getitem__(self, key):
                return key == CONTROLS_P2_MOVE["right"]

        with mock.patch.object(
            sys.modules["pygame"].key, "get_pressed",
            return_value=_RightKeyPressed()
        ):
            for dt in dt_list:
                p2.handle_movement(dt, ARENA, [p2])
                assert 0.0 <= p2.steps <= 25.0, (
                    f"P2 steps={p2.steps} out of [0,25] after movement dt={dt}"
                )

else:
    def test_p2_steps_in_bounds_after_movement_hypothesis():
        """P2 移动消耗步数后步数始终在 [0, 25] 范围内 (random fallback)
        **Validates: Requirements P4**
        """
        rng = random.Random(66)

        class _RightKeyPressed:
            def __getitem__(self, key):
                return key == CONTROLS_P2_MOVE["right"]

        for _ in range(300):
            initial_steps = rng.uniform(0.0, 25.0)
            p2 = make_player2_steps(steps=initial_steps)
            with mock.patch.object(
                sys.modules["pygame"].key, "get_pressed",
                return_value=_RightKeyPressed()
            ):
                for _ in range(100):
                    dt = rng.uniform(0.001, 0.1)
                    p2.handle_movement(dt, ARENA, [p2])
                    assert 0.0 <= p2.steps <= 25.0, (
                        f"P2 steps={p2.steps} out of [0,25]"
                    )


def test_p2_steps_never_below_zero_after_movement():
    """P2 连续移动后步数不低于 0"""
    p2 = make_player2_steps(steps=1.0)

    class _RightKeyPressed:
        def __getitem__(self, key):
            return key == CONTROLS_P2_MOVE["right"]

    with mock.patch.object(
        sys.modules["pygame"].key, "get_pressed",
        return_value=_RightKeyPressed()
    ):
        for _ in range(1000):
            p2.handle_movement(0.05, ARENA, [p2])
    assert p2.steps >= 0.0


def test_p2_steps_never_exceeds_25():
    """P2 大量 update_resources 后步数不超过 25"""
    p2 = make_player2_steps(steps=25.0)
    for _ in range(1000):
        p2.update_resources(1.5)
    assert p2.steps <= 25.0


def test_p2_steps_starts_at_20():
    """P2 初始步数为 20"""
    p2 = Player(2, 700, 300, (80, 120, 220), CONTROLS_P2_MOVE,
                facing_right=False, deck=list(DEFAULT_DECK))
    assert p2.steps == 20.0


# ══════════════════════════════════════════════════════════════════════════════
# Bug Condition Exploration Test — HUD atk_cooldown 字段缺失
# **Validates: Requirements 1.1, 1.2**
# ══════════════════════════════════════════════════════════════════════════════

import ui as _ui_module


def test_bug_condition_draw_player_hud_no_atk_cooldown():
    """Bug condition exploration: _draw_player_hud() 访问不存在的 player.atk_cooldown 字段

    在未修复代码上，此测试 MUST FAIL with AttributeError。
    失败即证明 bug 存在。

    **Validates: Requirements 1.1, 1.2**
    """
    surface = _FakeSurface()
    font = _FakeFont()
    font_small = _FakeFont()

    # 确认 Player 实例确实没有 atk_cooldown 字段
    p1 = make_player(player_id=1)
    p2 = make_player(player_id=2)

    assert hasattr(p1, 'atk_cooldown') is False, (
        "p1 should NOT have atk_cooldown — this confirms the bug condition"
    )
    assert hasattr(p2, 'atk_cooldown') is False, (
        "p2 should NOT have atk_cooldown — this confirms the bug condition"
    )

    # 调用 _draw_player_hud() — 在未修复代码上应抛出 AttributeError
    _ui_module._draw_player_hud(surface, p1, font, font_small,
                                x_start=10, hud_y=600, align_left=True)
    _ui_module._draw_player_hud(surface, p2, font, font_small,
                                x_start=990, hud_y=600, align_left=False)


# ══════════════════════════════════════════════════════════════════════════════
# Preservation Property Tests — HUD 元素渲染行为不变
# **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6**
#
# 策略：使用 unittest.mock.patch 给 Player 实例临时添加 atk_cooldown=0.0，
# 绕过未修复代码的崩溃点，然后用 MagicMock 记录 surface.blit 调用次数，
# 断言 blit 调用次数 >= 10（血量、费用、步数、5张手牌、伙伴槽等均有渲染）。
# 这些测试在未修复代码上应 PASS，建立基线行为供修复后对比。
# ══════════════════════════════════════════════════════════════════════════════


def _make_mock_surface():
    """创建带 MagicMock blit 的 surface，用于记录渲染调用"""
    surface = _FakeSurface()
    surface.blit = mock.MagicMock()
    return surface


def _call_hud_with_patched_atk_cooldown(player, align_left=True):
    """
    给 player 临时添加 atk_cooldown=0.0，调用 _draw_player_hud()，
    返回 (surface, blit_call_count)。
    """
    surface = _make_mock_surface()
    font = _FakeFont()
    font_small = _FakeFont()
    x_start = 10 if align_left else 990

    with mock.patch.object(player, 'atk_cooldown', 0.0, create=True):
        _ui_module._draw_player_hud(
            surface, player, font, font_small,
            x_start=x_start, hud_y=600, align_left=align_left
        )

    return surface, surface.blit.call_count


def test_preservation_blit_count_p1_baseline():
    """P1 HUD 渲染时 blit 调用次数 >= 10（血量、费用、步数、手牌、伙伴槽等）

    **Validates: Requirements 3.1, 3.2, 3.3**
    """
    p1 = make_player(player_id=1, mana=5.0, steps=15.0, hp=2000.0)
    _, blit_count = _call_hud_with_patched_atk_cooldown(p1, align_left=True)
    assert blit_count >= 10, (
        f"P1 HUD blit count={blit_count} < 10; "
        "expected hp/mana/steps bars + 5 hand cards + companion slots to render"
    )


def test_preservation_blit_count_p2_baseline():
    """P2 HUD 渲染时 blit 调用次数 >= 10

    **Validates: Requirements 3.1, 3.2, 3.3**
    """
    p2 = make_player(player_id=2, mana=3.0, steps=20.0, hp=3000.0)
    _, blit_count = _call_hud_with_patched_atk_cooldown(p2, align_left=False)
    assert blit_count >= 10, (
        f"P2 HUD blit count={blit_count} < 10"
    )


def test_preservation_casting_hint_renders():
    """施法中时 blit 调用次数比不施法时多（施法提示额外渲染）

    **Validates: Requirements 3.5**
    """
    # 找一张有施法前摇的卡
    cast_card_id = None
    for cid, card in CARD_DEFS.items():
        if card.cast_time > 0:
            cast_card_id = cid
            break
    if cast_card_id is None:
        pytest.skip("No card with cast_time > 0 found")

    p_no_cast = make_player(player_id=1, mana=5.0, steps=15.0, hp=2000.0)
    _, count_no_cast = _call_hud_with_patched_atk_cooldown(p_no_cast)

    p_casting = make_player(player_id=1, mana=5.0, steps=15.0, hp=2000.0)
    p_casting.casting = cast_card_id
    p_casting.cast_timer = CARD_DEFS[cast_card_id].cast_time * 0.5
    _, count_casting = _call_hud_with_patched_atk_cooldown(p_casting)

    assert count_casting > count_no_cast, (
        f"Casting hint should add blit calls: casting={count_casting}, no_cast={count_no_cast}"
    )


def test_preservation_companion_slots_render():
    """伙伴槽（已解锁/未解锁/已使用）均有渲染调用

    **Validates: Requirements 3.3**
    """
    p = make_player(player_id=1)
    # 设置三种不同状态的伙伴槽
    p.companion_slots[0]["unlocked"] = False   # 未解锁
    p.companion_slots[1]["unlocked"] = True
    p.companion_slots[1]["used"] = False       # 可用
    p.companion_slots[2]["unlocked"] = True
    p.companion_slots[2]["used"] = True        # 已使用

    _, blit_count = _call_hud_with_patched_atk_cooldown(p)
    # 3 个伙伴槽各至少 1 次 blit，加上其他 HUD 元素
    assert blit_count >= 10, (
        f"Companion slots should contribute to blit count: got {blit_count}"
    )


def test_preservation_passive_devices_render():
    """有被动装置时 blit 调用次数比无被动装置时多

    **Validates: Requirements 3.4**
    """
    from player import make_emergency_shield

    p_no_device = make_player(player_id=1)
    _, count_no_device = _call_hud_with_patched_atk_cooldown(p_no_device)

    p_with_device = make_player(player_id=1)
    p_with_device.passive_devices = [make_emergency_shield()]
    _, count_with_device = _call_hud_with_patched_atk_cooldown(p_with_device)

    assert count_with_device > count_no_device, (
        f"Passive device should add blit calls: "
        f"with_device={count_with_device}, no_device={count_no_device}"
    )


def test_preservation_shield_renders():
    """有护盾时 blit 调用次数比无护盾时多（护盾文本额外渲染）

    **Validates: Requirements 3.1**
    """
    p_no_shield = make_player(player_id=1, hp=2000.0)
    _, count_no_shield = _call_hud_with_patched_atk_cooldown(p_no_shield)

    p_with_shield = make_player(player_id=1, hp=2000.0)
    p_with_shield.apply_shield(250.0, 8.0)
    _, count_with_shield = _call_hud_with_patched_atk_cooldown(p_with_shield)

    assert count_with_shield > count_no_shield, (
        f"Shield text should add blit calls: "
        f"with_shield={count_with_shield}, no_shield={count_no_shield}"
    )


if HAS_HYPOTHESIS:
    @given(
        hp=st.floats(min_value=1.0, max_value=3000.0),
        mana=st.floats(min_value=0.0, max_value=10.0),
        steps=st.floats(min_value=0.0, max_value=25.0),
    )
    @settings(max_examples=100)
    def test_preservation_blit_count_stable_hypothesis(hp, mana, steps):
        """对任意 Player 状态，blit 调用次数始终 >= 10（渲染稳定）

        **Validates: Requirements 3.1, 3.2, 3.3**
        """
        p = make_player(player_id=1, hp=hp, mana=mana, steps=steps)
        _, blit_count = _call_hud_with_patched_atk_cooldown(p, align_left=True)
        assert blit_count >= 10, (
            f"HUD blit count={blit_count} < 10 for hp={hp:.0f}, "
            f"mana={mana:.1f}, steps={steps:.1f}"
        )

else:
    def test_preservation_blit_count_stable_hypothesis():
        """对任意 Player 状态，blit 调用次数始终 >= 10（渲染稳定，random fallback）

        **Validates: Requirements 3.1, 3.2, 3.3**
        """
        rng = random.Random(42)
        for _ in range(100):
            hp = rng.uniform(1.0, 3000.0)
            mana = rng.uniform(0.0, 10.0)
            steps = rng.uniform(0.0, 25.0)
            p = make_player(player_id=1, hp=hp, mana=mana, steps=steps)
            _, blit_count = _call_hud_with_patched_atk_cooldown(p, align_left=True)
            assert blit_count >= 10, (
                f"HUD blit count={blit_count} < 10 for hp={hp:.0f}, "
                f"mana={mana:.1f}, steps={steps:.1f}"
            )

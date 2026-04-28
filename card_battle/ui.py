"""
HUD 渲染 - 显示在场地下方
"""
import pygame
from cards import CARD_DEFS
from player import StatusEffect

SUIT_COLOR = {
    "♥": (220, 80,  80),
    "♠": (100, 140, 220),
    "♣": (80,  200, 120),
    "♦": (220, 180, 60),
}

HUD_H = 160   # HUD区域高度（含伙伴槽）


def draw_hud(surface, game, font, font_small, arena_h):
    """在 arena_h 以下绘制双方HUD"""
    w = surface.get_width()
    hud_y = arena_h

    pygame.draw.rect(surface, (20, 22, 28), (0, hud_y, w, HUD_H))
    pygame.draw.line(surface, (80, 85, 90), (0, hud_y), (w, hud_y), 1)

    # 中间计时器
    elapsed = int(game.elapsed)
    mins = elapsed // 60
    secs = elapsed % 60
    timer_text = font.render(f"{mins:02d}:{secs:02d}", True, (200, 200, 200))
    surface.blit(timer_text, (w//2 - timer_text.get_width()//2, hud_y + 8))

    # P1 左侧 HUD
    _draw_player_hud(surface, game.p1, font, font_small,
                     x_start=10, hud_y=hud_y, align_left=True)

    # P2 右侧 HUD
    _draw_player_hud(surface, game.p2, font, font_small,
                     x_start=w - 10, hud_y=hud_y, align_left=False)

    # 被动装置触发提示
    for notif in game.passive_trigger_notifications:
        alpha = notif["timer"] / 2.0
        if alpha <= 0:
            continue
        player = game.p1 if notif["player_id"] == 1 else game.p2
        notif_text = font.render(f"【{notif['device_name']}】已触发！", True, (180, 200, 140))

        # 显示在对应玩家的 HUD 上方
        if notif["player_id"] == 1:
            notif_x = 10
            notif_y = hud_y - 30
        else:
            notif_x = w - 10 - notif_text.get_width()
            notif_y = hud_y - 30

        if alpha < 1.0:
            temp_surf = pygame.Surface(notif_text.get_size(), pygame.SRCALPHA)
            temp_surf.blit(notif_text, (0, 0))
            temp_surf.set_alpha(int(255 * alpha))
            surface.blit(temp_surf, (notif_x, notif_y))
        else:
            surface.blit(notif_text, (notif_x, notif_y))


def _draw_player_hud(surface, player, font, font_small, x_start, hud_y, align_left):
    color = player.color
    x = x_start
    y = hud_y + 8

    # 血量
    hp_text = font.render(f"HP {player.hp:.0f}", True, color)
    if align_left:
        surface.blit(hp_text, (x, y))
    else:
        surface.blit(hp_text, (x - hp_text.get_width(), y))

    # 护盾显示 (Task 5.4)
    if player.shield > 0:
        shield_text = font_small.render(f"🛡 {player.shield}", True, (0, 220, 220))
        if align_left:
            surface.blit(shield_text, (x + hp_text.get_width() + 6, y + 4))
        else:
            surface.blit(shield_text, (x - hp_text.get_width() - shield_text.get_width() - 6, y + 4))

    # 状态效果图标
    active_effects = player.get_active_status_effects()
    if active_effects:
        icon_gap = 20
        if align_left:
            icon_x = x + hp_text.get_width() + 80
        else:
            icon_x = x - hp_text.get_width() - 80 - (len(active_effects) - 1) * icon_gap

        for i, (status_id, remaining, info) in enumerate(active_effects):
            current_x = icon_x + i * icon_gap
            icon_text = font_small.render(info["icon"], True, info["color"])
            surface.blit(icon_text, (current_x, y + 2))

    y += 26

    # 费用条
    mana_label = font_small.render(f"费 {player.mana:.0f}/{player.MAX_MANA}", True, (120, 180, 255))
    if align_left:
        surface.blit(mana_label, (x, y))
        _draw_bar(surface, x + 80, y + 2, 100, 10,
                  player.mana / player.MAX_MANA, (80, 130, 220))
    else:
        surface.blit(mana_label, (x - mana_label.get_width(), y))
        _draw_bar(surface, x - 80 - 100, y + 2, 100, 10,
                  player.mana / player.MAX_MANA, (80, 130, 220))

    y += 18

    # 步数条
    steps_label = font_small.render(f"步 {player.steps:.0f}/{player.MAX_STEPS}", True, (120, 220, 140))
    if align_left:
        surface.blit(steps_label, (x, y))
        _draw_bar(surface, x + 80, y + 2, 100, 10,
                  player.steps / player.MAX_STEPS, (60, 180, 80))
    else:
        surface.blit(steps_label, (x - steps_label.get_width(), y))
        _draw_bar(surface, x - 80 - 100, y + 2, 100, 10,
                  player.steps / player.MAX_STEPS, (60, 180, 80))

    y += 22

    # 手牌
    card_w, card_h = 70, 45
    gap = 4
    total_w = 5 * card_w + 4 * gap

    if align_left:
        cx = x
    else:
        cx = x - total_w

    for i, card_id in enumerate(player.hand):
        card = CARD_DEFS[card_id]
        cx_i = cx + i * (card_w + gap)
        suit_color = SUIT_COLOR.get(card.suit, (200, 200, 200))

        # 卡牌背景
        can_afford = (player.mana >= player.effective_cost(card_id)
                      and (card.step_cost == 0 or player.steps >= card.step_cost))
        bg_color = (45, 50, 58) if can_afford else (30, 30, 35)
        border_color = suit_color if can_afford else (80, 80, 80)
        pygame.draw.rect(surface, bg_color, (cx_i, y, card_w, card_h), border_radius=4)
        pygame.draw.rect(surface, border_color, (cx_i, y, card_w, card_h), 1, border_radius=4)

        # 花色
        suit_surf = font_small.render(card.suit, True, suit_color)
        surface.blit(suit_surf, (cx_i + 3, y + 2))

        # 费用
        cost_surf = font_small.render(str(card.cost), True, (200, 200, 100))
        surface.blit(cost_surf, (cx_i + card_w - 14, y + 2))

        # 牌名（截短）
        name = card.name if len(card.name) <= 4 else card.name[:4]
        name_surf = font_small.render(name, True, (200, 200, 200))
        surface.blit(name_surf, (cx_i + card_w//2 - name_surf.get_width()//2,
                                  y + card_h//2 - 2))

        # 按键提示
        keys_p1 = ["Q", "E", "R", "F", "G"]
        keys_p2 = ["1", "2", "3", "4", "5"]
        key_label = keys_p1[i] if player.id == 1 else keys_p2[i]
        key_surf = font_small.render(key_label, True, (120, 120, 120))
        surface.blit(key_surf, (cx_i + card_w//2 - key_surf.get_width()//2,
                                 y + card_h - 14))

    # 施法提示
    if player.casting:
        cast_card = CARD_DEFS[player.casting]
        ratio = 1 - (player.cast_timer / cast_card.cast_time)
        cast_text = font_small.render(f"施法中 {cast_card.name}...", True, (255, 220, 80))
        cast_bar_w = 120
        cast_bar_h = 8
        if align_left:
            surface.blit(cast_text, (x, y + card_h + 4))
            _draw_bar(surface, x, y + card_h + 20, cast_bar_w, cast_bar_h, ratio, (255, 220, 80))
        else:
            surface.blit(cast_text, (x - cast_text.get_width(), y + card_h + 4))
            _draw_bar(surface, x - cast_bar_w, y + card_h + 20, cast_bar_w, cast_bar_h, ratio, (255, 220, 80))

    # 伙伴槽 (Tasks 12.1, 12.2)
    y += card_h + 6
    slot_w, slot_h = 60, 22
    gap_s = 4
    UNLOCK_LABELS = ["Z", "X", "C"] if player.id == 1 else ["7", "8", "9"]
    from cards import COMPANION_DEFS as _COMP_DEFS
    def _comp_name(cid):
        if cid is None:
            return "空"
        return _COMP_DEFS[cid].name if cid in _COMP_DEFS else cid

    for i, slot in enumerate(player.companion_slots):
        sx = (x + i * (slot_w + gap_s)) if align_left else (x - (3 - i) * (slot_w + gap_s))
        if not slot["unlocked"]:
            # 未解锁：显示倒计时
            remaining = max(0, slot["unlock_time"] - getattr(player, '_elapsed_ref', 0))
            bg = (30, 30, 35)
            pygame.draw.rect(surface, bg, (sx, y, slot_w, slot_h), border_radius=3)
            pygame.draw.rect(surface, (80, 80, 80), (sx, y, slot_w, slot_h), 1, border_radius=3)
            t = font_small.render(f"{remaining:.0f}s", True, (120, 120, 120))
            surface.blit(t, (sx + slot_w // 2 - t.get_width() // 2, y + 3))
        elif slot["used"]:
            # 已使用：灰色
            pygame.draw.rect(surface, (40, 40, 40), (sx, y, slot_w, slot_h), border_radius=3)
            pygame.draw.rect(surface, (70, 70, 70), (sx, y, slot_w, slot_h), 1, border_radius=3)
            name = _comp_name(slot["card_id"])[:3]
            t = font_small.render(name, True, (80, 80, 80))
            surface.blit(t, (sx + slot_w // 2 - t.get_width() // 2, y + 3))
        else:
            # 可用：高亮
            color = (200, 80, 140) if slot["card_id"] == "crimson_mage" else (80, 160, 220)
            pygame.draw.rect(surface, (45, 50, 58), (sx, y, slot_w, slot_h), border_radius=3)
            pygame.draw.rect(surface, color, (sx, y, slot_w, slot_h), 1, border_radius=3)
            name = _comp_name(slot["card_id"])[:3]
            t = font_small.render(f"{UNLOCK_LABELS[i]}:{name}", True, color)
            surface.blit(t, (sx + slot_w // 2 - t.get_width() // 2, y + 3))

    # 被动装置列表 (Tasks 15.1, 15.2)
    if player.passive_devices:
        y += slot_h + 4
        px = x_start
        for device in player.passive_devices:
            dev_color = (80, 80, 80) if device.triggered else (180, 200, 140)
            t = font_small.render(f"[{device.name}]", True, dev_color)
            if align_left:
                surface.blit(t, (px, y))
                px += t.get_width() + 4
            else:
                px -= t.get_width() + 4
                surface.blit(t, (px, y))


def _draw_bar(surface, x, y, w, h, ratio, color):
    pygame.draw.rect(surface, (50, 50, 50), (x, y, w, h))
    pygame.draw.rect(surface, color, (x, y, int(w * max(0, min(1, ratio))), h))


def draw_winner(surface, winner, font_big):
    w, h = surface.get_size()
    overlay = pygame.Surface((w, h), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 160))
    surface.blit(overlay, (0, 0))

    if winner == 0:
        text = "平局！"
    else:
        text = f"P{winner} 获胜！"

    t = font_big.render(text, True, (255, 220, 80))
    surface.blit(t, (w//2 - t.get_width()//2, h//2 - t.get_height()//2))

    hint = font_big.render("按 R 重新开始", True, (180, 180, 180))
    surface.blit(hint, (w//2 - hint.get_width()//2, h//2 + 50))

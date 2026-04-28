"""
卡组选择界面
对局开始前，双方玩家依次选择：
  1. 从40张普通卡中选10张
  2. 从12张伙伴卡中选3张
"""
import pygame
import math
from cards import CARD_DEFS, COMPANION_DEFS, FULL_CARD_POOL, FULL_COMPANION_POOL, DEFAULT_DECK, DEFAULT_COMPANIONS

# 花色颜色
SUIT_COLOR = {
    "♥": (220, 80,  80),
    "♠": (100, 140, 220),
    "♣": (80,  200, 120),
    "♦": (220, 180, 60),
}

# 花色顺序（用于排列卡牌）
SUIT_ORDER = ["♥", "♠", "♦", "♣"]

BG_COLOR       = (18, 20, 26)
PANEL_COLOR    = (28, 32, 40)
BORDER_COLOR   = (60, 65, 75)
TEXT_COLOR     = (210, 215, 220)
DIM_COLOR      = (100, 105, 110)
SELECTED_BG    = (45, 55, 70)
CONFIRM_COLOR  = (60, 180, 80)
CONFIRM_HOVER  = (80, 210, 100)
RESET_COLOR    = (180, 80, 60)
RESET_HOVER    = (210, 100, 80)

# 卡牌基础尺寸（用于计算缩放）
BASE_CARD_W, BASE_CARD_H = 88, 58
BASE_COMP_W, BASE_COMP_H = 110, 68
CARD_GAP_X, CARD_GAP_Y = 6, 6
COMP_GAP_X, COMP_GAP_Y = 8, 8

# 最小/最大窗口尺寸
MIN_WINDOW_W = 800
MIN_WINDOW_H = 600


class DeckSelectScreen:
    """
    卡组选择界面。
    流程：
      phase='normal_cards'  → P1选10张 → P2选10张
      phase='companions'    → P1选3张  → P2选3张
      done=True             → 返回结果
    """

    def __init__(self, screen, fonts):
        self.screen = screen
        self.font_big, self.font, self.font_small = fonts
        self.w, self.h = screen.get_size()

        self.phase = 'normal_cards'   # 'normal_cards' | 'companions'
        self.current_player = 1       # 1 or 2

        self.p1_deck: list[str] = []
        self.p2_deck: list[str] = []
        self.p1_companions: list[str] = []
        self.p2_companions: list[str] = []

        self.done = False

        # 鼠标悬停
        self._hover_id: str | None = None
        # 按钮矩形（每帧重建）
        self._confirm_rect: pygame.Rect | None = None
        self._reset_rect: pygame.Rect | None = None
        self._skip_rect: pygame.Rect | None = None
        # 卡牌矩形缓存 {card_id: pygame.Rect}
        self._card_rects: dict[str, pygame.Rect] = {}

        # 滚动偏移（暂不需要，卡牌全部可见）
        self._scroll_y = 0

        # 自适应布局参数
        self._update_layout_params()

    def _update_layout_params(self):
        """根据当前窗口大小更新布局参数"""
        w, h = self.w, self.h

        # 计算可用空间（减去标题、按钮区域）
        header_h = 70  # 标题区域高度
        btn_area_h = 70  # 按钮区域高度
        available_h = h - header_h - btn_area_h
        available_w = w - 60  # 左右各留 30px

        # 计算卡牌缩放比例
        # 普通卡：4行（4个花色），每行最多10张
        # 伙伴卡：4行，每行最多3张
        is_companion = self.phase == 'companions'

        if is_companion:
            base_card_w = BASE_COMP_W
            base_card_h = BASE_COMP_H
            cards_per_suit = 3  # 每个花色3张伙伴
        else:
            base_card_w = BASE_CARD_W
            base_card_h = BASE_CARD_H
            cards_per_suit = 10  # 每个花色10张卡

        # 计算每行能容纳的最大卡牌数
        gap = COMP_GAP_X if is_companion else CARD_GAP_X
        row_gap = COMP_GAP_Y + 8 if is_companion else CARD_GAP_Y + 4

        # 计算最大列数（考虑右侧面板空间）
        panel_min_w = 180  # 右侧面板最小宽度
        grid_max_w = available_w - panel_min_w - 20

        # 计算合适的缩放比例
        # 首先计算不缩放时需要的空间
        unscaled_row_w = cards_per_suit * (base_card_w + gap) - gap
        unscaled_total_h = 4 * (base_card_h + row_gap) - row_gap

        # 计算缩放比例
        scale_w = grid_max_w / unscaled_row_w if unscaled_row_w > grid_max_w else 1.0
        scale_h = available_h / unscaled_total_h if unscaled_total_h > available_h else 1.0
        scale = min(scale_w, scale_h, 1.2)  # 最大放大1.2倍
        scale = max(scale, 0.6)  # 最小缩小0.6倍

        self.card_scale = scale
        self.card_w = int(base_card_w * scale)
        self.card_h = int(base_card_h * scale)
        self.gap_x = int(gap * scale)
        self.row_gap = int(row_gap * scale)

        # 计算实际列数
        self.max_cols = cards_per_suit  # 固定行数，按花色排列

        # 计算面板位置
        self.grid_left = 30
        self.grid_top = header_h

        # 计算右侧面板位置
        grid_total_w = self.max_cols * (self.card_w + self.gap_x) - self.gap_x
        self.panel_x = self.grid_left + grid_total_w + 20
        self.panel_w = max(panel_min_w, w - self.panel_x - 10)
        self.panel_y = header_h
        self.panel_h = available_h

    def _handle_resize(self, new_w: int, new_h: int):
        """处理窗口大小变化"""
        # 确保最小窗口大小
        new_w = max(new_w, MIN_WINDOW_W)
        new_h = max(new_h, MIN_WINDOW_H)
        self.w, self.h = new_w, new_h
        # 重新设置窗口大小
        self.screen = pygame.display.set_mode((new_w, new_h), pygame.RESIZABLE)
        # 更新布局参数
        self._update_layout_params()

    # ── 当前选择列表 ──────────────────────────────────────────────────────────
    @property
    def _current_selection(self) -> list[str]:
        if self.phase == 'normal_cards':
            return self.p1_deck if self.current_player == 1 else self.p2_deck
        else:
            return self.p1_companions if self.current_player == 1 else self.p2_companions

    @property
    def _max_selection(self) -> int:
        return 10 if self.phase == 'normal_cards' else 3

    @property
    def _pool(self) -> list[str]:
        return FULL_CARD_POOL if self.phase == 'normal_cards' else FULL_COMPANION_POOL

    # ── 事件处理 ──────────────────────────────────────────────────────────────
    def handle_event(self, event: pygame.event.Event):
        if self.done:
            return

        # 窗口大小变化事件
        if event.type == pygame.VIDEORESIZE:
            self._handle_resize(event.w, event.h)
            return

        if event.type == pygame.MOUSEMOTION:
            mx, my = event.pos
            self._hover_id = None
            for cid, rect in self._card_rects.items():
                if rect.collidepoint(mx, my):
                    self._hover_id = cid
                    break

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            # 确认按钮
            if self._confirm_rect and self._confirm_rect.collidepoint(mx, my):
                self._confirm()
                return
            # 重置按钮
            if self._reset_rect and self._reset_rect.collidepoint(mx, my):
                self._reset_selection()
                return
            # 跳过（使用默认）
            if self._skip_rect and self._skip_rect.collidepoint(mx, my):
                self._skip_to_default()
                return
            # 卡牌点击
            for cid, rect in self._card_rects.items():
                if rect.collidepoint(mx, my):
                    self._toggle(cid)
                    break

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                self._confirm()
            elif event.key == pygame.K_ESCAPE:
                self._reset_selection()

    def _toggle(self, card_id: str):
        sel = self._current_selection
        if card_id in sel:
            sel.remove(card_id)
        else:
            if len(sel) < self._max_selection:
                sel.append(card_id)

    def _confirm(self):
        if len(self._current_selection) < self._max_selection:
            return   # 未选满，不允许确认
        self._advance()

    def _advance(self):
        """推进到下一个选择阶段"""
        if self.phase == 'normal_cards':
            if self.current_player == 1:
                self.current_player = 2
            else:
                # 两人都选完普通卡，进入伙伴选择
                self.phase = 'companions'
                self.current_player = 1
                # 阶段切换，重新计算布局参数
                self._update_layout_params()
        else:  # companions
            if self.current_player == 1:
                self.current_player = 2
            else:
                self.done = True

    def _reset_selection(self):
        sel = self._current_selection
        sel.clear()

    def _skip_to_default(self):
        """当前玩家使用默认配置跳过"""
        if self.phase == 'normal_cards':
            sel = self._current_selection
            sel.clear()
            sel.extend(DEFAULT_DECK)
        else:
            sel = self._current_selection
            sel.clear()
            sel.extend(DEFAULT_COMPANIONS)
        self._advance()

    # ── 更新 ──────────────────────────────────────────────────────────────────
    def update(self):
        pass

    # ── 渲染 ──────────────────────────────────────────────────────────────────
    def draw(self):
        # 每帧更新窗口大小和布局参数
        current_w, current_h = self.screen.get_size()
        if current_w != self.w or current_h != self.h:
            self.w, self.h = current_w, current_h
            self._update_layout_params()

        self._card_rects.clear()
        surf = self.screen
        surf.fill(BG_COLOR)

        if self.phase == 'normal_cards':
            self._draw_normal_cards_phase(surf)
        else:
            self._draw_companions_phase(surf)

        # 悬停提示（最后绘制，确保在最上层）
        if self._hover_id:
            self._draw_tooltip(surf, self._hover_id)

    def _draw_normal_cards_phase(self, surf: pygame.Surface):
        w, h = self.w, self.h

        # 标题
        p_color = (220, 80, 80) if self.current_player == 1 else (80, 120, 220)
        title = self.font_big.render(
            f"P{self.current_player} 选择普通卡组（{len(self._current_selection)}/10）",
            True, p_color)
        surf.blit(title, (w // 2 - title.get_width() // 2, 12))

        # 副标题
        sub = self.font_small.render("点击卡牌选择/取消，选满10张后按 Enter 或点击「确认」", True, DIM_COLOR)
        surf.blit(sub, (w // 2 - sub.get_width() // 2, 52))

        # 卡牌网格（按花色分行）- 使用自适应布局参数
        sel = self._current_selection

        for suit_idx, suit in enumerate(SUIT_ORDER):
            suit_cards = [cid for cid in FULL_CARD_POOL if CARD_DEFS[cid].suit == suit]
            row_y = self.grid_top + suit_idx * (self.card_h + self.row_gap)

            # 花色标签
            sc = SUIT_COLOR[suit]
            label = self.font_small.render(suit, True, sc)
            surf.blit(label, (8, row_y + self.card_h // 2 - label.get_height() // 2))

            for col_idx, cid in enumerate(suit_cards):
                cx = self.grid_left + col_idx * (self.card_w + self.gap_x)
                cy = row_y
                rect = pygame.Rect(cx, cy, self.card_w, self.card_h)
                self._card_rects[cid] = rect
                self._draw_card(surf, cid, rect, cid in sel, self._hover_id == cid)

        # 已选列表（右侧面板）- 使用自适应布局参数
        panel_x = self.panel_x
        panel_w = self.panel_w
        panel_y = self.panel_y
        panel_h = self.panel_h
        pygame.draw.rect(surf, PANEL_COLOR, (panel_x, panel_y, panel_w, panel_h), border_radius=6)
        pygame.draw.rect(surf, BORDER_COLOR, (panel_x, panel_y, panel_w, panel_h), 1, border_radius=6)

        sel_title = self.font_small.render("已选卡牌", True, TEXT_COLOR)
        surf.blit(sel_title, (panel_x + 8, panel_y + 6))

        for i, cid in enumerate(sel):
            card = CARD_DEFS[cid]
            sc = SUIT_COLOR.get(card.suit, TEXT_COLOR)
            t = self.font_small.render(f"{card.suit}{card.name} ({card.cost}费)", True, sc)
            surf.blit(t, (panel_x + 8, panel_y + 26 + i * 18))

        # 底部按钮区
        btn_y = h - 60
        self._draw_buttons(surf, btn_y)

    def _draw_companions_phase(self, surf: pygame.Surface):
        w, h = self.w, self.h

        p_color = (220, 80, 80) if self.current_player == 1 else (80, 120, 220)
        title = self.font_big.render(
            f"P{self.current_player} 选择伙伴卡（{len(self._current_selection)}/3）",
            True, p_color)
        surf.blit(title, (w // 2 - title.get_width() // 2, 12))

        sub = self.font_small.render("从12张伙伴卡中选3张，按 Enter 或点击「确认」", True, DIM_COLOR)
        surf.blit(sub, (w // 2 - sub.get_width() // 2, 52))

        # 伙伴卡网格（按花色分组）- 使用自适应布局参数
        sel = self._current_selection

        for suit_idx, suit in enumerate(SUIT_ORDER):
            comp_ids = [cid for cid in FULL_COMPANION_POOL if COMPANION_DEFS[cid].suit == suit]
            row_y = self.grid_top + suit_idx * (self.card_h + self.row_gap)

            sc = SUIT_COLOR[suit]
            label = self.font_small.render(suit, True, sc)
            surf.blit(label, (8, row_y + self.card_h // 2 - label.get_height() // 2))

            for col_idx, cid in enumerate(comp_ids):
                cx = self.grid_left + col_idx * (self.card_w + self.gap_x)
                cy = row_y
                rect = pygame.Rect(cx, cy, self.card_w, self.card_h)
                self._card_rects[cid] = rect
                self._draw_companion_card(surf, cid, rect, cid in sel, self._hover_id == cid)

        # 已选列表 - 使用自适应布局参数
        panel_x = self.panel_x
        panel_w = self.panel_w
        panel_y = self.panel_y
        panel_h = self.panel_h
        pygame.draw.rect(surf, PANEL_COLOR, (panel_x, panel_y, panel_w, panel_h), border_radius=6)
        pygame.draw.rect(surf, BORDER_COLOR, (panel_x, panel_y, panel_w, panel_h), 1, border_radius=6)

        sel_title = self.font_small.render("已选伙伴", True, TEXT_COLOR)
        surf.blit(sel_title, (panel_x + 8, panel_y + 6))

        for i, cid in enumerate(sel):
            comp = COMPANION_DEFS[cid]
            sc = SUIT_COLOR.get(comp.suit, TEXT_COLOR)
            t = self.font_small.render(f"{comp.suit}{comp.name}", True, sc)
            surf.blit(t, (panel_x + 8, panel_y + 26 + i * 22))

        btn_y = h - 60
        self._draw_buttons(surf, btn_y)

    def _draw_card(self, surf: pygame.Surface, card_id: str,
                   rect: pygame.Rect, selected: bool, hovered: bool):
        card = CARD_DEFS[card_id]
        sc = SUIT_COLOR.get(card.suit, TEXT_COLOR)

        if selected:
            bg = SELECTED_BG
            border = sc
            border_w = 2
        elif hovered:
            bg = (38, 44, 54)
            border = (160, 165, 175)
            border_w = 1
        else:
            bg = (28, 32, 40)
            border = BORDER_COLOR
            border_w = 1

        pygame.draw.rect(surf, bg, rect, border_radius=4)
        pygame.draw.rect(surf, border, rect, border_w, border_radius=4)

        # 花色
        suit_surf = self.font_small.render(card.suit, True, sc)
        surf.blit(suit_surf, (rect.x + 3, rect.y + 2))

        # 费用
        cost_surf = self.font_small.render(str(card.cost), True, (200, 200, 100))
        surf.blit(cost_surf, (rect.right - 14, rect.y + 2))

        # 牌名（最多4字）
        name = card.name if len(card.name) <= 4 else card.name[:4]
        name_surf = self.font_small.render(name, True, TEXT_COLOR if not selected else (255, 255, 255))
        surf.blit(name_surf, (rect.centerx - name_surf.get_width() // 2,
                               rect.centery - name_surf.get_height() // 2))

        # 选中标记
        if selected:
            check = self.font_small.render("✓", True, (100, 220, 100))
            surf.blit(check, (rect.right - 16, rect.bottom - 18))

    def _draw_companion_card(self, surf: pygame.Surface, comp_id: str,
                              rect: pygame.Rect, selected: bool, hovered: bool):
        comp = COMPANION_DEFS[comp_id]
        sc = SUIT_COLOR.get(comp.suit, TEXT_COLOR)

        if selected:
            bg = SELECTED_BG
            border = sc
            border_w = 2
        elif hovered:
            bg = (38, 44, 54)
            border = (160, 165, 175)
            border_w = 1
        else:
            bg = (28, 32, 40)
            border = BORDER_COLOR
            border_w = 1

        pygame.draw.rect(surf, bg, rect, border_radius=4)
        pygame.draw.rect(surf, border, rect, border_w, border_radius=4)

        # 花色
        suit_surf = self.font_small.render(comp.suit, True, sc)
        surf.blit(suit_surf, (rect.x + 3, rect.y + 2))

        # 名称
        name = comp.name if len(comp.name) <= 4 else comp.name[:4]
        name_surf = self.font_small.render(name, True, TEXT_COLOR if not selected else (255, 255, 255))
        surf.blit(name_surf, (rect.centerx - name_surf.get_width() // 2,
                               rect.y + 20))

        # HP
        hp_surf = self.font_small.render(f"HP {comp.hp}", True, DIM_COLOR)
        surf.blit(hp_surf, (rect.centerx - hp_surf.get_width() // 2, rect.y + 38))

        if selected:
            check = self.font_small.render("✓", True, (100, 220, 100))
            surf.blit(check, (rect.right - 16, rect.bottom - 18))

    def _draw_tooltip(self, surf: pygame.Surface, card_id: str):
        """在鼠标旁绘制卡牌/伙伴悬停提示"""
        mx, my = pygame.mouse.get_pos()
        is_companion = self.phase == 'companions'

        if is_companion:
            from cards import COMPANION_DEFS
            if card_id not in COMPANION_DEFS:
                return
            comp = COMPANION_DEFS[card_id]
            sc = SUIT_COLOR.get(comp.suit, TEXT_COLOR)
            lines = [
                (f"{comp.suit} {comp.name}", sc),
                (f"HP: {comp.hp}  ATK: {comp.attack}", DIM_COLOR),
                (comp.description[:28] if hasattr(comp, 'description') else "", DIM_COLOR),
            ]
        else:
            if card_id not in CARD_DEFS:
                return
            card = CARD_DEFS[card_id]
            sc = SUIT_COLOR.get(card.suit, TEXT_COLOR)
            cost_str = f"{card.cost}费"
            if card.step_cost:
                cost_str += f" +{card.step_cost}步"
            lines = [
                (f"{card.suit} {card.name}", sc),
                (cost_str, (200, 200, 100)),
                (card.card_type, DIM_COLOR),
                (card.description[:28], (180, 180, 180)),
            ]

        lines = [(t, c) for t, c in lines if t]
        pad = 8
        line_h = self.font_small.get_height() + 3
        tip_w = max(self.font_small.size(t)[0] for t, _ in lines) + pad * 2
        tip_h = len(lines) * line_h + pad * 2

        tx = min(mx + 14, self.w - tip_w - 4)
        ty = min(my + 14, self.h - tip_h - 4)

        pygame.draw.rect(surf, (22, 26, 34), (tx, ty, tip_w, tip_h), border_radius=5)
        pygame.draw.rect(surf, BORDER_COLOR, (tx, ty, tip_w, tip_h), 1, border_radius=5)
        for i, (text, color) in enumerate(lines):
            t = self.font_small.render(text, True, color)
            surf.blit(t, (tx + pad, ty + pad + i * line_h))

    def _draw_buttons(self, surf: pygame.Surface, btn_y: int):
        w = self.w
        sel_count = len(self._current_selection)
        max_sel = self._max_selection
        can_confirm = sel_count >= max_sel

        # 确认按钮
        confirm_w, confirm_h = 120, 38
        confirm_x = w // 2 - confirm_w - 10
        self._confirm_rect = pygame.Rect(confirm_x, btn_y, confirm_w, confirm_h)
        mx, my = pygame.mouse.get_pos()
        c_hover = self._confirm_rect.collidepoint(mx, my)
        c_color = CONFIRM_HOVER if (can_confirm and c_hover) else (CONFIRM_COLOR if can_confirm else (60, 80, 60))
        pygame.draw.rect(surf, c_color, self._confirm_rect, border_radius=6)
        pygame.draw.rect(surf, (100, 200, 120) if can_confirm else BORDER_COLOR,
                         self._confirm_rect, 1, border_radius=6)
        ct = self.font.render("确认 (Enter)", True, (255, 255, 255) if can_confirm else DIM_COLOR)
        surf.blit(ct, (self._confirm_rect.centerx - ct.get_width() // 2,
                        self._confirm_rect.centery - ct.get_height() // 2))

        # 重置按钮
        reset_w, reset_h = 120, 38
        reset_x = w // 2 + 10
        self._reset_rect = pygame.Rect(reset_x, btn_y, reset_w, reset_h)
        r_hover = self._reset_rect.collidepoint(mx, my)
        r_color = RESET_HOVER if r_hover else RESET_COLOR
        pygame.draw.rect(surf, r_color, self._reset_rect, border_radius=6)
        pygame.draw.rect(surf, (200, 100, 80), self._reset_rect, 1, border_radius=6)
        rt = self.font.render("重置 (Esc)", True, (255, 255, 255))
        surf.blit(rt, (self._reset_rect.centerx - rt.get_width() // 2,
                        self._reset_rect.centery - rt.get_height() // 2))

        # 跳过（使用默认）按钮
        skip_w, skip_h = 140, 38
        skip_x = w // 2 + reset_w + 20
        self._skip_rect = pygame.Rect(skip_x, btn_y, skip_w, skip_h)
        s_hover = self._skip_rect.collidepoint(mx, my)
        s_color = (80, 80, 120) if s_hover else (55, 55, 85)
        pygame.draw.rect(surf, s_color, self._skip_rect, border_radius=6)
        pygame.draw.rect(surf, BORDER_COLOR, self._skip_rect, 1, border_radius=6)
        st = self.font.render("使用默认跳过", True, DIM_COLOR)
        surf.blit(st, (self._skip_rect.centerx - st.get_width() // 2,
                        self._skip_rect.centery - st.get_height() // 2))

        # 进度提示
        prog = self.font_small.render(
            f"已选 {sel_count}/{max_sel}  {'✓ 可确认' if can_confirm else f'还需选 {max_sel - sel_count} 张'}",
            True, (100, 220, 100) if can_confirm else (200, 180, 80))
        surf.blit(prog, (w // 2 - prog.get_width() // 2, btn_y - 24))

    # ── 结果 ──────────────────────────────────────────────────────────────────
    def get_result(self):
        """返回 (p1_deck, p2_deck, p1_companions, p2_companions)"""
        return (
            list(self.p1_deck),
            list(self.p2_deck),
            list(self.p1_companions),
            list(self.p2_companions),
        )

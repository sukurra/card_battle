"""
卡牌对战原型 v0.1
操作说明：
  P1: WASD 移动，Q/E/R/F/G 打出手牌槽 1~5
  P2: 方向键移动，小键盘 1/2/3/4/5 打出手牌槽 1~5
  R: 重新开始（重新进入卡组选择）
"""
import pygame
import sys
from game import Game, ARENA_W, ARENA_H
from ui import draw_hud, draw_winner, HUD_H
from deck_select import DeckSelectScreen

BASE_WINDOW_W = ARENA_W
BASE_WINDOW_H = ARENA_H + HUD_H
FPS = 60

# 窗口缩放模式
SCALE_MODE_FIT = "fit"  # 保持比例，适应窗口
SCALE_MODE_STRETCH = "stretch"  # 拉伸填充
SCALE_MODE_CENTER = "center"  # 居中，不缩放


def load_fonts():
    import os
    cn_font_paths = [
        "C:/Windows/Fonts/msyh.ttc",    # 微软雅黑
        "C:/Windows/Fonts/simhei.ttf",  # 黑体
        "C:/Windows/Fonts/simsun.ttc",  # 宋体
    ]
    cn_font_path = None
    for p in cn_font_paths:
        if os.path.exists(p):
            cn_font_path = p
            break

    if cn_font_path:
        font_big   = pygame.font.Font(cn_font_path, 36)
        font       = pygame.font.Font(cn_font_path, 22)
        font_small = pygame.font.Font(cn_font_path, 16)
    else:
        font_big   = pygame.font.Font(None, 36)
        font       = pygame.font.Font(None, 22)
        font_small = pygame.font.Font(None, 16)
    return font_big, font, font_small


def run_deck_select(screen, fonts, clock):
    """运行卡组选择界面，返回 (p1_deck, p2_deck, p1_companions, p2_companions)"""
    selector = DeckSelectScreen(screen, fonts)
    while not selector.done:
        dt = clock.tick(FPS) / 1000.0
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            selector.handle_event(event)
        selector.update()
        selector.draw()
        pygame.display.flip()
    return selector.get_result()


def calculate_scale(window_w: int, window_h: int, base_w: int, base_h: int, mode: str = SCALE_MODE_FIT) -> tuple[float, float, float, float]:
    """
    计算缩放比例和偏移量
    返回: (scale_x, scale_y, offset_x, offset_y)
    """
    if mode == SCALE_MODE_FIT:
        ratio = min(window_w / base_w, window_h / base_h)
        scale_x = scale_y = ratio
        offset_x = (window_w - base_w * scale_x) / 2
        offset_y = (window_h - base_h * scale_y) / 2
    elif mode == SCALE_MODE_STRETCH:
        scale_x = window_w / base_w
        scale_y = window_h / base_h
        offset_x = 0
        offset_y = 0
    else:  # SCALE_MODE_CENTER
        scale_x = scale_y = 1.0
        offset_x = (window_w - base_w) / 2
        offset_y = (window_h - base_h) / 2
    return scale_x, scale_y, offset_x, offset_y


def transform_mouse_pos(mx: int, my: int, scale_x: float, scale_y: float, offset_x: float, offset_y: float) -> tuple[int, int]:
    """将屏幕鼠标坐标转换为游戏内部坐标"""
    return (int((mx - offset_x) / scale_x), int((my - offset_y) / scale_y))


def main():
    pygame.init()
    # 使用 RESIZABLE 标志允许窗口调整大小
    screen = pygame.display.set_mode((BASE_WINDOW_W, BASE_WINDOW_H), pygame.RESIZABLE)
    pygame.display.set_caption("卡牌对战原型 v0.1 (可调整大小)")
    clock = pygame.time.Clock()

    # 创建固定分辨率的游戏表面
    game_surface = pygame.Surface((BASE_WINDOW_W, BASE_WINDOW_H))

    fonts = load_fonts()
    font_big, font, font_small = fonts

    # 当前窗口大小和缩放参数
    window_w, window_h = BASE_WINDOW_W, BASE_WINDOW_H
    scale_mode = SCALE_MODE_FIT
    scale_x, scale_y, offset_x, offset_y = 1.0, 1.0, 0.0, 0.0

    def update_scale():
        nonlocal scale_x, scale_y, offset_x, offset_y
        scale_x, scale_y, offset_x, offset_y = calculate_scale(
            window_w, window_h, BASE_WINDOW_W, BASE_WINDOW_H, scale_mode
        )

    update_scale()

    # 卡组选择
    p1_deck, p2_deck, p1_companions, p2_companions = run_deck_select(screen, fonts, clock)

    game = Game()
    game.reset(p1_deck=p1_deck, p2_deck=p2_deck,
               p1_companions=p1_companions, p2_companions=p2_companions)

    while True:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)   # 防止卡顿时dt过大

        events = pygame.event.get()
        transformed_events = []

        for event in events:
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.VIDEORESIZE:
                window_w, window_h = event.w, event.h
                # 确保最小窗口大小
                window_w = max(window_w, 640)
                window_h = max(window_h, 480)
                update_scale()
                # 重新设置窗口大小（确保最小尺寸）
                screen = pygame.display.set_mode((window_w, window_h), pygame.RESIZABLE)
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    # 重新开始：重新进入卡组选择
                    p1_deck, p2_deck, p1_companions, p2_companions = run_deck_select(screen, fonts, clock)
                    game = Game()
                    game.reset(p1_deck=p1_deck, p2_deck=p2_deck,
                               p1_companions=p1_companions, p2_companions=p2_companions)
                elif event.key == pygame.K_F1:
                    # 切换缩放模式
                    if scale_mode == SCALE_MODE_FIT:
                        scale_mode = SCALE_MODE_STRETCH
                    elif scale_mode == SCALE_MODE_STRETCH:
                        scale_mode = SCALE_MODE_CENTER
                    else:
                        scale_mode = SCALE_MODE_FIT
                    update_scale()

            # 转换鼠标坐标
            if hasattr(event, 'pos'):
                mx, my = event.pos
                new_mx, new_my = transform_mouse_pos(mx, my, scale_x, scale_y, offset_x, offset_y)
                # 创建修改后的事件
                from copy import copy
                new_event = copy(event)
                new_event.pos = (new_mx, new_my)
                transformed_events.append(new_event)
            else:
                transformed_events.append(event)

        game.update(dt, transformed_events)

        # 绘制到游戏表面
        game_surface.fill((30, 35, 40))
        game.draw(game_surface, font_small)
        draw_hud(game_surface, game, font, font_small, ARENA_H)

        if game.winner is not None:
            draw_winner(game_surface, game.winner, font_big)

        # 将游戏表面缩放到窗口
        if scale_mode == SCALE_MODE_FIT or scale_mode == SCALE_MODE_CENTER:
            # 保持比例缩放
            scaled_w = int(BASE_WINDOW_W * scale_x)
            scaled_h = int(BASE_WINDOW_H * scale_y)
            scaled_surf = pygame.transform.scale(game_surface, (scaled_w, scaled_h))
            # 居中显示
            screen.fill((20, 22, 28))
            screen.blit(scaled_surf, (int(offset_x), int(offset_y)))
        else:
            # 拉伸填充
            scaled_surf = pygame.transform.scale(game_surface, (window_w, window_h))
            screen.blit(scaled_surf, (0, 0))

        pygame.display.flip()


if __name__ == "__main__":
    main()

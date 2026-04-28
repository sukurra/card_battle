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

WINDOW_W = ARENA_W
WINDOW_H = ARENA_H + HUD_H
FPS = 60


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


def main():
    pygame.init()
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
    pygame.display.set_caption("卡牌对战原型 v0.1")
    clock = pygame.time.Clock()

    fonts = load_fonts()
    font_big, font, font_small = fonts

    # 卡组选择
    p1_deck, p2_deck, p1_companions, p2_companions = run_deck_select(screen, fonts, clock)

    game = Game()
    game.reset(p1_deck=p1_deck, p2_deck=p2_deck,
               p1_companions=p1_companions, p2_companions=p2_companions)

    while True:
        dt = clock.tick(FPS) / 1000.0
        dt = min(dt, 0.05)   # 防止卡顿时dt过大

        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    # 重新开始：重新进入卡组选择
                    p1_deck, p2_deck, p1_companions, p2_companions = run_deck_select(screen, fonts, clock)
                    game = Game()
                    game.reset(p1_deck=p1_deck, p2_deck=p2_deck,
                               p1_companions=p1_companions, p2_companions=p2_companions)

        game.update(dt, events)

        # 绘制
        game.draw(screen, font_small)
        draw_hud(screen, game, font, font_small, ARENA_H)

        if game.winner is not None:
            draw_winner(screen, game.winner, font_big)

        pygame.display.flip()


if __name__ == "__main__":
    main()

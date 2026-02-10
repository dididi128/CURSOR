# -*- coding: utf-8 -*-
"""
扫雷游戏 - 基于 Pygame
- 9×9 棋盘，10 颗雷
- 左键翻开格子，右键插旗/取消插旗
- 双击已翻开的数字格子：如果周围旗数等于数字，自动翻开周围未标记格子
- 首次点击不会踩雷
- 按R键或点击状态栏重新开始
"""

import pygame
import random
import sys

# ============== 常量配置 ==============
BOARD_SIZE = 9          # 棋盘行数、列数
MINE_COUNT = 10         # 雷的数量
CELL_SIZE = 40         # 每个格子的像素边长
PADDING = 2            # 格子之间的间隙
HEADER_HEIGHT = 50     # 顶部状态栏高度

# 颜色定义（RGB）
COLOR_BG = (45, 52, 70)
COLOR_GRID = (60, 70, 90)
COLOR_CELL_HIDDEN = (80, 95, 120)
COLOR_CELL_REVEALED = (55, 65, 85)
COLOR_TEXT = (230, 230, 230)
COLOR_MINE = (220, 80, 80)
COLOR_FLAG = (255, 180, 80)
COLOR_NUMS = [
    None,           # 0 不显示数字
    (0, 180, 255),  # 1 蓝
    (0, 200, 100),  # 2 绿
    (255, 90, 90),  # 3 红
    (120, 0, 180),  # 4 紫
    (180, 100, 0),  # 5 棕
    (0, 180, 160),  # 6 青
    (50, 50, 50),   # 7 深灰
    (120, 120, 120) # 8 灰
]


def create_board(first_click_pos):
    """
    创建棋盘数据。首次点击位置不布雷，保证第一次不会踩雷。
    first_click_pos: (row, col) 首次点击的格子坐标
    """
    # 初始化：-1 表示雷，0~8 表示周围雷数
    board = [[0 for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)]

    # 随机放置雷
    fr, fc = first_click_pos
    placed = 0
    while placed < MINE_COUNT:
        r = random.randint(0, BOARD_SIZE - 1)
        c = random.randint(0, BOARD_SIZE - 1)
        if board[r][c] == -1:
            continue
        if (r, c) == (fr, fc):
            continue
        board[r][c] = -1
        placed += 1

    # 计算每个非雷格周围雷数
    for r in range(BOARD_SIZE):
        for c in range(BOARD_SIZE):
            if board[r][c] == -1:
                continue
            count = 0
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE and board[nr][nc] == -1:
                        count += 1
            board[r][c] = count

    return board


class Game:
    """游戏主逻辑与状态"""

    def __init__(self):
        pygame.init()
        self.screen_width = BOARD_SIZE * CELL_SIZE + (BOARD_SIZE + 1) * PADDING
        self.screen_height = HEADER_HEIGHT + BOARD_SIZE * CELL_SIZE + (BOARD_SIZE + 1) * PADDING
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        pygame.display.set_caption("扫雷 - 9×9")

        self.font = pygame.font.SysFont("microsoftyahei,simhei", 22)
        self.font_big = pygame.font.SysFont("microsoftyahei,simhei", 20)

        # 游戏状态
        self.board = None           # 雷与数字数据，首次点击后生成
        self.revealed = []         # 是否已翻开
        self.flagged = []          # 是否已插旗
        self.game_over = False     # 是否已结束（赢或输）
        self.win = False           # 是否胜利
        self.first_click = True    # 是否尚未进行第一次点击
        self.last_click_time = 0   # 上次点击时间（用于双击检测）
        self.last_click_pos = None # 上次点击位置

        self._init_grid_state()

    def _init_grid_state(self):
        """初始化格子状态数组"""
        self.revealed = [[False] * BOARD_SIZE for _ in range(BOARD_SIZE)]
        self.flagged = [[False] * BOARD_SIZE for _ in range(BOARD_SIZE)]

    def reset_game(self):
        """重置游戏状态，开始新的一局"""
        self.board = None
        self.game_over = False
        self.win = False
        self.first_click = True
        self.last_click_time = 0
        self.last_click_pos = None
        self._init_grid_state()

    def get_cell_rect(self, row, col):
        """返回格子在屏幕上的矩形区域（用于绘制和点击检测）"""
        x = PADDING + col * (CELL_SIZE + PADDING)
        y = HEADER_HEIGHT + PADDING + row * (CELL_SIZE + PADDING)
        return pygame.Rect(x, y, CELL_SIZE, CELL_SIZE)

    def handle_click(self, row, col, right=False, double_click=False):
        """
        处理鼠标点击。
        right=True 表示右键（插旗/取消插旗），否则为左键（翻开）。
        double_click=True 表示双击（自动翻开周围安全格子）。
        """
        if self.game_over:
            return
        if row < 0 or row >= BOARD_SIZE or col < 0 or col >= BOARD_SIZE:
            return

        if right:
            # 右键：插旗或取消插旗（仅对未翻开的格子有效）
            if not self.revealed[row][col]:
                self.flagged[row][col] = not self.flagged[row][col]
            return

        # 左键：翻开
        if self.flagged[row][col]:
            return

        # 双击已翻开的数字格子：自动翻开周围未标记的格子
        if double_click and self.revealed[row][col] and self.board and self.board[row][col] > 0:
            self._auto_reveal_around(row, col)
            self._check_win()
            return

        # 普通左键点击未翻开的格子
        if self.revealed[row][col]:
            return

        if self.first_click:
            self.first_click = False
            self.board = create_board((row, col))

        if self.board[row][col] == -1:
            self.game_over = True
            self.win = False
            return

        self._reveal(row, col)
        # 翻开后自动标记明显是雷的格子
        self._auto_flag_mines()
        self._check_win()

    def _auto_reveal_around(self, row, col):
        """
        双击数字格子时，如果周围旗数等于数字，自动翻开周围未标记的格子
        同时自动标记明显是雷的格子（当周围数字等于未翻开格子数时）
        """
        if not self.board or self.board[row][col] <= 0:
            return

        # 统计周围已标记的旗数
        flag_count = 0
        hidden_neighbors = []
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if dr == 0 and dc == 0:
                    continue
                nr, nc = row + dr, col + dc
                if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE:
                    if self.flagged[nr][nc]:
                        flag_count += 1
                    elif not self.revealed[nr][nc]:
                        hidden_neighbors.append((nr, nc))

        # 如果旗数等于数字，翻开周围未标记的格子
        if flag_count == self.board[row][col]:
            for nr, nc in hidden_neighbors:
                if self.board[nr][nc] == -1:
                    # 踩雷了
                    self.game_over = True
                    self.win = False
                    return
                self._reveal(nr, nc)

        # 自动标记明显是雷的格子：扫描所有已翻开的数字格子
        self._auto_flag_mines()

    def _reveal(self, row, col):
        """递归翻开格子：若为 0 则继续翻开周围八格"""
        if row < 0 or row >= BOARD_SIZE or col < 0 or col >= BOARD_SIZE:
            return
        if self.revealed[row][col] or self.flagged[row][col]:
            return

        self.revealed[row][col] = True

        if self.board[row][col] == -1:
            return
        if self.board[row][col] == 0:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    self._reveal(row + dr, col + dc)

    def _auto_flag_mines(self):
        """
        自动标记明显是雷的格子
        规则：对于每个已翻开的数字格子，如果数字等于周围未翻开的格子数，则这些格子都是雷
        """
        if not self.board:
            return
        
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                if not self.revealed[r][c] or self.board[r][c] <= 0:
                    continue
                
                # 统计周围未翻开的格子
                hidden_neighbors = []
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < BOARD_SIZE and 0 <= nc < BOARD_SIZE:
                            if not self.revealed[nr][nc] and not self.flagged[nr][nc]:
                                hidden_neighbors.append((nr, nc))
                
                # 如果数字等于未翻开格子数，说明都是雷，自动标记
                if self.board[r][c] == len(hidden_neighbors):
                    for nr, nc in hidden_neighbors:
                        self.flagged[nr][nc] = True

    def _check_win(self):
        """检查是否已翻开所有非雷格子"""
        revealed_count = sum(
            1 for r in range(BOARD_SIZE) for c in range(BOARD_SIZE)
            if self.revealed[r][c]
        )
        if revealed_count == BOARD_SIZE * BOARD_SIZE - MINE_COUNT:
            self.game_over = True
            self.win = True

    def draw(self):
        """绘制整个界面"""
        self.screen.fill(COLOR_BG)

        # 顶部状态栏
        if self.game_over:
            status = "胜利！按R重新开始" if self.win else "踩雷了！按R重新开始"
        else:
            flag_count = sum(1 for r in range(BOARD_SIZE) for c in range(BOARD_SIZE) if self.flagged[r][c])
            status = f"雷: {MINE_COUNT - flag_count}  左键翻开 右键插旗 双击数字自动翻开 按R重新开始"
        text = self.font.render(status, True, COLOR_TEXT)
        status_rect = pygame.Rect(0, 0, self.screen_width, HEADER_HEIGHT)
        self.screen.blit(text, (PADDING, (HEADER_HEIGHT - text.get_height()) // 2))

        # 若尚未生成棋盘，只画空格子
        if self.board is None:
            for r in range(BOARD_SIZE):
                for c in range(BOARD_SIZE):
                    self._draw_cell(r, c, hidden=True, flagged=self.flagged[r][c], value=0)
            pygame.display.flip()
            return

        # 绘制每个格子
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                hidden = not self.revealed[r][c]
                flagged = self.flagged[r][c]
                value = self.board[r][c]
                # 游戏结束且踩雷：显示所有雷
                if self.game_over and value == -1:
                    hidden = False
                self._draw_cell(r, c, hidden=hidden, flagged=flagged, value=value)

        pygame.display.flip()

    def _draw_cell(self, row, col, hidden, flagged, value):
        """绘制单个格子"""
        rect = self.get_cell_rect(row, col)

        if hidden:
            color = COLOR_CELL_HIDDEN
            pygame.draw.rect(self.screen, color, rect)
            if flagged:
                # 插旗：画小三角/文字
                flag_text = self.font_big.render("P", True, COLOR_FLAG)
                tr = flag_text.get_rect(center=rect.center)
                self.screen.blit(flag_text, tr)
        else:
            color = COLOR_CELL_REVEALED
            pygame.draw.rect(self.screen, color, rect)
            if value == -1:
                # 雷
                pygame.draw.circle(self.screen, COLOR_MINE, rect.center, CELL_SIZE // 2 - 4)
                mine_text = self.font_big.render("*", True, (255, 255, 255))
                tr = mine_text.get_rect(center=rect.center)
                self.screen.blit(mine_text, tr)
            elif value > 0:
                # 数字
                num_color = COLOR_NUMS[value] if value < len(COLOR_NUMS) else COLOR_TEXT
                num_text = self.font.render(str(value), True, num_color)
                tr = num_text.get_rect(center=rect.center)
                self.screen.blit(num_text, tr)

        # 格子边框
        pygame.draw.rect(self.screen, COLOR_GRID, rect, 1)


def main():
    """主入口：事件循环与窗口"""
    game = Game()
    clock = pygame.time.Clock()
    DOUBLE_CLICK_TIME = 300  # 双击时间间隔（毫秒）

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            
            # 键盘事件：按R键重新开始
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_r:
                    game.reset_game()
            
            if event.type == pygame.MOUSEBUTTONDOWN:
                x, y = event.pos
                # 点击状态栏：重新开始
                if y < HEADER_HEIGHT:
                    game.reset_game()
                    continue
                
                y -= HEADER_HEIGHT
                col = (x - PADDING) // (CELL_SIZE + PADDING)
                row = (y - PADDING) // (CELL_SIZE + PADDING)
                if 0 <= row < BOARD_SIZE and 0 <= col < BOARD_SIZE:
                    # 检测双击
                    current_time = pygame.time.get_ticks()
                    is_double_click = False
                    if (event.button == 1 and  # 左键
                        game.last_click_pos == (row, col) and
                        current_time - game.last_click_time < DOUBLE_CLICK_TIME):
                        is_double_click = True
                    
                    game.handle_click(row, col, right=(event.button == 3), double_click=is_double_click)
                    
                    # 记录点击信息
                    if event.button == 1:  # 左键
                        game.last_click_time = current_time
                        game.last_click_pos = (row, col)

        game.draw()
        clock.tick(30)


if __name__ == "__main__":
    main()

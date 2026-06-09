import pygame
import math
import sys
from enum import Enum
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict, Set
from collections import defaultdict
import json

# Initialize Pygame
pygame.init()

# Constants
WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 900
HEX_SIZE = 25
BOARD_RADIUS = 8

# Colors
COLOR_WHITE = (255, 255, 255)
COLOR_BLACK = (0, 0, 0)
COLOR_YELLOW = (255, 223, 0)
COLOR_ORANGE = (255, 165, 0)
COLOR_RED = (255, 0, 0)
COLOR_LIGHT_GRAY = (200, 200, 200)
COLOR_DARK_GRAY = (50, 50, 50)
COLOR_BLUE = (0, 100, 255)
COLOR_GREEN = (0, 200, 0)
COLOR_GRAY = (128, 128, 128)


class BugType(Enum):
    QUEEN = 0
    ANT = 1
    GRASSHOPPER = 2
    BEETLE = 3
    SPIDER = 4


BUG_NAMES = {
    BugType.QUEEN: "Queen",
    BugType.ANT: "Ant",
    BugType.GRASSHOPPER: "Grasshopper",
    BugType.BEETLE: "Beetle",
    BugType.SPIDER: "Spider"
}

BUG_LETTERS = {
    BugType.QUEEN: "Q",
    BugType.ANT: "A",
    BugType.GRASSHOPPER: "G",
    BugType.BEETLE: "B",
    BugType.SPIDER: "S"
}

INITIAL_BUGS = {
    BugType.QUEEN: 1,
    BugType.ANT: 3,
    BugType.GRASSHOPPER: 3,
    BugType.BEETLE: 2,
    BugType.SPIDER: 2
}


class Player(Enum):
    WHITE = 0
    BLACK = 1


@dataclass
class Bug:
    player: Player
    bug_type: BugType
    position: Tuple[int, int] = None
    level: int = 0


@dataclass
class HexCoord:
    q: int
    r: int

    def __eq__(self, other):
        return self.q == other.q and self.r == other.r

    def __hash__(self):
        return hash((self.q, self.r))

    def __add__(self, other):
        return HexCoord(self.q + other.q, self.r + other.r)

    def __sub__(self, other):
        return HexCoord(self.q - other.q, self.r - other.r)


class HiveGame:
    def __init__(self):
        self.display = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Hive - Board Game")
        self.clock = pygame.time.Clock()
        self.font_large = pygame.font.Font(None, 48)
        self.font_medium = pygame.font.Font(None, 28)
        self.font_small = pygame.font.Font(None, 18)
        self.font_tiny = pygame.font.Font(None, 14)
        self.font_hex = pygame.font.Font(None, 28)

        self.reset_game()

    def reset_game(self):
        self.board: Dict[HexCoord, List[Bug]] = defaultdict(list)
        self.current_player = Player.WHITE
        self.turn_number = 0
        self.selected_hex = None
        self.selected_bug_type = None
        self.valid_moves = []
        self.game_over = False
        self.winner = None
        self.error_hex = None
        self.error_time = 0

        self.bug_pool = {
            Player.WHITE: self._create_bug_pool(Player.WHITE),
            Player.BLACK: self._create_bug_pool(Player.BLACK)
        }

    def _create_bug_pool(self, player: Player) -> Dict[BugType, int]:
        return {bug_type: count for bug_type, count in INITIAL_BUGS.items()}

    def get_hex_at_pixel(self, x: int, y: int) -> Optional[HexCoord]:
        center_x = WINDOW_WIDTH * 0.6
        center_y = WINDOW_HEIGHT // 2

        dx = (x - center_x) / HEX_SIZE
        dy = (y - center_y) / HEX_SIZE

        q = (2 / 3 * dx)
        r = (-1 / 3 * dx + math.sqrt(3) / 3 * dy)

        return self.round_hex(HexCoord(int(round(q)), int(round(r))))

    def round_hex(self, hex: HexCoord) -> HexCoord:
        q, r = hex.q, hex.r
        s = -q - r

        rq = round(q)
        rr = round(r)
        rs = round(s)

        q_diff = abs(rq - q)
        r_diff = abs(rr - r)
        s_diff = abs(rs - s)

        if q_diff > r_diff and q_diff > s_diff:
            rq = -rr - rs
        elif r_diff > s_diff:
            rr = -rq - rs

        return HexCoord(rq, rr)

    def hex_to_pixel(self, hex_coord: HexCoord) -> Tuple[int, int]:
        center_x = WINDOW_WIDTH * 0.6
        center_y = WINDOW_HEIGHT // 2

        x = HEX_SIZE * (3 / 2 * hex_coord.q)
        y = HEX_SIZE * (math.sqrt(3) / 2 * hex_coord.q + math.sqrt(3) * hex_coord.r)

        return (int(center_x + x), int(center_y + y))

    def is_valid_placement(self, hex_coord: HexCoord) -> bool:
        """Check if a bug can be placed at this hex"""
        # Hex must be empty
        if hex_coord in self.board and len(self.board[hex_coord]) > 0:
            return False

        # First move - anywhere
        if len(self.board) == 0:
            return True

        # Second move - only adjacent to first bug
        if self.turn_number == 1:
            neighbors = self.get_neighbors(hex_coord)
            for neighbor in neighbors:
                if neighbor in self.board and len(self.board[neighbor]) > 0:
                    return True
            return False

        # After turn 1: must be adjacent to own color, not adjacent to enemy
        neighbors = self.get_neighbors(hex_coord)
        has_friendly_neighbor = False
        has_enemy_neighbor = False

        for neighbor in neighbors:
            if neighbor in self.board and len(self.board[neighbor]) > 0:
                top_bug = self.board[neighbor][-1]
                if top_bug.player == self.current_player:
                    has_friendly_neighbor = True
                else:
                    has_enemy_neighbor = True

        return has_friendly_neighbor and not has_enemy_neighbor

    def get_neighbors(self, hex_coord: HexCoord) -> List[HexCoord]:
        directions = [
            HexCoord(1, 0), HexCoord(1, -1), HexCoord(0, -1),
            HexCoord(-1, 0), HexCoord(-1, 1), HexCoord(0, 1)
        ]
        return [hex_coord + direction for direction in directions]

    def place_bug(self, hex_coord: HexCoord, bug_type: BugType) -> bool:
        if bug_type not in self.bug_pool[self.current_player]:
            return False

        if self.bug_pool[self.current_player][bug_type] <= 0:
            return False

        if not self.is_valid_placement(hex_coord):
            return False

        # Check queen placement rule (must be placed by turn 4)
        # turn_number // 2 adja a teljes körök számát
        current_round = self.turn_number // 2
        if current_round >= 4:  # 4. körből felfelé
            queen_placed = any(
                bug.player == self.current_player and bug.bug_type == BugType.QUEEN
                for bugs in self.board.values() for bug in bugs
            )
            if not queen_placed:
                return False

        bug = Bug(player=self.current_player, bug_type=bug_type, position=hex_coord, level=0)
        self.board[hex_coord].append(bug)
        self.bug_pool[self.current_player][bug_type] -= 1

        return True

    def is_hive_connected(self) -> bool:
        """Check if all bugs form a single connected component"""
        if len(self.board) == 0:
            return True

        start = next(iter(self.board))
        visited = set()
        stack = [start]

        while stack:
            hex_coord = stack.pop()
            if hex_coord in visited:
                continue
            visited.add(hex_coord)

            for neighbor in self.get_neighbors(hex_coord):
                if neighbor in self.board and len(self.board[neighbor]) > 0 and neighbor not in visited:
                    stack.append(neighbor)

        return len(visited) == len(self.board)

    def is_pinned(self, hex_coord: HexCoord) -> bool:
        """Check if a bug can be physically slid out without breaking the hive (One-Hive Rule)"""
        if hex_coord not in self.board or len(self.board[hex_coord]) == 0:
            return False

        # Remove the bug temporarily
        bug = self.board[hex_coord].pop()

        # Check if hive remains connected
        connected = self.is_hive_connected()

        # Put the bug back
        self.board[hex_coord].append(bug)

        # If hive disconnects, the bug is pinned
        return not connected

    def get_valid_moves(self, hex_coord: HexCoord) -> List[HexCoord]:
        """Get all valid moves for a bug at this hex"""
        if hex_coord not in self.board or len(self.board[hex_coord]) == 0:
            return []

        bug = self.board[hex_coord][-1]

        if bug.player != self.current_player:
            return []

        # Cannot move if queen is not yet placed
        queen_placed = any(
            b.player == self.current_player and b.bug_type == BugType.QUEEN
            for bugs in self.board.values() for b in bugs
        )
        if not queen_placed:
            return []

        # Check if pinned (One-Hive Rule)
        if self.is_pinned(hex_coord):
            return []

        moves = []

        if bug.bug_type == BugType.QUEEN:
            moves = self.get_queen_moves(hex_coord)
        elif bug.bug_type == BugType.ANT:
            moves = self.get_ant_moves(hex_coord)
        elif bug.bug_type == BugType.GRASSHOPPER:
            moves = self.get_grasshopper_moves(hex_coord)
        elif bug.bug_type == BugType.BEETLE:
            moves = self.get_beetle_moves(hex_coord)
        elif bug.bug_type == BugType.SPIDER:
            moves = self.get_spider_moves(hex_coord)

        return moves

    def get_queen_moves(self, hex_coord: HexCoord) -> List[HexCoord]:
        """Queen moves exactly 1 hex in any direction on the ground"""
        moves = []
        for neighbor in self.get_neighbors(hex_coord):
            # Csak az alapszinten lehet mozogni
            if neighbor not in self.board or len(self.board[neighbor]) == 0:
                if self.can_slide_to(hex_coord, neighbor):
                    moves.append(neighbor)
        return moves

    def get_ant_moves(self, hex_coord: HexCoord) -> List[HexCoord]:
        """Ant can slide any distance around the hive perimeter"""
        moves = []
        visited = {hex_coord}
        stack = []

        # Start from neighbors
        for neighbor in self.get_neighbors(hex_coord):
            if self.can_slide_to(hex_coord, neighbor):
                stack.append(neighbor)

        while stack:
            current = stack.pop(0)
            if current in visited:
                continue

            visited.add(current)
            moves.append(current)

            # Explore neighbors from current position
            for neighbor in self.get_neighbors(current):
                if neighbor not in visited and (neighbor not in self.board or len(self.board[neighbor]) == 0):
                    if self.can_slide_to_from_path(current, neighbor, hex_coord):
                        stack.append(neighbor)

        return moves

    def can_slide_to_from_path(self, from_hex: HexCoord, to_hex: HexCoord, origin: HexCoord) -> bool:
        """Check if a bug can slide during ant movement"""
        if to_hex in self.board and len(self.board[to_hex]) > 0:
            return False

        neighbors_from = set(self.get_neighbors(from_hex))
        neighbors_to = set(self.get_neighbors(to_hex))
        common = neighbors_from & neighbors_to

        occupied_common = 0
        for neighbor in common:
            if neighbor in self.board and len(self.board[neighbor]) > 0:
                occupied_common += 1

        return occupied_common < 2

    def get_grasshopper_moves(self, hex_coord: HexCoord) -> List[HexCoord]:
        """Grasshopper jumps over one or more bugs in a straight line"""
        moves = []
        directions = [
            HexCoord(1, 0), HexCoord(1, -1), HexCoord(0, -1),
            HexCoord(-1, 0), HexCoord(-1, 1), HexCoord(0, 1)
        ]

        for direction in directions:
            current = hex_coord + direction
            jumped = False

            # Jump over all bugs in this direction
            while current in self.board and len(self.board[current]) > 0:
                jumped = True
                current = current + direction

            # Landing spot must be empty
            if jumped and (current not in self.board or len(self.board[current]) == 0):
                moves.append(current)

        return moves

    def get_beetle_moves(self, hex_coord: HexCoord) -> List[HexCoord]:
        """Beetle can climb on top of other bugs or move to adjacent empty hexes"""
        moves = []
        for neighbor in self.get_neighbors(hex_coord):
            # Can move to empty adjacent hex
            if neighbor not in self.board or len(self.board[neighbor]) == 0:
                if self.can_slide_to(hex_coord, neighbor):
                    moves.append(neighbor)
            else:
                # Can climb on top
                moves.append(neighbor)

        return moves

    def get_spider_moves(self, hex_coord: HexCoord) -> List[HexCoord]:
        """Spider moves exactly 3 hexes in a path"""
        moves = []
        
        # First step
        first_step = set()
        for neighbor in self.get_neighbors(hex_coord):
            if self.can_slide_to(hex_coord, neighbor):
                first_step.add(neighbor)

        # Second step
        second_step = {}
        for pos1 in first_step:
            for neighbor in self.get_neighbors(pos1):
                if neighbor != hex_coord and (neighbor not in self.board or len(self.board[neighbor]) == 0):
                    if self.can_slide_to(pos1, neighbor):
                        if neighbor not in second_step:
                            second_step[neighbor] = []
                        second_step[neighbor].append(pos1)

        # Third step
        for pos2, from_positions in second_step.items():
            for neighbor in self.get_neighbors(pos2):
                # Don't go back to starting position or prev position
                if neighbor != hex_coord and neighbor not in first_step and (neighbor not in self.board or len(self.board[neighbor]) == 0):
                    if self.can_slide_to(pos2, neighbor):
                        moves.append(neighbor)

        return moves

    def can_slide_to(self, from_hex: HexCoord, to_hex: HexCoord) -> bool:
        """
        Check if a bug can physically slide to an adjacent empty hex.
        A bogár akkor tud csúszni, ha van hozzá fizikailag elég helye.
        """
        if from_hex == to_hex:
            return False

        # Target must be empty
        if to_hex in self.board and len(self.board[to_hex]) > 0:
            return False

        # Get common neighbors
        neighbors_from = set(self.get_neighbors(from_hex))
        neighbors_to = set(self.get_neighbors(to_hex))
        common = neighbors_from & neighbors_to

        # Count occupied common neighbors
        occupied_common = 0
        for neighbor in common:
            if neighbor in self.board and len(self.board[neighbor]) > 0:
                occupied_common += 1

        # Can slide if less than 2 common neighbors are occupied
        return occupied_common < 2

    def move_bug(self, from_hex: HexCoord, to_hex: HexCoord) -> bool:
        """Move a bug from one hex to another"""
        if from_hex not in self.board or len(self.board[from_hex]) == 0:
            return False

        bug = self.board[from_hex][-1]

        if bug.player != self.current_player:
            return False

        valid_moves = self.get_valid_moves(from_hex)
        if to_hex not in valid_moves:
            return False

        self.board[from_hex].pop()
        self.board[to_hex].append(bug)

        if len(self.board[from_hex]) == 0:
            del self.board[from_hex]

        return True

    def check_win_condition(self) -> bool:
        """Check if anyone has won"""
        white_queen_pos = None
        black_queen_pos = None

        for hex_coord, bugs in self.board.items():
            if len(bugs) > 0:
                top_bug = bugs[-1]
                if top_bug.bug_type == BugType.QUEEN:
                    if top_bug.player == Player.WHITE:
                        white_queen_pos = hex_coord
                    else:
                        black_queen_pos = hex_coord

        if white_queen_pos is None or black_queen_pos is None:
            return False

        white_surrounded = self.is_queen_surrounded(white_queen_pos)
        black_surrounded = self.is_queen_surrounded(black_queen_pos)

        if white_surrounded and black_surrounded:
            self.game_over = True
            self.winner = None
            return True
        elif white_surrounded:
            self.game_over = True
            self.winner = Player.BLACK
            return True
        elif black_surrounded:
            self.game_over = True
            self.winner = Player.WHITE
            return True

        return False

    def is_queen_surrounded(self, hex_coord: HexCoord) -> bool:
        """Check if queen is surrounded on all 6 sides"""
        neighbors = self.get_neighbors(hex_coord)

        for neighbor in neighbors:
            if neighbor not in self.board or len(self.board[neighbor]) == 0:
                return False

        return True

    def get_bug_button_rect(self, bug_type: BugType, index: int, is_left: bool) -> pygame.Rect:
        if is_left:
            x_base = 10
        else:
            x_base = WINDOW_WIDTH - 130
        y_base = 100 + index * 50
        return pygame.Rect(x_base, y_base, 120, 45)

    def handle_click(self, pos: Tuple[int, int]) -> bool:
        settings_rect = pygame.Rect(10, 10, 50, 50)
        if settings_rect.collidepoint(pos):
            self.show_settings_menu()
            return True

        # Check bug buttons on the left side
        bug_type_index = 0
        for bug_type in BugType:
            rect = self.get_bug_button_rect(bug_type, bug_type_index, is_left=True)
            if rect.collidepoint(pos):
                if self.bug_pool[self.current_player][bug_type] > 0:
                    self.selected_hex = None
                    self.valid_moves = []
                    self.selected_bug_type = bug_type
                return True
            bug_type_index += 1

        hex_coord = self.get_hex_at_pixel(pos[0], pos[1])
        if hex_coord is None:
            return False

        # If a bug type is selected from pool, try to place it
        if self.selected_bug_type is not None:
            if self.place_bug(hex_coord, self.selected_bug_type):
                self.selected_bug_type = None
                self.selected_hex = None
                self.valid_moves = []

                if not self.check_win_condition():
                    self.end_turn()
                return True
            else:
                self.error_hex = hex_coord
                self.error_time = pygame.time.get_ticks()
                return False

        # If a hex is already selected for movement
        if self.selected_hex is not None:
            if hex_coord == self.selected_hex:
                self.selected_hex = None
                self.valid_moves = []
                return True

            # Try to move
            if hex_coord in self.valid_moves:
                if self.move_bug(self.selected_hex, hex_coord):
                    self.selected_hex = None
                    self.valid_moves = []

                    if not self.check_win_condition():
                        self.end_turn()
                    return True
            else:
                # Switch selection
                if hex_coord in self.board and len(self.board[hex_coord]) > 0:
                    bug = self.board[hex_coord][-1]
                    if bug.player == self.current_player:
                        self.selected_hex = hex_coord
                        self.valid_moves = self.get_valid_moves(hex_coord)
                        return True

                self.selected_hex = None
                self.valid_moves = []
                return False
        else:
            # Try to select a bug
            if hex_coord in self.board and len(self.board[hex_coord]) > 0:
                bug = self.board[hex_coord][-1]
                if bug.player == self.current_player:
                    self.selected_hex = hex_coord
                    self.valid_moves = self.get_valid_moves(hex_coord)
                    return True

        return False

    def end_turn(self):
        self.turn_number += 1
        self.current_player = Player.BLACK if self.current_player == Player.WHITE else Player.WHITE
        self.selected_hex = None
        self.selected_bug_type = None
        self.valid_moves = []

    def show_settings_menu(self):
        menu_running = True
        while menu_running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    return False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        menu_running = False
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if pygame.Rect(WINDOW_WIDTH // 2 - 120, WINDOW_HEIGHT // 2 - 60, 240, 50).collidepoint(event.pos):
                        self.reset_game()
                        return True
                    if pygame.Rect(WINDOW_WIDTH // 2 - 120, WINDOW_HEIGHT // 2 + 20, 240, 50).collidepoint(event.pos):
                        return False

            bg_color = COLOR_WHITE if self.current_player == Player.WHITE else COLOR_BLACK
            text_color = COLOR_BLACK if self.current_player == Player.WHITE else COLOR_WHITE

            self.display.fill(bg_color)

            title = self.font_large.render("Menu", True, text_color)
            self.display.blit(title, (WINDOW_WIDTH // 2 - title.get_width() // 2, 100))

            new_game_rect = pygame.Rect(WINDOW_WIDTH // 2 - 120, WINDOW_HEIGHT // 2 - 60, 240, 50)
            pygame.draw.rect(self.display, COLOR_LIGHT_GRAY if bg_color == COLOR_WHITE else COLOR_DARK_GRAY,
                             new_game_rect)
            pygame.draw.rect(self.display, text_color, new_game_rect, 2)
            new_game_text = self.font_medium.render("New Game", True, text_color)
            self.display.blit(new_game_text, (new_game_rect.centerx - new_game_text.get_width() // 2,
                                              new_game_rect.centery - new_game_text.get_height() // 2))

            quit_rect = pygame.Rect(WINDOW_WIDTH // 2 - 120, WINDOW_HEIGHT // 2 + 20, 240, 50)
            pygame.draw.rect(self.display, COLOR_RED, quit_rect)
            pygame.draw.rect(self.display, text_color, quit_rect, 2)
            quit_text = self.font_medium.render("Quit", True, text_color)
            self.display.blit(quit_text, (
            quit_rect.centerx - quit_text.get_width() // 2, quit_rect.centery - quit_text.get_height() // 2))

            pygame.display.flip()
            self.clock.tick(60)

    def draw_hexagon(self, center: Tuple[int, int], radius: int, color: Tuple[int, int, int], fill: bool = True,
                     width: int = 2):
        points = []
        for i in range(6):
            angle = math.pi / 3 * i
            x = center[0] + radius * math.cos(angle)
            y = center[1] + radius * math.sin(angle)
            points.append((x, y))

        if fill:
            pygame.draw.polygon(self.display, color, points)
        pygame.draw.polygon(self.display, COLOR_BLACK, points, width)

    def draw_board(self):
        bg_color = COLOR_WHITE if self.current_player == Player.WHITE else COLOR_BLACK
        text_color = COLOR_BLACK if self.current_player == Player.WHITE else COLOR_WHITE

        self.display.fill(bg_color)

        # Draw hexagons
        for q in range(-BOARD_RADIUS, BOARD_RADIUS + 1):
            for r in range(-BOARD_RADIUS, BOARD_RADIUS + 1):
                if abs(q + r) <= BOARD_RADIUS:
                    hex_coord = HexCoord(q, r)
                    pixel_pos = self.hex_to_pixel(hex_coord)
                    self.draw_hexagon(pixel_pos, HEX_SIZE, COLOR_YELLOW, fill=True)

        # Draw error highlight
        if self.error_hex is not None:
            current_time = pygame.time.get_ticks()
            if current_time - self.error_time < 1000:
                pixel_pos = self.hex_to_pixel(self.error_hex)
                self.draw_hexagon(pixel_pos, HEX_SIZE, COLOR_RED, fill=False, width=3)
            else:
                self.error_hex = None

        # Draw bugs
        for hex_coord, bugs in self.board.items():
            pixel_pos = self.hex_to_pixel(hex_coord)

            if len(bugs) > 0:
                top_bug = bugs[-1]
                letter = BUG_LETTERS[top_bug.bug_type]

                if top_bug.player == Player.WHITE:
                    letter_color = COLOR_WHITE
                else:
                    letter_color = COLOR_BLACK

                letter_text = self.font_hex.render(letter, True, letter_color)
                self.display.blit(letter_text, (
                pixel_pos[0] - letter_text.get_width() // 2, pixel_pos[1] - letter_text.get_height() // 2))

        # Draw selected hex
        if self.selected_hex is not None and self.selected_bug_type is None:
            pixel_pos = self.hex_to_pixel(self.selected_hex)
            pygame.draw.circle(self.display, COLOR_BLUE, pixel_pos, HEX_SIZE + 3, 2)

        # Draw valid moves
        for move_hex in self.valid_moves:
            pixel_pos = self.hex_to_pixel(move_hex)
            pygame.draw.circle(self.display, COLOR_GREEN, pixel_pos, HEX_SIZE - 5, 2)

        # Settings button
        settings_rect = pygame.Rect(10, 10, 50, 50)
        pygame.draw.rect(self.display, COLOR_LIGHT_GRAY if bg_color == COLOR_WHITE else COLOR_DARK_GRAY, settings_rect)
        pygame.draw.rect(self.display, text_color, settings_rect, 2)
        settings_text = self.font_medium.render("⚙", True, text_color)
        self.display.blit(settings_text, (settings_rect.centerx - settings_text.get_width() // 2,
                                          settings_rect.centery - settings_text.get_height() // 2))

        # Turn info
        turn_text = self.font_small.render(f"Turn: {self.turn_number // 2 + 1}", True, text_color)
        self.display.blit(turn_text, (WINDOW_WIDTH - 180, 10))

        player_name = "White" if self.current_player == Player.WHITE else "Black"
        player_text = self.font_small.render(f"Player: {player_name}", True, text_color)
        self.display.blit(player_text, (WINDOW_WIDTH - 180, 40))

        self.draw_bug_pool(text_color)

        pygame.display.flip()

    def draw_bug_pool(self, text_color):
        y_start = 100
        x_left = 10

        self.display.blit(self.font_small.render("Your Bugs:", True, text_color), (x_left, y_start - 25))

        bug_type_index = 0
        for bug_type in BugType:
            count = self.bug_pool[self.current_player][bug_type]
            rect = self.get_bug_button_rect(bug_type, bug_type_index, is_left=True)

            button_color = COLOR_LIGHT_GRAY if self.current_player == Player.WHITE else COLOR_DARK_GRAY
            if self.selected_bug_type == bug_type:
                pygame.draw.rect(self.display, COLOR_BLUE, rect)
            else:
                pygame.draw.rect(self.display, button_color, rect)

            pygame.draw.rect(self.display, text_color, rect, 2)

            bug_text = f"{count}x {BUG_NAMES[bug_type][:3]}"
            text_surf = self.font_tiny.render(bug_text, True, text_color)
            self.display.blit(text_surf, (rect.x + 5, rect.y + 5))

            letter_surf = self.font_small.render(BUG_LETTERS[bug_type], True, text_color)
            self.display.blit(letter_surf, (rect.x + 80, rect.y + 12))

            bug_type_index += 1

        x_right = WINDOW_WIDTH - 130
        enemy_player = Player.BLACK if self.current_player == Player.WHITE else Player.WHITE
        if enemy_player == Player.WHITE:
            self.display.blit(self.font_small.render("White:", True, text_color), (x_right, y_start - 25))
        else:
            self.display.blit(self.font_small.render("Black:", True, text_color), (x_right, y_start - 25))

        bug_type_index = 0
        for bug_type in BugType:
            count = self.bug_pool[enemy_player][bug_type]
            rect = pygame.Rect(x_right, y_start + bug_type_index * 50, 120, 45)

            button_color = COLOR_LIGHT_GRAY if enemy_player == Player.WHITE else COLOR_DARK_GRAY
            pygame.draw.rect(self.display, button_color, rect)
            pygame.draw.rect(self.display, COLOR_GRAY, rect, 2)

            bug_text = f"{count}x {BUG_NAMES[bug_type][:3]}"
            text_surf = self.font_tiny.render(bug_text, True, text_color)
            self.display.blit(text_surf, (rect.x + 5, rect.y + 5))

            letter_surf = self.font_small.render(BUG_LETTERS[bug_type], True, text_color)
            self.display.blit(letter_surf, (rect.x + 80, rect.y + 12))

            bug_type_index += 1

    def draw_game_over(self):
        bg_color = COLOR_WHITE
        text_color = COLOR_BLACK

        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill(bg_color)
        self.display.blit(overlay, (0, 0))

        if self.winner is None:
            result_text = self.font_large.render("Draw!", True, text_color)
        else:
            winner_name = "White" if self.winner == Player.WHITE else "Black"
            result_text = self.font_large.render(f"{winner_name} Wins!", True, text_color)

        self.display.blit(result_text, (WINDOW_WIDTH // 2 - result_text.get_width() // 2,
                                        WINDOW_HEIGHT // 2 - result_text.get_height() // 2))

        pygame.display.flip()
        pygame.time.wait(3000)

    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                if event.type == pygame.MOUSEBUTTONDOWN:
                    self.handle_click(event.pos)

            if self.game_over:
                self.draw_game_over()
                self.reset_game()

            self.draw_board()
            self.clock.tick(60)

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    game = HiveGame()
    game.run()

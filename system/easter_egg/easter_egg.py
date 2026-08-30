import tkinter as tk
import random
import math
import os
from PIL import Image, ImageTk, ImageOps

# --- CONFIGURATION ---
WIDTH = 1920
HEIGHT = 1080
SEG_SIZE = 18
PIPE_SPEED = 70
DVD_COUNT = 8
BUBBLE_MACHINE_DELAY_MIN = 10
BUBBLE_MACHINE_DELAY_MAX = 50

APPLE_TREE_MIN_DELAY = 1000
APPLE_TREE_MAX_DELAY = 5000

COLORS = [
    "#ff0055",
    "#00ffcc",
    "#ffcc00",
    "#0099ff",
    "#cc00ff",
    "#00ff66",
    "#ff3300",
    "#ffffff"
]

BLACK = "#050505"
TEXT_BG = "#0a0a0a"


class ChaosWallpaperApp:
    def __init__(self, root):
        self.root = root

        global WIDTH, HEIGHT
        WIDTH = self.root.winfo_screenwidth()
        HEIGHT = self.root.winfo_screenheight()

        self.root.overrideredirect(True)
        self.root.geometry(f"{WIDTH}x{HEIGHT}+0+0")
        self.root.configure(bg=BLACK)

        self.canvas = tk.Canvas(
            self.root,
            width=WIDTH,
            height=HEIGHT,
            bg=BLACK,
            highlightthickness=0
        )
        self.canvas.pack(fill="both", expand=True)

        self.running = True
        self.apples = []
        self.pipes = []
        self.bubbles = []
        self.dvd_logos = []
        self.snails = []
        self.fertilizer_charges = 0

        # Chess game simulation state
        self.chess_move_timer = 0
        self.chess_pieces = []
        self.chess_turn = "white"
        self.chess_message_id = None
        self.match_over_timer = 0

        # Tracks which entity is currently playing which color.
        self.dino_color = "white"

        self.left_label_id = None
        self.right_label_id = None

        self.load_assets()
        self.init_environment()
        self.game_loop()

    def load_image(self, path, max_w, max_h):
        if not os.path.exists(path):
            return None

        try:
            img = tk.PhotoImage(file=path)

            w, h = img.width(), img.height()
            factor = max(1, max(w // max_w, h // max_h))

            if factor > 1:
                img = img.subsample(factor, factor)

            return img

        except Exception as e:
            print(
                f"Warning: Could not load or downscale "
                f"{path}: {e}"
            )
            return None

    def load_assets(self):
        self.snail_img = self.load_image(
            os.path.join("assets", "snail.png"),
            24,
            24
        )

        self.bush_img = self.load_image(
            os.path.join("assets", "snail_bush.png"),
            100,
            60
        )

        self.apple_img = self.load_image(
            os.path.join("assets", "apple.png"),
            SEG_SIZE,
            SEG_SIZE
        )

        self.rotten_apple_img = self.load_image(
            os.path.join("assets", "rotten_apple.png"),
            SEG_SIZE,
            SEG_SIZE
        )

        self.tree_img = self.load_image(
            os.path.join("assets", "apple_tree.png"),
            140,
            160
        )

        self.dinosaur_img = self.load_image(
            os.path.join("assets", "dinosaur.png"),
            90,
            90
        )

        self.elephant_right_img = self.load_image(
            os.path.join("assets", "elephant.png"),
            90,
            90
        )

        self.chess_board_img = self.load_image(
            os.path.join("assets", "chess_board.png"),
            128,
            128
        )

        sheet_path = os.path.join(
            "assets",
            "chess_spritesheet.png"
        )

        self.white_piece_images = {}
        self.black_piece_images = {}

        if os.path.exists(sheet_path):
            try:
                pil_sheet = Image.open(
                    sheet_path
                ).convert("RGBA")

                sheet_w, sheet_h = pil_sheet.size
                icon_w = sheet_w // 6

                types = [
                    "pawn",
                    "rook",
                    "knight",
                    "bishop",
                    "queen",
                    "king"
                ]

                for idx, t in enumerate(types):
                    box = (
                        idx * icon_w,
                        0,
                        (idx + 1) * icon_w,
                        sheet_h
                    )

                    piece_crop = pil_sheet.crop(box)

                    piece_resized = piece_crop.resize(
                        (14, 14),
                        Image.Resampling.LANCZOS
                    )

                    self.white_piece_images[t] = (
                        ImageTk.PhotoImage(piece_resized)
                    )

                    r, g, b, a = piece_resized.split()

                    dark_piece = Image.merge(
                        "RGBA",
                        (
                            ImageOps.invert(r),
                            ImageOps.invert(g),
                            ImageOps.invert(b),
                            a
                        )
                    )

                    self.black_piece_images[t] = (
                        ImageTk.PhotoImage(dark_piece)
                    )

            except Exception as e:
                print(
                    "Warning: Failed to process chess "
                    f"spritesheet colors with Pillow: {e}"
                )

    def _snap(self, coord):
        return round(coord / SEG_SIZE) * SEG_SIZE

    # ============================================================
    # ENVIRONMENT
    # ============================================================

    def init_environment(self):
        for _ in range(80):
            x = random.randint(0, WIDTH)
            y = random.randint(0, HEIGHT)
            sz = random.randint(1, 2)

            self.canvas.create_oval(
                x,
                y,
                x + sz,
                y + sz,
                fill="#333333",
                outline=""
            )

        box_w, box_h = 540, 140
        bx = (WIDTH - box_w) // 2
        by = (HEIGHT - box_h) // 2

        self.canvas.create_rectangle(
            bx,
            by,
            bx + box_w,
            by + box_h,
            fill=TEXT_BG,
            outline="#555555",
            width=3
        )

        self.canvas.create_text(
            WIDTH // 2,
            by + 45,
            text="CONGRATS! You found the easter egg!",
            fill="white",
            font=("Arial", 16, "bold")
        )

        self.canvas.create_text(
            WIDTH // 2,
            by + 95,
            text="Press ALT+F4 to exit.",
            fill="#88ccff",
            font=("Arial", 12, "bold")
        )

        mx = WIDTH - 120
        my = HEIGHT - 80

        self.canvas.create_rectangle(
            mx - 50,
            my - 25,
            mx + 50,
            my + 25,
            fill="#1a1a1a",
            outline="#555",
            width=2
        )

        self.canvas.create_oval(
            mx - 15,
            my - 45,
            mx + 15,
            my - 25,
            fill="#444",
            outline="#777",
            width=2
        )

        self.canvas.create_text(
            mx,
            my,
            text="BUBBLE\nMACHINE",
            fill="#aaa",
            font=("Arial", 8, "bold"),
            justify="center"
        )

        self.tree_base_x = 120
        self.tree_base_y = 140

        if self.tree_img:
            self.canvas.create_image(
                self.tree_base_x,
                self.tree_base_y,
                image=self.tree_img
            )
        else:
            self.canvas.create_line(
                self.tree_base_x,
                self.tree_base_y,
                self.tree_base_x,
                self.tree_base_y + 120,
                fill="#5c4033",
                width=12
            )

            self.canvas.create_oval(
                self.tree_base_x - 60,
                self.tree_base_y - 80,
                self.tree_base_x + 60,
                self.tree_base_y + 20,
                fill="#1e4d2b",
                outline="#2e8b57",
                width=3
            )

        self.canvas.create_text(
            self.tree_base_x,
            self.tree_base_y + 80,
            text="APPLE TREE",
            fill="#88cc88",
            font=("Arial", 8, "bold")
        )

        self.bush_x = 100
        self.bush_y = HEIGHT - 100

        if self.bush_img:
            self.canvas.create_image(
                self.bush_x,
                self.bush_y,
                image=self.bush_img
            )
        else:
            self.canvas.create_oval(
                self.bush_x - 50,
                self.bush_y - 30,
                self.bush_x + 50,
                self.bush_y + 30,
                fill="#14381e",
                outline="#228b22",
                width=3
            )

        self.canvas.create_text(
            self.bush_x,
            self.bush_y + 45,
            text="SNAIL BUSH",
            fill="#77bb77",
            font=("Arial", 8, "bold")
        )

        self.init_chess_scene()

        for _ in range(DVD_COUNT):
            self.create_dvd_logo()

        for _ in range(5):
            self.create_pipe()

        self.spawn_bubbles_loop()
        self.tree_drop_loop()
        self.snail_spawn_loop()

    # ============================================================
    # CHESS
    # ============================================================

    def init_chess_scene(self):
        board_cx = WIDTH - 180
        board_cy = 110

        self.board_origin_x = board_cx - 64
        self.board_origin_y = board_cy - 64
        self.board_center_x = board_cx
        self.board_center_y = board_cy

        if self.chess_board_img:
            self.canvas.create_image(
                board_cx,
                board_cy,
                image=self.chess_board_img
            )
        else:
            self.canvas.create_rectangle(
                self.board_origin_x,
                self.board_origin_y,
                self.board_origin_x + 128,
                self.board_origin_y + 128,
                fill="#b58863",
                outline="#333",
                width=2
            )

        left_dino_x = board_cx - 115
        left_dino_y = board_cy

        if self.dinosaur_img:
            self.canvas.create_image(
                left_dino_x,
                left_dino_y,
                image=self.dinosaur_img
            )
        else:
            self.canvas.create_oval(
                left_dino_x - 30,
                left_dino_y - 30,
                left_dino_x + 30,
                left_dino_y + 30,
                fill="#2e8b57",
                outline="#fff"
            )

        ele_color_str = (
            "White"
            if self.dino_color == "white"
            else "Black"
        )

        self.left_label_id = self.canvas.create_text(
            left_dino_x,
            left_dino_y + 45,
            text=f"Dino ({ele_color_str})",
            fill="#cc99ff",
            font=("Arial", 8, "bold")
        )

        right_el_x = board_cx + 115
        right_el_y = board_cy

        if self.elephant_right_img:
            self.canvas.create_image(
                right_el_x,
                right_el_y,
                image=self.elephant_right_img
            )
        else:
            self.canvas.create_oval(
                right_el_x - 30,
                right_el_y - 30,
                right_el_x + 30,
                right_el_y + 30,
                fill="#777777",
                outline="#fff"
            )

        right_color_str = (
            "Black"
            if self.dino_color == "white"
            else "White"
        )

        self.right_label_id = self.canvas.create_text(
            right_el_x,
            right_el_y + 45,
            text=f"Elephant ({right_color_str})",
            fill="#cc99ff",
            font=("Arial", 8, "bold")
        )

        self.setup_chess_pieces()

    def setup_chess_pieces(self):
        for p in self.chess_pieces:
            self.canvas.delete(p["id"])

        self.chess_pieces = []

        back_row = [
            "rook",
            "knight",
            "bishop",
            "queen",
            "king",
            "bishop",
            "knight",
            "rook"
        ]

        black_side_color = (
            "black"
            if self.dino_color == "white"
            else "white"
        )

        white_side_color = (
            "white"
            if self.dino_color == "white"
            else "black"
        )

        for c, ptype in enumerate(back_row):
            self.spawn_piece(
                c,
                0,
                ptype,
                black_side_color
            )

        for c in range(8):
            self.spawn_piece(
                c,
                1,
                "pawn",
                black_side_color
            )

        for c in range(8):
            self.spawn_piece(
                c,
                6,
                "pawn",
                white_side_color
            )

        for c, ptype in enumerate(back_row):
            self.spawn_piece(
                c,
                7,
                ptype,
                white_side_color
            )

        self.chess_turn = "white"

    def spawn_piece(self, col, row, ptype, pcolor):
        px = self.board_origin_x + col * 16 + 8
        py = self.board_origin_y + row * 16 + 8

        img_dict = (
            self.white_piece_images
            if pcolor == "white"
            else self.black_piece_images
        )

        if ptype in img_dict:
            pid = self.canvas.create_image(
                px,
                py,
                image=img_dict[ptype]
            )
        else:
            fill_col = (
                "#ffffff"
                if pcolor == "white"
                else "#333333"
            )

            pid = self.canvas.create_oval(
                px - 5,
                py - 5,
                px + 5,
                py + 5,
                fill=fill_col,
                outline="#00ffcc",
                width=1.5
            )

        self.chess_pieces.append({
            "id": pid,
            "type": ptype,
            "color": pcolor,
            "col": col,
            "row": row
        })

    def get_piece_at(self, col, row):
        for p in self.chess_pieces:
            if p["col"] == col and p["row"] == row:
                return p

        return None

    def get_valid_moves_for_piece(self, piece):
        moves = []

        c = piece["col"]
        r = piece["row"]
        ptype = piece["type"]
        pcolor = piece["color"]

        forward_dir = -1 if pcolor == "white" else 1

        if ptype == "pawn":
            nc = c
            nr = r + forward_dir

            if (
                0 <= nr <= 7
                and not self.get_piece_at(nc, nr)
            ):
                moves.append((nc, nr))

                start_row = (
                    6
                    if pcolor == "white"
                    else 1
                )

                nnr = r + (forward_dir * 2)

                if (
                    r == start_row
                    and not self.get_piece_at(nc, nnr)
                ):
                    moves.append((nc, nnr))

            for dc in [-1, 1]:
                nc = c + dc
                nr = r + forward_dir

                if (
                    0 <= nc <= 7
                    and 0 <= nr <= 7
                ):
                    target = self.get_piece_at(
                        nc,
                        nr
                    )

                    if (
                        target
                        and target["color"] != pcolor
                    ):
                        moves.append((nc, nr))

        elif ptype == "knight":
            knight_steps = [
                (2, 1),
                (2, -1),
                (-2, 1),
                (-2, -1),
                (1, 2),
                (1, -2),
                (-1, 2),
                (-1, -2)
            ]

            for dc, dr in knight_steps:
                nc = c + dc
                nr = r + dr

                if (
                    0 <= nc <= 7
                    and 0 <= nr <= 7
                ):
                    target = self.get_piece_at(
                        nc,
                        nr
                    )

                    if (
                        not target
                        or target["color"] != pcolor
                    ):
                        moves.append((nc, nr))

        elif ptype in [
            "bishop",
            "rook",
            "queen"
        ]:
            directions = []

            if ptype in ["rook", "queen"]:
                directions += [
                    (1, 0),
                    (-1, 0),
                    (0, 1),
                    (0, -1)
                ]

            if ptype in ["bishop", "queen"]:
                directions += [
                    (1, 1),
                    (1, -1),
                    (-1, 1),
                    (-1, -1)
                ]

            for dc, dr in directions:
                nc = c + dc
                nr = r + dr

                while (
                    0 <= nc <= 7
                    and 0 <= nr <= 7
                ):
                    target = self.get_piece_at(
                        nc,
                        nr
                    )

                    if not target:
                        moves.append((nc, nr))
                    else:
                        if target["color"] != pcolor:
                            moves.append((nc, nr))

                        break

                    nc += dc
                    nr += dr

        elif ptype == "king":
            for dc in [-1, 0, 1]:
                for dr in [-1, 0, 1]:
                    if dc == 0 and dr == 0:
                        continue

                    nc = c + dc
                    nr = r + dr

                    if (
                        0 <= nc <= 7
                        and 0 <= nr <= 7
                    ):
                        target = self.get_piece_at(
                            nc,
                            nr
                        )

                        if (
                            not target
                            or target["color"] != pcolor
                        ):
                            moves.append((nc, nr))

        return moves

    def update_chess_simulation(self):
        if self.match_over_timer > 0:
            self.match_over_timer -= 1

            if self.match_over_timer == 0:
                if self.chess_message_id:
                    self.canvas.delete(
                        self.chess_message_id
                    )

                    self.chess_message_id = None

                self.dino_color = (
                    "black"
                    if self.dino_color == "white"
                    else "white"
                )

                left_col_str = (
                    "White"
                    if self.dino_color == "white"
                    else "Black"
                )

                right_col_str = (
                    "Black"
                    if self.dino_color == "white"
                    else "White"
                )

                self.canvas.itemconfig(
                    self.left_label_id,
                    text=f"Dino ({left_col_str})"
                )

                self.canvas.itemconfig(
                    self.right_label_id,
                    text=f"Elephant ({right_col_str})"
                )

                self.setup_chess_pieces()

            return

        self.chess_move_timer += 1

        if self.chess_move_timer > 25:
            self.chess_move_timer = 0

            kings = [
                p
                for p in self.chess_pieces
                if p["type"] == "king"
            ]

            white_king = next(
                (
                    k
                    for k in kings
                    if k["color"] == "white"
                ),
                None
            )

            black_king = next(
                (
                    k
                    for k in kings
                    if k["color"] == "black"
                ),
                None
            )

            if (
                not white_king
                or not black_king
                or len(self.chess_pieces) <= 3
            ):
                if not white_king:
                    winner_text = "BLACK WINS"
                elif not black_king:
                    winner_text = "WHITE WINS"
                else:
                    winner_text = "DRAW"

                self.chess_message_id = (
                    self.canvas.create_text(
                        self.board_center_x,
                        self.board_center_y,
                        text=winner_text,
                        fill="#ffcc00",
                        font=("Arial", 16, "bold")
                    )
                )

                self.match_over_timer = 120
                return

            current_side_pieces = [
                p
                for p in self.chess_pieces
                if p["color"] == self.chess_turn
            ]

            all_possible_moves = []

            for piece in current_side_pieces:
                valid_coords = (
                    self.get_valid_moves_for_piece(
                        piece
                    )
                )

                for tc, tr in valid_coords:
                    all_possible_moves.append(
                        (piece, tc, tr)
                    )

            if all_possible_moves:
                (
                    chosen_piece,
                    target_col,
                    target_row
                ) = random.choice(
                    all_possible_moves
                )

                target_piece = self.get_piece_at(
                    target_col,
                    target_row
                )

                if target_piece:
                    self.canvas.delete(
                        target_piece["id"]
                    )

                    self.chess_pieces.remove(
                        target_piece
                    )

                chosen_piece["col"] = target_col
                chosen_piece["row"] = target_row

                px = (
                    self.board_origin_x
                    + target_col * 16
                    + 8
                )

                py = (
                    self.board_origin_y
                    + target_row * 16
                    + 8
                )

                self.canvas.coords(
                    chosen_piece["id"],
                    px,
                    py
                )

            self.chess_turn = (
                "black"
                if self.chess_turn == "white"
                else "white"
            )

    # ============================================================
    # DVD LOGOS
    # ============================================================

    def create_dvd_logo(self):
        w, h = 90, 45

        x = random.randint(
            150,
            WIDTH - w - 100
        )

        y = random.randint(
            150,
            HEIGHT - h - 100
        )

        vx = random.choice([-3, 3])
        vy = random.choice([-2, 2])

        color = random.choice(COLORS)

        rect = self.canvas.create_rectangle(
            x,
            y,
            x + w,
            y + h,
            outline=color,
            width=2
        )

        txt = self.canvas.create_text(
            x + w / 2,
            y + h / 2,
            text="DVD",
            fill=color,
            font=("Arial", 14, "bold")
        )

        self.dvd_logos.append({
            "rect": rect,
            "txt": txt,
            "x": x,
            "y": y,
            "vx": vx,
            "vy": vy,
            "w": w,
            "h": h,
            "color": color
        })

    def update_dvd_logos(self):
        for d in self.dvd_logos:
            d["x"] += d["vx"]
            d["y"] += d["vy"]

            hit = False

            if (
                d["x"] <= 0
                or d["x"] + d["w"] >= WIDTH
            ):
                d["vx"] *= -1
                hit = True

            if (
                d["y"] <= 0
                or d["y"] + d["h"] >= HEIGHT
            ):
                d["vy"] *= -1
                hit = True

            if hit:
                d["color"] = random.choice([
                    c
                    for c in COLORS
                    if c != d["color"]
                ])

                self.canvas.itemconfig(
                    d["rect"],
                    outline=d["color"]
                )

                self.canvas.itemconfig(
                    d["txt"],
                    fill=d["color"]
                )

            self.canvas.coords(
                d["rect"],
                d["x"],
                d["y"],
                d["x"] + d["w"],
                d["y"] + d["h"]
            )

            self.canvas.coords(
                d["txt"],
                d["x"] + d["w"] / 2,
                d["y"] + d["h"] / 2
            )

    # ============================================================
    # APPLES
    # ============================================================

    def add_apple(
        self,
        start_x=None,
        start_y=None,
        target_x=None,
        target_y=None
    ):
        if start_x is None:
            sx = self.tree_base_x
            sy = self.tree_base_y + 40
        else:
            sx = start_x
            sy = start_y

        if target_x is None:
            tx = self._snap(
                random.randint(200, WIDTH - 100)
            )

            ty = self._snap(
                random.randint(150, HEIGHT - 100)
            )
        else:
            tx = self._snap(target_x)
            ty = self._snap(target_y)

        if self.apple_img:
            oid = self.canvas.create_image(
                sx,
                sy,
                image=self.apple_img
            )
        else:
            oid = self.canvas.create_oval(
                sx,
                sy,
                sx + SEG_SIZE,
                sy + SEG_SIZE,
                fill="#ff2222",
                outline="#ffffff",
                width=1.5
            )

        self.apples.append({
            "x": sx,
            "y": sy,
            "target_x": tx,
            "target_y": ty,
            "rolling": True,
            "id": oid,
            "rotten": False,
            "rot_timer": 180
        })

    def tree_drop_loop(self):
        if not self.running:
            return

        rand_tx = random.randint(
            200,
            WIDTH - 150
        )

        rand_ty = random.randint(
            200,
            HEIGHT - 150
        )

        self.add_apple(
            self.tree_base_x,
            self.tree_base_y + 40,
            rand_tx,
            rand_ty
        )

        delay = max(
            APPLE_TREE_MIN_DELAY,
            APPLE_TREE_MAX_DELAY - (
                self.fertilizer_charges * 2000
            )
        )

        if self.fertilizer_charges > 0:
            self.fertilizer_charges -= 1

        self.root.after(
            delay,
            self.tree_drop_loop
        )

    def update_apples(self):
        for app in self.apples[:]:
            if app["rolling"]:
                dx = app["target_x"] - app["x"]
                dy = app["target_y"] - app["y"]
                dist = math.sqrt(dx**2 + dy**2)
    
                if dist > 4:
                    app["x"] += (dx / dist) * 4
                    app["y"] += (dy / dist) * 4
                else:
                    app["x"] = app["target_x"]
                    app["y"] = app["target_y"]
                    app["rolling"] = False
                    app["x"] = self._snap(app["x"])
                    app["y"] = self._snap(app["y"])
    
            else:
                if not app["rotten"]:
                    app["rot_timer"] -= 1
    
                    if app["rot_timer"] <= 0:
                        app["rotten"] = True
    
                        if self.rotten_apple_img:
                            self.canvas.itemconfig(
                                app["id"],
                                image=self.rotten_apple_img
                            )
                        else:
                            self.canvas.itemconfig(
                                app["id"],
                                fill="#6b4423"
                            )
    
            # Safely update the canvas position.
            try:
                item_type = self.canvas.type(app["id"])
    
                if item_type == "image":
                    self.canvas.coords(
                        app["id"],
                        app["x"],
                        app["y"]
                    )
    
                elif item_type in ("rectangle", "oval"):
                    self.canvas.coords(
                        app["id"],
                        app["x"],
                        app["y"],
                        app["x"] + SEG_SIZE,
                        app["y"] + SEG_SIZE
                    )
    
            except tk.TclError:
                # The canvas item was already deleted.
                if app in self.apples:
                    self.apples.remove(app)
    
    # ============================================================
    # SMART SNAKE AI
    # ============================================================

    def grid_blocked(self, x, y, pipe):
        # Outside screen.
        if (
            x < 0
            or x >= WIDTH
            or y < 0
            or y >= HEIGHT
        ):
            return True

        # Own body.
        if (x, y) in pipe['coords']:
            return True

        # Other snake bodies.
        for other in self.pipes:
            if (
                other is pipe
                or not other['active']
            ):
                continue

            if (x, y) in other['coords']:
                return True

        # DVDs.
        for d in self.dvd_logos:
            if (
                x < d['x'] + d['w']
                and x + SEG_SIZE > d['x']
                and y < d['y'] + d['h']
                and y + SEG_SIZE > d['y']
            ):
                return True

        return False

    def count_open_space(
        self,
        pipe,
        start_x,
        start_y,
        max_nodes=100
    ):
        directions = [
            (SEG_SIZE, 0),
            (-SEG_SIZE, 0),
            (0, SEG_SIZE),
            (0, -SEG_SIZE)
        ]

        queue = [
            (start_x, start_y)
        ]

        visited = {
            (start_x, start_y)
        }

        index = 0

        while (
            index < len(queue)
            and len(visited) < max_nodes
        ):
            x, y = queue[index]
            index += 1

            for dx, dy in directions:
                nx = x + dx
                ny = y + dy

                position = (
                    nx,
                    ny
                )

                if position in visited:
                    continue

                if self.grid_blocked(
                    nx,
                    ny,
                    pipe
                ):
                    continue

                visited.add(position)
                queue.append(position)

        return len(visited)

    def find_path_to_apple(
        self,
        pipe,
        max_nodes=500
    ):
        """
        BFS pathfinding.

        Finds a safe route from the snake's head
        to the closest reachable apple.
        """

        if not self.apples:
            return None

        start = pipe["coords"][0]

        # Only chase apples which are actually sitting
        # on the grid.
        apples = [
            a
            for a in self.apples
            if not a["rolling"]
            and not a["rotten"]
        ]

        if not apples:
            return None

        # Sort by Manhattan distance first.
        apples.sort(
            key=lambda a:
                abs(a["x"] - start[0])
                + abs(a["y"] - start[1])
        )

        directions = [
            (SEG_SIZE, 0),
            (-SEG_SIZE, 0),
            (0, SEG_SIZE),
            (0, -SEG_SIZE)
        ]

        # Try nearby apples until we find one that is
        # actually reachable.
        for target in apples[:5]:
            target_pos = (
                target["x"],
                target["y"]
            )

            queue = [start]
            came_from = {
                start: None
            }

            queue_index = 0

            while (
                queue_index < len(queue)
                and len(came_from) < max_nodes
            ):
                current = queue[queue_index]
                queue_index += 1

                if current == target_pos:
                    break

                for dx, dy in directions:
                    nxt = (
                        current[0] + dx,
                        current[1] + dy
                    )

                    if nxt in came_from:
                        continue

                    if self.grid_blocked(
                        nxt[0],
                        nxt[1],
                        pipe
                    ):
                        continue

                    came_from[nxt] = current
                    queue.append(nxt)

            if target_pos not in came_from:
                continue

            # Reconstruct the path.
            path = []
            current = target_pos

            while current != start:
                path.append(current)
                current = came_from[current]

            path.reverse()

            return path

        return None

    def count_open_space(
        self,
        pipe,
        start_x,
        start_y,
        max_nodes=80
    ):
        """
        Flood-fill a small area to determine how much
        open space exists around a potential move.

        This stops snakes from choosing a direction that
        is technically safe but leads into a tiny dead end.
        """

        directions = [
            (SEG_SIZE, 0),
            (-SEG_SIZE, 0),
            (0, SEG_SIZE),
            (0, -SEG_SIZE)
        ]

        queue = [
            (start_x, start_y)
        ]

        visited = {
            (start_x, start_y)
        }

        index = 0

        while (
            index < len(queue)
            and len(visited) < max_nodes
        ):
            x, y = queue[index]
            index += 1

            for dx, dy in directions:
                nx = x + dx
                ny = y + dy

                pos = (nx, ny)

                if pos in visited:
                    continue

                if self.grid_blocked(
                    nx,
                    ny,
                    pipe
                ):
                    continue

                visited.add(pos)
                queue.append(pos)

        return len(visited)

    def choose_safe_direction(self, pipe):
        hx, hy = pipe['coords'][0]

        current_dx, current_dy = pipe['direction']

        possible_dirs = [
            (1, 0),
            (-1, 0),
            (0, 1),
            (0, -1)
        ]

        candidates = []

        for direction in possible_dirs:
            dx, dy = direction

            # Don't instantly reverse.
            if (
                dx == -current_dx
                and dy == -current_dy
            ):
                continue

            nx = hx + dx * SEG_SIZE
            ny = hy + dy * SEG_SIZE

            score = 0

            # ====================================================
            # HARD COLLISION CHECK
            # ====================================================

            if self.grid_blocked(
                nx,
                ny,
                pipe
            ):
                continue

            # ====================================================
            # WALL SAFETY
            # ====================================================

            wall_distance = min(
                nx,
                ny,
                WIDTH - nx,
                HEIGHT - ny
            )

            if wall_distance < SEG_SIZE * 3:
                score -= 100

            elif wall_distance < SEG_SIZE * 6:
                score -= 25

            # ====================================================
            # DON'T TRAP YOURSELF
            # ====================================================

            open_space = self.count_open_space(
                pipe,
                nx,
                ny,
                100
            )

            score += open_space * 0.8

            # ====================================================
            # FIND ENEMY
            # ====================================================

            enemies = [
                other
                for other in self.pipes
                if (
                    other is not pipe
                    and other['active']
                    and other['coords']
                )
            ]

            if enemies:
                # Choose the closest enemy.
                enemy = min(
                    enemies,
                    key=lambda other:
                        abs(
                            other['coords'][0][0]
                            - nx
                        )
                        +
                        abs(
                            other['coords'][0][1]
                            - ny
                        )
                )

                enemy_head_x, enemy_head_y = (
                    enemy['coords'][0]
                )

                distance = (
                    abs(enemy_head_x - nx)
                    +
                    abs(enemy_head_y - ny)
                )

                victim_length = len(
                    enemy['coords']
                )

                # Longer snakes are more valuable.
                kill_value = (
                    20
                    + math.sqrt(
                        victim_length
                    ) * 12
                )

                # =================================================
                # HUNTING
                # =================================================

                # Reward getting closer to the enemy.
                score += max(
                    0,
                    500 - distance
                ) * (
                    kill_value / 100
                )

                # =================================================
                # INTERCEPTION
                # =================================================

                # Look farther along the enemy body.
                #
                # This makes the snake try to get ahead of
                # the enemy instead of simply following it.
                look_count = min(
                    len(enemy['coords']),
                    12
                )

                for i in range(
                    1,
                    look_count
                ):
                    ex, ey = enemy['coords'][i]

                    intercept_distance = (
                        abs(ex - nx)
                        +
                        abs(ey - ny)
                    )

                    if intercept_distance < SEG_SIZE * 8:
                        score += (
                            max(
                                0,
                                SEG_SIZE * 8
                                - intercept_distance
                            )
                            * (
                                kill_value / 80
                            )
                        )

                # =================================================
                # CUTTING ACROSS THE ENEMY
                # =================================================

                # If we're beside the enemy rather than directly
                # behind it, strongly encourage the move.
                for ex, ey in enemy['coords'][:20]:
                    if (
                        abs(ex - nx)
                        <= SEG_SIZE * 2
                        and
                        abs(ey - ny)
                        <= SEG_SIZE * 2
                    ):
                        score += kill_value * 2

            # ====================================================
            # APPLES
            # ====================================================

            normal_apples = [
                a
                for a in self.apples
                if (
                    not a['rolling']
                    and not a['rotten']
                )
            ]

            if normal_apples:
                nearest = min(
                    normal_apples,
                    key=lambda a:
                        abs(a['x'] - nx)
                        +
                        abs(a['y'] - ny)
                )

                distance = (
                    abs(nearest['x'] - nx)
                    +
                    abs(nearest['y'] - ny)
                )

                score += max(
                    0,
                    200 - distance
                ) * 0.4

            # ====================================================
            # RANDOMNESS
            # ====================================================

            score += random.uniform(
                0,
                8
            )

            candidates.append(
                (
                    score,
                    direction
                )
            )

        if not candidates:
            return (
                current_dx,
                current_dy
            )

        candidates.sort(
            key=lambda item: item[0],
            reverse=True
        )

        return candidates[0][1]

    # ============================================================
    # PIPES / SNAKES
    # ============================================================

    def create_pipe(self):
        start_x = self._snap(
            random.randint(
                300,
                WIDTH - 300
            )
        )

        start_y = self._snap(
            random.randint(
                300,
                HEIGHT - 300
            )
        )

        color = random.choice(COLORS)

        direction = random.choice([
            (1, 0),
            (-1, 0),
            (0, 1),
            (0, -1)
        ])

        coords = []
        seg_ids = []

        ox = -direction[0]
        oy = -direction[1]

        for i in range(5):
            cx = (
                start_x
                + ox * SEG_SIZE * i
            )

            cy = (
                start_y
                + oy * SEG_SIZE * i
            )

            coords.append(
                (cx, cy)
            )

            outline_col = (
                "#ffffff"
                if i == 0
                else "#222222"
            )

            width_val = (
                2
                if i == 0
                else 1
            )

            sid = self.canvas.create_rectangle(
                cx,
                cy,
                cx + SEG_SIZE,
                cy + SEG_SIZE,
                fill=color,
                outline=outline_col,
                width=width_val
            )

            seg_ids.append(sid)

        self.pipes.append({
            "coords": coords,
            "segments": seg_ids,
            "direction": direction,
            "color": color,
            "growth_pending": 0,
            "active": True,
            "invulnerable_ticks": 20
        })

    def update_pipes(self):
        for p in self.pipes[:]:
            if not p['active'] or len(p['coords']) != len(p['segments']):
                continue

            if p['invulnerable_ticks'] > 0:
                p['invulnerable_ticks'] -= 1

            hx, hy = p['coords'][0]

            # Let the AI choose where to go.
            if random.random() < 0.35:
                p['direction'] = self.choose_safe_direction(p)

            dx, dy = p['direction']

            new_hx = hx + dx * SEG_SIZE
            new_hy = hy + dy * SEG_SIZE

            if p['invulnerable_ticks'] == 0:
                # ------------------------------------------------
                # Wall collision
                # ------------------------------------------------
                if (
                    new_hx < 0
                    or new_hx >= WIDTH
                    or new_hy < 0
                    or new_hy >= HEIGHT
                ):
                    self.respawn_pipe(p)
                    continue

                # ------------------------------------------------
                # Own-body collision
                # ------------------------------------------------
                if (new_hx, new_hy) in p['coords']:
                    self.respawn_pipe(p)
                    continue

                # ------------------------------------------------
                # DVD collision
                # ------------------------------------------------
                dvd_hit = False

                for d in self.dvd_logos:
                    if (
                        new_hx < d['x'] + d['w']
                        and new_hx + SEG_SIZE > d['x']
                        and new_hy < d['y'] + d['h']
                        and new_hy + SEG_SIZE > d['y']
                    ):
                        dvd_hit = True
                        break

                if dvd_hit:
                    self.respawn_pipe(p)
                    continue

                # ------------------------------------------------
                # Snake-vs-snake collision
                #
                # Head hitting another snake's body kills
                # the OTHER snake. The attacker survives.
                # ------------------------------------------------
                killed_snake = None

                for other in self.pipes:
                    if other is p or not other['active']:
                        continue

                    # Don't count the enemy head as a body.
                    # Head-to-head is handled as a mutual kill.
                    for index, (cx, cy) in enumerate(other['coords']):
                        if (
                            new_hx < cx + SEG_SIZE
                            and new_hx + SEG_SIZE > cx
                            and new_hy < cy + SEG_SIZE
                            and new_hy + SEG_SIZE > cy
                        ):
                            killed_snake = other
                            break

                    if killed_snake:
                        break

                if killed_snake:
                    # Bigger snakes are worth more.
                    victim_length = len(
                        killed_snake['coords']
                    )

                    reward_growth = max(
                        3,
                        victim_length // 3
                    )

                    p['growth_pending'] += reward_growth

                    self.respawn_pipe(
                        killed_snake
                    )

            # ----------------------------------------------------
            # Eat apple
            # ----------------------------------------------------
            eaten_index = -1

            for i, app in enumerate(self.apples):
                if (
                    not app['rolling']
                    and not app['rotten']
                    and app['x'] == new_hx
                    and app['y'] == new_hy
                ):
                    eaten_index = i
                    break

            if eaten_index != -1:
                p['growth_pending'] += 3

                dead_apple = self.apples.pop(
                    eaten_index
                )

                self.canvas.delete(
                    dead_apple['id']
                )

            # ----------------------------------------------------
            # Add new head
            # ----------------------------------------------------
            p['coords'].insert(
                0,
                (new_hx, new_hy)
            )

            new_head_id = self.canvas.create_rectangle(
                new_hx,
                new_hy,
                new_hx + SEG_SIZE,
                new_hy + SEG_SIZE,
                fill=p['color'],
                outline="#ffffff",
                width=2
            )

            p['segments'].insert(
                0,
                new_head_id
            )

            if len(p['segments']) > 1:
                self.canvas.itemconfig(
                    p['segments'][1],
                    outline="#222222",
                    width=1
                )

            # ----------------------------------------------------
            # Growth
            # ----------------------------------------------------
            if p['growth_pending'] > 0:
                p['growth_pending'] -= 1
            else:
                old_coord = p['coords'].pop()
                old_sid = p['segments'].pop()

                self.canvas.delete(
                    old_sid
                )

            self.canvas.tag_raise(
                p['segments'][0]
            )

    # ============================================================
    # SNAILS
    # ============================================================

    def snail_spawn_loop(self):
        if not self.running:
            return

        if len(self.snails) < 3:
            self.create_snail()

        self.root.after(
            12000,
            self.snail_spawn_loop
        )

    def create_snail(self):
        if self.snail_img:
            sid = self.canvas.create_image(
                self.bush_x,
                self.bush_y,
                image=self.snail_img
            )
        else:
            sid = self.canvas.create_oval(
                self.bush_x - 10,
                self.bush_y - 10,
                self.bush_x + 10,
                self.bush_y + 10,
                fill="#c2b280",
                outline="#ffffff"
            )

        self.snails.append({
            "x": self.bush_x,
            "y": self.bush_y,
            "id": sid,
            "state": "seeking_rotten",
            "target_apple": None
        })

    def update_snails(self):
        for s in self.snails[:]:
            if s["state"] == "seeking_rotten":
                rotten_apples = [
                    a
                    for a in self.apples
                    if (
                        a["rotten"]
                        and not a["rolling"]
                    )
                ]

                if rotten_apples:
                    target = min(
                        rotten_apples,
                        key=lambda a:
                            math.sqrt(
                                (
                                    a["x"]
                                    - s["x"]
                                ) ** 2
                                + (
                                    a["y"]
                                    - s["y"]
                                ) ** 2
                            )
                    )

                    s["target_apple"] = target
                    s["state"] = "eating"

            elif s["state"] == "eating":
                if s["target_apple"] in self.apples:
                    ta = s["target_apple"]

                    dx = ta["x"] - s["x"]
                    dy = ta["y"] - s["y"]

                    dist = math.sqrt(
                        dx ** 2 + dy ** 2
                    )

                    if dist > 5:
                        s["x"] += (
                            dx / dist
                        ) * 2

                        s["y"] += (
                            dy / dist
                        ) * 2
                    else:
                        self.apples.remove(
                            ta
                        )

                        self.canvas.delete(
                            ta["id"]
                        )

                        s["state"] = (
                            "returning_fertilizer"
                        )
                else:
                    s["state"] = (
                        "seeking_rotten"
                    )

            elif s["state"] == "returning_fertilizer":
                target_x = self.tree_base_x
                target_y = self.tree_base_y + 60

                dx = target_x - s["x"]
                dy = target_y - s["y"]

                dist = math.sqrt(
                    dx ** 2 + dy ** 2
                )

                if dist > 10:
                    s["x"] += (
                        dx / dist
                    ) * 2

                    s["y"] += (
                        dy / dist
                    ) * 2
                else:
                    self.fertilizer_charges += 2
                    s["state"] = (
                        "heading_home"
                    )

            elif s["state"] == "heading_home":
                dx = self.bush_x - s["x"]
                dy = self.bush_y - s["y"]

                dist = math.sqrt(
                    dx ** 2 + dy ** 2
                )

                if dist > 10:
                    s["x"] += (
                        dx / dist
                    ) * 2

                    s["y"] += (
                        dy / dist
                    ) * 2
                else:
                    s["state"] = (
                        "seeking_rotten"
                    )

            self.canvas.coords(
                s["id"],
                s["x"],
                s["y"]
            )

    # ============================================================
    # BUBBLES
    # ============================================================

    def spawn_bubbles_loop(self):
        if not self.running:
            return

        bx = WIDTH - 120
        by = HEIGHT - 105

        r = random.randint(
            8,
            22
        )

        color = random.choice(
            COLORS
        )

        oid = self.canvas.create_oval(
            bx - r,
            by - r,
            bx + r,
            by + r,
            outline=color,
            width=1.5
        )

        self.bubbles.append({
            "id": oid,
            "x": bx,
            "y": by,
            "r": r,
            "vx": random.uniform(
                -0.8,
                0.8
            ),
            "vy": random.uniform(
                -2.5,
                -1.0
            )
        })

        self.root.after(
            random.randint(
                BUBBLE_MACHINE_DELAY_MIN,
                BUBBLE_MACHINE_DELAY_MAX
            ),
            self.spawn_bubbles_loop
        )

    def update_bubbles(self):
        for b in self.bubbles[:]:
            b["x"] += b["vx"]
            b["y"] += b["vy"]

            if b["y"] < -40:
                self.canvas.delete(
                    b["id"]
                )

                self.bubbles.remove(
                    b
                )

                continue

            popped = False

            for p in self.pipes:
                if not p["active"]:
                    continue

                for cx, cy in p["coords"]:
                    if (
                        math.sqrt(
                            (
                                cx - b["x"]
                            ) ** 2
                            + (
                                cy - b["y"]
                            ) ** 2
                        )
                        < SEG_SIZE + b["r"]
                    ):
                        popped = True
                        break

                if popped:
                    break

            if not popped:
                for d in self.dvd_logos:
                    if (
                        d["x"]
                        < b["x"]
                        < d["x"] + d["w"]
                        and d["y"]
                        < b["y"]
                        < d["y"] + d["h"]
                    ):
                        popped = True
                        break

            if popped:
                self.canvas.delete(
                    b["id"]
                )

                self.bubbles.remove(
                    b
                )

                continue

            self.canvas.coords(
                b["id"],
                b["x"] - b["r"],
                b["y"] - b["r"],
                b["x"] + b["r"],
                b["y"] + b["r"]
            )

    # ============================================================
    # RESPAWN
    # ============================================================

    def respawn_pipe(self, p):
        if not p["active"]:
            return

        p["active"] = False

        for sid in p["segments"]:
            try:
                self.canvas.itemconfig(
                    sid,
                    fill="white"
                )
            except Exception:
                pass

        def _cleanup_and_rebuild():
            for sid in p["segments"]:
                try:
                    self.canvas.delete(
                        sid
                    )
                except Exception:
                    pass

            if p in self.pipes:
                self.pipes.remove(
                    p
                )

            if self.running:
                self.create_pipe()

        self.root.after(
            300,
            _cleanup_and_rebuild
        )

    # ============================================================
    # MAIN LOOP
    # ============================================================

    def game_loop(self):
        if not self.running:
            return

        self.update_dvd_logos()
        self.update_bubbles()
        self.update_apples()
        self.update_pipes()
        self.update_snails()
        self.update_chess_simulation()

        self.root.after(
            PIPE_SPEED,
            self.game_loop
        )


if __name__ == "__main__":
    root = tk.Tk()
    app = ChaosWallpaperApp(root)
    root.mainloop()
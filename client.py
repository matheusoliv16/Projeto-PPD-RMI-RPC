"""
client.py
---------
Interface gráfica do jogador usando Tkinter + RPC/RMI com Pyro5.
"""

import argparse
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog
from typing import Dict, Optional, Tuple
from urllib import response

import Pyro5.api
import Pyro5.errors

ROWS = 5
COLS = 6
EMPTY = "."

DEFAULT_URI = "PYRO:dara.service@localhost:9090"

BOARD_MARGIN = 50
NODE_GAP = 85
PIECE_RADIUS = 22
NODE_RADIUS = 5

BG_COLOR = "#f5f1e8"
CHAT_HEADER_BG = "#d9d4c7"
LINE_COLOR = "#202020"
BLUE = "#2563eb"
RED = "#dc2626"


class DaraClientApp:
    def __init__(self, root: tk.Tk, server_uri: str, player_name: str) -> None:
        self.root = root
        self.root.title("Dara RPC/RMI - Cliente")
        self.root.configure(bg=BG_COLOR)
        self.root.resizable(False, False)

        self.server_uri = server_uri
        self.service = Pyro5.api.Proxy(server_uri)

        self.player_id: Optional[int] = None
        self.symbol: Optional[str] = None
        self.state: Dict = {}
        self.selected_piece: Optional[Tuple[int, int]] = None
        self.last_chat_index = 0
        self.endgame_shown = False

        self.canvas_width = BOARD_MARGIN * 2 + NODE_GAP * (COLS - 1)
        self.canvas_height = BOARD_MARGIN * 2 + NODE_GAP * (ROWS - 1)

        self._build_interface()
        self._draw_board()
        self._register_player(player_name)
        self._schedule_updates()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _build_interface(self) -> None:
        container = tk.Frame(self.root, bg=BG_COLOR)
        container.pack(fill="both", expand=True, padx=18, pady=18)

        main_area = tk.Frame(container, bg=BG_COLOR)
        main_area.pack(fill="both", expand=True)

        left_area = tk.Frame(main_area, bg=BG_COLOR)
        left_area.pack(side="left", fill="both", padx=(0, 22))

        right_area = tk.Frame(main_area, bg=BG_COLOR, width=360)
        right_area.pack(side="right", fill="y")
        right_area.pack_propagate(False)

        self.title_label = tk.Label(
            left_area,
            text="Conectando...",
            font=("Arial", 18, "bold"),
            bg=BG_COLOR,
            fg="#111111",
        )
        self.title_label.pack(pady=(0, 8))

        self.phase_label = tk.Label(
            left_area,
            text="Fase: -",
            font=("Arial", 11, "bold"),
            bg=BG_COLOR,
            fg="#333333",
        )
        self.phase_label.pack()

        self.turn_label = tk.Label(
            left_area,
            text="Turno: -",
            font=("Arial", 11),
            bg=BG_COLOR,
            fg="#333333",
        )
        self.turn_label.pack(pady=(2, 4))

        self.status_label = tk.Label(
            left_area,
            text="Aguardando início da partida...",
            font=("Arial", 10),
            bg=BG_COLOR,
            fg="#555555",
            wraplength=560,
            justify="center",
        )
        self.status_label.pack(pady=(0, 12))

        self.canvas = tk.Canvas(
            left_area,
            width=self.canvas_width,
            height=self.canvas_height,
            bg=BG_COLOR,
            highlightthickness=0,
        )
        self.canvas.pack(pady=(0, 14))
        self.canvas.bind("<Button-1>", self._on_board_click)

        legend_frame = tk.Frame(left_area, bg=BG_COLOR)
        legend_frame.pack(pady=(0, 10))

        tk.Label(
            legend_frame,
            text="● Jogador 1 (X)",
            font=("Arial", 10, "bold"),
            fg="black",
            bg=BG_COLOR,
        ).pack(side="left", padx=12)

        tk.Label(
            legend_frame,
            text="○ Jogador 2 (O)",
            font=("Arial", 10, "bold"),
            fg="#1d4ed8",
            bg=BG_COLOR,
        ).pack(side="left", padx=12)

        self.btn_resign = tk.Button(
            left_area,
            text="Desistir",
            command=self._resign,
            bg=RED,
            fg="white",
            font=("Arial", 10, "bold"),
            relief="flat",
            padx=18,
            pady=7,
            cursor="hand2",
        )
        self.btn_resign.pack(pady=(2, 0))

        chat_outer = tk.Frame(right_area, bg=CHAT_HEADER_BG, bd=1, relief="solid")
        chat_outer.pack(fill="both", expand=True)

        chat_header = tk.Label(
            chat_outer,
            text="Chat da partida",
            font=("Arial", 12, "bold"),
            bg=CHAT_HEADER_BG,
            fg="#222222",
            anchor="center",
            padx=10,
            pady=8,
        )
        chat_header.pack(fill="x")

        self.chat_text = tk.Text(
            chat_outer,
            width=40,
            height=25,
            state="disabled",
            font=("Consolas", 10),
            bg="white",
            fg="#222222",
            bd=0,
            padx=10,
            pady=8,
            wrap="word",
        )
        self.chat_text.pack(fill="both", expand=True)

        send_frame = tk.Frame(right_area, bg=BG_COLOR)
        send_frame.pack(fill="x", pady=(10, 0))

        self.entry_message = tk.Entry(send_frame, font=("Arial", 10))
        self.entry_message.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.entry_message.bind("<Return>", lambda _event: self._send_chat())

        self.btn_send = tk.Button(
            send_frame,
            text="Enviar",
            command=self._send_chat,
            bg=BLUE,
            fg="white",
            font=("Arial", 10, "bold"),
            relief="flat",
            padx=14,
            pady=6,
            cursor="hand2",
        )
        self.btn_send.pack(side="right")

    def _register_player(self, player_name: str) -> None:
        try:
            response = self.service.register_player(player_name)
        except Exception as exc:
            messagebox.showerror(
                "Erro de conexão",
                f"Não foi possível conectar ao servidor:\n{exc}",
            )
            self.root.destroy()
            return

        if not response.get("ok"):
            messagebox.showerror(
                "Erro ao entrar",
                response.get("error", "Erro desconhecido."),
            )
            self.root.destroy()
            return

        self.player_id = response["player_id"]
        self.symbol = response["symbol"]
        self.state = response["state"]

        self.root.title(f"Dara RPC/RMI - {player_name} ({self.symbol})")
        self.title_label.config(
            text=f"Você é o Jogador {self.player_id} ({self.symbol})"
        )
        self._render_state()

    def _schedule_updates(self) -> None:
        self._refresh_state()
        self._refresh_chat()
        self.root.after(700, self._schedule_updates)

    def _refresh_state(self) -> None:
        try:
            response = self.service.get_state()
            if response.get("ok"):
                self.state = response["state"]
                self._render_state()
        except Exception as exc:
            self._append_chat(f"Falha ao atualizar estado: {exc}")

    def _refresh_chat(self) -> None:
        try:
            response = self.service.get_chat_messages(self.last_chat_index)
            if response.get("ok"):
                for msg in response["messages"]:
                    self._append_chat_message(msg)
                self.last_chat_index = response["next_index"]
        except Exception as exc:
            self._append_chat(f"Falha ao atualizar chat: {exc}")

    def _render_state(self) -> None:
        self._draw_board()
        self._update_labels()
        self._show_winner_if_needed()

    def _update_labels(self) -> None:
        if not self.state:
            return

        phase = self.state.get("phase", "waiting")
        current_turn = self.state.get("current_turn")
        winner = self.state.get("winner")
        players = self.state.get("players", {})
        pending_capture = self.state.get("pending_capture")

        phase_map = {
            "waiting": "Aguardando jogadores",
            "placement": "Colocação",
            "movement": "Movimentação",
            "finished": "Encerrado",
        }

        self.phase_label.config(text=f"Fase: {phase_map.get(phase, phase)}")

        if current_turn in players:
            current_name = players[current_turn]["name"]
            self.turn_label.config(
                text=f"Turno atual: Jogador {current_turn} - {current_name}"
            )
        else:
            self.turn_label.config(text="Turno atual: -")

        if phase == "waiting":
            status = "Aguardando o segundo jogador conectar para iniciar a partida."

        elif phase == "placement":
            p1 = players.get(1, {})
            p2 = players.get(2, {})
            status = (
                "Fase inicial: cada jogador ainda está colocando suas peças. "
                f"Restam para colocar — J1: {p1.get('pieces_to_place', 0)} | "
                f"J2: {p2.get('pieces_to_place', 0)}."
            )

        elif phase == "movement" and pending_capture == self.player_id:
            status = "Você formou uma linha de 3. Clique em uma peça adversária para capturar."

        elif phase == "movement" and pending_capture:
            status = "O adversário formou uma linha de 3 e precisa capturar uma peça."

        elif phase == "movement":
            status = (
                "Todas as peças já foram colocadas. "
                "Mova uma peça sua para uma interseção adjacente vazia."
            )

        elif phase == "finished":
            if winner in players:
                status = (
                    f"Partida encerrada. Vencedor: "
                    f"Jogador {winner} - {players[winner]['name']}."
                )
            else:
                status = "Partida encerrada."

        else:
            status = ""

        self.status_label.config(text=status)

    def _show_winner_if_needed(self) -> None:
        winner = self.state.get("winner")
        phase = self.state.get("phase")

        if phase == "finished" and winner and not self.endgame_shown:
            self.endgame_shown = True

            if winner == self.player_id:
                messagebox.showinfo("Fim de jogo", "Você venceu!")
            else:
                messagebox.showinfo("Fim de jogo", "Você perdeu.")

    def _grid_to_pixel(self, row: int, col: int) -> Tuple[int, int]:
        x = BOARD_MARGIN + col * NODE_GAP
        y = BOARD_MARGIN + row * NODE_GAP
        return x, y

    def _pixel_to_grid(self, x: int, y: int) -> Optional[Tuple[int, int]]:
        best = None
        best_dist = float("inf")

        for r in range(ROWS):
            for c in range(COLS):
                px, py = self._grid_to_pixel(r, c)
                dist = (px - x) ** 2 + (py - y) ** 2

                if dist < best_dist:
                    best_dist = dist
                    best = (r, c)

        if best_dist <= 30**2:
            return best

        return None

    def _draw_board(self) -> None:
        self.canvas.delete("all")

        for r in range(ROWS):
            x1, y = self._grid_to_pixel(r, 0)
            x2, _ = self._grid_to_pixel(r, COLS - 1)
            self.canvas.create_line(x1, y, x2, y, fill=LINE_COLOR, width=3)

        for c in range(COLS):
            x, y1 = self._grid_to_pixel(0, c)
            _, y2 = self._grid_to_pixel(ROWS - 1, c)
            self.canvas.create_line(x, y1, x, y2, fill=LINE_COLOR, width=3)

        for r in range(ROWS):
            for c in range(COLS):
                x, y = self._grid_to_pixel(r, c)
                self.canvas.create_oval(
                    x - NODE_RADIUS,
                    y - NODE_RADIUS,
                    x + NODE_RADIUS,
                    y + NODE_RADIUS,
                    fill=LINE_COLOR,
                    outline=LINE_COLOR,
                )

        board = self.state.get("board")

        if not board:
            return

        for r in range(ROWS):
            for c in range(COLS):
                symbol = board[r][c]

                if symbol == EMPTY:
                    continue

                x, y = self._grid_to_pixel(r, c)

                if self.selected_piece == (r, c):
                    self.canvas.create_oval(
                        x - PIECE_RADIUS - 8,
                        y - PIECE_RADIUS - 8,
                        x + PIECE_RADIUS + 8,
                        y + PIECE_RADIUS + 8,
                        outline=BLUE,
                        width=3,
                    )

                if symbol == "X":
                    self.canvas.create_oval(
                        x - PIECE_RADIUS,
                        y - PIECE_RADIUS,
                        x + PIECE_RADIUS,
                        y + PIECE_RADIUS,
                        fill="#111111",
                        outline="#111111",
                        width=2,
                    )

                elif symbol == "O":
                    self.canvas.create_oval(
                        x - PIECE_RADIUS,
                        y - PIECE_RADIUS,
                        x + PIECE_RADIUS,
                        y + PIECE_RADIUS,
                        fill="white",
                        outline="#1f2937",
                        width=2,
                    )

    def _on_board_click(self, event: tk.Event) -> None:
        clicked = self._pixel_to_grid(event.x, event.y)

        if clicked is None:
            return

        row, col = clicked

        if not self.state or self.player_id is None:
            return

        phase = self.state.get("phase")
        board = self.state.get("board", [])
        current_turn = self.state.get("current_turn")
        pending_capture = self.state.get("pending_capture")

        if phase == "finished":
            return

        if phase == "waiting":
            self._append_chat("Aguardando o segundo jogador entrar.")
            return

        if pending_capture == self.player_id:
            self._call_remote("capture_piece", self.player_id, row, col)
            self.selected_piece = None
            return

        if pending_capture and pending_capture != self.player_id:
            self._append_chat("Aguarde o adversário concluir a captura.")
            return

        if current_turn != self.player_id:
            self._append_chat("Não é seu turno.")
            return

        if phase == "placement":
            self._call_remote("place_piece", self.player_id, row, col)
            return

        if phase == "movement":
            if self.selected_piece is None:
                if board and board[row][col] == self.symbol:
                    self.selected_piece = (row, col)
                    self._draw_board()
                else:
                    self._append_chat("Selecione uma peça sua.")
            else:
                from_row, from_col = self.selected_piece
                self.selected_piece = None

                self._call_remote(
                    "move_piece",
                    self.player_id,
                    from_row,
                    from_col,
                    row,
                    col,
                )

                self._draw_board()

    def _call_remote(self, method_name: str, *args) -> None:
        try:
            method = getattr(self.service, method_name)
            response = method(*args)

        except Exception as exc:
            self._append_chat(f"Erro na chamada remota: {exc}")
            return

        if response.get("state"):
            self.state = response["state"]
            self._render_state()

        if response.get("ok"):
            message = response.get("message")
            if message:
                self._append_chat(message)
        else:
            error = response.get("error", "Jogada inválida.")
            self._append_chat(error)

    def _send_chat(self) -> None:
        if self.player_id is None:
            return

        text = self.entry_message.get().strip()

        if not text:
            return

        try:
            response = self.service.send_chat(self.player_id, text)

            if response.get("ok"):
                self.entry_message.delete(0, "end")
                self._refresh_chat()
            else:
                self._append_chat(
                    response.get("error", "Não foi possível enviar a mensagem.")
                )

        except Exception as exc:
            self._append_chat(f"Erro ao enviar mensagem: {exc}")

    def _resign(self) -> None:
        if self.player_id is None:
            return

        if messagebox.askyesno("Desistir", "Deseja realmente desistir da partida?"):
            self._call_remote("resign", self.player_id)

    def _append_chat_message(self, msg: Dict) -> None:
        text = f"[{msg['time']}] {msg['name']}: {msg['message']}"
        self._append_chat(text)

    def _append_chat(self, text: str) -> None:
        if not text:
            return

        self.chat_text.config(state="normal")
        self.chat_text.insert("end", text + "\n")
        self.chat_text.see("end")
        self.chat_text.config(state="disabled")

    def _on_close(self) -> None:
        if self.player_id is not None and self.state.get("phase") not in (None, "finished"):
            try:
                self.service.resign(self.player_id)
            except Exception:
                pass

        self.root.destroy()


def ask_initial_data(default_uri: str) -> Tuple[str, str]:
    root = tk.Tk()
    root.withdraw()

    uri = simpledialog.askstring(
        "Servidor",
        "Informe a URI do servidor RPC:",
        initialvalue=default_uri,
    )

    if not uri:
        sys.exit(0)

    name = simpledialog.askstring(
        "Jogador",
        "Informe seu nome:",
    )

    if not name:
        sys.exit(0)

    root.destroy()
    return uri, name


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Cliente Tkinter do jogo Dara via RPC/RMI"
    )
    parser.add_argument(
        "--server",
        default=DEFAULT_URI,
        help="URI do servidor Pyro5",
    )
    parser.add_argument(
        "--name",
        default=None,
        help="Nome do jogador",
    )

    args = parser.parse_args()

    if args.name:
        server_uri = args.server
        player_name = args.name
    else:
        server_uri, player_name = ask_initial_data(args.server)

    root = tk.Tk()

    try:
        DaraClientApp(root, server_uri, player_name)
        root.mainloop()

    except Pyro5.errors.CommunicationError as exc:
        messagebox.showerror("Erro de comunicação", str(exc))


if __name__ == "__main__":
    main()
"""
game_logic.py
---------------
Este arquivo concentra TODA a regra do jogo Dara.

A ideia principal da arquitetura RPC/RMI é deixar o servidor como dono do estado
real da partida. Portanto, os clientes não validam regras: eles apenas pedem ao
servidor para colocar, mover ou capturar peças. O servidor chama esta classe e
retorna o novo estado para os dois jogadores.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


ROWS = 5
COLS = 6
PIECES_PER_PLAYER = 12
EMPTY = "."


class GameError(Exception):
    """Erro de regra do jogo com mensagem amigável para o cliente."""


@dataclass
class Player:
    """Representa um jogador registrado na partida."""

    player_id: int
    name: str
    symbol: str
    placed: int = 0
    captured: int = 0
    resigned: bool = False

    @property
    def pieces_on_board(self) -> int:
        return self.placed - self.captured

    @property
    def pieces_to_place(self) -> int:
        return PIECES_PER_PLAYER - self.placed


class DaraGame:
    """
    Classe principal da lógica do jogo Dara.

    Regras implementadas:
    - Tabuleiro 5x6.
    - 2 jogadores, cada um com 12 peças.
    - Fase de colocação: cada jogador posiciona uma peça por turno.
    - Na fase de colocação, não é permitido formar linha de 3.
    - Fase de movimentação: peças movem apenas para casas adjacentes vazias.
    - Movimentos apenas na horizontal ou vertical.
    - Ao formar linha de 3 na movimentação, o jogador deve capturar uma peça rival.
    - O jogo termina quando um jogador fica com apenas 2 peças.
    """

    def __init__(self) -> None:
        self.board: List[List[str]] = [[EMPTY for _ in range(COLS)] for _ in range(ROWS)]
        self.players: Dict[int, Player] = {}
        self.next_player_id = 1
        self.current_turn: Optional[int] = None
        self.phase = "waiting"  # waiting, placement, movement, finished
        self.winner: Optional[int] = None
        self.last_error: str = ""
        self.pending_capture: Optional[int] = None
        self.started = False

    # ------------------------------------------------------------------
    # Registro e estado
    # ------------------------------------------------------------------
    def register_player(self, name: str) -> Dict:
        """Registra um jogador e inicia a partida automaticamente com 2 jogadores."""
        name = (name or "").strip()
        if not name:
            raise GameError("Informe um nome para entrar na partida.")

        if len(self.players) >= 2:
            raise GameError("A partida já possui dois jogadores.")

        player_id = self.next_player_id
        self.next_player_id += 1
        symbol = "X" if player_id == 1 else "O"
        self.players[player_id] = Player(player_id=player_id, name=name, symbol=symbol)

        # Definição clara de quem começa: o primeiro jogador registrado inicia.
        if len(self.players) == 1:
            self.current_turn = player_id
            self.phase = "waiting"
        elif len(self.players) == 2:
            self.phase = "placement"
            self.started = True

        return {
            "player_id": player_id,
            "symbol": symbol,
            "message": "Você entrou na partida.",
        }

    def get_state(self) -> Dict:
        """Retorna um estado serializável para ser enviado via RPC aos clientes."""
        return {
            "board": [row[:] for row in self.board],
            "players": {
                pid: {
                    "id": p.player_id,
                    "name": p.name,
                    "symbol": p.symbol,
                    "placed": p.placed,
                    "captured": p.captured,
                    "pieces_on_board": p.pieces_on_board,
                    "pieces_to_place": p.pieces_to_place,
                    "resigned": p.resigned,
                }
                for pid, p in self.players.items()
            },
            "current_turn": self.current_turn,
            "phase": self.phase,
            "winner": self.winner,
            "pending_capture": self.pending_capture,
            "last_error": self.last_error,
            "started": self.started,
        }

    # ------------------------------------------------------------------
    # Jogadas
    # ------------------------------------------------------------------
    def place_piece(self, player_id: int, row: int, col: int) -> Dict:
        """Coloca uma peça durante a fase de colocação."""
        self._clear_error()
        self._ensure_can_play(player_id)

        if self.phase != "placement":
            raise GameError("A fase de colocação já terminou.")

        player = self.players[player_id]
        self._validate_position(row, col)

        if self.board[row][col] != EMPTY:
            raise GameError("Essa posição já está ocupada.")

        if player.placed >= PIECES_PER_PLAYER:
            raise GameError("Você já colocou todas as suas peças.")

        self.board[row][col] = player.symbol

        # Na colocação, a regra pede que não se forme linha de 3.
        if self._forms_three(row, col, player.symbol):
            self.board[row][col] = EMPTY
            raise GameError("Na fase de colocação não é permitido formar linha de 3.")

        player.placed += 1
        self._advance_after_normal_turn()
        self._maybe_switch_to_movement()
        return self.get_state()

    def move_piece(self, player_id: int, from_row: int, from_col: int, to_row: int, to_col: int) -> Dict:
        """Move uma peça na fase de movimentação."""
        self._clear_error()
        self._ensure_can_play(player_id)

        if self.phase != "movement":
            raise GameError("A movimentação só é permitida depois que todas as peças forem colocadas.")

        player = self.players[player_id]
        self._validate_position(from_row, from_col)
        self._validate_position(to_row, to_col)

        if self.board[from_row][from_col] != player.symbol:
            raise GameError("Selecione uma peça sua para mover.")

        if self.board[to_row][to_col] != EMPTY:
            raise GameError("A casa de destino precisa estar vazia.")

        if not self._is_adjacent(from_row, from_col, to_row, to_col):
            raise GameError("O movimento deve ser para uma casa adjacente na horizontal ou vertical.")

        self.board[from_row][from_col] = EMPTY
        self.board[to_row][to_col] = player.symbol

        if self._forms_three(to_row, to_col, player.symbol):
            # Quando forma linha de 3, o turno fica preso até o jogador capturar.
            self.pending_capture = player_id
        else:
            self._advance_after_normal_turn()

        return self.get_state()

    def capture_piece(self, player_id: int, row: int, col: int) -> Dict:
        """Captura uma peça adversária quando existe captura pendente."""
        self._clear_error()
        self._ensure_registered(player_id)

        if self.phase != "movement":
            raise GameError("Captura só ocorre na fase de movimentação.")

        if self.pending_capture != player_id:
            raise GameError("Você só pode capturar depois de formar uma linha de 3.")

        self._validate_position(row, col)
        player = self.players[player_id]
        opponent_id = self._opponent_id(player_id)
        opponent = self.players[opponent_id]

        if self.board[row][col] != opponent.symbol:
            raise GameError("Escolha uma peça do adversário para capturar.")

        self.board[row][col] = EMPTY
        opponent.captured += 1
        self.pending_capture = None

        self._check_winner_after_capture(player_id, opponent_id)
        if self.phase != "finished":
            self._advance_after_normal_turn()
        return self.get_state()

    def resign(self, player_id: int) -> Dict:
        """Encerra a partida por desistência."""
        self._clear_error()
        self._ensure_registered(player_id)
        if self.phase == "finished":
            return self.get_state()

        self.players[player_id].resigned = True
        self.winner = self._opponent_id(player_id) if len(self.players) == 2 else None
        self.phase = "finished"
        self.current_turn = None
        self.pending_capture = None
        return self.get_state()

    # ------------------------------------------------------------------
    # Validações e utilitários internos
    # ------------------------------------------------------------------
    def _clear_error(self) -> None:
        self.last_error = ""

    def _set_error_and_raise(self, message: str) -> None:
        self.last_error = message
        raise GameError(message)

    def _ensure_registered(self, player_id: int) -> None:
        if player_id not in self.players:
            self._set_error_and_raise("Jogador não registrado.")

    def _ensure_can_play(self, player_id: int) -> None:
        self._ensure_registered(player_id)
        if self.phase == "waiting":
            self._set_error_and_raise("Aguardando o segundo jogador entrar.")
        if self.phase == "finished":
            self._set_error_and_raise("A partida já terminou.")
        if self.pending_capture is not None and self.pending_capture != player_id:
            self._set_error_and_raise("Aguarde o adversário realizar a captura.")
        if self.pending_capture == player_id:
            self._set_error_and_raise("Você precisa capturar uma peça antes de continuar.")
        if self.current_turn != player_id:
            self._set_error_and_raise("Ainda não é o seu turno.")

    def _validate_position(self, row: int, col: int) -> None:
        if row < 0 or row >= ROWS or col < 0 or col >= COLS:
            self._set_error_and_raise("Posição fora do tabuleiro.")

    def _opponent_id(self, player_id: int) -> int:
        for pid in self.players:
            if pid != player_id:
                return pid
        self._set_error_and_raise("Ainda não existe adversário registrado.")
        return -1

    def _advance_after_normal_turn(self) -> None:
        if len(self.players) == 2 and self.phase != "finished":
            self.current_turn = self._opponent_id(self.current_turn)  # type: ignore[arg-type]

    def _maybe_switch_to_movement(self) -> None:
        if len(self.players) == 2:
            all_placed = all(p.placed == PIECES_PER_PLAYER for p in self.players.values())
            if all_placed:
                self.phase = "movement"

    def _is_adjacent(self, r1: int, c1: int, r2: int, c2: int) -> bool:
        return abs(r1 - r2) + abs(c1 - c2) == 1

    def _forms_three(self, row: int, col: int, symbol: str) -> bool:
        """Verifica se a última jogada formou 3 peças consecutivas na horizontal ou vertical."""
        # Horizontal: qualquer janela de 3 na linha que contenha a coluna jogada.
        for start_col in range(max(0, col - 2), min(col, COLS - 3) + 1):
            if all(self.board[row][c] == symbol for c in range(start_col, start_col + 3)):
                return True

        # Vertical: qualquer janela de 3 na coluna que contenha a linha jogada.
        for start_row in range(max(0, row - 2), min(row, ROWS - 3) + 1):
            if all(self.board[r][col] == symbol for r in range(start_row, start_row + 3)):
                return True

        return False

    def _check_winner_after_capture(self, player_id: int, opponent_id: int) -> None:
        opponent = self.players[opponent_id]
        if opponent.pieces_on_board <= 2:
            self.winner = player_id
            self.phase = "finished"
            self.current_turn = None

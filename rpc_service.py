"""
rpc_service.py
--------------
Este arquivo expõe a camada remota do sistema.

Com Pyro5, os métodos desta classe podem ser chamados por outro processo ou
por outra máquina na rede como se fossem métodos locais. Isso simula a ideia de
RMI/RPC: o cliente chama register_player(), place_piece(), move_piece(), etc.,
e o servidor executa a lógica real.
"""

from datetime import datetime
from threading import RLock
from typing import Dict, List

import Pyro5.api

from game_logic import DaraGame, GameError


@Pyro5.api.expose
class DaraRPCService:
    """Serviço remoto acessado pelos clientes via Pyro5."""

    def __init__(self) -> None:
        self.game = DaraGame()
        self.chat_messages: List[Dict] = []
        # O lock evita conflitos quando dois clientes chamam métodos quase ao mesmo tempo.
        self.lock = RLock()

    def register_player(self, nome: str) -> Dict:
        """
        Registra um jogador na partida.

        Retorna o identificador do jogador e o símbolo da peça.
        O primeiro jogador recebe X e começa a partida; o segundo recebe O.
        """
        with self.lock:
            try:
                result = self.game.register_player(nome)
                self._system_message(f"{nome} entrou na partida como {result['symbol']}.")
                return {"ok": True, **result, "state": self.game.get_state()}
            except GameError as exc:
                return {"ok": False, "error": str(exc), "state": self.game.get_state()}

    def get_state(self) -> Dict:
        """
        Retorna o estado atual da partida.

        Os clientes chamam este método periodicamente para sincronizar tabuleiro,
        turno, fase, peças restantes, vencedor e captura pendente.
        """
        with self.lock:
            return {"ok": True, "state": self.game.get_state()}

    def place_piece(self, player_id: int, row: int, col: int) -> Dict:
        """
        Coloca uma peça no tabuleiro durante a fase de colocação.

        O servidor valida se é o turno correto, se a casa está vazia e se a jogada
        não forma linha de 3, pois isso é proibido na fase de colocação.
        """
        with self.lock:
            try:
                state = self.game.place_piece(int(player_id), int(row), int(col))
                return {"ok": True, "state": state}
            except GameError as exc:
                return {"ok": False, "error": str(exc), "state": self.game.get_state()}

    def move_piece(self, player_id: int, from_row: int, from_col: int, to_row: int, to_col: int) -> Dict:
        """
        Move uma peça durante a fase de movimentação.

        O servidor valida origem, destino, dono da peça, casa vazia e adjacência.
        Se o movimento formar linha de 3, o jogador deverá chamar capture_piece().
        """
        with self.lock:
            try:
                state = self.game.move_piece(
                    int(player_id), int(from_row), int(from_col), int(to_row), int(to_col)
                )
                return {"ok": True, "state": state}
            except GameError as exc:
                return {"ok": False, "error": str(exc), "state": self.game.get_state()}

    def capture_piece(self, player_id: int, row: int, col: int) -> Dict:
        """
        Captura uma peça do adversário após formar uma linha de 3.

        A captura só é aceita quando existe captura pendente para esse jogador.
        Depois da captura, o servidor verifica se o adversário ficou com 2 peças.
        """
        with self.lock:
            try:
                state = self.game.capture_piece(int(player_id), int(row), int(col))
                return {"ok": True, "state": state}
            except GameError as exc:
                return {"ok": False, "error": str(exc), "state": self.game.get_state()}

    def send_chat(self, player_id: int, message: str) -> Dict:
        """
        Envia uma mensagem de chat para a partida.

        O chat fica armazenado no servidor e os clientes buscam mensagens novas
        com get_chat_messages(last_index). Assim os dois jogadores conversam pela
        própria aplicação durante toda a partida.
        """
        with self.lock:
            state = self.game.get_state()
            players = state["players"]
            if int(player_id) not in players:
                return {"ok": False, "error": "Jogador não registrado."}

            text = (message or "").strip()
            if not text:
                return {"ok": False, "error": "Digite uma mensagem antes de enviar."}

            player = players[int(player_id)]
            self.chat_messages.append(
                {
                    "index": len(self.chat_messages),
                    "time": datetime.now().strftime("%H:%M:%S"),
                    "player_id": int(player_id),
                    "name": player["name"],
                    "message": text,
                    "system": False,
                }
            )
            return {"ok": True, "next_index": len(self.chat_messages)}

    def get_chat_messages(self, last_index: int) -> Dict:
        """
        Retorna mensagens de chat a partir de um índice.

        O cliente guarda o último índice recebido e pergunta periodicamente se há
        mensagens novas, evitando baixar todo o histórico a cada atualização.
        """
        with self.lock:
            index = max(0, int(last_index))
            return {
                "ok": True,
                "messages": self.chat_messages[index:],
                "next_index": len(self.chat_messages),
            }

    def resign(self, player_id: int) -> Dict:
        """
        Desiste da partida.

        O servidor encerra o jogo, define o adversário como vencedor e sincroniza
        esse resultado para os dois clientes por meio de get_state().
        """
        with self.lock:
            try:
                state = self.game.resign(int(player_id))
                player_name = state["players"].get(int(player_id), {}).get("name", "Um jogador")
                self._system_message(f"{player_name} desistiu da partida.")
                return {"ok": True, "state": state}
            except GameError as exc:
                return {"ok": False, "error": str(exc), "state": self.game.get_state()}

    def _system_message(self, text: str) -> None:
        """Adiciona uma mensagem automática ao chat."""
        self.chat_messages.append(
            {
                "index": len(self.chat_messages),
                "time": datetime.now().strftime("%H:%M:%S"),
                "player_id": 0,
                "name": "Sistema",
                "message": text,
                "system": True,
            }
        )

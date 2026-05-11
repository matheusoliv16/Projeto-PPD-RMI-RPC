# Dara RPC/RMI em Python

Projeto acadêmico que implementa o jogo **Dara** usando uma arquitetura de comunicação remota por método, no estilo **RPC/RMI**, com a biblioteca **Pyro5**.

A principal diferença em relação a uma versão com `socket + JSON` é que aqui o cliente não envia mensagens manuais como `send_json()` e `recv_json()`. Em vez disso, o cliente chama métodos remotos diretamente, como:

```python
service.place_piece(player_id, row, col)
service.move_piece(player_id, from_row, from_col, to_row, to_col)
service.send_chat(player_id, message)
```

O servidor recebe essas chamadas, valida as regras do jogo e mantém o estado central da partida.

---

## Estrutura do projeto

```text
dara_rpc/
│
├── server.py          # Inicia o servidor RPC/RMI com Pyro5
├── client.py          # Interface Tkinter do jogador
├── game_logic.py      # Regras e estado principal do jogo Dara
├── rpc_service.py     # Métodos remotos expostos aos clientes
├── requirements.txt   # Dependências do projeto
└── README.md          # Instruções de instalação e execução
```

---

## Responsabilidade de cada arquivo

### `game_logic.py`

Contém a classe `DaraGame`, responsável pelas regras do jogo:

- tabuleiro 5x6;
- dois jogadores;
- 12 peças por jogador;
- fase de colocação;
- proibição de linha de 3 na fase de colocação;
- fase de movimentação;
- movimentos apenas horizontais ou verticais;
- validação de adjacência;
- formação de linha de 3;
- captura de peça adversária;
- desistência;
- definição de vencedor.

Esse arquivo não depende de interface gráfica nem de rede. Ele é a lógica pura do jogo.

### `rpc_service.py`

Contém a classe `DaraRPCService`, exposta remotamente pelo Pyro5.

Ela disponibiliza as operações remotas:

- `register_player(nome)`
- `get_state()`
- `place_piece(player_id, row, col)`
- `move_piece(player_id, from_row, from_col, to_row, to_col)`
- `capture_piece(player_id, row, col)`
- `send_chat(player_id, message)`
- `get_chat_messages(last_index)`
- `resign(player_id)`

Cada método remoto chama a lógica central em `game_logic.py` e devolve uma resposta amigável para o cliente.

### `server.py`

Inicia o servidor RPC/RMI.

O servidor:

- cria o serviço remoto;
- registra o objeto no Pyro5;
- mantém o estado central da partida;
- aceita chamadas de clientes na mesma máquina ou na rede local.

### `client.py`

Implementa a interface gráfica do jogador com Tkinter.

O cliente:

- conecta no servidor RPC;
- registra o jogador;
- mostra o tabuleiro 5x6;
- mostra fase, turno, peças restantes e vencedor;
- permite colocar peças;
- permite mover peças;
- permite capturar peças;
- mostra mensagens de erro;
- possui chat em tempo real;
- possui botão de desistência.

---

## Regras implementadas

- O tabuleiro possui 5 linhas e 6 colunas.
- Existem dois jogadores.
- Cada jogador possui 12 peças.
- O primeiro jogador registrado inicia a partida.
- O primeiro jogador recebe a peça `X`.
- O segundo jogador recebe a peça `O`.
- Na fase de colocação, cada jogador coloca uma peça por turno.
- Na fase de colocação, não é permitido formar uma linha de 3 peças.
- Depois que os dois jogadores colocam suas 12 peças, começa a fase de movimentação.
- Na movimentação, o jogador seleciona uma peça sua e move para uma casa adjacente vazia.
- A movimentação só pode ocorrer na horizontal ou vertical.
- Ao formar uma linha de 3 peças na horizontal ou vertical, o jogador deve capturar uma peça do adversário.
- O jogo termina quando um jogador fica com apenas 2 peças.
- O jogador que reduziu o adversário a 2 peças é declarado vencedor.
- Um jogador também pode vencer se o adversário desistir.

---

## Instalação

Crie e ative um ambiente virtual:

### Windows

```bash
python -m venv .venv
.venv\Scripts\activate
```

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Instale as dependências:

```bash
pip install -r requirements.txt
```

---

## Como executar na mesma máquina

Abra um terminal na pasta do projeto e execute o servidor:

```bash
python server.py
```

O servidor exibirá uma URI parecida com:

```text
PYRO:dara.service@localhost:9090
```

Depois, abra dois novos terminais e execute dois clientes:

```bash
python client.py --server PYRO:dara.service@localhost:9090 --name Jogador1
```

```bash
python client.py --server PYRO:dara.service@localhost:9090 --name Jogador2
```

Também é possível executar apenas:

```bash
python client.py
```

Nesse caso, o programa perguntará a URI do servidor e o nome do jogador em janelas de diálogo.

---

## Como executar em máquinas diferentes na mesma rede

No computador que será o servidor, execute:

```bash
python server.py --host 0.0.0.0 --port 9090
```

O servidor mostrará algo como:

```text
Para clientes na rede local: PYRO:dara.service@192.168.0.10:9090
```

Nos computadores dos jogadores, execute:

```bash
python client.py --server PYRO:dara.service@192.168.0.10:9090 --name Maria
```

```bash
python client.py --server PYRO:dara.service@192.168.0.10:9090 --name João
```

Troque `192.168.0.10` pelo IP mostrado no terminal do servidor.

> Observação: se houver firewall no computador servidor, libere a porta `9090`.

---

## Fluxo de funcionamento

1. O servidor inicia e registra o serviço RPC.
2. O jogador abre o cliente.
3. O cliente chama `register_player(nome)`.
4. O servidor devolve o `player_id` e o símbolo da peça.
5. O cliente chama `get_state()` periodicamente.
6. Ao clicar no tabuleiro, o cliente chama `place_piece()` ou `move_piece()`.
7. O servidor valida a jogada usando `DaraGame`.
8. O estado atualizado fica disponível para os dois clientes.
9. O chat usa `send_chat()` para enviar mensagens.
10. O chat usa `get_chat_messages(last_index)` para buscar mensagens novas.
11. Se alguém desistir, o cliente chama `resign()`.
12. O servidor encerra a partida e define o vencedor.

---

## Como jogar pela interface

### Fase de colocação

Clique em uma casa vazia do tabuleiro para colocar sua peça.

Se a jogada formar uma linha de 3, ela será recusada, pois isso não é permitido na fase de colocação.

### Fase de movimentação

Clique primeiro em uma peça sua para selecioná-la.

Depois clique em uma casa vazia adjacente para mover.

A casa precisa estar imediatamente acima, abaixo, à esquerda ou à direita.

### Captura

Quando um movimento formar uma linha de 3 peças, o sistema mostrará captura pendente.

Nesse momento, clique em uma peça do adversário para capturá-la.

### Chat

Digite a mensagem no campo de texto e clique em **Enviar** ou pressione **Enter**.

As mensagens são armazenadas no servidor e atualizadas automaticamente nos dois clientes.

### Desistência

Clique em **Desistir da partida**.

O adversário será declarado vencedor.

---

## Observações para apresentação

Este projeto demonstra uma arquitetura RPC/RMI porque:

- o cliente chama métodos remotos diretamente;
- o servidor centraliza estado e regras;
- a comunicação principal não usa socket manual;
- os métodos remotos representam operações do jogo;
- dois clientes podem interagir com o mesmo objeto remoto;
- o estado é sincronizado por chamadas periódicas a `get_state()`;
- o chat também é implementado por chamadas remotas.

Na explicação, uma boa forma de dividir é:

1. `game_logic.py`: regras do jogo.
2. `rpc_service.py`: interface remota.
3. `server.py`: publicação do serviço.
4. `client.py`: interface do jogador.
5. Pyro5: camada RPC/RMI.

---

## Possíveis melhorias futuras

- Criar sala para múltiplas partidas.
- Adicionar tela inicial mais elaborada.
- Adicionar placar histórico.
- Usar Name Server do Pyro5 para descoberta automática do serviço.
- Adicionar autenticação simples para reconexão de jogador.
- Melhorar o visual do tabuleiro com imagens de peças.

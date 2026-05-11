"""
server.py
---------
Inicializa o servidor RPC/RMI do jogo Dara usando Pyro5.

Execute este arquivo primeiro. Ele cria uma instância de DaraRPCService e deixa
os métodos remotos disponíveis para dois clientes na rede.
"""

import argparse
import socket

import Pyro5.api

from rpc_service import DaraRPCService


def get_local_ip() -> str:
    """Tenta descobrir o IP local para facilitar o acesso por outras máquinas."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor RPC do jogo Dara")
    parser.add_argument("--host", default="0.0.0.0", help="Host para escutar. Use 0.0.0.0 para rede local.")
    parser.add_argument("--port", type=int, default=9090, help="Porta do servidor RPC.")
    args = parser.parse_args()

    service = DaraRPCService()

    # Pyro5 Daemon é o componente que recebe chamadas remotas de método.
    daemon = Pyro5.api.Daemon(host=args.host, port=args.port)
    uri = daemon.register(service, objectId="dara.service")

    local_ip = get_local_ip()
    print("Servidor Dara RPC iniciado!")
    print(f"URI local: {uri}")
    print(f"Para clientes na mesma máquina: PYRO:dara.service@localhost:{args.port}")
    print(f"Para clientes na rede local:   PYRO:dara.service@{local_ip}:{args.port}")
    print("Abra dois clientes e informe essa URI quando solicitado.")
    print("Pressione Ctrl+C para encerrar.\n")

    try:
        daemon.requestLoop()
    except KeyboardInterrupt:
        print("\nServidor encerrado.")
    finally:
        daemon.close()


if __name__ == "__main__":
    main()

#  Hockey em Rede (Atari 2600 - Video Olympics)

Este projeto implementa uma versão do clássico **Hockey** do *Video Olympics (Atari 2600)*, com **suporte a dois jogadores em rede** utilizando **sockets TCP** e **interface gráfica em Pygame**.

---

##  Objetivo do Jogo

Cada jogador controla uma barra vertical (raquete) posicionada em lados opostos da tela.  
O objetivo é **rebater a bola** e **marcar gols** no adversário, fazendo a bola ultrapassar sua trave.

O jogo tem **duração de 3 minutos**, e o vencedor é quem tiver **maior pontuação ao final** do tempo.

---

## Funcionamento da Comunicação TCP

A comunicação entre os jogadores é feita através de **sockets TCP**, garantindo uma conexão confiável e ordenada entre **cliente e servidor**.

### Estrutura Geral

- **Servidor (`server.py`)**  
  Controla toda a lógica do jogo: posição da bola, detecção de colisões, placar e tempo.  
  Também é responsável por enviar o estado atualizado do jogo para os clientes.

- **Clientes (`client.py`)**  
  Executados por cada jogador.  
  Enviam apenas os **comandos de movimento** (para cima/baixo) e recebem do servidor o **estado atual do jogo** (posições, placar e tempo).

###  Fluxo de Comunicação

1. O **servidor** é iniciado e fica **escutando conexões TCP** em uma porta (ex.: `9999`).
2. Quando um **cliente se conecta**, o servidor atribui um **ID de jogador** (`0` ou `1`).
3. A cada frame:
   - O **cliente** envia um pacote JSON com seu comando:
     ```json
     { "type": "input", "dir": -1 }
     ```
     onde `dir = -1` (para cima), `1` (para baixo), ou `0` (parado).

   - O **servidor** atualiza a lógica do jogo (movimentos, colisões, pontuação, etc.) e envia o novo estado:
     ```json
     {
       "type": "state",
       "paddles": [150, 240],
       "ball": [400, 230],
       "scores": [2, 1],
       "time": 85
     }
     ```

4. O **cliente** redesenha a tela com base nesse estado, mantendo ambos os jogadores sincronizados.

---

## Tecnologias Utilizadas

- **Python 3.13**
- **Pygame 2.6.1** — para renderização gráfica e controle de entrada
- **Sockets TCP (módulo `socket`)** — para comunicação em rede
- **JSON** — formato de troca de mensagens entre cliente e servidor
- **Threading** — para tratar recepção de dados sem travar o jogo

---

## Como Executar

### 1. Instalar dependências
```bash
py -m pip install pygame
```

### 2. Iniciar o servidor

No computador que hospedará a partida:
```bash
py server.py
```

### 3. Iniciar os clientes

Em dois terminais (ou computadores diferentes), conecte-se ao servidor:

```bash
py client.py 127.0.0.1 9999
```

(Substitua 127.0.0.1 pelo IP do servidor, se for em rede local.)

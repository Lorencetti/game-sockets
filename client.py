import pygame
import socket
import threading
import json
import sys
import time

SERVER_HOST = '127.0.0.1'  # troque pelo IP do servidor se não for local
SERVER_PORT = 9999

# ---------------- Funções auxiliares ----------------
def send_json(conn, obj):
    data = json.dumps(obj) + "\n"
    conn.sendall(data.encode())

def recv_loop(conn, state_holder, stop_event):
    buf = b""
    conn.settimeout(0.5)
    while not stop_event.is_set():
        try:
            data = conn.recv(4096)
            if not data:
                break
            buf += data
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                try:
                    msg = json.loads(line.decode())
                    state_holder['last'] = msg
                except:
                    pass
        except socket.timeout:
            continue
        except Exception as e:
            print("recv error", e)
            break
    stop_event.set()

# ---------------- Função principal ----------------
def main():
    pygame.init()
    clock = pygame.time.Clock()

    # Conexão com o servidor
    conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    conn.connect((SERVER_HOST, SERVER_PORT))
    print("Connected to server", SERVER_HOST, SERVER_PORT)

    # Espera a mensagem de identificação
    fbuf = b""
    conn.settimeout(10)
    player_id = None
    while player_id is None:
        data = conn.recv(4096)
        if not data:
            print("Server closed")
            return
        fbuf += data
        while b"\n" in fbuf:
            line, fbuf = fbuf.split(b"\n", 1)
            try:
                msg = json.loads(line.decode())
                if msg.get("type") == "assign":
                    player_id = msg.get("player")
                    break
            except:
                pass

    print("Assigned player", player_id)
    conn.settimeout(None)

    # Thread para receber atualizações do servidor
    state_holder = {'last': None}
    stop_event = threading.Event()
    t = threading.Thread(target=recv_loop, args=(conn, state_holder, stop_event), daemon=True)
    t.start()

    # Valores iniciais padrão
    WIDTH, HEIGHT = 800, 480
    paddle_w, paddle_h = 10, 80
    ball_size = 8

    # Cria janela com double buffering
    screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.DOUBLEBUF)
    pygame.display.set_caption(f"Hockey - Player {player_id}")

    dir_sent = 0  # último comando de direção enviado
    running = True
    game_over = False

    while running and not stop_event.is_set():
        # ----- Entrada do jogador -----
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        keys = pygame.key.get_pressed()
        dir_now = 0
        if keys[pygame.K_UP]:
            dir_now = -1
        elif keys[pygame.K_DOWN]:
            dir_now = 1

        # Envia apenas se mudou a direção
        if dir_now != dir_sent:
            try:
                send_json(conn, {"type": "input", "dir": dir_now})
                dir_sent = dir_now
            except Exception as e:
                print("send error", e)
                break

        # ----- Atualização e renderização -----
        state = state_holder.get('last', None)
        if state and state.get("type") in ("state", "gameover"):
            WIDTH = state.get("width", WIDTH)
            HEIGHT = state.get("height", HEIGHT)
            paddle_w = state.get("paddle_w", paddle_w)
            paddle_h = state.get("paddle_h", paddle_h)
            ball_size = state.get("ball_size", ball_size)

            # Atualiza tela
            screen.fill((135, 206, 235))  # azul claro de fundo (sempre redesenha)

            paddles = state["paddles"]
            ball = state["ball"]
            scores = state["scores"]
            remaining = state["time"]

            paddle0_x = 30
            paddle1_x = WIDTH - 30 - paddle_w

            # ----- Desenha objetos -----
            pygame.draw.rect(screen, (0, 0, 0), (paddle0_x, paddles[0], paddle_w, paddle_h))
            pygame.draw.rect(screen, (0, 0, 0), (paddle1_x, paddles[1], paddle_w, paddle_h))
            pygame.draw.rect(screen, (0, 0, 0), (ball[0], ball[1], ball_size, ball_size))

            # ----- Desenha placar e tempo -----
            font = pygame.font.SysFont(None, 36)
            txt = font.render(f"{scores[0]}  -  {scores[1]}", True, (0, 0, 0))
            screen.blit(txt, (WIDTH // 2 - txt.get_width() // 2, 10))

            tmin = remaining // 60
            tsec = remaining % 60
            time_txt = font.render(f"{tmin:02d}:{tsec:02d}", True, (0, 0, 0))
            screen.blit(time_txt, (WIDTH // 2 - time_txt.get_width() // 2, 50))

            ptxt = font.render(f"You: P{player_id}", True, (0, 0, 0))
            screen.blit(ptxt, (10, 10))

            # ----- Game over -----
            if state.get("type") == "gameover":
                game_over = True
                big = pygame.font.SysFont(None, 72)
                if scores[0] > scores[1]:
                    winner = "Player 0"
                elif scores[1] > scores[0]:
                    winner = "Player 1"
                else:
                    winner = "Tie"
                win_txt = big.render(f"Game Over - {winner}", True, (255, 0, 0))
                screen.blit(win_txt, (WIDTH // 2 - win_txt.get_width() // 2, HEIGHT // 2 - 30))

        # Atualiza tela (sem flicker)
        pygame.display.update()
        clock.tick(30)  # FPS limitado a 30 (suave)

    stop_event.set()
    try:
        conn.close()
    except:
        pass
    pygame.quit()

# ---------------- Execução direta ----------------
if __name__ == "__main__":
    if len(sys.argv) >= 3:
        SERVER_HOST = sys.argv[1]
        SERVER_PORT = int(sys.argv[2])
    main()

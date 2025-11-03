import socket
import threading
import json
import time
import random

HOST = '0.0.0.0'
PORT = 9999

# Game constants
WIDTH, HEIGHT = 800, 480
PADDLE_W, PADDLE_H = 10, 80
PADDLE_SPEED = 6
BALL_SIZE = 8
BALL_SPEED = 5
GAME_TIME = 180  # seconds (3 minutes)
TICK = 1/60  # 60 FPS

def send_json(conn, obj):
    data = json.dumps(obj) + "\n"
    conn.sendall(data.encode())

def recv_lines(conn, queue, player_index, stop_event):
    # read data by lines (JSON per line)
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
                    queue[player_index] = msg
                except Exception as e:
                    print("Invalid JSON from player:", e)
        except socket.timeout:
            continue
        except Exception as e:
            print("recv error:", e)
            break
    stop_event.set()

class GameServer:
    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind((HOST, PORT))
        self.sock.listen(2)
        print("Server listening on", HOST, PORT)

        self.clients = [None, None]
        self.client_conns = [None, None]
        self.threads = []
        self.stop_event = threading.Event()

        # Game state
        self.paddles = [HEIGHT//2 - PADDLE_H//2, HEIGHT//2 - PADDLE_H//2]  # y positions
        self.scores = [0, 0]
        self.ball_x = WIDTH // 2
        self.ball_y = HEIGHT // 2
        angle = random.uniform(-0.6, 0.6)
        self.ball_vx = BALL_SPEED * (1 if random.random() < 0.5 else -1)
        self.ball_vy = BALL_SPEED * angle

        self.inputs = [ {'dir':0}, {'dir':0} ]  # last input messages per player

        self.start_time = None

    def accept_clients(self):
        print("Waiting for 2 players to connect...")
        for i in range(2):
            conn, addr = self.sock.accept()
            print(f"Player {i} connected from {addr}")
            self.client_conns[i] = conn
            # send assignment
            send_json(conn, {"type":"assign", "player": i})
        print("Both players connected.")

    def start_recv_threads(self):
        stop = self.stop_event
        queue = [None, None]
        for i in range(2):
            t = threading.Thread(target=recv_lines, args=(self.client_conns[i], queue, i, stop), daemon=True)
            t.start()
            self.threads.append(t)

        # thread to pull queue into self.inputs
        def updater():
            while not stop.is_set():
                for i in range(2):
                    if queue[i] is not None:
                        msg = queue[i]
                        queue[i] = None
                        # expect messages of shape {"type":"input","dir": -1/0/1}
                        if isinstance(msg, dict) and msg.get("type") == "input":
                            self.inputs[i] = msg
                time.sleep(0.01)
        t2 = threading.Thread(target=updater, daemon=True)
        t2.start()
        self.threads.append(t2)

    def reset_ball(self, toward=-1):
        self.ball_x = WIDTH // 2
        self.ball_y = HEIGHT // 2
        angle = random.uniform(-0.5, 0.5)
        self.ball_vx = BALL_SPEED * (1 if toward > 0 else -1)
        self.ball_vy = BALL_SPEED * angle

    def run(self):
        try:
            self.accept_clients()
            self.start_recv_threads()

            self.start_time = time.time()
            last = time.time()
            while not self.stop_event.is_set():
                now = time.time()
                dt = now - last
                if dt < TICK:
                    time.sleep(max(0, TICK - dt))
                    now = time.time()
                    dt = now - last
                last = now

                # update paddles based on self.inputs
                for i in range(2):
                    dir_val = self.inputs[i].get("dir", 0)
                    self.paddles[i] += dir_val * PADDLE_SPEED
                    # clamp
                    if self.paddles[i] < 0:
                        self.paddles[i] = 0
                    if self.paddles[i] > HEIGHT - PADDLE_H:
                        self.paddles[i] = HEIGHT - PADDLE_H

                # update ball
                self.ball_x += self.ball_vx
                self.ball_y += self.ball_vy

                # top/bottom collision
                if self.ball_y <= 0:
                    self.ball_y = 0
                    self.ball_vy *= -1
                if self.ball_y >= HEIGHT - BALL_SIZE:
                    self.ball_y = HEIGHT - BALL_SIZE
                    self.ball_vy *= -1

                # left paddle collision (player 0) --- paddle x is at x = 30
                paddle0_x = 30
                paddle1_x = WIDTH - 30 - PADDLE_W

                if (self.ball_x <= paddle0_x + PADDLE_W and self.ball_x >= paddle0_x - BALL_SIZE):
                    if self.ball_y + BALL_SIZE >= self.paddles[0] and self.ball_y <= self.paddles[0] + PADDLE_H:
                        self.ball_x = paddle0_x + PADDLE_W
                        self.ball_vx *= -1.05  # speed up slightly on hit
                        # change vy based on where it hit
                        rel = (self.ball_y + BALL_SIZE/2) - (self.paddles[0] + PADDLE_H/2)
                        self.ball_vy += rel * 0.03

                # right paddle collision (player 1)
                if (self.ball_x + BALL_SIZE >= paddle1_x and self.ball_x + BALL_SIZE <= paddle1_x + PADDLE_W + BALL_SIZE):
                    if self.ball_y + BALL_SIZE >= self.paddles[1] and self.ball_y <= self.paddles[1] + PADDLE_H:
                        self.ball_x = paddle1_x - BALL_SIZE
                        self.ball_vx *= -1.05
                        rel = (self.ball_y + BALL_SIZE/2) - (self.paddles[1] + PADDLE_H/2)
                        self.ball_vy += rel * 0.03

                # check goals
                if self.ball_x < 0:
                    # player 1 scores
                    self.scores[1] += 1
                    self.reset_ball(toward=-1)  # send to left or right? choose toward last scorer? We'll randomize
                    self.reset_ball(toward=1)
                elif self.ball_x > WIDTH:
                    self.scores[0] += 1
                    self.reset_ball(toward=-1)

                # compute remaining time
                elapsed = time.time() - self.start_time
                remaining = max(0, GAME_TIME - int(elapsed))

                # prepare state
                state = {
                    "type":"state",
                    "paddles": [int(self.paddles[0]), int(self.paddles[1])],
                    "ball": [int(self.ball_x), int(self.ball_y)],
                    "scores": self.scores,
                    "time": remaining,
                    "width": WIDTH,
                    "height": HEIGHT,
                    "paddle_w": PADDLE_W,
                    "paddle_h": PADDLE_H,
                    "ball_size": BALL_SIZE
                }

                # broadcast
                for conn in self.client_conns:
                    try:
                        send_json(conn, state)
                    except Exception as e:
                        print("send error:", e)
                        self.stop_event.set()

                if remaining <= 0:
                    print("Game over. Scores:", self.scores)
                    self.stop_event.set()

            # after loop, send final state with type 'gameover'
            final = dict(state)
            final["type"] = "gameover"
            for conn in self.client_conns:
                try:
                    send_json(conn, final)
                    conn.close()
                except:
                    pass

        except Exception as e:
            print("Server error:", e)
        finally:
            self.stop_event.set()
            self.sock.close()
            print("Server closed.")

if __name__ == "__main__":
    server = GameServer()
    server.run()

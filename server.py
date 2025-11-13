import socket
import threading
import os
import time
from queue import PriorityQueue

# Konfigurimi bazë i serverit
HOST = '192.168.1.26'  # Ndrysho këtë IP me IP-në reale të pajisjes server
PORT = 8080
MAX_CONNECTIONS = 5
TIMEOUT_SECONDS = 60

# Variabla globale
clients = {}  # addr -> {conn, role, last_active}
traffic_stats = {'sent': 0, 'received': 0}
message_counts = {}
lock = threading.Lock()

# Krijimi i socket-it të serverit
server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind((HOST, PORT))
server.listen(MAX_CONNECTIONS)
print(f"Serveri u startua në {HOST}:{PORT}")

# Radhë me prioritet (admin ka prioritet më të lartë)
request_queue = PriorityQueue()

# Funksion për përditësimin e statistikave
def update_stats(addr, data_len, direction='received'):
    with lock:
        traffic_stats[direction] += data_len
        message_counts[addr] = message_counts.get(addr, 0) + 1

# Funksion për ruajtjen e statistikave në file
def log_stats():
    while True:
        with open('server_stats.txt', 'w') as f:
            f.write(f"--- STATISTIKAT E SERVERIT ({time.strftime('%H:%M:%S')}) ---\n")
            f.write(f"1. Numri i lidhjeve aktive: {len(clients)} / {MAX_CONNECTIONS}\n")
            f.write(f"2. IP adresat e klientëve aktivë: {[addr for addr in clients.keys()]}\n\n")
            for addr, data in clients.items():
                f.write(f"Klient: {addr} | Roli: {data['role']} | Mesazhe: {message_counts.get(addr,0)}\n")
            f.write(f"\nTrafiku total (bytes):\n  - Dërguar: {traffic_stats['sent']}\n  - Pranuar: {traffic_stats['received']}\n")
            f.write("---------------------------------------------------------\n")
        time.sleep(10)

# Funksion për përpunimin e kërkesave nga radhë
def process_requests():
    while True:
        if not request_queue.empty():
            priority, (conn, addr, message) = request_queue.get()
            try:
                response = handle_command(conn, addr, message)
                if response:
                    conn.send(response.encode())
                    update_stats(addr, len(response), 'sent')
            except Exception as e:
                print(f"Gabim gjatë përpunimit të kërkesës nga {addr}: {e}")
                continue

# Funksion për ekzekutimin e komandave
def handle_command(conn, addr, message):
    if message == '/list':
        files = os.listdir('.')
        return '\n'.join(files)

    elif message.startswith('/read '):
        filename = message.split(' ', 1)[1]
        if os.path.exists(filename):
            with open(filename, 'r') as f:
                return f.read()
        else:
            return 'Skedari nuk ekziston.'

    elif message.startswith('/delete '):
        filename = message.split(' ', 1)[1]
        if os.path.exists(filename):
            os.remove(filename)
            return f"Skedari '{filename}' u fshi."
        else:
            return 'Skedari nuk ekziston.'

    elif message.startswith('/info '):
        filename = message.split(' ', 1)[1]
        if os.path.exists(filename):
            size = os.path.getsize(filename)
            ctime = time.ctime(os.path.getctime(filename))
            mtime = time.ctime(os.path.getmtime(filename))
            return f"Madhësia: {size} bytes\nKrijuar: {ctime}\nModifikuar: {mtime}"
        else:
            return 'Skedari nuk ekziston.'

    elif message.startswith('/search '):
        keyword = message.split(' ', 1)[1].lower()
        files = [f for f in os.listdir('.') if keyword in f.lower()]
        return '\n'.join(files) if files else 'Asnjë skedar nuk u gjet me këtë fjalë kyçe.'

    elif message.startswith('/upload '):
        filename = message.split(' ', 1)[1]
        with open(filename, 'wb') as f:
            while True:
                data = conn.recv(1024)
                if b'<END>' in data:
                    f.write(data.replace(b'<END>', b''))
                    break
                f.write(data)
        return f"Skedari '{filename}' u pranua me sukses."

    elif message.startswith('/download '):
        filename = message.split(' ', 1)[1]
        if os.path.exists(filename):
            with open(filename, 'rb') as f:
                while True:
                    data = f.read(1024)
                    if not data:
                        break
                    conn.send(data)
                conn.send(b'<END>')
            return None
        else:
            return 'Skedari nuk ekziston.'

    elif message == 'STATS':
        return f"Aktivë: {len(clients)} klientë | Trafik total: {traffic_stats}"

    else:
        return f"U pranua mesazhi: {message}"

# Funksion për trajtimin e një klienti individual
def handle_client(conn, addr):
    try:
        role = conn.recv(1024).decode('utf-8')
        clients[addr] = {'conn': conn, 'role': role, 'last_active': time.time()}
        print(f"[+] Klienti {addr} u lidh si {role}")
        conn.settimeout(TIMEOUT_SECONDS)

        while True:
            try:
                data = conn.recv(1024)
                if not data:
                    break
                message = data.decode('utf-8')
                update_stats(addr, len(data), 'received')

                clients[addr]['last_active'] = time.time()
                priority = 0 if clients[addr]['role'] == 'admin' else 1
                request_queue.put((priority, (conn, addr, message)))

            except socket.timeout:
                print(f"[-] Klienti {addr} u shkëput për shkak të mosaktivitetit.")
                break

    except Exception as e:
        print(f"Gabim me klientin {addr}: {e}")
    finally:
        with lock:
            if addr in clients:
                del clients[addr]
        conn.close()

# Thread për logim dhe përpunim të kërkesave
threading.Thread(target=log_stats, daemon=True).start()
threading.Thread(target=process_requests, daemon=True).start()

# Pranimi i lidhjeve të reja
while True:
    conn, addr = server.accept()
    if len(clients) >= MAX_CONNECTIONS:
        conn.send(b"Serveri eshte i mbushur. Provo me vone.")
        conn.close()
        continue

    thread = threading.Thread(target=handle_client, args=(conn, addr))
    thread.start()
 
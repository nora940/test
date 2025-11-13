import socket
import threading
import os

HOST = '192.168.1.26'  # IP e serverit
PORT = 8080

# Zgjedhja e rolit të klientit
role = input("Vendos rolin (admin/user): ").strip().lower()
if role not in ['admin', 'user']:
    print("Roli i pavlefshëm! Përdor 'admin' ose 'user'.")
    exit()

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
client.connect((HOST, PORT))

# Dërgojmë rolin tek serveri
client.send(role.encode('utf-8'))
print(f"Lidhja me serverin u realizua si {role}.")

# Funksion për marrjen e mesazheve
def receive_messages():
    while True:
        try:
            data = client.recv(4096)
            if not data:
                print("\n[!] Lidhja me serverin u ndërpre.")
                break
            print(f"\n[Server]: {data.decode('utf-8')}\n> ", end='')
        except:
            break

threading.Thread(target=receive_messages, daemon=True).start()

print("\nKomandat e disponueshme:")
if role == 'admin':
    print("/list, /read <file>, /upload <file>, /download <file>, /delete <file>, /search <keyword>, /info <file>, STATS")
else:
    print("/read <file>, /search <keyword>")

# Funksion për ngarkim file
def upload_file(filename):
    if not os.path.exists(filename):
        print("[!] Skedari nuk ekziston.")
        return
    client.send(f"/upload {filename}".encode())
    with open(filename, 'rb') as f:
        data = f.read()
        client.sendall(data)
    client.send(b'<END>')
    print(f"[+] Skedari '{filename}' u dërgua në server.")

# Funksion për shkarkim file
def download_file(filename):
    client.send(f"/download {filename}".encode())
    with open(f"downloaded_{filename}", 'wb') as f:
        while True:
            data = client.recv(1024)
            if b'<END>' in data:
                f.write(data.replace(b'<END>', b''))
                break
            f.write(data)
    print(f"[+] Skedari '{filename}' u shkarkua si 'downloaded_{filename}'.")

# Komandat e përdoruesit
while True:
    try:
        command = input("> ").strip()
        if command.lower() == 'exit':
            print("Po mbyllet lidhja...")
            client.close()
            break

        if role != 'admin' and command.split(' ')[0] not in ['/read', '/search']:
            print("[!] Nuk ke privilegje për këtë komandë.")
            continue

        if command.startswith('/upload '):
            upload_file(command.split(' ', 1)[1])
            continue

        if command.startswith('/download '):
            download_file(command.split(' ', 1)[1])
            continue

        client.send(command.encode())

    except KeyboardInterrupt:
        print("\nPo dal nga programi...")
        client.close()
        break

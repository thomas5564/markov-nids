import socket

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.bind(("0.0.0.0", 8080))

server.listen()
connection, addr = server.accept()
print(f"connection received from {connection}")

data = connection.recv(1024)
print("message received")

decoded_data = data.decode()
print(f"{decoded_data}")

connection.sendall(b"hi guys")
connection.close()
server.close()
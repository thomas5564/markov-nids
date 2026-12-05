import socket

client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

client.connect(("192.168.64.5", 6969))

print("Connected!")

client.sendall(b"hello from python \n")

client.close()
#!/usr/bin/env python3
"""
Simple CLI File Transfer Tool
Usage:
    Send: python filetransfer.py send <file_path>
    Receive: python filetransfer.py receive
"""

import socket
import os
import sys
import struct
import hashlib
from pathlib import Path

BUFFER_SIZE = 4096
DEFAULT_PORT = 5001

class FileTransfer:
    def __init__(self, port=DEFAULT_PORT):
        self.port = port

    def send_file(self, filepath):
        """Send a file to a receiver"""
        if not os.path.exists(filepath):
            print(f"Error: File '{filepath}' not found")
            return

        filepath = Path(filepath)
        filesize = filepath.stat().st_size
        filename = filepath.name

        print(f"\n Preparing to send: {filename}")
        print(f"Size: {self._format_size(filesize)}")

        # Get receiver's IP
        receiver_ip = input("\n Enter receiver's IP address: ").strip()

        try:
            # Create socket and connect
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            print(f"\n Connecting to {receiver_ip}:{self.port}...")
            sock.connect((receiver_ip, self.port))
            print(" Connected!")

            # Send filename length and filename
            filename_bytes = filename.encode('utf-8')
            sock.sendall(struct.pack('!I', len(filename_bytes)))
            sock.sendall(filename_bytes)

            # Send file size
            sock.sendall(struct.pack('!Q', filesize))

            # Send file data with progress
            sent = 0
            hash_md5 = hashlib.md5()

            with open(filepath, 'rb') as f:
                print("\n Sending file...")
                while sent < filesize:
                    data = f.read(BUFFER_SIZE)
                    if not data:
                        break
                    sock.sendall(data)
                    hash_md5.update(data)
                    sent += len(data)
                    self._show_progress(sent, filesize)

            # Send checksum
            checksum = hash_md5.hexdigest()
            sock.sendall(checksum.encode('utf-8'))

            # Wait for confirmation
            confirmation = sock.recv(2).decode('utf-8')
            if confirmation == 'OK':
                print(f"\n\n File sent successfully!")
                print(f"🔐 Checksum: {checksum[:16]}...")
            else:
                print("\n\n Transfer completed but verification failed")

            sock.close()

        except ConnectionRefusedError:
            print(f"\n Connection refused. Make sure receiver is running on {receiver_ip}:{self.port}")
        except Exception as e:
            print(f"\n Error: {e}")

    def receive_file(self, save_dir="."):
        """Receive a file from a sender"""
        save_dir = Path(save_dir)
        save_dir.mkdir(exist_ok=True)

        # Get local IP
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)

        print(f"\n File Receiver Started")
        print(f" Your IP: {local_ip}")
        print(f"Port: {self.port}")
        print(f" Save location: {save_dir.absolute()}")
        print(f"\n Waiting for connection...")

        try:
            # Create server socket
            server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind(('0.0.0.0', self.port))
            server.listen(1)

            # Accept connection
            conn, addr = server.accept()
            print(f"Connected to {addr[0]}")

            # Receive filename
            filename_len = struct.unpack('!I', conn.recv(4))[0]
            filename = conn.recv(filename_len).decode('utf-8')

            # Receive file size
            filesize = struct.unpack('!Q', conn.recv(8))[0]

            print(f"\n Receiving: {filename}")
            print(f"Size: {self._format_size(filesize)}")

            # Receive file data
            filepath = save_dir / filename
            received = 0
            hash_md5 = hashlib.md5()

            with open(filepath, 'wb') as f:
                print("\n Receiving file...")
                while received < filesize:
                    data = conn.recv(min(BUFFER_SIZE, filesize - received))
                    if not data:
                        break
                    f.write(data)
                    hash_md5.update(data)
                    received += len(data)
                    self._show_progress(received, filesize)

            # Receive and verify checksum
            received_checksum = conn.recv(32).decode('utf-8')
            calculated_checksum = hash_md5.hexdigest()

            if received_checksum == calculated_checksum:
                conn.sendall(b'OK')
                print(f"\n\nFile received successfully!")
                print(f"Saved to: {filepath}")
                print(f" Checksum verified: {calculated_checksum[:16]}...")
            else:
                conn.sendall(b'ER')
                print(f"\n\n File received but checksum mismatch!")
                print(f"Expected: {received_checksum[:16]}...")
                print(f"Got: {calculated_checksum[:16]}...")

            conn.close()
            server.close()

        except KeyboardInterrupt:
            print("\n\n Interrupted by user")
        except Exception as e:
            print(f"\nError: {e}")

    def _show_progress(self, current, total):
        """Display transfer progress bar"""
        percent = int(100 * current / total)
        bar_length = 40
        filled = int(bar_length * current / total)
        bar = '█' * filled + '░' * (bar_length - filled)
        print(f'\r[{bar}] {percent}% ({self._format_size(current)}/{self._format_size(total)})', end='')

    def _format_size(self, size):
        """Format bytes to human readable size"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"


def main():
    if len(sys.argv) < 2:
        print(" CLI File Transfer Tool\n")
        print("Usage:")
        print("  Send:    python filetransfer.py send <file_path>")
        print("  Receive: python filetransfer.py receive [save_dir]")
        print("\nExample:")
        print("  python filetransfer.py send document.pdf")
        print("  python filetransfer.py receive ~/Downloads")
        sys.exit(1)

    command = sys.argv[1].lower()
    ft = FileTransfer()

    if command == 'send':
        if len(sys.argv) < 3:
            print("Error: Please specify a file to send")
            print("Usage: python filetransfer.py send <file_path>")
            sys.exit(1)
        ft.send_file(sys.argv[2])

    elif command == 'receive':
        save_dir = sys.argv[2] if len(sys.argv) > 2 else "."
        ft.receive_file(save_dir)

    else:
        print(f"Unknown command: {command}")
        print("Use 'send' or 'receive'")
        sys.exit(1)


if __name__ == '__main__':
    main()
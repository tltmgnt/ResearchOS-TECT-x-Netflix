"""Bounded local HTTP server with socket timeouts and graceful shutdown."""
import socket
from http.server import ThreadingHTTPServer
from threading import BoundedSemaphore

class BoundedServer(ThreadingHTTPServer):
    daemon_threads=False
    block_on_close=True
    request_queue_size=32

    def __init__(self,address,handler,workers=16,socket_timeout=15):
        if not 1<=workers<=128 or not 1<=socket_timeout<=120:
            raise ValueError("Invalid worker or socket timeout configuration")
        self.slots=BoundedSemaphore(workers)
        self.socket_timeout=socket_timeout
        super().__init__(address,handler)

    def get_request(self):
        sock,address=super().get_request()
        sock.settimeout(self.socket_timeout)
        return sock,address

    def process_request(self,request,client_address):
        if not self.slots.acquire(blocking=False):
            try:
                request.settimeout(1)
                body=b'{"error":"Service busy"}'
                request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nConnection: close\r\nContent-Type: application/json\r\nRetry-After: 1\r\nContent-Length: "+str(len(body)).encode()+b"\r\n\r\n"+body)
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request,client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self,request,client_address):
        try:
            super().process_request_thread(request,client_address)
        finally:
            self.slots.release()

    def handle_error(self,request,client_address):
        # Avoid emitting request contents or peer details in exception logs.
        pass

"""Bounded subscriptions to raw listening and the selected call mix."""
from collections import deque
from threading import Lock
import numpy as np


class RoomMedia:
    def __init__(self):
        self.lock = Lock()
        self.subscribers = {}

    def subscribe(self, key, listen, captions):
        with self.lock:
            self.subscribers[key] = (set(listen), set(captions), deque(maxlen=40))

    def remove(self, key):
        with self.lock:
            self.subscribers.pop(key, None)

    def publish(self, kind, device, samples):
        if not device:
            return
        with self.lock:
            interested = [q for listen, captions, q in self.subscribers.values()
                          if device in (listen if kind == b'L' else captions)]
            if interested:
                packet = kind + bytes.fromhex(device) + (np.clip(samples, -1, 1)*32767).astype('<i2').tobytes()
                for queue in interested:
                    queue.append(packet)

    def drain(self, key):
        with self.lock:
            subscriber = self.subscribers.get(key)
            if not subscriber:
                return []
            queue = subscriber[2]
            packets = list(queue)
            queue.clear()
            return packets

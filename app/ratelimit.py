"""Limite de tentativas (janela deslizante, em memória: vale para 1 processo do servidor)."""

import threading
import time
from collections import deque

MAX_KEYS = 10_000  # acima disso, varre as chaves vencidas


class AttemptLimiter:
    def __init__(self, window_seconds: int, clock=time.monotonic):
        self.window = window_seconds
        self.clock = clock
        self._attempts: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def attempt(self, key: str, max_attempts: int) -> int | None:
        """Conta uma tentativa. Passou do limite: devolve quantos segundos faltam.

        Conferir e contar é um passo só: várias tentativas ao mesmo tempo não furam o limite.
        """
        with self._lock:
            now = self.clock()
            if len(self._attempts) > MAX_KEYS:
                self._sweep(now)
            attempts = self._attempts.setdefault(key, deque())
            while attempts and now - attempts[0] >= self.window:
                attempts.popleft()
            if len(attempts) >= max_attempts:
                return max(1, int(self.window - (now - attempts[0])) + 1)
            attempts.append(now)
            return None

    def forgive(self, key: str) -> None:
        """A última tentativa deu certo: não conta contra quem divide o mesmo IP."""
        with self._lock:
            attempts = self._attempts.get(key)
            if attempts:
                attempts.pop()

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)

    def _sweep(self, now: float) -> None:
        self._attempts = {
            key: attempts
            for key, attempts in self._attempts.items()
            if attempts and now - attempts[-1] < self.window
        }

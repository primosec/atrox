from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Sequence
from concurrent.futures import Executor, Future
from datetime import datetime
from typing import TypeVar

from atrox_recon.application.cancellation import CancellationToken
from atrox_recon.application.ports import Clock, DnsResolver
from atrox_recon.config.settings import ReconConfig
from atrox_recon.domain.dns import DnsAnswer, DnsStatus, RecordType
from atrox_recon.domain.errors import NetworkError, QueryLimitExceededError, QueryTimeoutError

ItemT = TypeVar("ItemT")
ResultT = TypeVar("ResultT")
POLL_SECONDS = 0.2
TIMEOUT_MESSAGE = "tempo esgotado"


class RunContext:
    def __init__(
        self,
        *,
        config: ReconConfig,
        resolver: DnsResolver,
        clock: Clock,
        token: CancellationToken,
        executor: Executor,
        logger: logging.Logger,
    ) -> None:
        self.config = config
        self.token = token
        self.logger = logger
        self._resolver = resolver
        self._clock = clock
        self._executor = executor
        self._lock = threading.Lock()
        self._queries = 0
        self._dns_cache: dict[tuple[str, RecordType], DnsAnswer] = {}

    @property
    def resolver_server(self) -> str:
        return self._resolver.server

    @property
    def queries_made(self) -> int:
        with self._lock:
            return self._queries

    def now(self) -> datetime:
        return self._clock.now()

    def query_timeout(self) -> float:
        return self.token.timeout(self.config.query_timeout)

    def consume_query(self) -> None:
        self.token.raise_if_stopped()
        with self._lock:
            if self._queries >= self.config.max_total_queries:
                raise QueryLimitExceededError(
                    f"Limite de {self.config.max_total_queries} consultas de rede por análise atingido"
                )
            self._queries += 1

    def resolve(self, name: str, rtype: RecordType) -> DnsAnswer:
        name = name.rstrip(".").lower()
        key = (name, rtype)
        with self._lock:
            cached = self._dns_cache.get(key)
        if cached is not None:
            return cached
        answer = self._query(name, rtype)
        with self._lock:
            self._dns_cache[key] = answer
        return answer

    def resolve_all(self, queries: Sequence[tuple[str, RecordType]]) -> tuple[DnsAnswer, ...]:
        return self.gather(self._resolve_pair, queries)

    def gather(self, function: Callable[[ItemT], ResultT], items: Sequence[ItemT]) -> tuple[ResultT, ...]:
        futures = [self._executor.submit(function, item) for item in items]
        try:
            return tuple(self._wait(future) for future in futures)
        finally:
            for future in futures:
                future.cancel()

    def _resolve_pair(self, query: tuple[str, RecordType]) -> DnsAnswer:
        return self.resolve(query[0], query[1])

    def _query(self, name: str, rtype: RecordType) -> DnsAnswer:
        server = self._resolver.server
        try:
            self.consume_query()
        except QueryLimitExceededError as error:
            return DnsAnswer(name, rtype, DnsStatus.ERROR, server, error=str(error))
        self.logger.debug("Consulta DNS %s %s via %s", rtype, name, server)
        try:
            response = self._resolver.resolve(name, rtype, timeout=self.query_timeout())
        except QueryTimeoutError:
            return DnsAnswer(name, rtype, DnsStatus.TIMEOUT, server, error=TIMEOUT_MESSAGE)
        except NetworkError as error:
            return DnsAnswer(name, rtype, DnsStatus.ERROR, server, error=str(error))
        return DnsAnswer(name, rtype, response.status, server, response.records)

    def _wait(self, future: Future[ResultT]) -> ResultT:
        while True:
            try:
                return future.result(timeout=POLL_SECONDS)
            except TimeoutError:
                if future.done():
                    raise
                self.token.raise_if_stopped()

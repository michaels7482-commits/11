"""Bounded in-process fallback for trusted, authorized adapter callbacks.

Route authorization is a caller assertion, not a permission or capability lease.
The native gateway must still validate both at invocation. No commands are parsed
or executed here, and the default cost ceiling is zero.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import threading


@dataclass(frozen=True)
class Route:
    name: str
    authorized: bool
    available: bool
    destructive: bool = False
    cost: float = 0.0
    rank: int = 100


class NoSafeRoute(RuntimeError):
    pass


def _cost(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError("Route cost must be finite and nonnegative")
    return value


class FallbackRouter:
    def __init__(self, *, max_attempts=3, failure_threshold=3, max_routes=64):
        for name, value, maximum in (("max_attempts", max_attempts, 64), ("failure_threshold", failure_threshold, 100), ("max_routes", max_routes, 1000)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError(name + " is outside its bounded range")
        self.max_attempts, self.failure_threshold, self.max_routes = max_attempts, failure_threshold, max_routes
        self._failures = {}
        self._lock = threading.RLock()

    @staticmethod
    def _validate(route):
        if not isinstance(route, Route) or not isinstance(route.name, str) or not route.name.strip() or len(route.name) > 128:
            raise ValueError("Invalid route identity")
        if any(type(getattr(route, name)) is not bool for name in ("authorized", "available", "destructive")):
            raise ValueError("Route authority and availability flags must be booleans")
        _cost(route.cost)
        if type(route.rank) is not int or not -10000 <= route.rank <= 10000:
            raise ValueError("Invalid route rank")

    def choose(self, routes: list[Route], *, allow_destructive: bool = False, max_cost: float = 0.0) -> Route:
        if not isinstance(routes, (list, tuple)) or not 1 <= len(routes) <= self.max_routes:
            raise NoSafeRoute("NO_AUTHORIZED_SAFE_ROUTE")
        if type(allow_destructive) is not bool:
            raise ValueError("allow_destructive must be boolean")
        _cost(max_cost)
        for route in routes:
            self._validate(route)
        if len({route.name for route in routes}) != len(routes):
            raise ValueError("Route names must be unique")
        with self._lock:
            valid = [route for route in routes if route.authorized and route.available and route.cost <= max_cost
                     and (allow_destructive or not route.destructive)
                     and self._failures.get(route.name, 0) < self.failure_threshold]
        if not valid:
            raise NoSafeRoute("NO_AUTHORIZED_SAFE_ROUTE")
        return min(valid, key=lambda route: (route.rank, route.cost, route.name))

    def record_failure(self, route: Route, error: str) -> dict:
        self._validate(route)
        if not isinstance(error, str):
            raise ValueError("Route failure must be text")
        with self._lock:
            if route.name not in self._failures and len(self._failures) >= self.max_routes:
                raise ValueError("Route failure state capacity reached")
            count = min(self.failure_threshold, self._failures.get(route.name, 0) + 1)
            self._failures[route.name] = count
        return {"route": route.name, "status": "ROUTE_FAILED", "error": error[:500], "failures": count,
                "circuit": "OPEN" if count >= self.failure_threshold else "CLOSED", "portfolio_blocked": False}

    def reset(self, route: Route):
        """Explicit caller recovery after checking the failing prerequisite."""
        self._validate(route)
        with self._lock:
            self._failures.pop(route.name, None)

    def execute(self, routes, callback, *, allow_destructive=False, max_cost=0.0):
        """Attempt each safe route at most once, within the configured attempt cap.

        The callback is trusted application code; it must supply its own I/O
        deadline. This synchronous router cannot safely interrupt running code.
        """
        if not callable(callback):
            raise ValueError("A trusted adapter callback is required")
        # Validate the complete candidate set before any callback can run.
        self.choose(routes, allow_destructive=allow_destructive, max_cost=max_cost)
        remaining, failures = list(routes), []
        for attempt in range(1, self.max_attempts + 1):
            try:
                route = self.choose(remaining, allow_destructive=allow_destructive, max_cost=max_cost)
            except NoSafeRoute:
                break
            remaining = [item for item in remaining if item.name != route.name]
            try:
                value = callback(route)
            except Exception as error:
                # Do not retain arbitrary exception messages, which may contain
                # secrets or sensitive callback inputs.
                failures.append(self.record_failure(route, type(error).__name__))
                continue
            self.reset(route)
            return {"status": "COMPLETED", "route": route.name, "value": value, "attempts": attempt, "failures": failures}
        raise NoSafeRoute("NO_AUTHORIZED_SAFE_ROUTE: bounded attempts exhausted")

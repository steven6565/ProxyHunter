"""In-process local backend controller for the Windows EXE.

Same public surface as RemoteBackendController, but discovery/validation/
gateway/export run inside the packaged app (localhost mode).  No VPS/HTTP
dependency.  Remote support stays available in backend.remote_controller.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from backend.controller import BackendController, BackendWorker


class LocalBackendController:
    def __init__(self, on_event=None, url: str = "", api_key: str = ""):
        self.on_event = on_event or (lambda kind, data: None)
        self.backend = BackendController(on_event=self.on_event)
        self.worker = BackendWorker(self.backend)
        self.config = self.backend.config
        self.started = self.backend.started
        self.operation = "idle"
        self.progress = 0.0
        self._last_stats = self.backend.stats()
        # Start the local rotating gateway like the server does on startup.
        try:
            self.worker.submit(self.backend.gateway_start())
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------- operations
    async def refresh_stats(self) -> None:
        self._last_stats = self.backend.stats()

    def stats(self) -> dict:
        return self._last_stats or self.backend.stats()

    async def discover(self, workers=None):
        self.operation = "discovery"
        try:
            return await asyncio.wrap_future(
                self.worker.submit(self.backend.discover(workers=workers))
            )
        finally:
            self.operation = "idle"

    async def check(self, proxies=None, limit=0):
        self.operation = "validation"
        try:
            return await asyncio.wrap_future(
                self.worker.submit(self.backend.check(proxies=proxies, limit=limit))
            )
        finally:
            self.operation = "idle"

    async def discover_and_check(self, limit=0):
        self.operation = "discovery+check"
        try:
            return await asyncio.wrap_future(
                self.worker.submit(self.backend.discover_and_check(limit=limit))
            )
        finally:
            self.operation = "idle"

    def request_stop(self) -> None:
        self.backend.request_stop()

    # --------------------------------------------------------------- gateway
    async def gateway_start(self) -> bool:
        return bool(await asyncio.wrap_future(self.worker.submit(self.backend.gateway_start())))

    async def gateway_stop(self) -> None:
        await asyncio.wrap_future(self.worker.submit(self.backend.gateway_stop()))

    async def gateway_restart(self) -> bool:
        return bool(await asyncio.wrap_future(self.worker.submit(self.backend.gateway_restart())))

    def gateway_select_countries(self, selection) -> tuple[bool, str]:
        return self.backend.gateway_select_countries(selection)

    def gateway_set_mode(self, mode: str) -> bool:
        return self.backend.gateway_set_mode(mode)

    def gateway_set_credentials(self, username: str, password: str) -> None:
        self.backend.gateway_set_credentials(username, password)

    @property
    def gateway(self):
        return _LocalGateway(self)

    @property
    def rotation_modes(self):
        return self.backend.rotation_modes

    # ----------------------------------------------------------------- reads
    def sources(self) -> list[dict]:
        return self.backend.sources()

    def set_source(self, name, enabled) -> bool:
        return self.backend.set_source(name, enabled)

    async def test_source(self, name):
        return await asyncio.wrap_future(self.worker.submit(self.backend.test_source(name)))

    def proxies(self, country="", protocol="", working_only=True, max_latency=0, limit=0) -> list[dict]:
        return self.backend.proxies(country=country, protocol=protocol, working_only=working_only,
                                    max_latency=max_latency, limit=limit)

    def countries(self) -> dict:
        return self.backend.countries()

    def capacity(self) -> dict:
        return self.backend.capacity()

    def worker_presets(self) -> dict:
        return self.backend.worker_presets

    # --------------------------------------------------------------- exports
    def export(self, directory, name="working_proxies", formats=("txt",),
               address_format="ip_port", proxies=None) -> list[dict]:
        return self.backend.export(str(Path(directory).expanduser()), name, formats=formats,
                                   address_format=address_format, proxies=proxies)

    def close(self) -> None:
        try:
            self.worker.shutdown()
        finally:
            self.backend.close()


class _LocalGateway:
    def __init__(self, ctrl):
        self.ctrl = ctrl

    @property
    def bind(self):
        return self.ctrl.backend.gateway.bind

    @property
    def port(self):
        return self.ctrl.backend.gateway.port

    def snapshot(self):
        return self.ctrl.backend.gateway.snapshot()

    @property
    def running(self):
        return self.ctrl.backend.gateway.running

    async def start(self):
        return await self.ctrl.gateway_start()

    async def stop(self):
        await self.ctrl.gateway_stop()

    async def restart(self):
        return await self.ctrl.gateway_restart()

    def set_countries(self, selection):
        return self.ctrl.gateway_select_countries(selection)

    def set_mode(self, mode):
        return self.ctrl.gateway_set_mode(mode)

    def set_credentials(self, user, password):
        self.ctrl.gateway_set_credentials(user, password)

    def available_countries(self):
        return self.ctrl.countries()

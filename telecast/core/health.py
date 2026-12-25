# Copyright (C) @itsSmartDev

"""Tiny HTTP health server for PaaS hosts (Render, Koyeb, etc.).

If the ``PORT`` environment variable is set, the bot listens on it and answers
every request with ``200 OK``. Hosts like Render use this as the web-service
health check and to route traffic to the instance. When ``PORT`` is unset the
server is not started, so local/Docker runs behave exactly as before.
"""

import asyncio
import os

from telecast.core.logging import logger


class HealthServer:
    def __init__(self):
        self.server = None
        self.port = None

    async def start(self):
        port_env = os.getenv("PORT")
        if not port_env:
            return
        try:
            self.port = int(port_env)
        except ValueError:
            logger.warning(f"Ignoring invalid PORT value: {port_env!r}")
            return

        host = os.getenv("HOST", "0.0.0.0")
        self.server = await asyncio.start_server(self._handle, host, self.port)
        logger.info(f"Health server listening on {host}:{self.port}")

    async def _handle(self, reader, writer):
        try:
            try:
                await asyncio.wait_for(reader.read(2048), timeout=5)
            except asyncio.TimeoutError:
                pass
            writer.write(
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Type: text/plain; charset=utf-8\r\n"
                b"Content-Length: 2\r\n"
                b"Connection: close\r\n\r\nOK"
            )
            await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def stop(self):
        if self.server:
            self.server.close()
            try:
                await self.server.wait_closed()
            except Exception:
                pass
            self.server = None
            logger.info("Health server stopped")

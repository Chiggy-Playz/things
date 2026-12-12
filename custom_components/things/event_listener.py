"""Shared CoAP server that receives events nodes push on their own.

Every other endpoint in this integration is HA calling out to a node
(api.py's GET/POST). A button (or later, a PIR) is the opposite direction:
the node's own GPIO interrupt fires and it POSTs straight to us, unprompted
(see node/lib/thread/thread.c's thread_send_event()). Something has to be
listening for that, which is what this module is.

One CoAP server for the whole HA instance, refcounted across however many
config entries actually need it (see const.py's PUSH_CAPS) rather than one
per entry, since they'd all just be trying to bind the same UDP port.
"""

from __future__ import annotations

from collections.abc import Callable
import json
import logging

import aiocoap
import aiocoap.resource as resource

from homeassistant.core import HomeAssistant

from .const import COAP_PORT, DOMAIN

_LOGGER = logging.getLogger(__name__)

DATA_LISTENER = "event_listener"

EventCallback = Callable[[str, str], None]


class _EventResource(resource.Resource):
    """POST /event -> {"cap": "...", "event": "..."}."""

    def __init__(self, dispatch: dict[str, EventCallback]) -> None:
        super().__init__()
        self._dispatch = dispatch

    async def render_post(self, request: aiocoap.Message) -> aiocoap.Message:
        try:
            body = json.loads(request.payload)
            cap = body["cap"]
            event = body["event"]
        except (ValueError, KeyError) as err:
            _LOGGER.warning("Bad /event payload: %s", err)
            return aiocoap.Message(code=aiocoap.BAD_REQUEST)

        host = request.remote.sockaddr[0]
        callback = self._dispatch.get(host)
        if callback is None:
            _LOGGER.debug("Event from unregistered host %s: %s/%s", host, cap, event)
        else:
            callback(cap, event)

        return aiocoap.Message(code=aiocoap.CHANGED)


class ThingsEventListener:
    """One CoAP server context, started/stopped by refcount."""

    def __init__(self) -> None:
        self._context: aiocoap.Context | None = None
        self._dispatch: dict[str, EventCallback] = {}
        self._refcount = 0

    async def async_add(self, host: str, callback: EventCallback) -> None:
        """Register a host's callback, starting the server on first use."""
        self._refcount += 1
        if self._context is None:
            root = resource.Site()
            root.add_resource(["event"], _EventResource(self._dispatch))
            self._context = await aiocoap.Context.create_server_context(
                root, bind=("::", COAP_PORT)
            )
        self._dispatch[host] = callback

    async def async_remove(self, host: str) -> None:
        """Unregister a host, shutting the server down once nothing needs it."""
        self._dispatch.pop(host, None)
        self._refcount -= 1
        if self._refcount <= 0 and self._context is not None:
            await self._context.shutdown()
            self._context = None


def get_listener(hass: HomeAssistant) -> ThingsEventListener:
    """Return the one listener shared by every config entry."""
    return hass.data.setdefault(DOMAIN, {}).setdefault(
        DATA_LISTENER, ThingsEventListener()
    )

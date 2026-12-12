"""Event platform for a Things wireless button.

A button never gets polled or commanded - the node pushes a CoAP POST
/event the instant its own GPIO interrupt fires (see
node/lib/button/button.c), and this entity just reacts. There is nothing
for it to send out, unlike climate/number.
"""

from __future__ import annotations

import logging

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CAP_BUTTON
from .device import device_info_for
from .event_listener import get_listener

_LOGGER = logging.getLogger(__name__)

EVENT_PRESSED = "pressed"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the button event entity (only called if button is in caps)."""
    async_add_entities([ThingsButtonEvent(entry)])


class ThingsButtonEvent(EventEntity):
    """Fires "pressed" whenever the node's button push arrives."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = EventDeviceClass.BUTTON
    _attr_event_types = [EVENT_PRESSED]

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_button"
        self._attr_device_info = device_info_for(entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        await get_listener(self.hass).async_add(
            self._entry.data[CONF_HOST], self._on_node_event
        )

    async def async_will_remove_from_hass(self) -> None:
        await get_listener(self.hass).async_remove(self._entry.data[CONF_HOST])

    def _on_node_event(self, cap: str, event: str) -> None:
        if cap != CAP_BUTTON or event != EVENT_PRESSED:
            return
        self._trigger_event(EVENT_PRESSED)
        self.async_write_ha_state()

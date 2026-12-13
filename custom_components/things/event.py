"""Event platform for a Things wireless button.

A button never gets polled or commanded - the node pushes a CoAP POST
/event the instant its own GPIO interrupt fires (see
node/lib/button/button.c), and this entity just reacts. There is nothing
for it to send out, unlike climate/number.
"""

from __future__ import annotations

import logging

from homeassistant.components.event import (
    ButtonEventType,
    EventDeviceClass,
    EventEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CAP_BUTTON
from .coordinator import ThingsCoordinator
from .device import device_info_for
from .event_listener import get_listener

_LOGGER = logging.getLogger(__name__)

# What the node sends on the wire (node/lib/button/button.c) - fired on the
# press-down edge, never on release. Mapped to HA's standard PRESS_START below.
NODE_EVENT_PRESSED = "pressed"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the button event entity (only called if button is in caps)."""
    async_add_entities([ThingsButtonEvent(entry.runtime_data, entry)])


class ThingsButtonEvent(CoordinatorEntity[ThingsCoordinator], EventEntity):
    """Fires PRESS_START whenever the node's button push arrives.

    Presses are pushed, but availability is not: the coordinator's slow
    /battery poll is the only thing that notices a dead node, so this entity
    follows it and shows "unavailable" when that poll fails.
    """

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = EventDeviceClass.BUTTON
    _attr_event_types = [ButtonEventType.PRESS_START]

    def __init__(self, coordinator: ThingsCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_button"
        self._attr_device_info = device_info_for(entry)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()  # also subscribes to the coordinator
        await get_listener(self.hass).async_add(
            self._entry.data[CONF_HOST], self._on_node_event
        )

    async def async_will_remove_from_hass(self) -> None:
        await get_listener(self.hass).async_remove(self._entry.data[CONF_HOST])

    def _on_node_event(self, cap: str, event: str) -> None:
        if cap != CAP_BUTTON or event != NODE_EVENT_PRESSED:
            return
        self.coordinator.mark_alive()
        self._trigger_event(ButtonEventType.PRESS_START)
        self.async_write_ha_state()

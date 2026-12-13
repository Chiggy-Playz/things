"""Binary sensor platform for a Things PIR motion sensor.

A PIR node never gets polled - the node pushes a CoAP POST /event with
"motion" whenever its sensor fires (see node/lib/pir/pir.c) and this entity
just reacts. The node never sends an "off", so the entity turns itself off
once PIR_CLEAR_DELAY_SECONDS have passed with no further motion; every new
motion event restarts that countdown.
"""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CAP_PIR, PIR_CLEAR_DELAY_SECONDS
from .coordinator import ThingsCoordinator
from .device import device_info_for
from .event_listener import get_listener

_LOGGER = logging.getLogger(__name__)

# What the node sends on the wire (node/lib/pir/pir.c).
NODE_EVENT_MOTION = "motion"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the motion binary sensor (only called if pir is in caps)."""
    async_add_entities([ThingsMotionSensor(entry.runtime_data, entry)])


class ThingsMotionSensor(CoordinatorEntity[ThingsCoordinator], BinarySensorEntity):
    """On while motion keeps arriving, off after a quiet period.

    Motion is pushed, but availability is not: the coordinator's slow
    /battery poll is the only thing that notices a dead node, so this entity
    follows it and shows "unavailable" when that poll fails.
    """

    _attr_has_entity_name = True
    # No _attr_name on purpose: with a device class set, HA names the entity
    # after it ("Motion") and shows "Detected"/"Clear" as the states.
    _attr_device_class = BinarySensorDeviceClass.MOTION
    _attr_is_on = False

    def __init__(self, coordinator: ThingsCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_pir"
        self._attr_device_info = device_info_for(entry)
        self._cancel_clear: CALLBACK_TYPE | None = None

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()  # also subscribes to the coordinator
        await get_listener(self.hass).async_add(
            self._entry.data[CONF_HOST], self._on_node_event
        )

    async def async_will_remove_from_hass(self) -> None:
        self._cancel_pending_clear()
        await get_listener(self.hass).async_remove(self._entry.data[CONF_HOST])

    def _cancel_pending_clear(self) -> None:
        if self._cancel_clear is not None:
            self._cancel_clear()
            self._cancel_clear = None

    @callback
    def _on_node_event(self, cap: str, event: str) -> None:
        if cap != CAP_PIR or event != NODE_EVENT_MOTION:
            return
        self.coordinator.mark_alive()
        self._cancel_pending_clear()
        self._cancel_clear = async_call_later(
            self.hass, timedelta(seconds=PIR_CLEAR_DELAY_SECONDS), self._clear
        )
        self._attr_is_on = True
        self.async_write_ha_state()

    @callback
    def _clear(self, _now) -> None:
        self._cancel_clear = None
        self._attr_is_on = False
        self.async_write_ha_state()

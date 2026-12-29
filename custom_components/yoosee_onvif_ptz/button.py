from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_PORT,
    DEFAULT_PORT,
    DOMAIN,
)


@dataclass(frozen=True, kw_only=True)
class YooseePtzButtonDescription(ButtonEntityDescription):
    direction: str


PTZ_BUTTONS: tuple[YooseePtzButtonDescription, ...] = (
    YooseePtzButtonDescription(
        key="up",
        name="Up",
        icon="mdi:arrow-up",
        direction="up",
    ),
    YooseePtzButtonDescription(
        key="down",
        name="Down",
        icon="mdi:arrow-down",
        direction="down",
    ),
    YooseePtzButtonDescription(
        key="left",
        name="Left",
        icon="mdi:arrow-left",
        direction="left",
    ),
    YooseePtzButtonDescription(
        key="right",
        name="Right",
        icon="mdi:arrow-right",
        direction="right",
    ),
    YooseePtzButtonDescription(
        key="stop",
        name="Stop",
        icon="mdi:stop-circle-outline",
        direction="stop",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Yoosee ONVIF PTZ button entities for a config entry."""
    async_add_entities(
        YooseePtzButton(hass, entry, description) for description in PTZ_BUTTONS
    )


class YooseePtzButton(ButtonEntity):
    """Representation of a Yoosee PTZ direction/stop button."""

    entity_description: YooseePtzButtonDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        description: YooseePtzButtonDescription,
    ) -> None:
        self.hass = hass
        self._entry = entry
        self.entity_description = description

        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Yoosee / ONVIF",
            model="gSOAP PTZ",
            configuration_url=(
                f"http://{entry.data[CONF_HOST]}:"
                f"{entry.data.get(CONF_PORT, DEFAULT_PORT)}"
            ),
        )

    async def async_press(self) -> None:
        """Handle button press."""
        executor = self.hass.data[DOMAIN]["execute_ptz"]
        await executor(
            entry=self._entry,
            direction=self.entity_description.direction,
        )

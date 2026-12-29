"""Select platform for the Nome-LLama-Manager integration.

A single "Model" select entity lists every model from llama-manager's
/api/models; picking one just *selects* it (HA persists the choice). The
actual actions live on the Start/Stop buttons in button.py, which act on
the currently selected model.

The option list follows every coordinator poll, so models added or deleted
in the llama-manager UI appear/disappear here automatically.
"""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, NAME


def option_map(models: list[dict]) -> list[tuple[str, dict]]:
    """(display option, model) pairs for a model list; duplicate names
    get the id appended so every option is unique."""
    seen: set[str] = set()
    pairs = []
    for m in models:
        option = m.get("name") or m.get("id")
        if option in seen:
            option = f"{option} ({m.get('id')})"
        seen.add(option)
        pairs.append((option, m))
    return pairs


class LlamaModelSelect(CoordinatorEntity, SelectEntity):
    """Dropdown holding the currently selected llama-manager model."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:cpu-64-bit"
    _attr_name = "Model"
    _attr_unique_id = "model_select"

    def __init__(self, coordinator, entry_id: str):
        super().__init__(coordinator)
        self._entry_id = entry_id
        # The user's choice. Tracked separately because SelectEntity.state
        # is just current_option — reading self.state inside current_option
        # would recurse forever.
        self._selected: str | None = None

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name=NAME,
            manufacturer="Nome",
        )

    @property
    def options(self) -> list[str]:
        return [option for option, _ in option_map(self.coordinator.data.models)]

    @property
    def current_option(self) -> str | None:
        """The user's choice, or the first option if it is no longer valid."""
        opts = self.options
        if self._selected in opts:
            return self._selected
        return opts[0] if opts else None

    async def async_select_option(self, option: str) -> None:
        """Selection only — no API call; the Start/Stop buttons act on it."""
        self._selected = option
        self.async_write_ha_state()


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
) -> None:
    """Set up the Model select."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities([LlamaModelSelect(coordinator, entry.entry_id)])
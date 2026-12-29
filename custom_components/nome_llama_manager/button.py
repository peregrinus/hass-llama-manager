"""Button platform for the Nome-LLama-Manager integration.

Two buttons acting on the model currently selected in the "Model" select
entity (select.py):

- "Start Model": POST /api/models/<id>/run for the selected model.
- "Stop Model":  POST /api/models/<id>/stop for the selected model.

Both buttons are unavailable when llama-manager is unreachable or no model
is selected.
"""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity, UpdateFailed

from .api import LlamaAuthError
from .const import DOMAIN, NAME
from .select import option_map

_LOGGER = logging.getLogger(__name__)

SELECT_UNIQUE_ID = "model_select"


class LlamaModelButton(CoordinatorEntity, ButtonEntity):
    """Start or stop the currently selected model."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:cpu-64-bit"

    def __init__(self, coordinator, entry_id: str, kind: str):
        super().__init__(coordinator)
        self._entry_id = entry_id
        self._kind = kind  # "start" or "stop"
        self._attr_name = "Start Model" if kind == "start" else "Stop Model"
        self._attr_unique_id = f"model_{kind}_button"

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry_id)},
            name=NAME,
            manufacturer="Nome",
        )

    def _select_state(self) -> str | None:
        """Current state (selected option) of this integration's Model select."""
        registry = er.async_get(self.hass)
        for entity in er.async_entries_for_config_entry(registry, self._entry_id):
            if entity.unique_id == SELECT_UNIQUE_ID and entity.domain == "select":
                state = self.hass.states.get(entity.entity_id)
                return state.state if state is not None else None
        return None

    def _selected_model(self) -> dict | None:
        """The model selected in the Model select, falling back to the first."""
        models = self.coordinator.data.models
        if not models:
            return None
        pairs = option_map(models)
        selected = self._select_state()
        for option, model in pairs:
            if option == selected:
                return model
        return pairs[0][1]

    @property
    def available(self) -> bool:
        return bool(
            self.coordinator.last_update_success
            and self.coordinator.data
            and self.coordinator.data.healthy
            and self.coordinator.data.models
        )

    async def async_press(self) -> None:
        model = self._selected_model()
        if model is None:
            _LOGGER.warning("llama-manager %s: no model selected", self._kind)
            return
        action = "run_model" if self._kind == "start" else "stop_model"
        try:
            await getattr(self.coordinator.client, action)(model["id"])
        except (LlamaAuthError, UpdateFailed) as err:
            _LOGGER.error(
                "llama-manager %s failed for model %s: %s", action, model["id"], err
            )
        # 409 ("already running" / "not running") is a no-op; the state comes
        # from the next poll either way.
        await self.coordinator.async_request_refresh()


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities
) -> None:
    """Set up the Start/Stop model buttons."""
    coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        [
            LlamaModelButton(coordinator, entry.entry_id, "start"),
            LlamaModelButton(coordinator, entry.entry_id, "stop"),
        ]
    )
"""Represent a socket."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic.v1 import Field

from ..const import ATTR_DEVICE_STATE, ATTR_STARTUP_ON_OFF, StartupOnOff
from ..resource import BaseResponse

if TYPE_CHECKING:
    # avoid cyclic import at runtime.
    from . import Device


class SocketResponse(BaseResponse):
    """Represent API response for a blind."""

    startup_on_off: int | None = Field(alias=ATTR_STARTUP_ON_OFF)
    state: int | None = Field(alias=ATTR_DEVICE_STATE)


class Socket:
    """Represent a socket."""

    def __init__(self, device: Device, index: int) -> None:
        """Create object of class."""
        self.device = device
        self.index = index

    @property
    def state(self) -> bool | None:
        """State."""
        if self.raw.state is None:
            return None

        return self.raw.state == 1

    @property
    def startup_on_off(self) -> StartupOnOff | None:
        """Return what the outlet does when power comes back, if known."""
        try:
            return StartupOnOff(self.raw.startup_on_off)
        except ValueError:
            return None

    @property
    def raw(self) -> SocketResponse:
        """Return raw data that it represents."""
        socket_control_response = self.device.raw.socket_control
        assert socket_control_response is not None
        return socket_control_response[self.index]

    def __repr__(self) -> str:
        """Return representation of class object."""
        if self.state is None:
            state = "unknown"
        else:
            state = "on" if self.state else "off"

        return f"<Socket #{self.index} - name: {self.device.name}, state: {state}>"

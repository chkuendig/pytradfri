"""Test Socket."""

from copy import deepcopy

from pytradfri.const import StartupOnOff
from pytradfri.device import Device
from pytradfri.resource import TypeRaw

from .devices import OUTLET


def socket(raw: TypeRaw) -> Device:
    """Return socket."""
    return Device(raw).socket_control.sockets[0]


def test_socket() -> None:
    """Test socket."""
    plug = socket(OUTLET)

    assert plug.state == 0


def test_socket_startup_on_off() -> None:
    """Test what an outlet does when power comes back."""
    assert socket(OUTLET).startup_on_off is None

    raw = deepcopy(OUTLET)
    raw["3312"][0]["5849"] = 4
    socket_control = Device(raw).socket_control
    assert socket_control is not None
    assert socket_control.sockets[0].startup_on_off is StartupOnOff.PREVIOUS

    cmd = socket_control.set_startup_on_off(StartupOnOff.OFF)
    assert cmd.data == {"3312": [{"5849": 1}]}

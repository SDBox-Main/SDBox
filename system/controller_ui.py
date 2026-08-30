"""Controller-to-UI helpers shared by the console screens.

The UI remains usable when no controller (or no HID backend) is available.  When
the sdlibs generic controller module is present, input from every discovered
controller is combined into one Xbox-style navigation facade.
"""

import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional


SYSTEM_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SYSTEM_DIR.parent


class NullController:
    """A controller with every input released."""

    connected = False
    require_controller = False
    controller_count = 0

    def __getattr__(self, name: str):
        if name in {"LS", "RS"}:
            return _NullStick()
        if name in {"LT", "RT"}:
            return 0.0
        return False

    def stop(self) -> None:
        return None


class _NullStick:
    x = 0.0
    y = 0.0


class _CombinedStick:
    """Expose the stick moved furthest across a controller group."""

    def __init__(self, group, stick_name):
        self.group = group
        self.stick_name = stick_name

    def _coordinates(self):
        selected_x = 0.0
        selected_y = 0.0
        selected_magnitude = -1.0
        selected_controller = None
        for controller in self.group.controllers:
            try:
                stick = getattr(controller, self.stick_name)
                x = float(stick.x)
                y = float(stick.y)
            except Exception:
                continue
            magnitude = x * x + y * y
            if magnitude > selected_magnitude:
                selected_x = x
                selected_y = y
                selected_magnitude = magnitude
                selected_controller = controller
        if selected_magnitude > 0.01:
            self.group._last_active_controller = selected_controller
        return selected_x, selected_y

    @property
    def x(self):
        return self._coordinates()[0]

    @property
    def y(self):
        return self._coordinates()[1]


class ControllerGroup:
    """Dynamically aggregate every generic controller into one facade."""

    BOOLEAN_INPUTS = {
        "A",
        "B",
        "X",
        "Y",
        "LB",
        "RB",
        "START",
        "SELECT",
        "GUIDE",
        "LS_pressed",
        "RS_pressed",
        "DPAD_UP",
        "DPAD_DOWN",
        "DPAD_LEFT",
        "DPAD_RIGHT",
    }
    ANALOG_INPUTS = {"LT", "RT"}
    STICK_INPUTS = {"LS", "RS"}
    SYNC_INTERVAL = 0.20

    def __init__(self, generic_module):
        self._generic = generic_module
        self._controllers = {}
        self._last_active_controller = None
        self._last_sync = 0.0
        self._require_controller = False
        # Controller one starts the generic module's shared discovery thread.
        self._add_controller(0)
        self._sync(force=True)

    def _add_controller(self, global_number):
        if global_number in self._controllers:
            return
        controller = self._generic.XboxControllerEmu(
            controller_number=int(global_number) + 1
        )
        controller.require_controller = self._require_controller
        self._controllers[global_number] = controller

    def _registry_numbers(self):
        registry = self._generic.GLOBAL_CONTROLLER_NUMBERS
        lock = getattr(self._generic, "_CONTROLLER_REGISTRY_LOCK", None)
        if lock is not None:
            with lock:
                return list(registry.keys())
        try:
            return list(registry.keys())
        except RuntimeError:
            return []

    def _sync(self, force=False):
        now = time.monotonic()
        if not force and now - self._last_sync < self.SYNC_INTERVAL:
            return
        self._last_sync = now
        for global_number in self._registry_numbers():
            try:
                self._add_controller(int(global_number))
            except Exception as exc:
                print(
                    "Could not attach menu input to controller "
                    + str(global_number)
                    + ": "
                    + str(exc),
                    file=sys.stderr,
                )

    @property
    def controllers(self):
        self._sync()
        return list(self._controllers.values())

    @property
    def connected(self):
        return any(bool(getattr(controller, "connected", False)) for controller in self.controllers)

    @property
    def controller_count(self):
        return sum(bool(getattr(controller, "connected", False)) for controller in self.controllers)

    @property
    def require_controller(self):
        return self._require_controller

    @require_controller.setter
    def require_controller(self, value):
        self._require_controller = bool(value)
        for controller in self._controllers.values():
            try:
                controller.require_controller = self._require_controller
            except Exception:
                pass

    @property
    def DEVICE_INFO(self):
        for controller in self.controllers:
            if bool(getattr(controller, "connected", False)):
                return getattr(controller, "DEVICE_INFO", {})
        return {"layout": "xbox_360", "supports": {}}

    def all_pressed(self, *names):
        """Return true when one controller holds every named button."""
        for controller in self.controllers:
            try:
                if all(bool(getattr(controller, name)) for name in names):
                    self._last_active_controller = controller
                    return True
            except Exception:
                continue
        return False

    def __getattr__(self, name):
        if name in self.BOOLEAN_INPUTS:
            for controller in self.controllers:
                try:
                    if bool(getattr(controller, name)):
                        self._last_active_controller = controller
                        return True
                except Exception:
                    continue
            return False
        if name in self.ANALOG_INPUTS:
            strongest = 0.0
            strongest_controller = None
            for controller in self.controllers:
                try:
                    value = float(getattr(controller, name))
                    if value > strongest:
                        strongest = value
                        strongest_controller = controller
                except Exception:
                    continue
            if strongest > 0.05:
                self._last_active_controller = strongest_controller
            return strongest
        if name in self.STICK_INPUTS:
            return _CombinedStick(self, name)
        raise AttributeError(
            type(self).__name__ + " object has no attribute " + repr(name)
        )

    def set_vibration(self, left_motor, right_motor, duration=5000):
        connected = [
            controller
            for controller in self.controllers
            if bool(getattr(controller, "connected", False))
        ]
        if not connected:
            return None
        target = self._last_active_controller
        if target not in connected:
            target = connected[0]
        return target.set_vibration(left_motor, right_motor, duration)

    def stop(self):
        for controller in list(self._controllers.values()):
            try:
                controller.stop()
            except Exception:
                pass
        self._controllers.clear()


def _find_module_imports() -> Optional[Path]:
    configured = os.environ.get("SDBOX_MODULE_IMPORTS_PYTHON")
    if configured:
        candidate = Path(configured)
        if candidate.is_dir():
            return candidate

    # Standard checkout layout: SDBOX_DIR/../SDPython/module_imports/python
    candidate = PROJECT_ROOT.parent / "SDPython" / "module_imports" / "python"
    if candidate.is_dir():
        os.environ.setdefault("SDBOX_MODULE_IMPORTS_PYTHON", str(candidate))
        return candidate
    return None


def create_controller():
    """Create an Xbox-style facade aggregating all generic controllers.

    A NullController is returned on machines without the optional HID stack so
    keyboard and mouse login are always available.
    """

    module_path = _find_module_imports()
    if module_path is not None and str(module_path) not in sys.path:
        sys.path.insert(0, str(module_path))

    try:
        import sdlibs.controller.generic as generic

        controllers = ControllerGroup(generic)
        controllers.require_controller = False
        return controllers
    except Exception as exc:
        print(f"Controller support unavailable: {exc}", file=sys.stderr)
        return NullController()


class ControllerNavigator:
    """Poll a generic controller and emit edge/repeat navigation actions."""

    POLL_MS = 35
    INITIAL_REPEAT_DELAY = 0.34
    REPEAT_INTERVAL = 0.12
    STICK_THRESHOLD = 0.55

    def __init__(
        self,
        root,
        controller,
        callback: Callable[[str], None],
    ) -> None:
        self.root = root
        self.controller = controller
        self.callback = callback
        self.running = False
        self._after_id = None
        self._previous = {}
        self._next_repeat = {}

    def set_callback(self, callback: Callable[[str], None]) -> None:
        self.callback = callback

    def start(self) -> None:
        if self.running:
            return
        self.running = True
        self._tick()

    def stop(self) -> None:
        self.running = False
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    @staticmethod
    def _value(controller, name: str, default=False):
        try:
            return getattr(controller, name)
        except Exception:
            return default

    def _read_actions(self):
        controller = self.controller
        left_stick = self._value(controller, "LS", _NullStick())
        try:
            stick_x = float(left_stick.x)
            stick_y = float(left_stick.y)
        except Exception:
            stick_x = stick_y = 0.0

        # Most controller implementations in sdlibs expose positive Y as up.
        together = getattr(controller, "all_pressed", None)
        menu_combo = (
            together("START", "SELECT")
            if callable(together)
            else bool(self._value(controller, "START"))
            and bool(self._value(controller, "SELECT"))
        )

        return {
            "up": bool(self._value(controller, "DPAD_UP"))
            or stick_y > self.STICK_THRESHOLD,
            "down": bool(self._value(controller, "DPAD_DOWN"))
            or stick_y < -self.STICK_THRESHOLD,
            "left": bool(self._value(controller, "DPAD_LEFT"))
            or stick_x < -self.STICK_THRESHOLD,
            "right": bool(self._value(controller, "DPAD_RIGHT"))
            or stick_x > self.STICK_THRESHOLD,
            "accept": bool(self._value(controller, "A")),
            "back": bool(self._value(controller, "B")),
            "erase": bool(self._value(controller, "X")),
            "space": bool(self._value(controller, "Y")),
            "tab_left": bool(self._value(controller, "LB")),
            "tab_right": bool(self._value(controller, "RB")),
            "menu": bool(self._value(controller, "START")),
            "menu_combo": menu_combo,
        }

    def _tick(self) -> None:
        if not self.running:
            return

        now = time.monotonic()
        actions = self._read_actions()
        directional = {"up", "down", "left", "right"}

        for action, active in actions.items():
            was_active = self._previous.get(action, False)
            should_emit = active and not was_active

            if action in directional and active:
                if should_emit:
                    self._next_repeat[action] = now + self.INITIAL_REPEAT_DELAY
                elif now >= self._next_repeat.get(action, float("inf")):
                    should_emit = True
                    self._next_repeat[action] = now + self.REPEAT_INTERVAL
            elif not active:
                self._next_repeat.pop(action, None)

            if should_emit:
                try:
                    self.callback(action)
                except Exception as exc:
                    print(f"Controller UI action failed: {exc}", file=sys.stderr)

            self._previous[action] = active

        self._after_id = self.root.after(self.POLL_MS, self._tick)


def stop_controller(controller) -> None:
    try:
        controller.stop()
    except Exception:
        pass

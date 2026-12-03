"""Keyboard / gamepad input -> rider actions and menu actions."""
from dataclasses import dataclass

import pygame

DEFAULT_KEYS = {
    "accel": ["up", "w"],
    "brake": ["down", "s"],
    "left": ["left", "a"],
    "right": ["right", "d"],
    "punch": ["z", "j"],
    "kick": ["x", "k"],
    "pause": ["escape", "p"],
}

# gamepad (XInput layout as reported by SDL)
PAD_ACCEL, PAD_BRAKE, PAD_PUNCH, PAD_KICK, PAD_PAUSE = 0, 1, 2, 3, 7
AXIS_STEER, AXIS_LT, AXIS_RT = 0, 4, 5
DEADZONE = 0.35


@dataclass
class RiderInput:
    accel: bool = False
    brake: bool = False
    left: bool = False
    right: bool = False
    punch: bool = False     # edge: pressed this step
    kick: bool = False      # edge: pressed this step
    steer: float = 0.0      # analogue steering (-1..1) used by the AI; added to left/right


def _codes(names):
    out = []
    for n in names:
        try:
            out.append(pygame.key.key_code(n))
        except (ValueError, pygame.error):
            pass
    return out


class Controls:
    def __init__(self, bindings=None):
        self.set_bindings(bindings or DEFAULT_KEYS)
        self._punch = False
        self._kick = False
        self.joysticks = {}
        try:
            pygame.joystick.init()
            for i in range(pygame.joystick.get_count()):
                j = pygame.joystick.Joystick(i)
                self.joysticks[j.get_instance_id()] = j
        except pygame.error:
            pass

    def set_bindings(self, bindings):
        merged = dict(DEFAULT_KEYS)
        merged.update(bindings or {})
        self.bindings = merged
        self.codes = {a: _codes(n) for a, n in merged.items()}

    def is_action_key(self, action, key):
        return key in self.codes.get(action, ())

    def process_event(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key in self.codes["punch"]:
                self._punch = True
            elif e.key in self.codes["kick"]:
                self._kick = True
        elif e.type == pygame.JOYBUTTONDOWN:
            if e.button == PAD_PUNCH:
                self._punch = True
            elif e.button == PAD_KICK:
                self._kick = True
        elif e.type == pygame.JOYDEVICEADDED:
            try:
                j = pygame.joystick.Joystick(e.device_index)
                self.joysticks[j.get_instance_id()] = j
            except pygame.error:
                pass
        elif e.type == pygame.JOYDEVICEREMOVED:
            self.joysticks.pop(e.instance_id, None)

    def clear_edges(self):
        self._punch = self._kick = False

    def poll(self):
        pressed = pygame.key.get_pressed()

        def held(action):
            return any(pressed[c] for c in self.codes[action])

        inp = RiderInput(held("accel"), held("brake"), held("left"), held("right"),
                         self._punch, self._kick)
        for j in self.joysticks.values():
            try:
                nb, na = j.get_numbuttons(), j.get_numaxes()
                if nb > PAD_ACCEL and j.get_button(PAD_ACCEL):
                    inp.accel = True
                if nb > PAD_BRAKE and j.get_button(PAD_BRAKE):
                    inp.brake = True
                if na > AXIS_RT and j.get_axis(AXIS_RT) > 0.0:
                    inp.accel = True
                if na > AXIS_LT and j.get_axis(AXIS_LT) > 0.0:
                    inp.brake = True
                if na > AXIS_STEER:
                    ax = j.get_axis(AXIS_STEER)
                    inp.left |= ax < -DEADZONE
                    inp.right |= ax > DEADZONE
                if j.get_numhats():
                    hx, hy = j.get_hat(0)
                    inp.left |= hx < 0
                    inp.right |= hx > 0
            except pygame.error:
                continue
        self.clear_edges()
        return inp


_axis_state = {}


def menu_action(event):
    """Translate an event to 'up','down','left','right','select','back' or None."""
    if event.type == pygame.JOYAXISMOTION and event.axis in (0, 1):
        # analogue stick: fire once when crossing the threshold, re-arm near centre
        key = (getattr(event, "instance_id", 0), event.axis)
        prev = _axis_state.get(key, 0)
        cur = -1 if event.value < -0.6 else (1 if event.value > 0.6 else (0 if abs(event.value) < 0.3 else prev))
        _axis_state[key] = cur
        if cur != prev and cur != 0:
            if event.axis == 0:
                return "left" if cur < 0 else "right"
            return "up" if cur < 0 else "down"
        return None
    if event.type == pygame.KEYDOWN:
        k = event.key
        if k in (pygame.K_UP, pygame.K_w):
            return "up"
        if k in (pygame.K_DOWN, pygame.K_s):
            return "down"
        if k in (pygame.K_LEFT, pygame.K_a):
            return "left"
        if k in (pygame.K_RIGHT, pygame.K_d):
            return "right"
        if k in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_z):
            return "select"
        if k in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_x):
            return "back"
    elif event.type == pygame.JOYHATMOTION:
        hx, hy = event.value
        if hy > 0:
            return "up"
        if hy < 0:
            return "down"
        if hx < 0:
            return "left"
        if hx > 0:
            return "right"
    elif event.type == pygame.JOYBUTTONDOWN:
        if event.button == 0:
            return "select"
        if event.button == 1:
            return "back"
        if event.button == PAD_PAUSE:
            return "back"
    return None

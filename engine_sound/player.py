"""Plays finished sounds beside a running game. Reads the telemetry log, writes to the Windows audio device, changes nothing in
the game. Several cars can be given; only the one that is driven is heard."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import time

import numpy as np

from .control import Control, Row
from .synth import BLOCK, RATE, Engine

STALE_MS, FROZEN_MS, RESUME_MS = 180, 100, 160


def parse(line, now, model):
    """wall ms, game ms, km/h, model, engine, throttle key, brake key, rpm -> Row, or None for anything but a fresh row of this car."""
    fields = line.strip().split(",")
    if len(fields) != 8 or fields[3] != model or any(value not in ("0", "1") for value in fields[4:7]):
        return None
    try:
        wall, game, speed, rpm = int(fields[0]), int(fields[1]), float(fields[2]), float(fields[7])
    except ValueError:
        return None
    on = fields[4] == "1"
    if not 0 <= now - wall < STALE_MS or game <= 0 or not 0 <= speed < 500 or on and not 300 <= rpm <= 12000:
        return None
    return Row(game, speed, rpm if on else 0.0, on, float(fields[5]), fields[6] == "1")


class Gate:
    """Silence at once when the game loses focus, pauses or changes the car. Sound returns after two fresh ticks and 160 ms."""

    def __init__(self):
        self.game, self.moved, self.resume, self.ticks, self.open = None, 0, 0, 0, False

    def close(self, now):
        self.game, self.ticks, self.resume, self.open = None, 0, now + RESUME_MS, False

    def step(self, now, row, allowed):
        if not allowed or row is None or self.game is not None and row.ms < self.game:
            self.close(now)
            return False
        if self.game is None:
            self.game, self.moved = row.ms, now
        elif row.ms > self.game:
            self.game, self.moved = row.ms, now
            self.ticks += now >= self.resume
            self.open = self.open or self.ticks >= 2
        if now - self.moved >= FROZEN_MS:
            self.close(now)
        return self.open


class Log:
    """Last complete line of the newest log of one game process."""

    def __init__(self, folder, pid):
        self.folder, self.pattern, self.path, self.look = Path(folder), f"engine-telemetry-{pid}-*.csv", None, 0

    def line(self, now):
        try:
            if now >= self.look:
                self.look = now + 1000
                self.path = max(self.folder.glob(self.pattern), key=lambda path: path.stat().st_mtime_ns, default=None)
            if self.path is None:
                return ""
            with self.path.open("rb") as stream:
                stream.seek(max(0, stream.seek(0, 2) - 1024))
                lines = stream.read().split(b"\n")
            return lines[-2].decode("ascii") if len(lines) > 1 else ""
        except (OSError, UnicodeError):
            return ""


class Format(c.Structure):
    _pack_ = 2
    _fields_ = [("tag", w.WORD), ("channels", w.WORD), ("rate", w.DWORD), ("average", w.DWORD), ("align", w.WORD), ("bits", w.WORD), ("extra", w.WORD)]


class Header(c.Structure):
    _fields_ = [("data", c.c_void_p), ("length", w.DWORD), ("recorded", w.DWORD), ("user", c.c_size_t), ("flags", w.DWORD), ("loops", w.DWORD),
                ("next", c.c_void_p), ("reserved", c.c_size_t)]


class Output:
    """Queue of 10 ms buffers. It starts with five and grows by one after every dropout, so a busy PC gets a little more delay
    instead of gaps."""

    def __init__(self, depth=5, most=12):
        self.winmm, self.device, self.depth = c.WinDLL("winmm"), c.c_void_p(), depth
        layout = Format(1, 2, RATE, RATE * 4, 4, 16, 0)
        if self.winmm.waveOutOpen(c.byref(self.device), -1, c.byref(layout), None, None, 0):
            raise OSError("No audio device")
        self.ring, self.index, self.streak, self.blocks, self.dropouts = [], 0, 0, 0, 0
        for _ in range(most):
            data = c.create_string_buffer(BLOCK * 4)
            header = Header(c.addressof(data), BLOCK * 4)
            if self.winmm.waveOutPrepareHeader(self.device, c.byref(header), c.sizeof(header)):
                raise OSError("The audio device refused a buffer")
            self.ring.append((data, header))

    def queued(self):
        return sum(bool(header.flags & 16) for _, header in self.ring)

    def ready(self):
        return self.queued() < self.depth and not self.ring[self.index][1].flags & 16

    def write(self, samples):
        if self.streak >= self.depth and not self.queued():
            self.dropouts += 1
            self.depth = min(self.depth + 1, len(self.ring))
        data, header = self.ring[self.index]
        data.raw = np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
        if self.winmm.waveOutWrite(self.device, c.byref(header), c.sizeof(header)):
            raise OSError("The audio device is gone")
        self.index, self.streak, self.blocks = (self.index + 1) % len(self.ring), self.streak + 1, self.blocks + 1

    def stop(self):
        self.winmm.waveOutReset(self.device)
        self.streak = 0

    def close(self):
        self.winmm.waveOutReset(self.device)
        for _, header in self.ring:
            self.winmm.waveOutUnprepareHeader(self.device, c.byref(header), c.sizeof(header))
        self.winmm.waveOutClose(self.device)


class Car:
    def __init__(self, sound):
        self.model, self.engine, self.control = sound["model"], Engine(sound), Control(sound)

    def reset(self):
        self.engine.reset()
        self.control.reset()

    def block(self, row):
        self.control.observe(row)
        return self.engine.step(**self.control.block())


def run(pid, folder, sounds):
    """Play until the game process ends. Returns the number of blocks and dropouts."""
    kernel, user = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("user32")
    kernel.OpenProcess.restype, kernel.GetTickCount64.restype = w.HANDLE, c.c_ulonglong
    kernel.WaitForSingleObject.argtypes, kernel.CloseHandle.argtypes = [w.HANDLE, w.DWORD], [w.HANDLE]
    kernel.CreateMutexW.restype, user.GetForegroundWindow.restype = w.HANDLE, w.HWND
    user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
    mutex = kernel.CreateMutexW(None, False, f"Local\\VehicleForgeEngineSound-{pid}")
    if not mutex or c.get_last_error() == 183:
        raise RuntimeError("Engine sound already plays for this game process")
    process = kernel.OpenProcess(0x100000, False, pid)                 # SYNCHRONIZE: enough to notice its end
    if not process:
        kernel.CloseHandle(mutex)
        raise RuntimeError("There is no such game process")
    cars, log, gate, playing, output = [Car(sound) for sound in sounds], Log(folder, pid), Gate(), None, None
    sounding = False
    c.WinDLL("winmm").timeBeginPeriod(1)
    try:
        c.WinDLL("avrt").AvSetMmThreadCharacteristicsW("Pro Audio", c.byref(w.DWORD()))      # the game keeps every core busy
    except OSError:
        pass
    try:
        output = Output()
        while kernel.WaitForSingleObject(process, 0) == 258:
            now, owner = kernel.GetTickCount64(), w.DWORD()
            user.GetWindowThreadProcessId(user.GetForegroundWindow(), c.byref(owner))
            allowed = owner.value == pid and not user.GetAsyncKeyState(0x1B) & 0x8000
            line = log.line(now)
            car, row = next(((car, row) for car in cars if (row := parse(line, now, car.model))), (None, None))
            if car is not playing:
                gate.close(now)
            if not gate.step(now, row, allowed and car is playing):
                if sounding:
                    output.stop()
                    playing.reset()
                playing, sounding = car, False
                time.sleep(0.008)
            elif output.ready():
                output.write(car.block(row))
                sounding = True
            else:
                time.sleep(0.002)
        return output.blocks, output.dropouts
    finally:
        if output:
            output.close()
        c.WinDLL("winmm").timeEndPeriod(1)
        kernel.CloseHandle(process)
        kernel.CloseHandle(mutex)

"""Relógio simulado e patch de ``time``/``datetime`` SÓ no namespace do módulo da estratégia.

O bot usa ``time.time()``, ``time.sleep()`` e ``datetime.now()`` (hora local ingênua: dia novo,
meia-noite da hibernação, horários do diário). No ensaio:

- ``time.time()``   → relógio simulado (epoch UTC em segundos);
- ``time.sleep(s)`` → avança o relógio simulado ``s`` segundos (sem dormir de verdade);
- ``datetime.now()`` → hora de Brasília (UTC−3, sem horário de verão), igual ao ``DAY_OFFSET_MS`` do
  ``simulation/engine.py``, para o "dia" do bot e o da engine coincidirem.

O patch é feito por atributo do módulo (``module.time``/``module.datetime``) e desfeito em ``restore()``.
"""
from __future__ import annotations

import datetime as datetime_module
import time as real_time
import types

LOCAL_OFFSET_SECONDS = -3 * 3600


class SimClock:
    def __init__(self, start_epoch):
        self.now = float(start_epoch)

    def __call__(self):
        return self.now

    def set(self, epoch):
        """Avança para ``epoch`` (nunca volta: sleeps do bot podem ter passado do tick)."""
        self.now = max(self.now, float(epoch))

    def advance(self, seconds):
        self.now += max(0.0, float(seconds))


def make_time_shim(clock):
    shim = types.SimpleNamespace()
    for attribute_name in dir(real_time):
        if not attribute_name.startswith("__"):
            setattr(shim, attribute_name, getattr(real_time, attribute_name))
    shim.time = clock
    shim.sleep = clock.advance
    shim.monotonic = clock
    return shim


def make_datetime_class(clock):
    class SimDatetime(datetime_module.datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is not None:
                return datetime_module.datetime.fromtimestamp(clock(), tz)
            naive_utc = datetime_module.datetime(1970, 1, 1) + datetime_module.timedelta(
                seconds=clock() + LOCAL_OFFSET_SECONDS)
            return cls(naive_utc.year, naive_utc.month, naive_utc.day, naive_utc.hour, naive_utc.minute,
                       naive_utc.second, naive_utc.microsecond)

        @classmethod
        def today(cls):
            return cls.now()

    return SimDatetime


class ModulePatch:
    """Troca ``time``/``datetime`` nos módulos dados; ``restore()`` desfaz."""

    def __init__(self, clock, modules):
        self.clock = clock
        self.saved = []
        time_shim = make_time_shim(clock)
        datetime_class = make_datetime_class(clock)
        for module in modules:
            for attribute_name, replacement in (("time", time_shim), ("datetime", datetime_class)):
                if hasattr(module, attribute_name):
                    self.saved.append((module, attribute_name, getattr(module, attribute_name)))
                    setattr(module, attribute_name, replacement)

    def restore(self):
        for module, attribute_name, original in reversed(self.saved):
            setattr(module, attribute_name, original)
        self.saved = []

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.restore()

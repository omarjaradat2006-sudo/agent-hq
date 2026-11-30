from auto_bounce2 import *
"""How-it-works series (in-20261129-hiw6): 6 mechanism cutaways in the ATM card-reader style, one template each.

This module only gathers them so approving the one Inspo card makes all six go live: the server's promote step copies
every auto_inspo_* module imported here (the six templates + the shared drawing kit and sound library) into auto_templates/,
and the template catalog lists each public function on its own:

  hiw_lock      HOW A KEY OPENS A LOCK        pin tumblers, wrong key jams, right key hits the shear line, bolt slides back
  hiw_toilet    WHAT HAPPENS WHEN YOU FLUSH   flapper, flow model, siphon, float + fill valve, refill
  hiw_pen       HOW A CLICK PEN WORKS         unrolled cam in a magnifier: plunger, rotator, deep/shallow slots
  hiw_watch     HOW A MECHANICAL WATCH TICKS  mainspring, gear train, escape wheel + pallet fork, balance (slow-mo -> 4 Hz)
  hiw_engine    HOW A CAR ENGINE WORKS        piston, crank, cam-driven valves, spark: suck, squeeze, bang, blow
  hiw_vending   HOW A VENDING MACHINE WORKS   coins, keypad, spiral screws the snacks forward, drop sensor re-spin
"""
from auto_inspo_mech import _Cam
from auto_inspo_sfx import _put
from auto_inspo_hiw_lock import hiw_lock, fit_hiw_lock, TEMPLATES as _T1
from auto_inspo_hiw_toilet import hiw_toilet, fit_hiw_toilet, TEMPLATES as _T2
from auto_inspo_hiw_pen import hiw_pen, fit_hiw_pen, TEMPLATES as _T3
from auto_inspo_hiw_watch import hiw_watch, fit_hiw_watch, TEMPLATES as _T4
from auto_inspo_hiw_engine import hiw_engine, fit_hiw_engine, TEMPLATES as _T5
from auto_inspo_hiw_vending import hiw_vending, fit_hiw_vending, TEMPLATES as _T6

TEMPLATES = {**_T1, **_T2, **_T3, **_T4, **_T5, **_T6}

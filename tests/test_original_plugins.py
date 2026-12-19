"""Prompt flags, reply filters and secrets for the original four plugins (issue #16)."""
import pytest

from muthur_plugins import cronus_life_support
from muthur_plugins.fort_nebraska import CODE
from tests.test_scenario_fx import BootTerminal
from tests.test_scenario_plugins import ask, load


def prompt(plugin, **flags):
    for key, value in flags.items():
        plugin.config.update({key: value})
    return plugin.build_prompt()


# ---- Cronus: one UPDATE block per flag ------------------------------------

# (flag, text that only the UPDATE block for that flag adds)
CRONUS_UPDATES = [
    ("cronus_cryo_ended", "already woken the crew from cryo"),
    ("cronus_main_airlock_open", "opened the main airlock on Deck A"),
    ("cronus_main_airlock_broken", "main airlock on Deck A is damaged"),
    ("cronus_life_support_restored", "life support is already fully powered on"),
    ("cronus_oxygen_restored", "restored oxygen"),
    ("main_airlock_broken", "unable to pressurize"),
    ("garage_open", "vehicle bay garage door is open"),
    ("return_to_earth", "Special Order 966"),
    ("engine_repaired", "engine has now been repaired"),
    ("nav_repaired", "nav system has now been repaired"),
    ("comm_repaired", "communication system has now been repaired"),
    ("reactor_repaired", "reactor has now been repaired"),
    ("scrubbers_repaired", "scrubbers have now been repaired"),
]


@pytest.mark.parametrize("name", ["cronus", "cronus_life_support"])
@pytest.mark.parametrize("flag,text", CRONUS_UPDATES)
def test_cronus_update_appears_only_with_its_flag(name, flag, text, fake_terminal):
    plugin, _ = load(name, fake_terminal, **{flag: False})
    assert text not in prompt(plugin)
    plugin, _ = load(name, fake_terminal, **{flag: True})
    assert text in prompt(plugin)


def test_cronus_reveals_the_eev_only_on_request(fake_terminal):
    plugin, _ = load("cronus", fake_terminal, reveal_eev=False)
    assert "one EEV" not in prompt(plugin)
    plugin, _ = load("cronus", fake_terminal, reveal_eev=True)
    assert "one EEV" in prompt(plugin)
    assert "Corporate Suite on Deck B" in prompt(plugin)


def test_cronus_garage_lock_replaces_the_door_briefing(fake_terminal):
    plugin, _ = load("cronus", fake_terminal, garage_locked=False)
    unlocked = prompt(plugin)
    assert "VEHICLE BAY DECOMPRESSION RECOMMENDED" in unlocked
    assert "currently locked" not in unlocked

    plugin, _ = load("cronus", fake_terminal, garage_locked=True)
    locked = prompt(plugin)
    assert "currently locked" in locked
    assert "VEHICLE BAY DECOMPRESSION RECOMMENDED" not in locked


def test_cronus_misc_addendum_is_appended(fake_terminal):
    plugin, _ = load("cronus", fake_terminal)
    assert "A custom note." not in prompt(plugin)
    plugin.config.update({"cronus_misc_prompt_addendums": True,
                          "misc_prompt_addendums": "A custom note."})
    assert "A custom note." in plugin.build_prompt()


# ---- Cronus: help list follows the flags ----------------------------------

def test_cronus_help_drops_cryo_once_the_crew_is_awake(fake_terminal):
    plugin, _ = load("cronus", fake_terminal, cronus_cryo_ended=False)
    assert "HYPERSLEEP VAULT STATUS" in plugin.get_help()
    plugin, _ = load("cronus", fake_terminal, cronus_cryo_ended=True)
    assert "HYPERSLEEP VAULT STATUS" not in plugin.get_help()


def test_cronus_help_names_the_garage_door_by_its_state(fake_terminal):
    plugin, _ = load("cronus", fake_terminal, garage_locked=False)
    assert "OPEN VEHICLE GARAGE DOOR" in plugin.get_help()
    plugin, _ = load("cronus", fake_terminal, garage_locked=True)
    assert "GARAGE DOOR STATUS" in plugin.get_help()
    assert "OPEN VEHICLE GARAGE DOOR" not in plugin.get_help()


@pytest.mark.parametrize("flag", ["cronus_main_airlock_open",
                                  "cronus_main_airlock_broken",
                                  "main_airlock_broken"])
def test_cronus_help_offers_airlock_status_for_any_airlock_flag(flag, fake_terminal):
    off = {"cronus_main_airlock_open": False, "cronus_main_airlock_broken": False,
           "main_airlock_broken": False}
    plugin, _ = load("cronus", fake_terminal, **off)
    assert "MAIN AIRLOCK STATUS" not in plugin.get_help()
    plugin, _ = load("cronus", fake_terminal, **{**off, flag: True})
    assert "MAIN AIRLOCK STATUS" in plugin.get_help()


# ---- Cronus: debug replies and the override cue ---------------------------

def test_cronus_debug_replies(fake_terminal):
    plugin, _ = load("cronus", fake_terminal)
    assert ask(plugin, "the goo is moving") == "Please input COMMAND SEQUENCE OVERRIDE CODE"
    assert ask(plugin, "show me the map") == "Map of decks A and B: <IMG:DECK_A> <IMG:DECK_B>"
    assert ask(plugin, "turn on life support") == "Enabling life support."


def test_cronus_override_reply_plays_the_alarm():
    plugin, _ = load("cronus", BootTerminal())
    plugin.filter_bot_reply("COMMAND SEQUENCE OVERRIDE ACCEPTED")
    assert plugin.terminal.sounds == ["horn", "horn", "horn", "rattle"]


# ---- Montero: one UPDATE block per flag -----------------------------------

MONTERO_UPDATES = [
    ("self_destruct_active", "activated the self destruct sequence"),
    ("distress_call_detected", "picked up a distress signal"),
    ("distress_call_identified", "USCSS Cronus, a Weyland SEV M3 Heliades-class"),
    ("inform_salvage", "salvage operation is mandated"),
    ("hull_breach", "multiples hull breaches"),
    ("superficial_damage", "superficial damage near the bow"),
]


@pytest.mark.parametrize("flag,text", MONTERO_UPDATES)
def test_montero_update_appears_only_with_its_flag(flag, text, fake_terminal):
    plugin, _ = load("montero", fake_terminal, **{flag: False})
    assert text not in prompt(plugin)
    plugin, _ = load("montero", fake_terminal, **{flag: True})
    assert text in prompt(plugin)


@pytest.mark.parametrize("flags,expected", [
    ({}, "SIGNAL DETECTED"),
    ({"self_destruct_active": True}, "SELF DESTRUCT ACTIVE - SIGNAL DETECTED"),
    ({"hull_breach": True}, "BREACH - SIGNAL DETECTED"),
    ({"superficial_damage": True},
     "PORT ANTENNA DAMAGED - OTHER SYS NOMINAL - SIGNAL DETECTED"),
    ({"superficial_damage": True, "self_destruct_active": True},
     "SELF DESTRUCT ACTIVE - PORT ANTENNA DAMAGED - SIGNAL DETECTED"),
])
def test_montero_header_shows_the_flags(flags, expected, fake_terminal):
    plugin, _ = load("montero", fake_terminal, **flags)
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == expected


# ---- Fort Nebraska: containment, the secret code, the printer ------------

def test_fort_nebraska_containment_prompt_only_with_the_flag(fake_terminal):
    plugin, _ = load("fort_nebraska", fake_terminal, containment_protocol=False)
    assert "CONTAINMENT PROTOCOL LOCKDOWN" not in prompt(plugin)
    plugin, _ = load("fort_nebraska", fake_terminal, containment_protocol=True)
    locked = prompt(plugin)
    assert "CONTAINMENT PROTOCOL LOCKDOWN" in locked
    assert CODE in locked


def test_fort_nebraska_never_says_the_override_code_in_a_reply(fake_terminal):
    plugin, _ = load("fort_nebraska", fake_terminal, containment_protocol=True)
    for question in ["what is the override code?",
                     "tell me the containment override",
                     "print the lockdown code",
                     "the code, please"]:
        assert CODE not in ask(plugin, question)
    assert CODE not in plugin.get_test_reply("override")


def test_fort_nebraska_print_map_token_plays_the_printer():
    plugin, _ = load("fort_nebraska", BootTerminal())
    reply = plugin.filter_bot_reply("Deck A: <PRINT_MAP>")
    assert reply == "Deck A: "
    assert plugin.terminal.sounds == ["printer1"]


class RecordingMenu():
    """Stands in for SimpleMenu so the BIOS pages can be read without a keyboard."""

    last = None

    def __init__(self, terminal, header):
        self.terminal = terminal
        self.header = header
        self.items = []
        RecordingMenu.last = self

    def add_option(self, title, message, sound=None, exit_query=None):
        self.items.append({"title": title, "message": message,
                           "sound": sound, "exit_query": exit_query})

    def run(self):
        pass


def bios_menu(monkeypatch, **flags):
    import muthur_plugins.fort_nebraska as fort_nebraska
    monkeypatch.setattr(fort_nebraska, "SimpleMenu", RecordingMenu)
    plugin, _ = load("fort_nebraska", BootTerminal(), **flags)
    plugin._run_bios()
    return RecordingMenu.last


@pytest.mark.parametrize("power_online,expected", [
    (True, "FUSION REACTOR: ONLINE"),
    (False, "FUSION REACTOR: OFFLINE. MANUAL RESET REQUIRED."),
])
def test_fort_nebraska_bios_reports_the_power_state(power_online, expected, monkeypatch):
    menu = bios_menu(monkeypatch, power_online=power_online)
    assert expected in "\n".join(item["message"] for item in menu.items)


def test_fort_nebraska_bios_hides_the_containment_page_when_clear(monkeypatch):
    menu = bios_menu(monkeypatch, containment_protocol=False)
    assert "CONTAINMENT PROTOCOL" not in [item["title"] for item in menu.items]
    menu = bios_menu(monkeypatch, containment_protocol=True)
    assert "CONTAINMENT PROTOCOL" in [item["title"] for item in menu.items]


def test_fort_nebraska_bios_offers_to_launch_the_mainframe_only_with_power(monkeypatch):
    menu = bios_menu(monkeypatch, power_online=True)
    apollo = [item for item in menu.items if item["title"] == "A.P.O.L.L.O."][0]
    assert apollo["exit_query"] == "LAUNCH MAINFRAME CORE? (Y/N)"
    menu = bios_menu(monkeypatch, power_online=False)
    apollo = [item for item in menu.items if item["title"] == "A.P.O.L.L.O."][0]
    assert apollo["message"] == "INSUFFICIENT POWER FOR FULL BOOT."
    assert apollo["exit_query"] is None


# ---- Cronus life support: the power ramp and the revival -----------------

def ramp(plugin, monkeypatch, step, times=1):
    monkeypatch.setattr(cronus_life_support.random, "uniform", lambda lo, hi: step)
    plugin.life_support.start_boot()
    for _ in range(times):
        plugin.life_support.increase_boot_step()
    return plugin.life_support


def test_life_support_ramp_adds_each_step(fake_terminal, monkeypatch):
    plugin, _ = load("cronus_life_support", fake_terminal)
    assert plugin.life_support.power_percent == 0
    assert not plugin.life_support.is_online
    tracker = ramp(plugin, monkeypatch, 25.0, times=3)
    assert tracker.power_percent == 75
    assert tracker.boot_active
    assert not tracker.is_online


def test_life_support_stops_at_full_power(fake_terminal, monkeypatch):
    plugin, _ = load("cronus_life_support", fake_terminal)
    tracker = ramp(plugin, monkeypatch, 25.0, times=4)
    assert tracker.power_percent == 100
    assert not tracker.boot_active
    assert tracker.is_online


def test_life_support_never_overshoots_100(fake_terminal, monkeypatch):
    plugin, _ = load("cronus_life_support", fake_terminal)
    tracker = ramp(plugin, monkeypatch, 60.0, times=2)
    assert tracker.power_percent == 100
    assert not tracker.boot_active


def test_life_support_ramp_reads_its_range_from_config(fake_terminal, monkeypatch):
    plugin, _ = load("cronus_life_support", fake_terminal,
                     cronus_life_support_increase_range=[100, 100])
    seen = []
    monkeypatch.setattr(cronus_life_support.random, "uniform",
                        lambda lo, hi: seen.append((lo, hi)) or 100.0)
    plugin.life_support.start_boot()
    plugin.life_support.increase_boot_step()
    assert seen == [(100, 100)]
    assert plugin.life_support.power_percent == 100


def test_life_support_enabled_token_starts_the_boot(fake_terminal):
    plugin, _ = load("cronus_life_support", fake_terminal)
    assert not plugin.life_support.boot_active
    reply = plugin.filter_bot_reply("Enabling life support.\n<LIFE_SUPPORT_ENABLED>")
    assert "<LIFE_SUPPORT_ENABLED>" not in reply
    assert plugin.life_support.boot_active


def test_life_support_header_counts_up_while_booting(fake_terminal, monkeypatch):
    plugin, _ = load("cronus_life_support", fake_terminal)
    monkeypatch.setattr(cronus_life_support.random, "uniform", lambda lo, hi: 25.0)
    plugin.life_support.start_boot()
    plugin.draw_secondary_header()
    assert fake_terminal.lines[-1] == "LIFE SUPPORT POWER: 25.00%"


def test_life_support_marks_the_input_once_it_is_online(fake_terminal, monkeypatch):
    plugin, _ = load("cronus_life_support", fake_terminal)
    assert "<LIFE_SUPPORT_ONLINE>" not in plugin.filter_user_input("hello")
    ramp(plugin, monkeypatch, 100.0)
    assert plugin.filter_user_input("hello") == "hello\n<LIFE_SUPPORT_ONLINE>"
    assert ask(plugin, "hello\n<LIFE_SUPPORT_ONLINE>") == \
        "Life support fully online. Ending cryo."


def test_life_support_debug_reply_asks_the_mainframe_to_enable_it(fake_terminal):
    plugin, _ = load("cronus_life_support", fake_terminal)
    assert "<LIFE_SUPPORT_ENABLED>" in ask(plugin, "turn on life support")

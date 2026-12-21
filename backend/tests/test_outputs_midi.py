import mido

from packs.midi import transport as midi


def test_build_note_on_message():
    msg = midi.build_message("note_on", channel=0, note=60, velocity=100)
    assert msg.type == "note_on"
    assert msg.channel == 0
    assert msg.note == 60
    assert msg.velocity == 100


def test_build_control_change_message():
    msg = midi.build_message("control_change", channel=1, control=7, value=64)
    assert msg.type == "control_change"
    assert msg.channel == 1
    assert msg.control == 7
    assert msg.value == 64


def test_get_port_is_cached(monkeypatch):
    opened = []

    class FakePort:
        closed = False

        def send(self, message):
            pass

    def fake_open_output(name):
        opened.append(name)
        return FakePort()

    monkeypatch.setattr(mido, "open_output", fake_open_output)
    midi._ports.clear()

    midi._get_port("Test Port")
    midi._get_port("Test Port")

    assert opened == ["Test Port"]


def test_send_writes_to_the_port(monkeypatch):
    sent = []

    class FakePort:
        closed = False

        def send(self, message):
            sent.append(message)

    monkeypatch.setattr(mido, "open_output", lambda name: FakePort())
    midi._ports.clear()

    message = midi.build_message("note_on", channel=0, note=1, velocity=1)
    midi.send("Test Port", message)

    assert sent == [message]


def test_check_reconnects_reopens_port_after_replug(monkeypatch):
    """BUG signalé par François : débrancher/rebrancher un appareil MIDI le
    laisse silencieusement injoignable — le port ouvert reste `closed=False`
    (rtmidi non notifié de la coupure) mais ne reçoit plus rien. Le port doit
    être fermé et rouvert dès que le nom réapparaît dans la liste système."""
    midi._input_ports.clear()
    midi._input_callbacks.clear()
    midi._last_seen_input_ports = None

    closed = []
    opened = []

    class FakePort:
        closed = False

        def poll(self):
            return None

        def close(self):
            self.closed = True
            closed.append(self)

    def fake_open_input(name):
        port = FakePort()
        opened.append((name, port))
        return port

    available = ["Test Port"]
    monkeypatch.setattr(mido, "get_input_names", lambda: list(available))
    monkeypatch.setattr(midi, "_open_input", fake_open_input)

    midi.start_listening("Test Port", lambda port, msg: None)
    first_port = midi._input_ports["Test Port"]
    assert opened == [("Test Port", first_port)]

    # Débranchement : le device disparaît de la liste système. Le port reste
    # ouvert côté rtmidi (pas de callback OS pour ça) mais ne reçoit plus rien.
    available.clear()
    midi.check_reconnects()
    assert midi._input_ports["Test Port"] is first_port  # rien à faire tant qu'il est absent

    # Rebranchement : réapparaît dans la liste -> doit être fermé et rouvert.
    available.append("Test Port")
    midi.check_reconnects()

    assert first_port.closed is True
    second_port = midi._input_ports["Test Port"]
    assert second_port is not first_port
    assert len(opened) == 2


def test_start_listening_on_ready_fires_on_open_and_reconnect_not_on_noop(monkeypatch):
    """Un `on_ready` (utilisé par `midi_dispatch` pour repasser un Launchpad en
    Programmer Mode, cf. BUG-016/DEC-31) doit être rappelé à chaque OUVERTURE
    RÉELLE du port — première écoute et réouverture après reconnexion — mais
    jamais sur un appel `start_listening` idempotent qui ne rouvre rien."""
    midi._input_ports.clear()
    midi._input_callbacks.clear()
    midi._on_ready_callbacks.clear()
    midi._last_seen_input_ports = None

    class FakePort:
        closed = False

        def poll(self):
            return None

        def close(self):
            self.closed = True

    monkeypatch.setattr(midi, "_open_input", lambda name: FakePort())
    available = ["Test Port"]
    monkeypatch.setattr(mido, "get_input_names", lambda: list(available))

    ready_calls = []
    midi.start_listening("Test Port", lambda port, msg: None, on_ready=lambda: ready_calls.append(1))
    assert len(ready_calls) == 1  # première ouverture

    midi.start_listening("Test Port", lambda port, msg: None)  # idempotent, déjà ouvert
    assert len(ready_calls) == 1  # pas de rappel

    available.clear()
    midi.check_reconnects()
    available.append("Test Port")
    midi.check_reconnects()  # réouverture après reconnexion
    assert len(ready_calls) == 2


def test_send_and_check_reconnects_are_mutually_exclusive(monkeypatch):
    # BUG-024 : plusieurs onglets Player ouverts en même temps peuvent
    # déclencher des resynchros LED concurrentes (chacune dans son propre
    # thread) pendant que `check_reconnects()` tourne aussi (toutes les 2s) —
    # rtmidi/CoreMIDI n'étant pas garanti thread-safe, tout accès doit passer
    # par le même verrou, jamais deux en même temps.
    import threading
    import time

    order: list[str] = []
    entered = threading.Event()

    class FakePort:
        closed = False

        def send(self, message):
            order.append("send-start")
            entered.set()
            time.sleep(0.05)  # laisse le temps à l'autre thread de tenter d'entrer
            order.append("send-end")

    monkeypatch.setattr(mido, "open_output", lambda name: FakePort())
    monkeypatch.setattr(mido, "get_input_names", lambda: [])
    midi._ports.clear()

    def do_send():
        midi.send("Test Port", mido.Message("note_on", note=1, velocity=1))

    t = threading.Thread(target=do_send)
    t.start()
    entered.wait(timeout=2)
    midi.check_reconnects()  # doit attendre que send() ait fini, pas s'exécuter en même temps
    order.append("check_reconnects-done")
    t.join(timeout=2)

    assert order == ["send-start", "send-end", "check_reconnects-done"]


def test_pump_coremidi_runs_without_error():
    # Appel réel (pas de mock) : no-op hors macOS, sinon un tour de boucle CoreFoundation non bloquant.
    midi.pump_coremidi()



def test_poll_loop_delivers_queued_messages_to_the_callback(monkeypatch):
    """L'écoute est en mode file (BUG-051) : le thread de lecture doit relayer chaque message
    en attente au callback enregistré, et survivre à un callback qui plante."""
    import time

    midi._input_ports.clear()
    midi._input_callbacks.clear()
    midi._on_ready_callbacks.clear()
    message = midi.build_message("note_on", channel=0, note=60, velocity=100)

    class QueuePort:
        closed = False

        def __init__(self):
            self.queue = [message, message]

        def poll(self):
            return self.queue.pop(0) if self.queue else None

        def close(self):
            self.closed = True

    monkeypatch.setattr(midi, "_open_input", lambda name: QueuePort())
    monkeypatch.setattr(mido, "get_input_names", lambda: ["Test Port"])
    received = []

    def callback(port, msg):
        received.append((port, msg))
        if len(received) == 1:
            raise RuntimeError("callback en panne")

    midi.start_listening("Test Port", callback)
    deadline = time.monotonic() + 2
    while len(received) < 2 and time.monotonic() < deadline:
        time.sleep(0.01)
    midi.stop_listening("Test Port")

    assert received == [("Test Port", message)] * 2

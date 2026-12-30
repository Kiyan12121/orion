"""Heavy libraries that load the first time they're used, not at startup (8.32).

numpy, the microphone library and the online voice cost about 45 MB between them, and on most days on a small laptop
the microphone is never touched. `np = lazy("numpy")` behaves like the module, or is None if it isn't installed."""
import importlib
import importlib.util
import platform


class _Lazy:
    def __init__(self, name):
        self.__dict__["_name"] = name

    def __getattr__(self, attr):
        return getattr(importlib.import_module(self.__dict__["_name"]), attr)

    def __repr__(self):
        return f"<{self.__dict__['_name']}, loaded when first used>"


def lazy(name):
    try:
        if name == "sounddevice" and platform.system() != "Windows":
            return importlib.import_module(name)      # needs a system library there, so find out now whether it works
        return _Lazy(name) if importlib.util.find_spec(name) else None
    except Exception:
        return None


def installed(*names):
    """Is it installed? Looks without loading: importing the wake-word library just to ask cost about 170 MB."""
    try:
        return all(importlib.util.find_spec(n) for n in names)
    except Exception:
        return False


def warm(*names):
    """Load them now, in the background, so the first word isn't delayed (used on machines with memory to spare)."""
    for n in names:
        try:
            importlib.import_module(n)
        except Exception:
            pass


def _for_the_exe_builder():     # never called: lets PyInstaller see what `lazy` will ask for
    import edge_tts, numpy, sounddevice  # noqa: F401,E401

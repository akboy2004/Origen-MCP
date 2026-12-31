"""Private test launched only by blender_ui62.mjs with factory settings."""
import os
from pathlib import Path
import sys
import traceback

import bpy

if os.environ.get("ORIGEN_DISPOSABLE_BLENDER_TEST") != "1" or bpy.data.filepath:
    raise RuntimeError("Run with the isolated test launcher.")
sys.dont_write_bytecode = True
bpy.context.preferences.view.show_splash = False
bpy.context.preferences.edit.use_global_undo = True
window = bpy.context.window
name = "OG61_KeyboardTest"


def send(key, char="", ctrl=False):
    area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
    pos = dict(x=area.x + area.width // 2, y=area.y + area.height // 2)
    window.event_simulate(type=key, value="PRESS", unicode=char, ctrl=ctrl, **pos)
    window.event_simulate(type=key, value="RELEASE", ctrl=ctrl, **pos)


def verify(visible):
    obj = bpy.data.objects.get(name)
    assert (obj is not None) == visible, "Unexpected keyboard test object state"
    if visible:
        assert abs(obj.location.x - .625) < 1e-5
    assert bpy.context.view_layer.objects.active.name == "Cube"


def search():
    send("F3")
    yield .6
    for ch in "origen apply reviewed job":
        send("SPACE" if ch == " " else ch.upper(), ch)
    yield .8
    send("RET")
    yield .7


def steps():
    verify(False)
    send("ESC")
    yield .5
    # Load and run the actual file via Blender's Text Editor operator.
    area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
    area.type = "TEXT_EDITOR"
    text = bpy.data.texts.load(str(Path(__file__).with_name("blender61.py")))
    area.spaces.active.text = text
    region = next(r for r in area.regions if r.type == "WINDOW")
    with bpy.context.temp_override(window=window, area=area, region=region):
        assert bpy.ops.text.run_script() == {"FINISHED"}
    area.type = "VIEW_3D"
    yield .6
    window.event_simulate(type="MOUSEMOVE",value="NOTHING",x=area.x+area.width//2,y=area.y+area.height//2)
    yield 1.0
    yield from search()
    verify(False)  # still awaiting editor confirmation
    send("RET")
    yield 1.0
    verify(True)
    print("BL62 F3 applied", flush=True)
    send("Z", ctrl=True)
    yield .8
    verify(False)
    print("BL62 Undo removed batch", flush=True)
    # Ctrl+Shift+Z is the default Blender redo binding.
    window.event_simulate(type="Z", value="PRESS", shift=True, ctrl=True)
    window.event_simulate(type="Z", value="RELEASE", shift=True, ctrl=True)
    yield .8
    verify(True)
    print("BL62 Redo restored batch", flush=True)


events = steps()


def tick():
    try:
        return next(events)
    except StopIteration:
        print("BL62 UI OK", flush=True)
    except Exception:
        traceback.print_exc()
    bpy.ops.wm.quit_blender()
    return None


bpy.app.timers.register(tick, first_interval=2)

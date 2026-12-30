import sys

# RunScript(script.easy.music,nowplaying), from the service when music comes by AirPlay, opens only its screen.
if sys.argv[1:2] == ["nowplaying"]:
    from resources.lib import nowplaying
    nowplaying.show()
else:
    from resources.lib import gui
    gui.run()

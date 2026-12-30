import xbmc
import xbmcgui

from resources.lib import renderer, tv_menu


# Left changed when Kodi ended with Easy Channel open.
if not xbmcgui.Window(10000).getProperty(tv_menu.RUNNING_PROPERTY):
    try:
        renderer.restore()
    except OSError as error:
        xbmc.log("Easy Channel: the video setting was not put back: %s" % error, xbmc.LOGWARNING)
tv_menu.run()

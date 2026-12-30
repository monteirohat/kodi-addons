import sys

from resources.lib import gui


# RunScript(script.easy.ai,chat) opens the conversation with the assistant alone, as the home screen of the Monteiro
# skin does.
gui.run(sys.argv[1:2] == ["chat"])

import sys


if sys.argv[1:2] == ["mcp"]:
    # A call of the AI assistant of Easy AI, see resources/lib/assistant.py.
    from resources.lib import assistant
    assistant.run(sys.argv[2] if len(sys.argv) > 2 else "")
else:
    from resources.lib import gui
    gui.run(sys.argv[1:])

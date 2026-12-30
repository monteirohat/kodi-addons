# Easy AI

Easy AI lets an AI assistant, such as Claude or ChatGPT, control Kodi when you ask it to: "pause the movie", "what is downloading?", "download the next episode of Super Wings", "put on ESPN". It is a server of the [Model Context Protocol](https://modelcontextprotocol.io) (MCP), the protocol assistants use to run tools, with tools for Kodi and for the add-ons that offer their own, as [Easy Movie](../script.m3u.movies/README.md#ai-assistant) and [Easy Channel](../script.m3u.channels/README.md#ai-assistant). Its window, in the design of Easy Channel, Easy Movie and the Monteiro skin, turns it on and shows what the assistant does.

It is off until you turn it on.

![Easy AI](resources/screenshots/screenshot-01.jpg)

## Features

- **Status**: whether the server runs, its address on your network, the private address with the secret key, hidden until you choose **Show key**, the port, how many tools the assistant has and its last call. **New key** makes another key, and **Change port** another port.
- **Tools**: every tool the assistant can use, under Kodi or the add-on that offers it. **OK** on a tool shows its name and what it does. A button chooses whether the tools of other add-ons are offered.
- **Activity**: the last 20 calls of the assistant, the latest first, with the time, how long each took, and whether it was done, failed or refused.
- **How to connect**: the steps to connect Claude Code, Claude Desktop, ChatGPT and claude.ai.
- On the left, whether the assistant is on, with its port, and the button that turns it on or off. The first time it is turned on, it makes the secret key.
- The server runs in the background, with Kodi, while it is on, and starts again by itself when the port or the key change.
- Interface in English and Brazilian Portuguese.

![The tools by add-on](resources/screenshots/screenshot-02.jpg)

## Using Easy AI

| Key | On the sections | On the right |
| --- | --- | --- |
| **Up / Down** | Move between Status, Tools, Activity and How to connect. Down after the last one reaches the button that turns the assistant on or off. | Move between tools or calls. Down after the last tool reaches the button of the tools of other add-ons. |
| **Right / OK** | Move to the section. | Show a tool, or press a button. |
| **Left** | | Return to the sections. |
| **Back** | Close Easy AI. | Return to the sections. |

The key stays hidden when you leave Status. The window reads the state of the server every 2 seconds, so a call of the assistant shows in Activity as it happens.

## With the Monteiro skin

**AI**, the last of the settings sections of the [Monteiro skin](../skin.monteiro/README.md), opens Easy AI, or offers to install it. With another skin, open **Add-ons > Program add-ons > Easy AI**.

## Installation

1. Install the **Monteiro** repository, as described in the [repository README](../README.md#installation).
2. Open **Settings > Add-ons > Install from repository > Monteiro > Program add-ons > Easy AI** and select **Install**, or select **AI** in the settings of the Monteiro skin.

## Connecting an assistant

Turn Easy AI on, open **Status** and choose **Show key**. The private address, as `http://192.168.1.20:8765/mcp/k7m2p-xq9re-...`, is what you give the assistant: its last part is the secret key. The key is made of letters and digits that cannot be taken for one another, so it can be read on the TV and typed elsewhere. Anyone who has it can control the device from your network: give it only to your assistant, and choose **New key** when you think someone else has it. The old key stops working at once, and the assistant needs the new address.

The server answers on your home network, over plain HTTP. Claude Code and Claude Desktop, on a computer of the same network, can use it as it is.

**Claude Code.** Run, with the private address:

```
claude mcp add --transport http kodi http://192.168.1.20:8765/mcp/<key>
```

Or keep the key out of the address, in a header:

```
claude mcp add --transport http kodi http://192.168.1.20:8765/mcp --header "Authorization: Bearer <key>"
```

Add `-s user` to have it in every folder. `claude mcp list` shows whether it connects. Then ask Claude, for example, "what is playing on the TV?".

**Claude Desktop.** Its connectors reach servers from the internet, so on your network it uses the server through [mcp-remote](https://www.npmjs.com/package/mcp-remote), which needs Node.js. Add this to `claude_desktop_config.json` (**Settings > Developer > Edit Config**), and restart Claude Desktop:

```json
{
  "mcpServers": {
    "kodi": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://192.168.1.20:8765/mcp/<key>", "--allow-http", "--transport", "http-only"]
    }
  }
}
```

`--allow-http` lets mcp-remote use plain HTTP, which is only fit for a network you trust.

**ChatGPT, and Claude on the web or the phone.** Their connectors reach the server from the internet, so they need it at a public HTTPS address, through a tunnel such as [Cloudflare Tunnel](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) or [Tailscale Funnel](https://tailscale.com/kb/1223/funnel), run on the device or on a computer of the same network, pointing to `http://<device>:8765`. The connector then gets `https://<tunnel address>/mcp/<key>`, as these connectors take an address, not a header. Easy AI sets up no tunnel. Before you make one, know that:

- anyone who learns the address, key included, can control your TV and its downloads from anywhere, so keep it private, and make a new key if it leaks;
- the key travels in the address, which the tunnel and the service of the assistant may keep in their logs;
- the assistant sees what the tools answer: what plays, the names of your movies, channels and downloads, and the name, IP address and drives of the device;
- the device stays reachable while the tunnel runs; stop the tunnel, or turn Easy AI off, when you do not use it.

## Tools

Kodi:

| Tool | What it does |
| --- | --- |
| `get_status` | What plays, with position, subtitles and audio, the volume, the screen, the device and its drives, and the add-ons with tools. |
| `play_pause` | Pauses or resumes what plays. |
| `stop_playback` | Stops what plays. |
| `seek` | Goes to a time, back or forward some seconds, or to a percentage. |
| `set_volume` | Sets the volume, changes it by a step, or mutes it. |
| `set_subtitles` | Turns the subtitles on or off, or chooses them by language. |
| `set_audio_language` | Chooses the audio track by language. |
| `notify` | Shows a short notification on the TV. |
| `search_library` | Searches the video library of Kodi. |
| `play_library_item` | Plays a movie or episode of the video library. |
| `list_addons` | Lists the add-ons that can be opened. |
| `open_addon` | Opens an add-on. |
| `open_screen` | Opens a screen of Kodi, as home, settings or the TV guide. |
| `press_button` | Presses a key of the remote. |
| `type_text` | Types into the keyboard open on the screen. |
| `restart_kodi` | Restarts Kodi. Refused while something plays, unless the user confirmed. |
| `reboot_device` | Restarts the device. Refused while something plays, unless the user confirmed. |

Easy Movie adds `movies_downloads`, `movies_search`, `movies_details`, `movies_sources`, `movies_download`, `movies_pause_download`, `movies_remove_download` and `movies_play`, and Easy Channel adds `channels_list` and `channels_play`, from Easy Movie 1.8.0 and Easy Channel 1.3.0 on.

There is no tool to run commands or to delete files. The paths of what plays are reduced to a file name, and web addresses to the word stream, since they may carry passwords. Easy Movie and Easy Channel give names, never the addresses of their lists, addons or sources.

## Security

- Each request carries the key, in the address (`/mcp/<key>`) or in an `Authorization: Bearer <key>` header. Others get 404 or 401. Keys are compared in constant time.
- After 10 wrong keys in a minute, the address that sent them waits a minute.
- Requests from web pages are refused, by their `Origin` header, so a page open in a browser of your network cannot reach the server, even through DNS rebinding. Only the web apps of Claude and ChatGPT may send one.
- Tools are called at most 60 times a minute.
- The server listens on every network of the device, over plain HTTP, as Kodi's own web server does. Someone who can watch the traffic of your network could read the key, so use it on a network you trust.

## Data and privacy

The settings, key included, are in `userdata/addon_data/script.easy.ai/settings.xml`, and what the window shows of the server, its state and the last calls, with the tool, the time and the result, in `state.json` next to them. Each call to an add-on writes a request and a response in `special://temp/mcp`, removed once answered. The Kodi log has a line for each call, with the tool, the result and the time it took, and never the key or the arguments. Easy AI connects to nothing by itself. The assistant you connect gets what its tools answer.

The settings can also be changed in **Add-ons > Program add-ons > Easy AI > Configure**:

| Setting | Default | What it does |
| --- | --- | --- |
| Let an AI assistant control this device | Off | Runs the server. |
| Address for the assistant | | The private address, with the key. Shown while the server runs. |
| Secret key | Made when turned on | Clear it to make a new one. A key shorter than 24 characters is replaced. |
| Port | 8765 | The port of the server, from 1024 to 65535. A port in use is reported on the TV, and tried again every 30 seconds. |
| Offer the tools of other add-ons | On | Also offers the tools of add-ons such as Easy Movie and Easy Channel. |

## Tools of other add-ons

An add-on offers tools to the assistant by declaring them, and answering them in its own script:

1. `resources/mcp.json` declares them: `{"version": 1, "tools": [...]}`. Each tool has a `name` of letters, digits, `_` and `-`, unique among all tools, so prefix it with the add-on, a `title`, a `description` for the assistant, an `inputSchema`, the JSON Schema of its arguments, of type `object`, and may have `annotations`, as `{"readOnlyHint": true}`, and a `timeout` in seconds, 30 when not given and at most 300.
2. For each call, Easy AI checks the arguments against the schema, writes a request file, `{"version": 1, "tool": "<name>", "arguments": {...}, "response": "<path>"}`, and runs `RunScript(<add-on id>,mcp,<request file>)`.
3. The script of the add-on, when its first argument is `mcp`, reads the request and writes the response file, next to the request, by writing another file and renaming it: `{"result": <text or any JSON value>}`, or `{"error": "<message for the assistant>"}`. It may go on after that, as to play a video.

Only enabled add-ons are asked. A declaration that cannot be read, or a tool whose name is taken, is left out, and the log says why. Easy AI lists the tools under the name of the add-on and the `title` of each. See `resources/lib/assistant.py` in Easy Movie and Easy Channel.

## Development

| Path | Purpose |
| --- | --- |
| `default.py` | Opens the window. |
| `service.py` | Starts the background service. |
| `resources/lib/gui.py` | The window: the sections, the switch, the key, the port, the tools and the last calls. |
| `resources/lib/server.py` | Runs the server while it is on, restarts it when the port or the key change, and keeps the address in the settings and the state in `state.json`. |
| `resources/lib/state.py` | Reads and writes `state.json`, shared by the service and the window. |
| `resources/lib/mcp.py` | The MCP server over HTTP, written for this add-on: requests, keys, origins, limits, and the protocol, from version 2025-03-26 to 2026-07-28. Does not import Kodi modules. |
| `resources/lib/kodi_tools.py` | The tools of Kodi, through its JSON-RPC API. |
| `resources/lib/addon_tools.py` | The tools of other add-ons, and the contract above. |
| `resources/skins/default/1080i/script-easy-ai-main.xml` | The window, generated by `tools/generate_easy_ai_skin.py`. |

The icon, fanart, header mark and the sparkles of the window are drawn by `tools/generate_easy_ai_art.py`, which needs Pillow and the [Inter](https://rsms.me/inter/) font. Pass the folder that holds `Inter-Bold.ttf` and `Inter-Medium.ttf` as its argument. The window is generated by running `python3 generate_easy_ai_skin.py` in `tools`.

## License

MIT. See [LICENSE](LICENSE).

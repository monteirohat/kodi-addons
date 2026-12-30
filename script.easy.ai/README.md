# Easy AI

Easy AI lets an AI assistant, such as Claude or ChatGPT, control Kodi when you ask it to: "pause the movie", "what is downloading?", "download the next episode of Super Wings", "put on ESPN". It is a server of the [Model Context Protocol](https://modelcontextprotocol.io) (MCP), the protocol assistants use to run tools, with tools for Kodi and for the add-ons that offer their own, as [Easy Movie](../script.m3u.movies/README.md#ai-assistant) and [Easy Channel](../script.m3u.channels/README.md#ai-assistant). Its window, in the design of Easy Channel, Easy Movie and the Monteiro skin, turns it on and shows what the assistant does.

From 1.1.0 the assistant can also live on the TV itself: Easy AI installs Claude Code, Codex or Antigravity, the programs that Anthropic, OpenAI and Google make for their assistants, signs them in to your own Claude, ChatGPT or Google account with a QR code, and lets you ask them with the remote, or by voice from an iPhone, with Siri. There is no API key and no API cost: each answer goes through your account with the maker, under its terms, as when you use that program on a computer.

It is off until you turn it on.

![Easy AI](resources/screenshots/screenshot-01.jpg)

## Features

- **Assistant**: the conversation with the assistant of the TV, with what you asked, each step it takes, in short words, as "Looks at the TV" or "Moves through the video", with a mark when it is done or failed, and its answers. **Ask** opens the keyboard of Kodi, **Stop** stops an answer, **New chat** starts another conversation, and the last button chooses the assistant. Questions asked with Siri show here too, marked Siri. **OK** on a line shows it whole. When the answer to what you typed ends, the keyboard opens again by itself, with the answer in it, so you can reply at once.
- **The conversation alone**: the same conversation and buttons across the whole screen, without the sections, which **Assistant** on the home screen of the Monteiro skin opens.
- **AI assistants**: Claude Code, Codex and Antigravity, each with its maker, the account it needs, and its state: Install, Downloading, Sign in, Ready or In use. **OK** installs one, signs it in, or makes it the one you ask. **Update** looks for a newer version, **Sign out** signs it out, and **Check again** reads their state again.
- **Siri**: how to ask the TV by voice from an iPhone, and **Set up Siri**, which shows a QR code for the iPhone.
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
| **Up / Down** | Move between Assistant, AI assistants, Siri, Status, Tools, Activity and How to connect. Down after the last one reaches the button that turns the assistant on or off. | Move between the lines of the conversation, assistants, tools or calls. Down after the last one reaches the buttons. |
| **Right / OK** | Move to the section. | Show a line or a tool, open an assistant, or press a button. |
| **Left** | | Return to the sections. |
| **Back** | Close Easy AI. | Return to the sections. |

The key stays hidden when you leave Status. The window reads the state of the server every 2 seconds, so a call of the assistant shows in Activity as it happens, and the conversation twice a second, so its steps show as they come. While the last line of the conversation is selected, it follows what comes; move up to read and it stays where you are.

The conversation alone opens at its end, on **Ask**. **Up** and **Down** move between the lines and the buttons, **OK** shows a line or presses a button, and **Back** closes it. When there is no assistant ready, **Ask** offers **Open AI assistants**, which opens Easy AI on AI assistants, and choosing an assistant that is not signed in opens it there to sign in; closing Easy AI then comes back to the conversation.

## With the Monteiro skin

**AI**, the last of the settings sections of the [Monteiro skin](../skin.monteiro/README.md), opens Easy AI, or offers to install it. **Assistant**, on the home screen, after **Add-ons**, opens the conversation alone, and shows only while Easy AI is installed. With another skin, open **Add-ons > Program add-ons > Easy AI**, or run `RunScript(script.easy.ai,chat)`, as from a favourite or a key of the remote, for the conversation alone.

## Installation

1. Install the **Monteiro** repository, as described in the [repository README](../README.md#installation).
2. Open **Settings > Add-ons > Install from repository > Monteiro > Program add-ons > Easy AI** and select **Install**, or select **AI** in the settings of the Monteiro skin.

## The assistant on the TV

The assistants run on the device, as programs of their makers, and use the tools of Easy AI as an assistant on a computer does. They need Easy AI on, and the device on the internet.

| Assistant | Maker | Account | Program | Download | Installed |
| --- | --- | --- | --- | --- | --- |
| Claude Code | Anthropic | Claude | `claude` | about 335 MB | about 335 MB |
| Codex | OpenAI | ChatGPT | `codex` | about 125 MB | about 300 MB |
| Antigravity | Google | Google | `agy` | about 120 MB | about 340 MB |

Each is a free download, and using it goes through your account with its maker, under its terms. Some plans include it and some do not, and each has its limits: the maker's page says which ([claude.com/pricing](https://claude.com/pricing), [chatgpt.com/pricing](https://chatgpt.com/pricing), [antigravity.google](https://antigravity.google)). Easy AI uses no API key and pays for nothing.

**Install.** Open **AI assistants** and press **OK** on one. Easy AI downloads the program from its maker, as its own installer would, with the progress on the TV, checks it against the checksum its maker publishes (SHA-256 for Claude Code and Codex, SHA-512 for Antigravity), and puts it in `~/.local/bin`, `/storage/.local/bin` on LibreELEC. It asks for at least 1 GB free. A download that does not match is removed and nothing changes. It needs Linux on an ARM64 or x86-64 processor, and Antigravity also needs glibc; the makers' install scripts need a full bash, which LibreELEC does not have, so Easy AI does not use them. The assistants never update by themselves: **Update** looks for a newer version and installs it.

**Sign in.** Press **OK** on an installed assistant. The TV shows a QR code and a short address, as `http://192.168.1.20:8765/signin/k7m2pxq9`:

1. Scan the QR code with the camera of a phone, or open the address on a phone or computer of the same network. The page is in the language of Kodi.
2. Choose the button of the page, which opens the sign-in of the maker, and sign in with your account.
3. Claude and Google then show a code: copy it, paste it in the page of Easy AI and choose **Send**. Or choose **Type the code** on the TV to type it with the remote. For Codex, the TV and the page show a code to type on the page of OpenAI instead.
4. The TV says when you are signed in, and the page too.

The address works on the first device that opens it, for ten minutes, and the sign-in stops then. Easy AI runs the program's own sign-in and gives it the code, and the program keeps the sign-in in its own folder, as `~/.claude`, `~/.codex` or `~/.gemini`: Easy AI never reads it. **Sign out** runs the program's own sign-out.

**Ask.** Open **Assistant** and choose **Ask**: type what you want with the keyboard of Kodi. The steps and the answer show as they come, and the next question goes on with the conversation, until **New chat**. When Easy AI is off, **Ask** offers to turn it on.

**Reply.** When the answer ends, the keyboard opens again by itself, with the answer in it: with the Monteiro skin, the name of the assistant and the whole answer above the keys, scrolling when it is long; with other skins, the answer as the heading of the keyboard. Type your reply, or press **Back** to read the conversation, with **Ask** selected. It opens again only for what you typed, in **Assistant** or the conversation alone, while it is on the screen: not after a question by Siri, after **Stop** or **New chat**, after an error, as when Easy AI is off or the assistant is not signed in, nor when another window, a dialog or the screensaver is over it, as the video the assistant played. Something typed while a question by Siri is being answered waits in the next keyboard.

What the assistant can do:

- It reaches Kodi only through the tools of Easy AI, listed in **Tools**, under the name `kodi`. It is started without any other tool: Claude Code with `--tools ""` and only `mcp__kodi` allowed; Codex in a read-only sandbox, without its shell, browser, computer use, pictures, plugins, apps or web search; Antigravity in its sandbox, denied commands, writing files and the web. It runs in a folder of its own in the profile, not where your files are.
- It is told that it runs on a TV, to answer in the language of Kodi, in a few short sentences, and to ask before stopping what plays, removing a download or restarting.
- An answer stops after 10 minutes, or when you choose **Stop**. One question is answered at a time.

## Asking with Siri

A shortcut of the Shortcuts app on an iPhone sends what you say to the assistant of the TV, which does it, and Siri reads the answer. It needs Easy AI on, an assistant ready in **AI assistants**, and the iPhone on the network of the TV.

1. In **Siri**, choose **Set up Siri**. The TV shows a QR code of a page, never the key.
2. Scan it with the camera of the iPhone. The page, in the language of Kodi, has the address of the TV for questions, with the key, as `http://192.168.1.20:8765/ask/<key>`, with a **Copy** button, and an **Add shortcut** button. It opens on one device only, for ten minutes, and closes when you close it on the TV.
3. Tap **Copy**, then **Add shortcut**. The Shortcuts app opens the shortcut **TV** and asks for the address of the TV: paste it, and tap **Add Shortcut**. The shortcut is signed for anyone, so it adds on any iPhone, of any Apple account, with no setting to change. It comes in the language of the iPhone; the page has it in English and in Portuguese too, for Siri in another language.
4. Say "Hey Siri, TV", then what you want, as "pause the movie".

For another iPhone, choose **Set up Siri** again: each page opens on one device. The shortcut asks what you want, sends it to the address as a form, and has Siri read the answer, so it can also be made by hand, with **Ask for Input**, **Get Contents of URL** (the address, **Method** POST, **Request Body** Form, with a field `text`) and **Show Result**.

The TV shows what was asked in a notification, then the answer, and both stay in **Assistant**, in the same conversation, marked Siri.

`/ask` takes the question as JSON, `{"text": "pause the movie"}`, as a form, `text=pause+the+movie`, or as the body itself, in plain text, and answers in plain text, without Markdown, made to be read aloud. It needs the key, as `/mcp` does, in the header or in the address, `/ask/<key>`. From a computer:

```
curl -H "Authorization: Bearer <key>" -H "Content-Type: text/plain" --data-binary "what is playing?" http://192.168.1.20:8765/ask
```

A question that comes while another is being answered waits for it, up to 5 minutes. The answer of the assistant can take from a few seconds to a minute.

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
- `/ask` needs the key as `/mcp` does, and counts wrong keys the same way.
- The pages of the sign-in and of Siri are at addresses of 8 random letters, made for each, which work for ten minutes, on the first device that opens them, only when asked by the IP address of the device, so not through DNS rebinding. A wrong address counts as a wrong key. A code sent by the page must come from the page itself, by its `Origin`. They are never cached, send no referrer to other sites, and run only their own script.
- The key never shows on the TV for Siri: the QR code has the address of the page, and only that page shows the key.
- The log never has the key, the addresses of these pages, the links of the sign-in or the codes.
- The server listens on every network of the device, over plain HTTP, as Kodi's own web server does. Someone who can watch the traffic of your network could read the key, so use it on a network you trust.

## Data and privacy

The settings, key included, are in `userdata/addon_data/script.easy.ai/settings.xml`, and what the window shows of the server, its state and the last calls, with the tool, the time and the result, in `state.json` next to them. Each call to an add-on writes a request and a response in `special://temp/mcp`, removed once answered. The service keeps the state of the assistants in `assistants.json` and the conversation, the last 150 lines, with how its last message ended and its answer, in `chat.json`; the window asks it to do things through small files in `commands`; the QR codes are in `qr`, and each assistant runs in `assistant/<assistant>`, all in the same folder. The programs keep their own sign-in and history in their folders of the home folder. While the keyboard waits for a reply, the answer is also in a property of the home screen of Kodi, `EasyAI.Reply`, for the skin, and is removed when the keyboard closes. The Kodi log has a line for each call, with the tool, the result and the time it took, and never the key or the arguments. Easy AI connects to nothing by itself, except, when you choose so in **AI assistants**, the download pages of the makers, to install or update an assistant. The assistant you connect, or the one on the TV, gets what its tools answer, and the assistant on the TV sends what you ask, and what the tools answer, to its maker, as any assistant does.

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
| `default.py` | Opens the window, or, with the argument `chat`, the conversation alone. |
| `service.py` | Starts the background service. |
| `resources/lib/gui.py` | The window: the sections, the switch, the key, the port, the tools, the last calls, the conversation, the assistants and Siri. The conversation alone, and the keyboard that opens again after an answer. |
| `resources/lib/server.py` | Runs the server while it is on, restarts it when the port or the key change, and keeps the address in the settings and the state in `state.json`. Runs the assistants of the TV beside it. |
| `resources/lib/assistants.py` | The assistants of the service: their state, the commands of the window, the sign-ins and their pages, the conversation, `/ask` and the page of Siri. Does not import Kodi modules. |
| `resources/lib/agents.py` | How Claude Code, Codex and Antigravity are started, as in Broidy, and what their output says. Does not import Kodi modules. |
| `resources/lib/install.py` | Downloads and installs the programs, checking their checksums. |
| `resources/lib/login.py` | Runs the sign-in of a program in a terminal of its own and reads its link and code. |
| `resources/lib/page.py` | The pages of the sign-in and of Siri, and the QR codes, as PNG. |
| `resources/shortcuts/<language>/TV.shortcut` | The shortcut of Siri, in English and in Portuguese, written and signed for anyone by `tools/generate_easy_ai_shortcut.py` on a Mac. Its signature lasts about two years, so it is signed again before then. |
| `resources/lib/qrcodegen.py` | The [QR Code generator library](https://www.nayuki.io/page/qr-code-generator-library) of Project Nayuki, version 1.8.0, unchanged, under the MIT license. |
| `resources/lib/state.py` | Reads and writes `state.json`, shared by the service and the window, reads what the service writes of the assistants, and sends it the commands of the window. |
| `resources/lib/mcp.py` | The MCP server over HTTP, written for this add-on: requests, keys, origins, limits, and the protocol, from version 2025-03-26 to 2026-07-28. Does not import Kodi modules. |
| `resources/lib/kodi_tools.py` | The tools of Kodi, through its JSON-RPC API. |
| `resources/lib/addon_tools.py` | The tools of other add-ons, and the contract above. |
| `resources/skins/default/1080i/script-easy-ai-main.xml` | The window, generated by `tools/generate_easy_ai_skin.py`. |
| `resources/skins/default/1080i/script-easy-ai-chat.xml` | The conversation alone, generated by the same script. |

The icon, fanart, header mark and the sparkles of the window are drawn by `tools/generate_easy_ai_art.py`, which needs Pillow and the [Inter](https://rsms.me/inter/) font. Pass the folder that holds `Inter-Bold.ttf` and `Inter-Medium.ttf` as its argument. The windows are generated by running `python3 generate_easy_ai_skin.py` in `tools`.

## License

MIT. See [LICENSE](LICENSE). `resources/lib/qrcodegen.py` is Copyright (c) Project Nayuki, under the MIT license written at its top.

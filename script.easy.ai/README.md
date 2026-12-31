# Easy AI

Easy AI lets an AI assistant, such as Claude or ChatGPT, control Kodi when you ask it to: "pause the movie", "what is downloading?", "download the next episode of Super Wings", "put on ESPN". It is a server of the [Model Context Protocol](https://modelcontextprotocol.io) (MCP), the protocol assistants use to run tools, with tools for Kodi and for the add-ons that offer their own, as [Easy Movie](../script.m3u.movies/README.md#ai-assistant), [Easy Channel](../script.m3u.channels/README.md#ai-assistant), [Easy Weather](../script.easy.weather/README.md#ai-assistant) and [Easy Network](../script.easy.network/README.md#ai-assistant). Its window, in the design of Easy Channel, Easy Movie and the Monteiro skin, turns it on and shows what the assistant does.

From 1.1.0 the assistant can also live on the TV itself: Easy AI installs Claude Code, Codex or Antigravity, the programs that Anthropic, OpenAI and Google make for their assistants, signs them in to your own Claude, ChatGPT or Google account with a QR code, and lets you ask them with the remote, or by voice from an iPhone, with Siri. From 1.2.0 the same conversation also opens on a phone, from a QR code, to speak or type one message after another. There is no API key and no API cost: each answer goes through your account with the maker, under its terms, as when you use that program on a computer.

It is off until you turn it on.

![Easy AI](resources/screenshots/screenshot-01.jpg)

## Features

- **Assistant**: the conversation with the assistant of the TV, with what you asked, each step it takes, in short words, as "Looks at the TV" or "Moves through the video", with a mark when it is done or failed, and its answers. **Ask** opens the keyboard of Kodi, **Stop** stops an answer, **New chat** starts another conversation, the next button chooses the assistant, and **Phone** shows a QR code that opens the same conversation on a phone. Questions asked with Siri or on the phone show here too, marked Siri or Phone. **OK** on a line shows it whole. When the answer to what you typed ends, the keyboard opens again by itself, with the answer in it, so you can reply at once.
- **The conversation alone**: the same conversation and buttons across the whole screen, without the sections, which **Assistant** on the home screen of the Monteiro skin opens.
- **AI assistants**: Claude Code, Codex and Antigravity, each with its maker, the account it needs, and its state: Install, Downloading, Sign in, Ready or In use. **OK** installs one, signs it in, or makes it the one you ask. **Update** looks for a newer version, **Sign out** signs it out, and **Check again** reads their state again.
- **Siri**: how to ask the TV by voice from an iPhone, and **Set up Siri**, which shows a QR code for the iPhone. To keep talking, it points to **Phone**.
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

**Install.** Open **AI assistants** and press **OK** on one. Easy AI downloads the program from its maker, as its own installer would, with the progress on the TV, checks it against the checksum its maker publishes (SHA-256 for Claude Code and Codex, SHA-512 for Antigravity), and puts it in `~/.local/bin`, `/storage/.local/bin` on LibreELEC. Codex from 0.180 runs its tools through a second program of the same release, `codex-code-mode-host`, which Easy AI downloads and checks with it; without it Codex answers but cannot use any tool, so **Update** installs it for a Codex installed by Easy AI 1.2.0 or before, even when Codex is up to date. It asks for at least 1 GB free. A download that does not match is removed and nothing changes. It needs Linux on an ARM64 or x86-64 processor, and Antigravity also needs glibc; the makers' install scripts need a full bash, which LibreELEC does not have, so Easy AI does not use them. The assistants never update by themselves: **Update** looks for a newer version and installs it.

**Sign in.** Press **OK** on an installed assistant. The TV shows a QR code and a short address, as `http://192.168.1.20:8765/signin/k7m2pxq9`:

1. Scan the QR code with the camera of a phone, or open the address on a phone or computer of the same network. The page is in the language of Kodi.
2. Choose the button of the page, which opens the sign-in of the maker, and sign in with your account.
3. Claude and Google then show a code: copy it, paste it in the page of Easy AI and choose **Send**. Or choose **Type the code** on the TV to type it with the remote. For Codex, the TV and the page show a code to type on the page of OpenAI instead.
4. The TV says when you are signed in, and the page too.

The address works on the first device that opens it, for ten minutes, and the sign-in stops then. Easy AI runs the program's own sign-in and gives it the code, and the program keeps the sign-in in its own folder, as `~/.claude`, `~/.codex` or `~/.gemini`: Easy AI never reads it. **Sign out** runs the program's own sign-out.

**Ask.** Open **Assistant** and choose **Ask**: type what you want with the keyboard of Kodi. The steps and the answer show as they come, and the next question goes on with the conversation, until **New chat**. When Easy AI is off, **Ask** offers to turn it on.

**Reply.** When the answer ends, the keyboard opens again by itself, with the answer in it: with the Monteiro skin, the name of the assistant and the whole answer above the keys, scrolling when it is long; with other skins, the answer as the heading of the keyboard. Type your reply, or press **Back** to read the conversation, with **Ask** selected. It opens again only for what you typed, in **Assistant** or the conversation alone, while it is on the screen: not after a question by Siri or on the phone, after **Stop** or **New chat**, after an error, as when Easy AI is off or the assistant is not signed in, nor when another window, a dialog, the screensaver or the QR code of **Phone** is over it, as the video the assistant played. Something typed while a question by Siri or the phone is being answered waits in the next keyboard.

What the assistant can do:

- It reaches Kodi only through the tools of Easy AI, listed in **Tools**, under the name `kodi`. It is started without any other tool: Claude Code with `--tools ""` and only `mcp__kodi` allowed; Codex in a read-only sandbox, without its shell, browser, computer use, pictures, plugins, apps or web search; Antigravity in its sandbox, denied commands, writing files and the web. It runs in a folder of its own in the profile, not where your files are.
- It is told that it runs on a TV, to answer in the language of Kodi, in a few short sentences, to call only the tools a request needs, as the person waits, and to ask before stopping what plays, removing a download or restarting. Claude Code runs with low effort, as what is asked of a TV takes a tool or two.
- An answer stops after 10 minutes, or when you choose **Stop**. One question is answered at a time.

## Asking with Siri

A shortcut of the Shortcuts app on an iPhone sends what you say to the assistant of the TV, which does it, and Siri reads the answer. It needs Easy AI on, an assistant ready in **AI assistants**, and the iPhone on the network of the TV.

1. In **Siri**, choose **Set up Siri**. The TV shows a QR code of a page, never the key.
2. Scan it with the camera of the iPhone. The page, in the language of Kodi, has the address of the TV for questions, with the key, as `http://192.168.1.20:8765/ask/<key>`, with a **Copy** button, and an **Add shortcut** button. It opens on one device only, for ten minutes, and closes when you close it on the TV.
3. Tap **Copy**, then **Add shortcut**. The Shortcuts app opens the shortcut **TV** and asks for the address of the TV: paste it, and tap **Add Shortcut**. The shortcut is signed for anyone, so it adds on any iPhone, of any Apple account, with no setting to change. It comes in the language of the iPhone; the page has it in English and in Portuguese too, for Siri in another language.
4. Say "Hey Siri, TV", then what you want, as "pause the movie". After each answer Siri asks "Anything else?" and listens again, so you can go on, as "now go to the CNN channel", without "Hey Siri" again. Say "no", "stop" or "thanks" to end.

For another iPhone, choose **Set up Siri** again: each page opens on one device. The shortcut asks what you want, sends it to the address as a form, and has Siri read the answer, so it can also be made by hand, with **Ask for Input**, **Get Contents of URL** (the address, **Method** POST, **Request Body** Form, with a field `text`) and **Show Result**.

The TV shows what was asked in a notification, then the answer, and both stay in **Assistant**, in the same conversation, marked Siri.

`/ask` takes the question as JSON, `{"text": "pause the movie"}`, as a form, `text=pause+the+movie`, or as the body itself, in plain text, and answers in plain text, without Markdown, made to be read aloud. It needs the key, as `/mcp` does, in the header or in the address, `/ask/<key>`. From a computer:

```
curl -H "Authorization: Bearer <key>" -H "Content-Type: text/plain" --data-binary "what is playing?" http://192.168.1.20:8765/ask
```

A question that comes while another is being answered waits for it, up to 5 minutes. The answer of the assistant can take from a few seconds to a minute.

## Talking from a phone

Siri takes one request at a time, and each one starts again with "Hey Siri, TV". To keep talking, open the conversation on a phone: the same conversation as **Assistant**, on a page of the TV, where you speak, type or dictate, and see each step and the answer as they come. It works in Safari on an iPhone and in Chrome on Android, on the network of the TV, and needs Easy AI on and an assistant ready in **AI assistants**: the page asks the one the TV asks, as it is signed in there, and never sets up another.

1. In **Assistant**, or the conversation alone, choose **Phone**. The TV shows a QR code of a page, never the key.
2. Scan it with the camera of the phone. The first time, the page asks to install the certificate of the TV, so the conversation opens on a secure connection, where you can talk with it by voice (see below); a phone that has it goes straight on. The page then sends the phone on to the conversation, at an address with the key, as `https://192.168.1.20:8766/phone/<key>`, and the TV goes back to the conversation. The QR code works on the first phone that opens it, for ten minutes, and closes with **Close** or the window.
3. Tap the button with the sound wave, next to the field, and say what you want, one command after another (see below). Or type what you want and tap **Send**, or the send key of the keyboard. The field keeps the focus, so the keyboard stays up for the next message.

Add the page to the Home Screen, as it says the first time (**Share > Add to Home Screen** on the iPhone; the menu of Chrome, then **Add to Home screen**, on Android), or keep it as a bookmark: it opens again without the QR code until the key changes. On the iPhone it opens on its own, as an app, with the icon of Easy AI.

What is asked on the phone goes to the same conversation, one message at a time, and **Assistant** on the TV shows it, marked Phone, with its steps and answer; the page shows what was asked on the TV and with Siri too, marked so. While the assistant answers, **Send** becomes **Stop**, and what you type meanwhile waits in the field. The speaker button reads aloud the answers to what you ask on the phone, in the language of Kodi; iOS lets a page speak only after a tap, so tap it once on each visit. The TV shows no notification of what is asked on the phone, and its keyboard does not open after an answer to it.

**Talking by voice.** The button with the sound wave opens a calm screen over the conversation, with a large circle that shows what happens: small and dim with **One moment…** while the microphone of the phone starts, which can take a moment on an iPhone, so wait for **Listening…** to speak; it breathes while it listens (**Listening…**), and grows and pulses when it hears you, with what you say under it as you speak. When you stop speaking for a little over a second, what you said goes to the TV, as a message of the phone, with the assistant asked to answer in a sentence or two, saying the result and not the steps.

**Commands only, by default.** The page never speaks: it listens again at once after each command, so you give one command after another without waiting for the answers. While the TV works on the last command, the screen says **The TV is working on your last command…**, with its last step, and a ring shows around the circle; the answer shows under the circle when it comes, in large letters, the last one replacing the one before. A command said while the TV still works waits, shown as **Waiting to send:** and the command, and goes as soon as the TV is free, in the order said, as the TV takes one message at a time. There is no sound at all: after a page spoke, an iPhone may start the microphone without its sound for a while, about 20 seconds, which is why this mode reads nothing.

**Read answers.** The switch at the top of that screen has the answers read aloud, as in the voice mode of ChatGPT; the phone keeps the choice. Then it takes turns: the circle turns while the assistant works (**Thinking…**), with its last step, pulses while it reads the answer aloud (**Answering…**), with the answer in small letters, and listens again when the answer ends. With it on, the iPhone may need a moment or a tap before it listens again, as the screen says: when the microphone starts at once, as it does without sound, or soon after an answer was read, and hears no word for 4 seconds, the page starts it once more, and if that fails too, the circle says **The microphone did not start. Tap to talk.** Tap it after a moment.

- Tap the circle while it speaks to interrupt it and speak at once; tap it while it listens to send what you said without waiting.
- Say only "stop", "no", "thanks", "bye", "that's all" or "done", or in Portuguese "para", "não", "obrigado", "tchau", "só isso" or "pronto", as with the shortcut of Siri, and it closes, saying goodbye only when it reads the answers. **End** closes it at any time; a command still waiting stays in the field, to send.
- In commands only, it listens on, session after session, and when it hears no word for about a minute, the circle grows dim with **Tap to talk**: tap it to go on. Reading the answers, it does so when it hears nothing for about 8 seconds, twice. When the page is left or the screen turns off, it stops listening and speaking, and waits for a tap too; an answer it was waiting for to read is read when the page shows again.
- When the TV is busy with another question, as one asked on the TV or with Siri, it says so and sends yours when the TV is free. Without connection with the TV it says so, and a tap tries again, with the commands still waiting.
- While it is open the screen stays on, where the browser lets a page keep it on.
- iOS may not let a page listen again without a tap: when the microphone does not start without one, or stops at once twice in a row, the circle asks for a tap at each turn, **Tap to talk**, while the page is open, and the rest works the same.

**The voice.** With **Read answers**, the answers are read by the speech synthesis of the phone, at no cost, with its best voice for the language of Kodi: a Premium voice, then an Enhanced one, then the one of the system. The voices that come with an iPhone are the compact ones; for a more natural one, download it in **Settings > Accessibility > Spoken Content > Voices**, then the language, as Portuguese (Brazil), and a voice marked Enhanced or Premium. The page uses it the next time it opens. The speed is the normal one of the phone.

Each turn is a single session of the speech recognition of the browser, which ends when you pause, so no word is lost while a new one starts. To see why a phone misses a voice, the page sends the TV what the recognition and the speech did, by name, with the time of each and how many words, never the words or the key: when voice mode ends, and every 30 seconds while it is open. The TV keeps the last of it in `voice-trace.jsonl` in the folder of the add-on, at most 200 KB, the oldest dropped: whether the answers are read (`open`, and `read` when the switch changes), start of the recognition and how it began (a tap, the button, or by itself), when the microphone started (`audiostart`), heard a sound or speech, each change of the words heard, as a count, the pause that sent them, errors by their code, the end, a command waiting (`queue`, with how many wait), the message sent, with how many still wait, an answer shown (`answer`), a minute without words (`idle`), the word to stop (`bye`), and the answer read, with the kind of voice that read it, Premium, Enhanced or the one of the system, never its name. Reading the answers: when the speech was cut short (`cancel`), the silent word that lets the page speak (`prime`), the wait after the speech (`settle`), how long after the page spoke the recognition started (`since`), a microphone that started too quickly or soon after the page spoke (`suspect`) and heard nothing (`dead`), the new try (`retry`) and the request for a tap (`mic-failed`).

The answers are read aloud in voice mode only with **Read answers**, whatever the speaker button says, which is for what you type. The button shows only on HTTPS, where the browser offers speech recognition; on HTTP, or when the browser cannot hear, the microphone of the keyboard dictates into the field, as before, and if you refuse the microphone the button goes for good on that phone, until the data of the site is cleared.

The page asks the TV for the conversation every second while the assistant answers, and every two seconds otherwise, only while it is on the screen, and gets the conversation again only when it changed. A message is taken at once and answered in the background, so no request waits on the phone. When the key changes, the page says its address no longer works: choose **Phone** on the TV again.

### The certificate of the TV

Browsers let a page hear only on a secure connection, HTTPS: Safari offers no speech recognition elsewhere from iOS 26, and Chrome refuses the microphone. No public authority gives a certificate to an address of a home network, so the TV makes its own, with the `openssl` command of the system, the first time it is needed: a certificate authority of the TV, named **Easy AI TV** and 4 letters, which each phone installs once, and the certificate of the server, signed by it for the address of the TV. The pages of the phone are then also served with HTTPS, on the port after the port of the server, 8766, or the next free one; the HTTP port works as before, for `/mcp`, `/ask` and the other pages. Without `openssl`, as on some systems other than LibreELEC, or at an address outside the ranges of home networks, there is no HTTPS, and the QR code opens the conversation on HTTP, as before.

On an iPhone, in Safari:

1. Scan the QR code of **Phone**. The page says **Install the certificate of the TV**. Tap **Install**, then **Allow** when Safari asks to download a configuration profile, and **Close**.
2. Open **Settings > General > VPN & Device Management**, tap **Easy AI TV** under **Downloaded Profile**, then **Install**, your passcode, **Install** and **Install** again, and **Done**. Do it within a few minutes: iOS forgets a profile not installed.
3. Open **Settings > General > About > Certificate Trust Settings**, turn on **Easy AI TV** under **Enable Full Trust for Root Certificates**, and tap **Continue**.
4. Come back to Safari: the page goes on by itself, or tap **Continue**. The conversation opens on HTTPS, with the button with the sound wave. The first time you tap it, Safari asks to use the microphone and speech recognition: allow it.

On Android, in Chrome: tap **Download**, then open **Settings > Security > Encryption & credentials > Install a certificate > CA certificate**, choose `easy-ai-tv.cer`, and come back to the page. The names vary a little from phone to phone.

The page names these settings in the language of the phone, which may not be the one of the TV, in English and in Portuguese. **Go on without the certificate** opens the conversation on HTTP, as before: there the button to talk by voice does not show, as browsers hear only on HTTPS, and the dictation of the keyboard works on any phone. If you added the page to the Home Screen before installing the certificate, remove it, open the conversation again from **Phone**, and add it again: the new one opens on HTTPS. A new address of the TV needs nothing on the phone: the TV makes the certificate of the server again for it, with the same authority. Easy AI records and transcribes nothing itself: the speech recognition of the browser does, as with the dictation of the keyboard.

To remove the certificate, delete the profile **Easy AI TV** in **VPN & Device Management** on the iPhone, or the certificate in **Encryption & credentials > User credentials** on Android.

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

Easy Movie adds `movies_downloads`, `movies_search`, `movies_details`, `movies_sources`, `movies_download`, `movies_pause_download`, `movies_remove_download` and `movies_play`, and Easy Channel adds `channels_list` and `channels_play`, from Easy Movie 1.8.0 and Easy Channel 1.3.0 on. Easy Weather adds `weather_now`, `weather_forecast` and `weather_open`, from Easy Weather 1.2.0 on, and Easy Network adds `network_devices`, `network_scan` and `network_open`.

There is no tool to run commands or to delete files. The paths of what plays are reduced to a file name, and web addresses to the word stream, since they may carry passwords. Easy Movie and Easy Channel give names, never the addresses of their lists, addons or sources.

## Security

- Each request carries the key, in the address (`/mcp/<key>`) or in an `Authorization: Bearer <key>` header. Others get 404 or 401. Keys are compared in constant time.
- After 10 wrong keys in a minute, the address that sent them waits a minute.
- Requests from web pages are refused, by their `Origin` header, so a page open in a browser of your network cannot reach the server, even through DNS rebinding. Only the web apps of Claude and ChatGPT may send one.
- Tools are called at most 60 times a minute.
- `/ask` needs the key as `/mcp` does, and counts wrong keys the same way.
- The pages of the sign-in and of Siri are at addresses of 8 random letters, made for each, which work for ten minutes, on the first device that opens them, only when asked by the IP address of the device, so not through DNS rebinding. A wrong address counts as a wrong key. A code sent by the page must come from the page itself, by its `Origin`. They are never cached, send no referrer to other sites, and run only their own script.
- The key never shows on the TV for Siri: the QR code has the address of the page, and only that page shows the key.
- The key never shows on the TV for the phone either. The QR code of **Phone** has `/pair/<token>`, an address of 8 random letters, as the pages of the sign-in and of Siri: ten minutes, the first device that opens it, at the IP address of the device, a wrong one counted as a wrong key. It answers with a redirect to `/phone/<key>`, or, where the TV has HTTPS, first with a page that checks whether the phone trusts the certificate of the TV, which it offers to install, and the TV stops showing it once a phone opened it.
- `/phone/<key>`, the conversation on a phone, needs the key in its address, and counts wrong keys as `/mcp` does. It answers only at the IP address of the device, and refuses web pages by their `Origin` but its own: a request of the page itself carries `Origin: http://<address of the device>`, the same as its `Host`, which no other site can send, even through DNS rebinding, since a rebound name is not an IP address. The server checks this before the key, for this one route; `/mcp` and `/ask` still refuse every web page. Messages and **Stop** are taken as JSON only, which a form of another site cannot send. The page is never cached, sends no referrer to other sites, cannot be framed, runs only its own script, and writes the conversation as text, never as HTML.
- That address holds the key, as the shortcut of Siri does, so a bookmark or the icon on the Home Screen keeps working: whoever has it can control the TV from your network. If it leaks, **New key** in **Status** ends it, and every phone scans the code of **Phone** again.
- The certificate authority of the TV, which a phone trusts to open the page on HTTPS, cannot vouch for any site of the internet. A root certificate trusted on a phone could otherwise sign for any site, so that whoever got its key could read what the phone sends there. This one carries critical name constraints, which iOS, Android and browsers check: it may sign only for the private addresses of home networks, `10.0.0.0/8`, `172.16.0.0/12` and `192.168.0.0/16`, and for the name `invalid`, which no site has, so the phone refuses whatever it signs for another address or for a domain name, as `www.google.com`. Its key is made on the TV and never leaves it: it is in a folder that only its owner may open, in files that only their owner may read (0700 and 0600), it is never served or logged, and the page offers only the certificate itself, to the device that opened the QR code. Someone who took that key from the TV could, at most, pass for another device of your network to that phone, as with any certificate for a local address. The certificate of the server lasts 397 days, within the 825 that Apple allows, and is made again for a new address or a month before it ends; the authority lasts ten years.
- On HTTPS, only `/pair` and `/phone` are served, and `/phone` accepts only its own `Origin` there, `https://<address of the device>:<port>`; on HTTP, only `http://`.
- The log never has the key, the addresses of these pages, the tokens, the links of the sign-in, the codes or what was asked.
- The server listens on every network of the device, over plain HTTP, as Kodi's own web server does, and with HTTPS only for the page of the phone. Someone who can watch the traffic of your network could read the key, so use it on a network you trust.

## Data and privacy

The settings, key included, are in `userdata/addon_data/script.easy.ai/settings.xml`, and what the window shows of the server, its state and the last calls, with the tool, the time and the result, in `state.json` next to them. Each call to an add-on writes a request and a response in `special://temp/mcp`, removed once answered. The service keeps the state of the assistants in `assistants.json` and the conversation, the last 150 lines, with how its last message ended and its answer, in `chat.json`; the window asks it to do things through small files in `commands`; the QR codes are in `qr`, and each assistant runs in `assistant/<assistant>`, all in the same folder. The programs keep their own sign-in and history in their folders of the home folder. While the keyboard waits for a reply, the answer is also in a property of the home screen of Kodi, `EasyAI.Reply`, for the skin, and is removed when the keyboard closes. The certificates of HTTPS are in `tls`: the authority and its key, the certificate of the server and its key, readable only by their owner, and in `state.json` there, the address they are for, the name of the authority and when they end. What is asked on the phone is in `chat.json` with the rest, marked `phone`; the page of the phone reads it there, and keeps in the browser only whether to read the answers aloud and whether the browser refused to hear. The Kodi log has a line for each call, with the tool, the result and the time it took, and never the key or the arguments. Easy AI connects to nothing by itself, except, when you choose so in **AI assistants**, the download pages of the makers, to install or update an assistant. The assistant you connect, or the one on the TV, gets what its tools answer, and the assistant on the TV sends what you ask, and what the tools answer, to its maker, as any assistant does.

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
| `resources/lib/gui.py` | The window: the sections, the switch, the key, the port, the tools, the last calls, the conversation, with the QR code of **Phone**, the assistants and Siri. The conversation alone, and the keyboard that opens again after an answer. |
| `resources/lib/server.py` | Runs the server while it is on, restarts it when the port or the key change, and keeps the address in the settings and the state in `state.json`. Runs the assistants of the TV beside it. |
| `resources/lib/assistants.py` | The assistants of the service: their state, the commands of the window, the sign-ins and their pages, the conversation, `/ask`, the page of Siri, and `/pair` and `/phone`, the conversation on a phone. Does not import Kodi modules. |
| `resources/lib/agents.py` | How Claude Code, Codex and Antigravity are started, as in Broidy, and what their output says. Does not import Kodi modules. |
| `resources/lib/install.py` | Downloads and installs the programs, checking their checksums. |
| `resources/lib/login.py` | Runs the sign-in of a program in a terminal of its own and reads its link and code. |
| `resources/lib/page.py` | The pages of the sign-in and of Siri, and the QR codes, as PNG. |
| `resources/lib/phone.py` | The page of the conversation on a phone, with its script, its manifest for the Home Screen, and the page that checks the phone trusts the certificate of the TV, or says how to install it. Does not import Kodi modules. |
| `resources/lib/tls.py` | The certificates of HTTPS, made with `openssl`: the authority of the TV, with its name constraints, and the certificate of the server for its address, made again when it changes. Does not import Kodi modules. |
| `resources/shortcuts/<language>/TV.shortcut` | The shortcut of Siri, in English and in Portuguese, written and signed for anyone by `tools/generate_easy_ai_shortcut.py` on a Mac. Its signature lasts about two years, so it is signed again before then. |
| `resources/lib/qrcodegen.py` | The [QR Code generator library](https://www.nayuki.io/page/qr-code-generator-library) of Project Nayuki, version 1.8.0, unchanged, under the MIT license. |
| `resources/lib/state.py` | Reads and writes `state.json`, shared by the service and the window, reads what the service writes of the assistants, and sends it the commands of the window. |
| `resources/lib/mcp.py` | The MCP server over HTTP, written for this add-on: requests, keys, origins, limits, the other pages beside `/mcp`, the same pages with TLS on a port of their own, and the protocol, from version 2025-03-26 to 2026-07-28. Does not import Kodi modules. |
| `resources/lib/kodi_tools.py` | The tools of Kodi, through its JSON-RPC API. |
| `resources/lib/addon_tools.py` | The tools of other add-ons, and the contract above. |
| `resources/skins/default/1080i/script-easy-ai-main.xml` | The window, generated by `tools/generate_easy_ai_skin.py`. |
| `resources/skins/default/1080i/script-easy-ai-chat.xml` | The conversation alone, generated by the same script. |

The icon, fanart, header mark and the sparkles of the window are drawn by `tools/generate_easy_ai_art.py`, which needs Pillow and the [Inter](https://rsms.me/inter/) font. Pass the folder that holds `Inter-Bold.ttf` and `Inter-Medium.ttf` as its argument. The windows are generated by running `python3 generate_easy_ai_skin.py` in `tools`.

## License

MIT. See [LICENSE](LICENSE). `resources/lib/qrcodegen.py` is Copyright (c) Project Nayuki, under the MIT license written at its top.

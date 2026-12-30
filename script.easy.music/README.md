# Easy Music

Easy Music plays the music of your folders in the design of Easy Channel, Easy Movie and the Monteiro skin. The playlists are on the left, the songs of the playlist are on the right, and the player is in a bar at the bottom.

![Easy Music](resources/screenshots/screenshot-01.jpg)

## Features

- **All songs** first, then **Liked songs**, then one playlist for each folder that holds songs.
- Each song shows its number, title, artist and album, read from its tags, or from its file name when it has none. The song that plays shows moving bars and its title in blue.
- The player bar shows the cover, title and artist of the song, its album and place in the queue, the time and the progress, and the buttons **Shuffle**, **Previous**, **Play** and **Pause**, **Next**, **Repeat** (all songs, or one) and a heart that likes the song that plays.
- Hold OK on a song to play it, play it next, add it to the queue, like it, or see its details.
- Search looks for words in the titles, artists and albums of every song.
- The music goes on when Easy Music closes, and the play and pause keys of the remote work everywhere.
- **AirPlay**: music sent from an iPhone, iPad or Mac, from Spotify, Apple Music or any other app, opens its own screen, with the cover, title, artist and album, the phone that sends it, the progress, and buttons that also control the phone.
- Interface in English and Brazilian Portuguese.

## Adding your music

The first time Easy Music opens, it uses the music sources of Kodi. To add or remove folders:

1. Select the folder button at the top left, above the playlists.
2. Select **Add a folder** and choose the folder with your music, on a USB drive, a hard drive or a network share. Its subfolders become playlists.
3. To stop showing a folder, select it in the same list. The songs stay in the folder.

Select the arrows button to look for songs added to the folders since Easy Music opened.

## Using Easy Music

| Key | On the playlists | On the songs | On the player |
| --- | --- | --- | --- |
| **Up / Down** | Move between playlists. Down after the last one reaches the player. | Move between songs. Down after the last one reaches the player. | Up returns to the songs. |
| **Left / Right** | Left reaches the toolbar. Right moves to the songs. | Left returns to the playlists. | Move between the buttons. |
| **OK** | Show the songs of the playlist. | Play the playlist from this song. | Press the button. **Play** starts the playlist shown when nothing plays. |
| **Hold OK**, or **Menu** (**C** on a keyboard) | | Options of the song. | |
| **Back** | Close Easy Music. The music goes on. | Return to the playlists. | Return to the songs. |

## AirPlay

Kodi has its own AirPlay receiver, for music: it appears on iPhones, iPads and Macs under the name of the device in Kodi, **Kodi** unless it was changed. Easy Music adds what Kodi lacks around it.

1. On the iPhone, connected to the same Wi-Fi, select the AirPlay icon in Spotify, Apple Music or any other app, or in Control Center (hold the music controls), and choose **Kodi**.
2. The music plays here, and Easy Music shows it in its own screen instead of the black visualisation of Kodi: the cover, which also tints the screen, the title, artist and album, the phone that sends it (such as *iPhone de Andre · AirPlay*), the progress and time when the app sends them, and **Previous**, **Pause** and **Next**, which Kodi passes on to the phone, and a gear with the settings.
3. To stop, choose the iPhone again in AirPlay. The screen closes by itself, and the TV gets back the volume it had before.

Kodi does not know when the phone pauses, so the screen shows **Paused** when the time of the song stops moving for a few seconds, and keeps the song while the phone stays connected. **Back** closes the screen and the music goes on. Opening Easy Music while AirPlay plays opens the screen over the playlists. The player bar of the main window shows the song too.

It works with every app and every account, Spotify Family included, because the phone sends the sound. It is classic AirPlay: one phone at a time, with about two seconds of delay, which only shows when pausing.

### Settings

The **AirPlay** button of the toolbar, and the gear of the screen, open them:

| Setting | |
| --- | --- |
| Receive music by AirPlay | Turns the receiver of Kodi on or off. It needs Zeroconf, which Easy Music turns on with it. |
| Name in AirPlay | The name of this device in Kodi. Phones show it in AirPlay, and Kodi also uses it for UPnP, its web interface and remote apps such as Kore, so Easy Music explains this before changing it. AirPlay uses the new name at once; the other services after Kodi restarts. |
| The phone's volume controls the sound | On: the volume of the phone sets the volume of Kodi, across its whole range, so the middle of the phone's slider is fairly quiet. Off: AirPlay plays at the volume of Kodi. |
| Give the TV its volume back when AirPlay ends | Kodi returns to the volume it had before AirPlay, so the TV is not left at the phone's volume. |
| Open Easy Music when music comes by AirPlay | Off: Kodi shows its own visualisation, as before. |
| How to play from an iPhone | The steps above. |

**Repair AirPlay when Kodi starts before the network** is in the settings of the add-on, on by default. When Kodi starts before the Wi-Fi is up, its receiver announces a made-up hardware address, 00:01:02:03:04:05, and signs its answers with another one, so iPhones list it but fail to play to it. Easy Music asks the receiver, the way a phone does, which address it signs with, once the network is up and every five minutes while AirPlay is idle, and starts the receiver again when the address is not one of this device.

## With the Monteiro skin

**Music** on the home screen of the Monteiro skin opens Easy Music when it is installed.

## Development

| Path | Purpose |
| --- | --- |
| `default.py` | Opens the main window, or with the argument `nowplaying` the screen of AirPlay. |
| `service.py` | Starts the service. |
| `resources/lib/gui.py` | Main window, folders, liked songs, the queue and the player bar. |
| `resources/lib/nowplaying.py` | The screen of AirPlay. |
| `resources/lib/airplay_settings.py` | The settings of AirPlay. |
| `resources/lib/service.py` | Opens the screen of AirPlay when its music starts, gives the TV its volume back when it ends, and repairs the receiver of Kodi when it started before the network. |
| `resources/lib/airplay.py` | AirPlay without Kodi modules: whether the receiver signs with an address of this device, the phone connected to it and its name (from its remote control service, with `avahi-browse`), the copies of the cover, and the volume before a session. |
| `resources/lib/kodi.py` | Strings, notifications, JSON-RPC and settings of Kodi, and the cover of AirPlay, shared by the windows and the service. |
| `resources/lib/music.py` | Kinds, natural order and covers of songs, and their ID3 and FLAC tags. It does not import Kodi modules and can be tested with a regular Python 3 interpreter. |
| `resources/skins/default/` | Window layout and icons. |

The window layouts are generated by `tools/generate_easy_music_skin.py`, with the palette and parts of the Easy Channel generator. The icon, fanart, header symbol and the icons of the toolbar, the player and AirPlay are drawn by `tools/generate_easy_music_art.py`, which needs Pillow and the [Inter](https://rsms.me/inter/) font. The screenshot shows sample playlists made for it, with silent songs.

## License

MIT. See [LICENSE](LICENSE).

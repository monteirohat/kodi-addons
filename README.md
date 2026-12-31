<p align="center">
  <img src="repository.monteiromedia/resources/icon.png" alt="Monteiro" width="140">
</p>

<h1 align="center">Monteiro</h1>

<p align="center">
  Practical, open-source Kodi add-ons for LibreELEC and Raspberry Pi.<br>
  Watch M3U channels and movies, play your music, browse your photos and files, test your internet, manage the Wi-Fi and Bluetooth, and control your media center from the couch.
</p>

<p align="center">
  <b>English</b> · <a href="README.pt-BR.md">Português (Brasil)</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Kodi-21%20Omega-17B2E7" alt="Kodi 21 Omega">
  <img src="https://img.shields.io/badge/LibreELEC-12.2-3B8BFF" alt="LibreELEC 12.2">
  <img src="https://img.shields.io/badge/license-MIT-22272E" alt="MIT license">
  <a href="https://github.com/monteirohat/kodi-addons/releases"><img src="https://img.shields.io/github/downloads/monteirohat/kodi-addons/total?label=downloads&color=3B8BFF" alt="Release downloads"></a>
  <a href="https://github.com/monteirohat/kodi-addons/stargazers"><img src="https://img.shields.io/github/stars/monteirohat/kodi-addons?color=FFC53D" alt="GitHub stars"></a>
  <a href="#support-the-project"><img src="https://img.shields.io/badge/donate-PIX%20%C2%B7%20Revolut%20%C2%B7%20PayPal-EA4AAA?logo=githubsponsors&logoColor=white" alt="Donate with PIX, Revolut or PayPal"></a>
</p>

<p align="center">
  <img src=".github/assets/easy-channel.gif" alt="Easy Channel: browsing groups, a channel that does not respond, and the offer to remove it" width="860"><br>
  <sub>Easy Channel: switch groups, open a channel that does not respond, and remove it in one step, with <b>Check the channel before playing</b> on.</sub>
</p>

<p align="center">
  <a href="#installation">Installation</a> ·
  <a href="#add-ons">Add-ons</a> ·
  <a href="#help-and-feedback">Help and feedback</a> ·
  <a href="#support-the-project">Support</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

## Installation

Register the **Monteiro** repository in Kodi once, from its web address, and every add-on and update installs from it.

1. In Kodi, open **Settings > System > Add-ons** and turn on **Unknown sources**.
2. Open **Settings > File manager > Add source**, select **&lt;None&gt;**, enter `https://monteirohat.github.io/kodi-addons/`, name the source **Monteiro**, and select **OK**.
3. Open **Settings > Add-ons > Install from zip file > Monteiro** and select **repository.monteiromedia-1.0.5.zip**. Wait for the **Monteiro** repository installation notification.
4. Open **Install from repository > Monteiro** and install the add-ons you want. Easy Channel and Easy Movie are under **Video add-ons**, HDMI Switcher, Easy Files, Easy Speed, Easy Connect, Easy Bluetooth, Easy AI, Easy Weather and Easy Network are under **Program add-ons**, Easy Picture is under **Picture add-ons**, and Easy Music is under **Music add-ons**.

Updates arrive through the repository. If one is not visible yet, open the context menu of **Monteiro** and select **Check for updates**. Without internet access on the Kodi device, download the ZIP from the [latest release](https://github.com/monteirohat/kodi-addons/releases/latest), copy it to a USB drive and use **Install from zip file**.

## Add-ons

<table>
  <tr>
    <td align="center" width="33%">
      <a href="script.m3u.channels/README.md"><img src="script.m3u.channels/resources/icon.png" alt="Easy Channel" width="120"></a>
      <h3>Easy Channel</h3>
      Live TV from M3U lists in a TV box style screen that keeps only the channels that work.
      <br><br>
      <a href="#easy-channel">Overview</a> · <a href="script.m3u.channels/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.m3u.movies/README.md"><img src="script.m3u.movies/resources/icon.png" alt="Easy Movie" width="120"></a>
      <h3>Easy Movie</h3>
      The movies and series of your M3U lists as a poster catalog, with seasons and Continue watching.
      <br><br>
      <a href="#easy-movie">Overview</a> · <a href="script.m3u.movies/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.hdmi.switcher/README.md"><img src="script.hdmi.switcher/resources/hdmi-switcher-icon.png" alt="HDMI Switcher" width="120"></a>
      <h3>HDMI Switcher</h3>
      Choose the active HDMI display of a Raspberry Pi 4 directly from Kodi.
      <br><br>
      <a href="#hdmi-switcher">Overview</a> · <a href="script.hdmi.switcher/README.md">Guide</a>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <a href="script.easy.files/README.md"><img src="script.easy.files/resources/icon.png" alt="Easy Files" width="120"></a>
      <h3>Easy Files</h3>
      A file manager for the remote: copy, move, rename and delete with one long press.
      <br><br>
      <a href="#easy-files">Overview</a> · <a href="script.easy.files/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.easy.picture/README.md"><img src="script.easy.picture/resources/icon.png" alt="Easy Picture" width="120"></a>
      <h3>Easy Picture</h3>
      Your photos in a gallery, by album, and each one in full screen with one press of OK.
      <br><br>
      <a href="#easy-picture">Overview</a> · <a href="script.easy.picture/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="skin.monteiro/README.md"><img src="skin.monteiro/resources/icon.png" alt="Monteiro skin" width="120"></a>
      <h3>Monteiro skin</h3>
      A home screen and menus in the same design, with every Easy add-on one press away.
      <br><br>
      <a href="#monteiro-skin">Overview</a> · <a href="skin.monteiro/README.md">Guide</a>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <a href="script.easy.music/README.md"><img src="script.easy.music/resources/icon.png" alt="Easy Music" width="120"></a>
      <h3>Easy Music</h3>
      Your music by playlist, one for each folder, with a player bar always at hand.
      <br><br>
      <a href="#easy-music">Overview</a> · <a href="script.easy.music/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.monteiro.addons/README.md"><img src="script.monteiro.addons/resources/icon.png" alt="Monteiro Add-ons" width="120"></a>
      <h3>Monteiro Add-ons</h3>
      Every add-on of your repositories in one list, with its category, details and screenshots.
      <br><br>
      <a href="#monteiro-skin">Overview</a> · <a href="script.monteiro.addons/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.easy.speed/README.md"><img src="script.easy.speed/resources/icon.png" alt="Easy Speed" width="120"></a>
      <h3>Easy Speed</h3>
      The speed of your internet on the servers of fast.com, and a check of the connection step by step.
      <br><br>
      <a href="#easy-speed">Overview</a> · <a href="script.easy.speed/README.md">Guide</a>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <a href="script.easy.connect/README.md"><img src="script.easy.connect/resources/icon.png" alt="Easy Connect" width="120"></a>
      <h3>Easy Connect</h3>
      The Wi-Fi of LibreELEC: the current network with its password, the networks in range and the known ones.
      <br><br>
      <a href="#easy-connect">Overview</a> · <a href="script.easy.connect/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.easy.bluetooth/README.md"><img src="script.easy.bluetooth/resources/icon.png" alt="Easy Bluetooth" width="120"></a>
      <h3>Easy Bluetooth</h3>
      Pair and connect headphones, speakers, keyboards and game controllers, with their battery.
      <br><br>
      <a href="#easy-bluetooth">Overview</a> · <a href="script.easy.bluetooth/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.easy.ai/README.md"><img src="script.easy.ai/resources/icon.png" alt="Easy AI" width="120"></a>
      <h3>Easy AI</h3>
      Let an AI assistant, as Claude or ChatGPT, control the TV, Easy Movie, Easy Channel, Easy Weather and Easy Network when you ask it to.
      <br><br>
      <a href="#easy-ai">Overview</a> · <a href="script.easy.ai/README.md">Guide</a>
    </td>
  </tr>
  <tr>
    <td align="center" width="33%">
      <a href="script.easy.weather/README.md"><img src="script.easy.weather/resources/icon.png" alt="Easy Weather" width="120"></a>
      <h3>Easy Weather</h3>
      The weather now, the next 24 hours and the week, from Open-Meteo, also on the home screen of the skin.
      <br><br>
      <a href="#easy-weather">Overview</a> · <a href="script.easy.weather/README.md">Guide</a>
    </td>
    <td align="center" width="33%">
      <a href="script.easy.network/README.md"><img src="script.easy.network/resources/icon.png" alt="Easy Network" width="120"></a>
      <h3>Easy Network</h3>
      Every device on your home network, with its name, kind and maker, and a notice when a new one joins.
      <br><br>
      <a href="#easy-network">Overview</a> · <a href="script.easy.network/README.md">Guide</a>
    </td>
  </tr>
</table>

### Easy Channel

<img src="script.m3u.channels/resources/icon.png" alt="Easy Channel" width="72" align="left">

**Add an M3U list in a few steps, browse channels by group, and remove the ones that stop working as soon as they fail.** No playlist or EPG configuration is needed.

<br clear="left">

- Groups on the left, channels in the middle, and details of the focused channel on the right.
- Lists from a web address, a file, or the M3U files of a GitHub repository, with suggested repositories of free, public channels.
- When a channel does not open, Easy Channel offers to remove it, and **Check channels** tests a whole group at once.
- A **Favorites** group at the top, search across all lists, and export of a clean M3U file.
- Hold **OK** on a group to rename it or delete it.
- Selecting **TV** in Kodi's main menu opens Easy Channel.

![Easy Channel](script.m3u.channels/resources/screenshots/screenshot-01.jpg)

Read the [Easy Channel guide](script.m3u.channels/README.md) for every feature and setting.

### Easy Movie

<img src="script.m3u.movies/resources/icon.png" alt="Easy Movie" width="72" align="left">

**Turn the movies and series of your M3U lists into a poster catalog.** Open a movie to see its details, or a series to pick a season and continue where you stopped.

<br clear="left">

- Genres on the left and six posters per row, with title and running time.
- Episodes grouped into series automatically, with seasons, episodes, watched marks and a **Continue** button.
- A **Continue watching** group, and resume of movies and episodes where you stopped.
- Playback controls in the style of streaming apps, with 10 second skips, the speed, subtitles and audio tracks, and subtitles from OpenSubtitles turned on automatically in your language.
- Lists from a web address, a file, or GitHub, with a suggested repository of public domain movies.
- The same list manager, checks, favorites and failure detection as Easy Channel, in the same design.
- Folders with your own videos, on the SD card, USB drives or network shares, with posters and details from Cinemeta.
- The movies and series of Cinemeta and of Stremio addons, added by their address or picked from the community list of stremio-addons.net, on the same screen as your lists, whose sources, on a screen of their own with filters, orders and language flags, go to a torrent download manager with a queue you can reorder, or play at once. What is downloaded opens with a green check.
- With an empty library, selecting **Movies** or **TV shows** in Kodi's main menu opens Easy Movie.

<img src=".github/assets/easy-movie.gif" alt="Easy Movie: genres, posters, movie details and the Cinemeta catalog" width="860">

Read the [Easy Movie guide](script.m3u.movies/README.md) for every feature and setting.

### HDMI Switcher

<img src="script.hdmi.switcher/resources/hdmi-switcher-icon.png" alt="HDMI Switcher" width="72" align="left">

**Switch between a small HDMI display and an external monitor without touching the command line.** Pick a display, and Kodi restarts on it.

<br clear="left">

- Two display cards that show which display is active and which ones are connected, in the same dark design as Easy Channel and Easy Movie.
- Built for LibreELEC on Raspberry Pi 4, mapping the small display to `HDMI-A-1` and the external monitor to `HDMI-A-2`.
- Keeps your existing advanced settings and backs up the configuration file before the first change.
- Remembers the chosen display for future starts.

![HDMI Switcher](script.hdmi.switcher/resources/screenshots/screenshot-01.jpg)

HDMI Switcher needs a [one-time setup](script.hdmi.switcher/README.md#one-time-setup) that removes previous HDMI boot overrides. Read the [HDMI Switcher guide](script.hdmi.switcher/README.md) for details.

### Easy Files

<img src="script.easy.files/resources/icon.png" alt="Easy Files" width="72" align="left">

**A file manager for the remote control.** Places on the left, the folder on the right, and every option one long press away.

<br clear="left">

- Your home folder, USB drives, network shares and the folders of Kodi, with the free space of each drive.
- Hold **OK** on a file or folder to open, rename, copy, move or delete it, create a folder, or see its details.
- Copies show their progress and can be cancelled.

![Easy Files](script.easy.files/resources/screenshots/screenshot-01.jpg)

Read the [Easy Files guide](script.easy.files/README.md) for every feature.

### Easy Picture

<img src="script.easy.picture/resources/icon.png" alt="Easy Picture" width="72" align="left">

**Your photos on the TV, in a gallery.** Albums on the left, the pictures of the album on the right, and each picture in full screen with one press of OK.

<br clear="left">

- All pictures and your favorites first, then one album for each folder of photos.
- Left and Right move through the pictures in full screen.
- Hold **OK** on a picture to mark it as favorite, rotate or flip it, or see its date, size, resolution and folder.

![Easy Picture](script.easy.picture/resources/screenshots/screenshot-01.jpg)

Read the [Easy Picture guide](script.easy.picture/README.md) for every feature.

### Easy Music

<img src="script.easy.music/resources/icon.png" alt="Easy Music" width="72" align="left">

**Your music by playlist, with a player always at hand.** Playlists on the left, their songs on the right, and the player in a bar at the bottom.

<br clear="left">

- One playlist for each folder of music, with All songs and your liked songs first.
- The player bar has the cover, title and artist, play and pause, previous and next, shuffle, repeat, a heart and the progress of the song.
- Hold **OK** on a song to play it next, add it to the queue, like it or see its details. The music goes on when Easy Music closes.
- Music sent by **AirPlay** from an iPhone, iPad or Mac, from Spotify, Apple Music or any other app, opens its own screen with the cover, title and artist, and buttons that also control the phone.

![Easy Music](script.easy.music/resources/screenshots/screenshot-01.jpg)

Read the [Easy Music guide](script.easy.music/README.md) for every feature.

### Easy Speed

<img src="script.easy.speed/resources/icon.png" alt="Easy Speed" width="72" align="left">

**How fast is your internet, on the device that plays your videos.** A speedometer shows the speed as it is measured, on the servers of fast.com, the speed test of Netflix.

<br clear="left">

- Download, upload, latency, and latency while the connection is busy, with the video quality the connection plays without stopping.
- **Connection** checks the network, the router, the DNS and the internet one after the other, and says where a problem is and what to do.
- The kind of connection, the Wi-Fi signal and the last tests in a history.

![Easy Speed](script.easy.speed/resources/screenshots/screenshot-01.jpg)

Read the [Easy Speed guide](script.easy.speed/README.md) for every feature.

### Easy Connect

<img src="script.easy.connect/resources/icon.png" alt="Easy Connect" width="72" align="left">

**The Wi-Fi of LibreELEC, from the couch.** The network the device is connected to, the networks in range and the known ones, each in its section.

<br clear="left">

- The current network with its signal, frequency and channel, link speed, security, addresses and saved password, shown only when asked.
- The networks in range with their signal and a lock on the ones with a password. **OK** connects, and asks for the password on a new network.
- The known networks, in range or not, to connect, see the password, choose whether each one connects by itself, or forget it. A button turns the Wi-Fi on and off.

![Easy Connect](script.easy.connect/resources/screenshots/screenshot-01.jpg)

Read the [Easy Connect guide](script.easy.connect/README.md) for every feature.

### Easy Bluetooth

<img src="script.easy.bluetooth/resources/icon.png" alt="Easy Bluetooth" width="72" align="left">

**Headphones, speakers, keyboards and game controllers, without wires.** The paired devices and the ones nearby, each in its section.

<br clear="left">

- The paired devices with their kind, whether they are connected and their battery. **OK** on one opens a modal to connect or disconnect it, choose whether it connects by itself, or forget it.
- **Search for devices** lists the named devices nearby with their signal. **OK** pairs a device, trusts it and connects it, asking for a code when the device needs one.
- A button turns the Bluetooth on and off, and the Monteiro skin opens Easy Bluetooth from the home screen.

![Easy Bluetooth](script.easy.bluetooth/resources/screenshots/screenshot-01.jpg)

Read the [Easy Bluetooth guide](script.easy.bluetooth/README.md) for every feature.

### Easy AI

<img src="script.easy.ai/resources/icon.png" alt="Easy AI" width="72" align="left">

**Ask an AI assistant to run the TV.** Claude or ChatGPT control Kodi, Easy Movie, Easy Channel, Easy Weather and Easy Network when you ask, through the Model Context Protocol.

<br clear="left">

- Turned on in its window, it lets an assistant on your network see what plays, pause, seek, change the volume, the subtitles and the audio, search the library, open add-ons and press the keys of the remote.
- The assistant can also run on the TV itself, with the AI you set up in Easy AI: **Assistant** on the home screen of the Monteiro skin opens the conversation, asked with the remote, by voice through a Siri shortcut, or from a phone that reads a QR code, where you type or talk with it by voice.
- With Easy Movie, the assistant searches the catalog, lists the sources of a title, adds, pauses, moves and removes downloads, plays movies and episodes, and opens its screens, as Downloads, a search or the sources of a title. With Easy Channel, it lists and plays channels, and opens its screens, groups and TV player, where it changes channel. With Easy Weather, it tells the weather now and the forecast, and opens the forecast and the screen of a day. With Easy Network, it tells which devices are on the network and which are new, searches it again, and opens the list or a device.
- The window shows whether it runs, the private address with its secret key, the tools by add-on, the last calls and how to connect Claude and ChatGPT. The Monteiro skin opens it from **AI**, the last of the settings sections.

![Easy AI](script.easy.ai/resources/screenshots/screenshot-01.jpg)

Read the [Easy AI guide](script.easy.ai/README.md) for every feature.

### Easy Weather

<img src="script.easy.weather/resources/icon.png" alt="Easy Weather" width="72" align="left">

**The weather of today and the next days, from the couch.** The weather now stays on the left, from Open-Meteo, which is free and needs no account.

<br clear="left">

- **Today** has the next 24 hours with the chance of rain, and the humidity, wind, rain, UV index, sunrise and sunset of the day. **Next days** has the forecast of the week, and OK on a day opens its hours and details: rain, wind and gusts, humidity, UV index and feels like.
- It follows the location of the weather of Kodi, or a city you search for, in the units of the regional settings of Kodi.
- When the internet fails, the last forecast stays on the screen and Easy Weather tries again by itself. **Weather** on the home screen of the Monteiro skin shows the temperature and the sky of now.

![Easy Weather](script.easy.weather/resources/screenshots/screenshot-01.jpg)

Read the [Easy Weather guide](script.easy.weather/README.md) for every feature.

### Easy Network

<img src="script.easy.network/resources/icon.png" alt="Easy Network" width="72" align="left">

**What is on your network, from the couch.** Phones, TVs, computers, printers, cameras and speakers, each with its name, kind, maker and address.

<br clear="left">

- The devices online first, then the ones that left, with when they were last seen, and filters for the online, new and offline ones. **OK** on a device opens its details and services, and buttons to rename it, mark it as known, test it again, wake it up or forget it.
- A service searches the network every few minutes, lighter while something plays, and notifies when a new device joins it, after the video ends.
- **Network** on the home screen of the Monteiro skin shows how many devices are online.

![Easy Network](script.easy.network/resources/screenshots/screenshot-01.jpg)

Read the [Easy Network guide](script.easy.network/README.md) for every feature.

> [!NOTE]
> Easy Channel and Easy Movie do not provide any content. They play the M3U lists you add, and you are responsible for using only lists you are allowed to watch. The suggested GitHub repositories collect free, public channels and public domain movies, and are maintained by third parties.

## Monteiro skin

A Kodi skin in the design of the add-ons, under the MIT license. Its home screen opens the Easy add-ons directly, and its settings, menus, keyboard and player bars share their dark look and steel blue focus. Install it from **Monteiro > Look and feel > Skin**.

![Monteiro skin home screen](.github/assets/monteiro-skin.jpg)

- **TV** and **Movies** open Easy Channel and Easy Movie, **Music** opens Easy Music, **Weather** opens Easy Weather and shows the temperature and the sky of now, **Pictures** opens Easy Picture, **Files** opens Easy Files, **Speed** opens Easy Speed, and **Network** opens Easy Network and shows how many devices are online. Without an add-on, the item offers to install it.
- **Videos** opens the sources of Kodi, and **Add-ons** opens the installed add-ons, with a toolbar for search, repositories and updates. **Repositories** lists the add-ons of each repository with their categories, with [Monteiro Add-ons](script.monteiro.addons/README.md), which the skin installs with itself.
- The buttons at the top right open Easy Bluetooth, Easy Connect, whose icon shows the Wi-Fi signal, the settings of Kodi and the power menu.
- **AI**, the last of the settings sections, opens [Easy AI](script.easy.ai/README.md), which lets an AI assistant, as Claude or ChatGPT, control the TV, Easy Movie, Easy Channel, Easy Weather and Easy Network when you ask it to. Without it, the item offers to install it.
- **Assistant**, after **Add-ons**, opens the conversation with the assistant of Easy AI alone. It shows only while Easy AI is installed.

Read the [skin guide](skin.monteiro/README.md) for every screen.

## Help and feedback

- Found a problem? Open a [bug report](https://github.com/monteirohat/kodi-addons/issues/new?template=bug_report.yml).
- Have an idea? Open a [suggestion](https://github.com/monteirohat/kodi-addons/issues/new?template=feature_request.yml).
- Questions, tips and lists that work well belong in [Discussions](https://github.com/monteirohat/kodi-addons/discussions).

To build the repository, publish updates or change an add-on, read [CONTRIBUTING.md](CONTRIBUTING.md).

## Support the project

The add-ons are free and will stay free. If they are useful to you and you want to support the project, any amount helps.

<p>
  <a href="#support-the-project"><img src="https://img.shields.io/badge/Donate-PIX-32BCAD?style=for-the-badge&logo=pix&logoColor=white" alt="Donate with PIX"></a>
  <a href="https://revolut.me/andrludegv"><img src="https://img.shields.io/badge/Donate-Revolut-0666EB?style=for-the-badge&logo=revolut&logoColor=white" alt="Donate with Revolut"></a>
  <a href="https://www.paypal.me/AMonteiro818"><img src="https://img.shields.io/badge/Donate-PayPal-003087?style=for-the-badge&logo=paypal&logoColor=white" alt="Donate with PayPal"></a>
</p>

- **PIX**, from Brazil: use this random key in the app of your bank.

  ```
  abf3de6b-bad4-4225-8667-c941ebd31039
  ```

- **Revolut**, from anywhere: open [revolut.me/andrludegv](https://revolut.me/andrludegv), or send to the tag **@andrludegv** in the app.

- **PayPal**, from anywhere: open [paypal.me/AMonteiro818](https://www.paypal.me/AMonteiro818) and choose the amount.

## License

MIT. See [LICENSE](LICENSE).

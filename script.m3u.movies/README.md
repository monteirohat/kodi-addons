![Easy Movie](resources/fanart.jpg)

# Easy Movie

Easy Movie is a Kodi add-on that shows the movies and series of your M3U lists as a poster catalog. Add a list in a few steps, browse movies by genre with the remote, open a movie to see its details, and remove movies that no longer work as soon as they fail. It is the movie companion of [Easy Channel](../script.m3u.channels/README.md), with the same design, list manager and tools.

## Features

- One screen for everything: the groups of your lists and the catalogs of Cinemeta and of Stremio addons on the left, and six posters per row on the right, showing title and running time.
- Episodes such as `Show S01E02`, `Show 1x02` or `Show T01 E02` are grouped into one series card, with seasons, episodes and a **Continue** button for the next episode.
- Watched movies and episodes get an eye, movies and episodes stopped midway resume where you stopped, and a **Continue watching** group lists what is in progress.
- Movie details with a large poster, genre, running time and source list, and **Play**, **Favorite** and **Remove movie** buttons.
- Add lists from a web address, a file on the device or network, or the M3U files of a GitHub repository. No playlist configuration is required.
- The popular, featured and new movies and series of Cinemeta, the catalog of Stremio, and its genres, with movies and series together, after the groups of your lists. Catalog titles can be kept in **Favorites**, and those that are also in your lists play from there.
- Add Stremio addons by their address, as in Stremio, or pick them from the community list of [stremio-addons.net](https://stremio-addons.net) with the remote. Their catalogs join the groups, and their sources open over the whole screen, with filters, an order and the flags of their languages: a torrent goes to Downloads, and a direct link plays at once or downloads.
- The details of a movie or series that is downloaded show a green check, and so do its downloaded episodes.
- Download torrents from magnet links, `.torrent` files or the catalog, and the direct links of the catalog, into a folder you choose, with a download list that shows progress, speed, time left and the free space of the folder.
- Add folders with your own video files, on the SD card, a USB drive or a network share. Posters and details come from Cinemeta, and files can be renamed or deleted from the catalog.
- Playback controls in the style of streaming apps: play and pause between back and forward 10 seconds, the speed, from 1x to 1.5x with the sound, and the subtitle and audio tracks in a side panel. Near the end of an episode, **Next episode** plays the next one.
- Subtitles from [OpenSubtitles](https://www.opensubtitles.org), turned on automatically in your language when a movie has none, with no account needed.
- When a movie fails to open, or stops right after starting, Easy Movie offers to remove it.
- **Check movies** tests a whole genre at once and removes the movies that do not respond.
- **Favorites** genre at the top, kept across list updates.
- A search screen that looks in your lists, Cinemeta and the addons that can search at once, with the words searched at the top, filters for movies, series and each source on the left, and the posters on the right. Restore removed movies, and export a clean M3U file for other apps.
- With an empty library, selecting **Movies** or **TV shows** in Kodi's main menu opens Easy Movie, on the movies or on the series.
- Interface in English and Brazilian Portuguese.

## Screenshots

| Your lists | Movie details | GitHub repositories |
| --- | --- | --- |
| ![Your lists](resources/screenshots/screenshot-01.jpg) | ![Movie details](resources/screenshots/screenshot-02.jpg) | ![GitHub repositories](resources/screenshots/screenshot-03.jpg) |

| Catalog | Catalog movie | Catalog series | Addons |
| --- | --- | --- | --- |
| ![Catalog](resources/screenshots/screenshot-04.jpg) | ![Catalog movie](resources/screenshots/screenshot-05.jpg) | ![Catalog series](resources/screenshots/screenshot-06.jpg) | ![Addons](resources/screenshots/screenshot-07.jpg) |

## Installation

1. Install the **Monteiro** repository once, following the [repository instructions](../README.md#installation).
2. Open **Add-ons > Install from repository > Monteiro > Video add-ons > Easy Movie** and select **Install**.

Easy Movie requires Kodi 21 (Omega) or later. It was developed and tested on LibreELEC 12.2 with Kodi 21 on a Raspberry Pi 4, using the default Estuary skin.

## Getting started

1. Open Easy Movie from **Movies** in the main menu, or from **Add-ons > Video add-ons**. Without lists, it opens on the popular movies of Cinemeta. To add a list, select the gear icon, **Settings**, in the toolbar.
2. Select **GitHub**, then the suggested repository `OnlineM3U/publicdomainm3u`, choose **Search lists**, and pick `movies.m3u`. You can also use **Add list** with a web address or a file.
3. Close the manager. The groups of every list appear on the left, before the catalogs, and their posters on the right.

## Using Easy Movie

### Remote control

| Key | On the groups | On a poster |
| --- | --- | --- |
| **Up / Down** | Move between groups. The posters follow the highlighted group. | Move between rows. Up on the first row moves to the toolbar. |
| **Right** | Move to the posters. | Move to the next poster. |
| **Left** | Move to the toolbar, keeping the highlighted group. | Move to the previous poster. In the first column, return to the groups. |
| **OK** | Move to the posters. | Open the details. |
| **Back** | Close Easy Movie. | Return to the groups. |
| **Menu** (**C** on a keyboard) | | Favorite, remove or check a movie of your lists, or add a catalog title to **Favorites** or remove it. |

### Groups

| Group | Content |
| --- | --- |
| **Continue watching** | Movies stopped midway and series with episodes left, most recent first. |
| **Favorites** | Your favorite movies and series of the lists, then the catalog titles you added, newest first. A catalog title that is also in your lists shows once, as the movie or series of the lists. |
| **My movies** / **My series** | Every movie and series of your lists and folders, newest first. |
| Genres of your lists | The `group-title` of the lists, and the subfolders of video folders, ending with **Other**. |
| **Popular**, **Featured** and the year's movies and series | The most watched titles of Cinemeta right now, those it picks, and those released this year, movies and series apart. |
| Catalogs of addons | The catalogs of the addons you added, in the order of each addon, such as **Netflix · Movies**. The header names the addon. |
| Genres of Cinemeta | Popular movies and series of each genre together, from Action to Western, and Reality show, Talk show and Game show for series. |

Easy Movie opens on **Continue watching**, **Favorites** or **My movies**, the first that has titles, or else on the popular movies. The groups of the catalog load about 50 titles at a time, and the next ones load when the selection nears the last row. Loaded groups are kept while Easy Movie is open, so returning to one is instant.

### Movie details

The details window shows the poster, title, genre, running time and source list. **Play** starts the movie, **Favorite** adds it to or removes it from **Favorites**, and **Remove movie** removes it after confirmation. **Back** closes the window.

Running time comes from the `#EXTINF` duration in seconds. Lists that use `-1` show no running time.

### Series

Episodes are recognized by their name and grouped into series. The text before the episode code is the series name, so `Breaking Bad S01E02 - Cat's in the Bag` becomes episode 2 of season 1 of **Breaking Bad**, titled *Cat's in the Bag*. When a name is only `S01E01`, the `group-title` is used as the series name. Episodes of the same series from different lists are shown together.

| Recognized codes | Example |
| --- | --- |
| `SxxEyy` | `Show S01E02`, `Show s1e2`, `Show S01 E02` |
| `TxxEyy` | `Show T01E02`, `Show T1 E2` |
| `NxNN` | `Show 1x02` |
| Words | `Show Temporada 1 Episódio 2`, `Show Season 1 Episode 2` |
| Season and episode with a bar | `T01\|EP02`, `01\|EP02`, `3\|EP02 Title`, `T01\|02` |

Some lists keep the series name in a `pltv-subgroup` attribute and name episodes only with a code, as in `pltv-subgroup="30 Rock",T01|EP01`. Easy Movie then uses `pltv-subgroup` as the series name, which also replaces abbreviations such as `BBAT T1|EP01`. With `pltv-subgroup`, names made only of an episode number, as `EP001`, become episodes of season 1, and `T03|ESPECIAL` becomes a special of season 3. For movies, the same attribute usually holds the genre, so it is added to the movie genres.

The same stream in several lists is shown once. Episodes with the same code but different streams are all kept, in the order of the list, because some lists give several episodes the same number.

Opening a series shows its poster, seasons and episodes. **Continue** plays the next episode: the one stopped midway, or the first unwatched episode after the last one watched. Select a season and an episode to play any other episode. **Remove series** removes all its episodes.

When the series is known to the catalog, as a series downloaded from its sources or a series of a video folder with Cinemeta details, its details list every episode of the catalog, also those that are not in your lists. A downloaded episode has a green check, and a watched one an eye before its date. An episode in your lists plays, and the others open their [sources](#sources), to download them or watch them at once. The episodes of the catalog load a moment after the details open. A series downloaded from an addon lists the episodes of that addon, and those of Cinemeta once the addon is no longer installed, as when it went offline and was removed.

The series of your lists that are one title of Cinemeta show as one series, as a series downloaded in part from Cinemeta and in part from an addon that names it in Portuguese. The one with the most episodes keeps its name and poster. A title downloaded from an addon is looked up on Cinemeta by its name and year.

### Progress and Continue watching

Easy Movie remembers how far each movie and episode was watched. Playing past 90% marks it as watched, shown with an eye. A movie or episode stopped after the first minute offers **Resume** or **Play from the beginning** the next time.

The groups start with **Continue watching**, with movies stopped midway and series with episodes left, most recent first, followed by **Favorites**, **All movies** and **Series**. **All movies** and the genres show the newest movies first, such as a finished download. Movies that arrived together keep the order of their lists. Easy Movie opens on **Continue watching** when it has items.

### Playback controls

Movies and episodes play with the controls of Easy Movie, in the style of streaming apps, and so do the direct links of the catalog. They show the title, a time bar, **Subtitles** and **Audio** on the sides, play and pause between back and forward 10 seconds, and the speed before **Audio**. The controls hide after 5 seconds without a key, and stay while the movie is paused.

| Key | Controls hidden | Controls shown |
| --- | --- | --- |
| **OK**, **Up**, **Down**, **Info**, **Menu**, **Fast forward** or **Rewind** | Show the controls. | Use the highlighted button. |
| **Left / Right** | Go back or forward 10 seconds, showing the controls with the time bar highlighted. Presses add up, so three presses skip 30 seconds, and holding an arrow keeps skipping. **OK** then moves to the buttons. | Move between the buttons. |
| **Back** | Stop the movie. Its progress is kept. | Hide the controls. |
| **Play / Pause**, **Stop**, volume | Work as usual in Kodi. | Work as usual in Kodi. |

In the last minute of an episode, or the last tenth of a short one, the controls show with **Next episode** above the time bar, with the season and number of the next episode of your lists, when there is one. It has the focus, so **OK** plays it, and the controls stay while it is offered, also after a skip with the arrows. **Back** hides the controls, and showing them again brings the button back, with the focus, until the episode ends. From the other buttons, **Up** reaches it. The next episode starts where it stopped when it was started before. When the episode ends, the next one plays by itself, without leaving the video, and the button counts down the seconds until then. It is queued in the video playlist of Kodi when the episode starts, so Kodi goes on to it as with any playlist, and the button skips to the end of the episode for the same. To leave the series, stop the episode instead, with **Back** or **Stop**. An episode that stops before its end, as an incomplete file, does not lead to the next. Turn off **Play the next episode when one ends** in the settings to only offer the button.

**Subtitles** lists the subtitles of the video and subtitle files next to it, such as `Movie.pt-BR.srt`, with **Off** first. **Audio** lists the audio tracks, such as the Portuguese and English tracks of a dual audio release. The current track has a check mark. Select a track with **OK**, or close the panel with **Back**.

The speed button shows the speed of the video, as **1x**. Each **OK** goes on to the next speed, **1.25x**, **1.5x** and back to **1x**, and the video plays at the speed shown once the presses stop, so going from 1x to 1.5x does not play 1.25x on the way. The sound keeps its pitch, without the chipmunk voices. Each movie starts at **1x**. The next episode that follows on its own, or with **Next episode**, keeps the speed of the one before, and an episode opened from its series starts at **1x** again. A live stream, which has no duration, has no speed button, and the arrows go past it.

Kodi changes the speed with the sound only with **Sync playback to display** on, in **Settings > Player > Videos**. When it is off, choosing a speed other than 1x turns it on while the speed is in use, and the video goes on from where it was, as Kodi opens its audio track again to take the setting. It is turned back off when the playback ends: when you stop the video or open another title, or when the last episode ends with no next one following. It stays on through a return to 1x and through the next episodes that follow, so the audio track is opened again only once. The setting applies to all of Kodi, which does not use passthrough audio with it, as it may resample the sound, so it is not left on for live channels and music. When it was already on, Easy Movie leaves it on. When Kodi or Easy Movie stopped before the end of the playback, as after a crash, it is turned off when Kodi or Easy Movie start again, or after a minute without video. Kodi keeps the sound up to 1.5x. To also offer **2x**, raise that limit in the `advancedsettings.xml` file of Kodi, in its `userdata` folder, and restart Kodi:

```xml
<advancedsettings>
  <video>
    <maxtempo>2.1</maxtempo>
  </video>
</advancedsettings>
```

Kodi takes a `maxtempo` from 1.5 to 2.1, and plays at speeds below it, so 2x needs more than 2. A device that cannot decode the video twice as fast drops frames at 2x. **Fast forward** on the remote also plays faster, from 2x, but without the sound.

Turn off **Easy Movie player controls** in the settings to use the controls of the Kodi skin instead.

### Online subtitles

Subtitles come from [OpenSubtitles](https://www.opensubtitles.org), the largest collection of subtitles made by its community, through OpenSubtitles v3, the subtitles addon of Stremio. No account is needed.

When a movie or an episode starts, Easy Movie looks up its subtitles in the background. When the audio is in another language than the **Subtitle language** setting, Brazilian Portuguese at first, it turns on a subtitle in that language and shows **Subtitle in Portuguese (Brazil)**:

1. A subtitle of the video itself, or a subtitle file next to it, comes first.
2. Otherwise the best subtitle online is downloaded. For a video file on the device, its OpenSubtitles hash finds the subtitles made for that very file, shown as **Made for this file**. The others come by the likeness of their release name to the file name.
3. Languages are tried in order: Brazilian Portuguese, then Portuguese, then English. Choosing Portuguese, English or Spanish in the setting changes the order.

A movie with Portuguese audio, such as a dubbed release, gets no subtitle. The subtitles online are also listed in **Subtitles**, after the tracks of the video, with their release name. When a subtitle is out of sync, pick another one there. Turn off **Download subtitles automatically** to only list them.

The movie is found by its IMDb id, which Cinemeta gives for the videos of folders and the catalog. Movies of web lists are first looked up on Cinemeta by their name and year. When OpenSubtitles cannot be reached, as when the network is not up yet just after the device is turned on, the search tries again by itself for about two minutes. If it still fails, **Subtitles** says so, and choosing that line searches again. Downloaded subtitles are kept in the `subtitles` folder of the add-on data only while their movie plays.

### Toolbar

The toolbar above the genres shows the name of the focused tool.

| Icon | Tool |
| --- | --- |
| Magnifier | **Search movies and series** opens the search. See [Search](#search). |
| Check mark | **Check movies** tests every movie of the shown group of your lists. The tool shows the group name. Movies that do not respond can be removed all at once or one by one. The groups of the catalog are not checked. |
| Puzzle piece | **Addons** opens the Stremio addons. See [Addons](#addons). |
| Gear | **Settings** opens the list manager, with the settings of Easy Movie. See [Managing lists](#managing-lists). |
| Download arrow | **Downloads** opens the downloads, of torrents and direct links, and the order in which they download. See [Downloads](#downloads). |

### Search

The magnifier in the toolbar opens **Search** on a screen of its own. The main screen stays as it was behind it.

- The box at the top shows the words searched. **OK** on it opens the keyboard with them, to change them, and **Clear**, on its right, empties it. When there is no recent search, the keyboard opens at once.
- The movies and series of your lists and folders that match show at once. Their names are compared without accents and by words in any order, so `acao` finds **Ação** and `aneis senhor` finds **O Senhor dos Anéis**. A series is also found by the names of its episodes, after the series found by their names.
- [Cinemeta](https://v3-cinemeta.strem.io) and the [addons](#addons) that can search are asked at the same time, and their titles show as each one answers, while a spinner turns above the left side next to the names of those that have not answered yet. An addon is asked with one search catalog of each type, the ones made for searching first.
- On the left are **All**, **Movies** and **Series**, then **My lists**, **Cinemeta** and each addon that can search, with how many titles each found: **…** while it has not answered, and **–** when it did not answer. **Up** and **Down** show the titles of each. A title that Cinemeta and an addon both found shows once, and in the filters of both.
- On the right are the posters, as in the main screen. **OK** opens the details of a title, with **Play** and **Sources**, and **Menu** has the options of the main screen. Back from the details, and the end of a movie played from them, come back to the search as it was.
- With the box empty, the left side lists the last 10 searches. **OK** searches one again, and **Menu** removes it or all of them.
- **Search** opens again on the last search, with the same filter and the same poster highlighted. The first time it opens after Easy Movie opens again, the last search runs again.

| Key | On the box | On the left | On a poster |
| --- | --- | --- | --- |
| **Up / Down** | **Down** moves to the posters, or to the left side when there are none. | Move between the filters. Up on the first moves to the box. | Move between rows. Up on the first row moves to the box. |
| **Left / Right** | Move between the box and **Clear**. | **Right** moves to the posters. | Move between posters. Left in the first column moves to the left side. |
| **OK** | Open the keyboard. | Move to the posters, or search a recent search again. | Open the details. |
| **Back** | Close the search. | Close the search. | Move to the left side. |

### Movies that do not work

Before playing, Easy Movie checks that the stream answers, with a **Connecting** dialog that can be cancelled. The details window stays open meanwhile, so another episode can be picked right away. Kodi itself waits for an unresponsive server on its interface thread, which froze the screen for half a minute, so streams that do not answer are reported before Kodi tries them. A stream that answers is checked in about two seconds, and most open without the dialog appearing. A stream that does not answer is reported within 8 seconds, the **Check timeout** setting, with **Remove**, **Cancel** or **Play anyway**.


When a movie fails to open, stops before it starts, or ends within a minute of starting without reaching its end, Easy Movie asks whether to **Remove** it, **Keep** it, or **Try again**. For a video file of a folder, it says that the file may be incomplete, as after a copy or a download that was interrupted: its player reaches the end of the data when it plays or skips past it. Kodi stops waiting for an unreachable server after 8 seconds, and a movie still opening after 15 seconds is checked, so a dead link is reported in about 20 seconds. Stopping a movie after it started is never treated as a failure. A movie or episode that played for a while and stops far from its end, as a file cut short, keeps where it stopped and does not count as watched. When the drive of a video file stops answering, as a hard disk unplugged or failing, Easy Movie says so instead of offering to remove the video, and does not go on to the next episode, which is on the same drive.

The original M3U is never changed. Removed movies are recorded by stream address and hidden from every list, so a removal keeps working when a web list is downloaded again. Restore a movie from **Removed movies** in the list manager if it works again later. **Export clean M3U** in the list manager saves a list without its removed movies.

Genres are taken from `group-title`. Movies without a genre, or with a placeholder such as `Undefined`, are listed together under **Other** at the end of the genres. Posters come from `tvg-logo`. Movies without a poster show a clapperboard.

## Video folders

Select **Add list** > **Folder with videos** to add a folder with your own video files, such as `/storage/videos`, a USB drive under `/var/media`, or a network share such as `smb://`. The folder becomes a list like the others. A folder on this device, such as a USB drive, is read again each time Easy Movie opens and when Downloads closes, so new videos and finished downloads show at once. A network share is read again with the web lists, or with **Update list** after you add or remove files.

- Each first level subfolder with more than one movie or series becomes a genre, such as `Movies` or `Cartoons`. The folder of a single movie or series, as a torrent download makes, is not a genre, nor is a folder named after one of its titles, as `Pepper Chocolate` with episodes downloaded under two names.
- File names are cleaned for display: `O.Senhor.dos.Aneis.2001.1080p.BluRay.mkv` appears as **O Senhor dos Aneis (2001)**.
- Episodes are recognized by their codes, such as `Show.S01E02.mkv`, and take the name of their series from their folder. A folder where most files start with a number, such as `Pica Pau/196 - Adeus As Aulas.mp4`, is a series whose episodes are those numbers. Folders named `Season 2` or `Temporada 2` give the season.
- A poster is taken from an image next to the video with the same name, from `poster.jpg`, `folder.jpg` or `cover.jpg` in the folder of a series or of a movie alone in its folder, or else from Cinemeta. Without any, Kodi shows a frame of the video.
- Subtitles with the same name as the video, such as `Movie.srt` or `Movie.pt-BR.srt`, are loaded by Kodi.
- Files of macOS (`._*` and `.DS_Store`) and sample videos are ignored.
- While the drive of a folder is disconnected, its videos are hidden. Their progress and favorites are kept for when it comes back.

### Cinemeta details

Easy Movie looks up each movie and series of a folder on [Cinemeta](https://v3-cinemeta.strem.io), the metadata service of Stremio, and shows its poster, year, IMDb rating, genres, running time and description. Titles in Portuguese are found, and descriptions are in English. Lookups run in the background the first time a video appears, and the results are saved.

When a video gets the wrong details, open its menu (**Menu** or **C**) and select **Choose info**. Edit the search if needed, then pick the right result or **No info**.

### Renaming and deleting files

The menu of a video of a folder also offers:

| Option | What it does |
| --- | --- |
| **Rename file** | Renames the video and the files with its name next to it, such as subtitles and posters. Progress and favorites follow the new name. |
| **Delete file** / **Delete series files** | Deletes the video, or all episodes of a series, with the files that have their names, after a confirmation. |
| **Remove movie** / **Remove series** | Hides the video from the catalog without deleting it. **Removed movies** in the list manager restores it. |

Renaming and deleting need a drive that can be written. A drive formatted as NTFS that was not removed safely may be mounted read only. Easy Movie then reports that the files could not be changed.

## Catalog

After the groups of your lists come the movies and series of [Cinemeta](https://v3-cinemeta.strem.io), the metadata service of Stremio, and the catalogs of the [addons](#addons) you added. See [Groups](#groups).

Select a poster to open its details: poster, year, IMDb rating, genres, running time, director, cast and description. A series also shows its seasons and episodes with their air dates, and the description below the poster follows the highlighted episode. **Add to favorites** saves the title in **Favorites**, where it then shows a star, and **Menu** on a poster does the same without opening it.

When the title is also in your lists, found by the Cinemeta details of a video folder or by name and year, the details show **In your lists** with the list name and a **Play** button, which opens the movie or series from your lists. Descriptions are in English.

When the title is downloaded, a green check shows on its poster and before **Downloaded**, or the number of episodes downloaded of a series, and each downloaded episode has a green check. A title is downloaded when it is in a video folder of your lists, or when a download from its sources ended, in whichever folder it is. The details of a movie or series of a video folder show the same check.

### Sources

When an addon that gives sources is installed, movie details have a **Sources** button, and selecting an episode of a series does the same for that episode. The sources open over the whole screen, with the small poster of the title at the top, its name, and its year, or the season, episode and name of an episode. The addons are asked at the same time, and their sources show as they answer, while the top says which addons are still searching. An addon that fails is named, and so is one that has not answered after 8 seconds, while its sources still join the list when they arrive. Sources that arrive do not move the selection: the selected source stays where it is on the screen.

Each source shows its quality, as **4K**, **1080p**, **720p** or **SD**, its file or release name, whether it is a **Torrent**, with the download icon, or a **Direct link**, with the play icon, its size, seeds and addon when the addon gives them, and the flags of its languages, read from the flags the addons put in the names and from words such as `Dublado`, `Legendado`, `Dual Audio`, `MULTI`, `PT-BR`, `ITA` or `FRENCH`:

| Flag | Languages |
| --- | --- |
| Brazil | Portuguese (Brazil): the Brazilian flag, `PT-BR`, `Dublado`, `Nacional`, and the Portugal flag in the names of the Brazilian sites, as Comando and BluDV |
| Portugal | Portuguese (Portugal) |
| United Kingdom | English |
| Spain, France, Italy, Germany, Japan, South Korea, China, Russia | Spanish, French, Italian, German, Japanese, Korean, Chinese and Russian |
| Globe | Multi audio |
| Two speech bubbles | Dual audio |
| Subtitle lines | Subtitled, as `Legendado` |
| Gray badge with the code | Any other language, as `HI` or `PL` |

A source with more than four languages shows three flags and the number of the others, as `+2`.

The left side has the filters, with how many sources each one has: **All sources**, then **Quality**, **Kind**, **Language** and **Addon**, each shown when the sources have more than one value of it. OK turns a filter on or off, with a check, and only one value of each group is on at a time. The filters of different groups combine, as **1080p** with **Portuguese (Brazil)**, and the counts of each group count the sources that the filters of the other groups leave, so a count is what choosing that filter shows. **All sources** turns them all off.

**Order**, at the top right, chooses how the sources are listed:

- **Best first**: torrents without seeds last, then by quality, then the most seeds and the largest. This is the order at first.
- **Quality**: 4K first, the largest first within each quality.
- **Largest first**: by size.
- **Most seeds first**: torrents by seeds, direct links after them.
- **Addon**: in the order the addons were added, each in the order it gave.

The order chosen is kept for the next time.

- **Torrent**: goes to [Downloads](#downloads), into the download folder. When it is a pack of a whole season or collection, only the chosen file is downloaded. Episodes chosen one by one from the same pack download together, each with its own row in **Downloads**. Nothing of the pack downloads until its details arrive, and then only the chosen files do, also when Easy Movie was closed meanwhile.
- **Direct link**, with the play icon: OK offers **Watch now**, which plays it at once with the request headers the addon asks for and the [playback controls](#playback-controls), or **Download**. A download goes to [Downloads](#downloads), into the download folder, named after the title: an episode as `Series/Series S01E02.mp4`, a movie as `Movie (1999).mp4`. It continues after a lost connection and after Easy Movie closes, and shows in the catalog with the poster of its title once it ends. When the server does not answer, or the connection drops, it tries again by itself from where it stopped, five times over about 15 minutes, and shows **The connection failed, trying again** meanwhile, while the other downloads go on. A link that is gone fails at once. A live stream made of segments, as HLS, cannot be saved, and Easy Movie says so.

**Left** goes to the filters, **Right** comes back to the sources, and **Up** goes to **Order**. **Back** closes the sources, with the details as they were. When the download folder has less free space than the torrent needs, Easy Movie names the folder, its free space and the size of the torrent, and offers **Change folder**.

### Addons

The puzzle piece in the toolbar opens **Addons**, the Stremio addons whose catalogs and sources Easy Movie uses. A Stremio addon is a web address that describes itself in a `manifest.json` file and answers with catalogs, details, sources or subtitles.

- **Cinemeta** is built in and always listed first.
- **Discover addons** lists the addons of the community. See [Discover addons](#discover-addons).
- **Add addon** asks for the address of an addon. Paste its `manifest.json` address, the address without `manifest.json`, or a `stremio://` install link. Typing an address with the remote is slow, so paste it from a phone with [Kore](https://kodi.wiki/view/Kore) or Yatse while the keyboard is open.
- Each addon shows its logo, version, what it gives (catalogs, details, sources, subtitles), for which types, and its server.
- Select an addon to **Update addon**, which reads its manifest again, or **Remove addon**.
- An addon that must be configured first, such as one that asks for a language or an account, shows the address of its configuration page. Configure it there on a phone or computer, and add the address it gives, or find the addon in **Discover addons**, which does it with a QR code.

The catalogs of an addon that can be shown without a search or a genre appear in the groups, after the ones of Cinemeta. Catalogs of movies and series with the same name, as Netflix, show their type, and a catalog without a name takes the name of its addon. Their titles open with the details of the addon when it gives them, or of Cinemeta. The sources of addons are listed in [Sources](#sources).

### Discover addons

**Discover addons**, in **Addons**, lists the addons of [Stremio Addons](https://stremio-addons.net), the list of Stremio addons kept by the community, read from its [public API](https://docs.stremio-addons.net/developers/api). It shows the addons whose catalogs or sources Easy Movie uses, the most starred first. Addons of subtitles or live TV only, and adult addons, are left out.

- Each addon shows its logo, its stars, its description, what it gives and for which types, and on the right **Installed** with a green check, **Configure first**, or **Configurable**.
- **Search** finds addons by words of their name and description. Search again with nothing typed to list them all.
- **Show** goes through **All**, **Sources** and **Catalogs**, to list only the addons that give sources or catalogs.
- OK on an addon shows its description and offers **Install**, which adds it as **Add addon** does, reading its manifest from its own address. A **Configurable** addon also offers **Configure on the phone**, to choose its options first, as to add a debrid account.
- OK on an installed addon offers **Update addon** and **Remove addon**. An addon counts as installed when one with its id is, as one configured with other options.
- The list is read once a day and saved. When stremio-addons.net cannot be reached, the saved list shows with a line that says so, and without one, Discover addons says why and lists nothing until it is opened again.

#### Configure on the phone

An addon marked **Configure first** must be configured on its site before it is installed, as one that asks for an account or for the catalogs to show. OK offers **Configure on the phone**, which shows a QR code and the address it opens:

1. Point the camera of a phone on the same network as the TV at the QR code. It opens a page of Easy Movie.
2. **Open the configuration** opens the configuration page of the addon. Choose its options there.
3. Copy the install link it gives at the end, with its copy button or by holding its install button, paste it on the page of Easy Movie and select **Send to the TV**. A `stremio://` link works too.

Easy Movie reads the link as **Add addon** does and adds the addon. The page says so, or why it could not, as when the link is still the one of the addon before its configuration, and so does the TV, which closes the QR code a moment after the addon is added. The page is served only while the QR code is on the screen, on a free port, at an address with a random part that only the QR code gives, and its link is never written to the log of Kodi.

## Downloads

The download icon at the end of the toolbar opens **Downloads** on a screen of its own, with the torrents and the direct links downloaded from the catalog. The main screen stays as it was behind it.

- **Add magnet link**, at the top, asks for a magnet link or the web address of a `.torrent` file. Typing a long link with the remote is impractical, so paste it from a phone with a remote app such as Kore or Yatse while the keyboard is open.
- **Add .torrent file** picks a `.torrent` file, for example one copied to a USB drive.
- **Change folder** chooses where downloads are saved. On LibreELEC, a folder on the SD card asks for confirmation first, since downloads write a lot and wear cards out. Use a USB drive or hard disk instead. The folder and its free space show on the right of the buttons.
- **Clear list** takes every download off the list at once, after a confirmation, and keeps their files. When some have not finished, it asks whether to clear **Only finished** ones or **Clear all**, which stops the others.
- Below the buttons, a line tells how many downloads there are, how many are downloading and how many are queued, and the total download and upload speeds.
- Each download has a row with its poster, or a download icon, its place in the queue, its name, **Torrent** or **Direct link**, what it is doing, a progress bar, and the columns **Size**, **Speed**, **Left** and **%**. The heading of the column the list is ordered by is in blue. The rows update every two seconds. When the list does not fit, a scroll bar on its right shows how near its end the selection is.
- On the left are the filters **All**, **Downloading**, **Queued**, **Paused** and **Finished**, with how many downloads each has, and **Waiting for the folder** while a download waits for its drive. **Up** and **Down** show the downloads of each.
- Below the filters, **Order** sorts the list by **Priority**, the order in which they download, which is the first, **Name**, **Progress**, **Size**, **Date added**, newest first, **Status**, downloading first, or **Speed**, fastest first. The order is kept for the next time. A row stays where it is while the list updates, so the highlight never jumps: the list is sorted again when **Downloads** opens, when an order or filter is chosen, and when a download moves in the queue.
- **At the same time** tells how many downloads download at once, 2 by default. **OK** changes it from 1 to 5, as does **Downloads at the same time** in the settings.
- **OK** or **Menu** on a download opens its menu: **Pause** or **Resume**, **Download first**, **Move in the queue**, **Download last**, **Remove from the list** and **Remove and delete files**. With **Move in the queue**, the row gets a yellow frame and **Up** and **Down** move it in the queue, among the downloads shown, until **OK** puts it down. **Back** puts it back where it was. An episode chosen from a season pack has its own row: **Pause**, **Resume** and **Remove** act on that episode alone, and its place in the queue is that of its pack, since the episodes of a pack download together. A finished download has only the two **Remove** options.
- The engine pauses downloads when the folder is full. They then show **No space left in the folder** instead of paused, and go on after space is freed.
- When the download folder is not available, as when its USB drive or hard disk is unplugged or failing, **Downloads** still opens, marks the folder as not available and offers **Change folder**. Adding a torrent or a direct link asks for another folder first. The downloads of that drive wait for it, shown as **Waiting for the folder**, instead of downloading into the memory of the device, and go on by themselves when it returns, with a notice.

| Key | On the buttons | On the left | On a download |
| --- | --- | --- | --- |
| **Up / Down** | **Down** moves to the downloads, or to the left side when there are none. | Move between the filters, **Order** and **At the same time**. Up on the first filter moves to the buttons. | Move between downloads. Up on the first moves to the buttons. While moving a download, move it. |
| **Left / Right** | Move between the buttons. | **Right** moves to the downloads. | **Left** moves to the left side. |
| **OK** | Use the button. | On a filter, move to its downloads. On **Order** and **At the same time**, change them. | Open the menu of the download, or put down the one that moves. |
| **Menu** | | | Open the menu of the download. |
| **Back** | Close **Downloads**. | Close **Downloads**. | Move to the left side, or put back the download that moves. |

Downloads keep going after the screen is closed, while Kodi runs. When Kodi starts, unfinished downloads resume, in the order of the queue. Add the download folder as a video folder to see what you downloaded in the catalog.

### The queue

Torrest, the torrent engine, has no queue that can be changed: it only pauses and resumes torrents, and libtorrent starts them in the order they were added. So Easy Movie keeps the order itself, in `priority.json`, and the background service of Easy Movie follows it, also while Easy Movie is closed:

- The first downloads in the queue download, as many as **At the same time** says, and the service pauses the others, which show as **Queued**. A change of the order is followed within a second. A new download goes at the end of the queue.
- Torrents and direct links share the queue. Direct links download one at a time, so a second one waits its turn even when there is room.
- A download that got less than 2 MB in the last 3 minutes, as a torrent without seeds, does not hold up the others: the next one in the queue starts too, up to 3 more.
- A download you pause stays paused until you resume it, also after Kodi restarts, and the next one takes its turn. A resumed download downloads when its turn comes. A torrent that was paused before Easy Movie kept a queue, when the service first sees it, counts as paused by you.
- A direct link gives up its turn to one moved before it only when its server can go on from where it stopped, as most can. Otherwise it ends first, since stopping it would lose what it downloaded.
- The queue only decides which downloads run. It does not split the speed between those that run, which the peers of each torrent and the servers decide.

While [Easy Channel](../script.m3u.channels/README.md) is open, the torrents pause, and they go on by themselves within a few seconds of closing it. The many connections of a torrent can leave a live channel waiting for its video on a home router. A download you paused yourself stays paused, and the direct links keep downloading, one at a time, in the order of the queue.

Torrent downloads also upload to other people while they run. The upload speed is limited in the settings. You are responsible for what you download.

### Torrent engine

Easy Movie downloads with [Torrest](https://github.com/i96751414/torrest-cpp) 0.0.8, a torrent engine built on libtorrent with a REST API, released under the MIT license. Its executables for Linux (arm64, armv7, x64, x86), Android (arm64, arm, x64, x86), Windows (x64, x86) and macOS (x64, which Apple silicon Macs run with Rosetta) are in `resources/bin`, with its license and their SHA-256 checksums. Easy Movie copies the one of the device into its data folder, starts it as a separate process on port 61235 when **Downloads** opens or when Kodi starts with unfinished downloads, and stops it when Kodi quits. A failure of the engine does not stop Kodi. Torrest creates the folder of a download again when it is gone, so before it starts, the downloads whose folder is gone are moved aside to `held` in its data folder, and Easy Movie checks the folders every 5 seconds while it runs. They come back when their folder does.

## AI assistant

With [Easy AI](../script.easy.ai/README.md) turned on, an AI assistant such as Claude or ChatGPT can use Easy Movie when you ask it to:

| Tool | What it does |
| --- | --- |
| `movies_downloads` | Lists the downloads as **Downloads** shows them, with their state, progress and place in the queue, and the free space of the folder. |
| `movies_search` | Searches your lists and folders, and the catalog of Cinemeta. |
| `movies_details` | The details of a movie or series, with its episodes, how far each was watched and which are on the device. |
| `movies_sources` | Asks your addons for the sources of a movie or of one episode, all at once, and answers after 8 seconds at most with those that answered, naming the addons that did not. |
| `movies_download` | Downloads a source, or a magnet link, into the download folder, as **Downloads** does. |
| `movies_pause_download` | Pauses or resumes a download. A resumed one downloads when its turn comes. |
| `movies_move_download` | Moves a download in the queue: first, last, or one place up or down. |
| `movies_remove_download` | Takes a download off the list, keeping its files. One that has not finished stops, so the assistant asks you first. |
| `movies_play` | Plays a movie or an episode where it stopped, the next episode of a series, or a direct link of the sources, with the progress, subtitles and controls of Easy Movie. |
| `movies_open` | Opens a screen of Easy Movie on the TV, for you to use with the remote: the catalog, the series, **Downloads**, **Search** with the words asked, or the details or sources of a title. |

`movies_open` answers at once, before the screen shows. When Easy Movie is already open, what is over its main screen closes first, as the details or another screen, and the screen asked for opens over the main screen, so **Back** returns to it. It never stops what plays: while a video plays with the playback controls of Easy Movie, Kodi opens no screen over them, and the assistant says so instead. A screen asked for while Easy Movie waits on a dialog, as the keyboard or a list to choose from, opens when that dialog closes, if it closes within 30 seconds.

The assistant gets names, short ids and the names of the addons, never the addresses of your lists, addons or sources, which may hold passwords. It cannot delete files, and it does not take a direct link off the list before its end, since that discards what was downloaded. It uses the download folder chosen in **Downloads**: choose one there first. The tools are declared in `resources/mcp.json`, and answered by `resources/lib/assistant.py`.

## Managing lists

The list manager opens over the catalog, and the genres behind it are reloaded after every change.

- **Add list** adds a list from a web address or a file, or a folder with videos, and suggests a name.
- Select a list to **Update list**, **Rename list**, **Export clean M3U** or **Delete list**.
- **GitHub** opens the repository manager.
- **Removed movies** lists what you removed. Select movies to restore them.
- **Settings** opens the add-on settings.

### GitHub repositories

**Search lists** reads every `.m3u` and `.m3u8` file of a repository and shows the ones not added yet, with their size. When a repository has more than 30 lists, a filter narrows them first. Empty files are left out of the results. Files without movies and playlists of a single stream are skipped when adding, and the summary shows how many were skipped.

**Add repository** accepts `owner/name`, a GitHub address, or the address of a folder, and searches it right away. **Delete repository** removes a repository and keeps the lists added from it.

| Suggested repository | Content |
| --- | --- |
| [OnlineM3U/publicdomainm3u](https://github.com/OnlineM3U/publicdomainm3u) | Public domain movies and TV shows hosted by the Internet Archive, with posters and genres. |

The repository is maintained by a third party. Searches use the public GitHub API, which allows about 30 searches per hour from one network.

## Movies and TV shows menus

When Kodi's movie library is empty, selecting **Movies** in Kodi's main menu opens Easy Movie instead of the empty video sources. When the TV show library is empty, **TV shows** opens Easy Movie on the **Series** group. Closing Easy Movie returns to the main menu. When a library has content, Kodi's own screens open as usual.

Turn off **Open Easy Movie from the Movies menu** or **Open Easy Movie from the TV shows menu** in the settings to keep Kodi's behavior. This works with the Estuary skin, whose Movies and TV shows entries Easy Movie recognizes.

## Settings

| Setting | Default | Purpose |
| --- | --- | --- |
| Open Easy Movie from the Movies menu | On | Open Easy Movie when **Movies** is selected in Kodi's main menu and the movie library is empty. |
| Open Easy Movie from the TV shows menu | On | Open Easy Movie on the series when **TV shows** is selected and the TV show library is empty. |
| Easy Movie player controls | On | Show the controls of Easy Movie over movies, episodes and the direct links of the catalog. Off uses the controls of the Kodi skin, without the speed button. |
| Play the next episode when one ends | On | When an episode of your lists ends, play the next one. Off only offers it near the end. |
| Download subtitles automatically | On | Turn on a subtitle from OpenSubtitles when a movie has none in the subtitle language. |
| Subtitle language | Portuguese (Brazil) | Language of the online subtitles: Portuguese (Brazil), Portuguese, English or Spanish. English is also tried after the other languages. |
| Offer to remove movies that fail to play | On | Show the removal dialog after a failed playback. |
| Look up posters and details of folder videos on Cinemeta | On | Fetch posters and details of the movies and series of video folders. |
| Download folder | Not set | Folder for torrent downloads. **Downloads** asks for it the first time. |
| Upload limit (KB/s, 0 for no limit) | 200 | Maximum upload speed of torrent downloads. |
| Resume downloads when Kodi starts | On | Start the torrent engine with Kodi when there are unfinished downloads. |
| Downloads at the same time | 2 | How many downloads download at once, from 1 to 5. The others wait their turn in the queue. Also changed in **Downloads**. |
| Update lists every (hours) | 12 | Web lists are downloaded again after this interval. The saved copy is used when the provider is offline. |
| Check timeout (seconds) | 8 | Advanced. Time to wait for each stream during a check. |
| Movies checked at the same time | 10 | Advanced. Parallel requests during **Check movies**. |

## Supported M3U features

- `#EXTINF` duration, names with `tvg-logo`, `tvg-name` and `group-title`, including several genres separated by semicolons.
- `#EXTGRP` groups.
- `#EXTVLCOPT` user agent, referrer, origin and cookie options, sent as HTTP headers.
- `#KODIPROP` properties, such as `inputstream.adaptive` settings.
- HTTP, HTTPS and the other protocols Kodi plays. Checks only test HTTP and HTTPS streams.

## Data and privacy

Easy Movie stores its data in Kodi's add-on data folder, `userdata/addon_data/script.m3u.movies`, separate from Easy Channel.

| File | Content |
| --- | --- |
| `lists.json` | Added lists, with their names and addresses. |
| `cache/` | Saved copies of the lists. |
| `removed.json` | Removed movies. |
| `favorites.json` | Favorite movies and series. |
| `progress.json` | Playback position and watched state of movies and episodes. |
| `added.json` | When each movie first appeared in the lists, for showing the newest first. |
| `metadata.json` | Cinemeta details of the movies and series of video folders. |
| `watchlist.json` | Catalog titles added to **Favorites**. |
| `picks.json` | The files chosen from torrents of season packs, by torrent. |
| `priority.json` | The order in which the downloads download, and the torrents you paused. |
| `downloads.json` | The order of the list of **Downloads**. |
| `addons.json` | Stremio addons added in **Addons**, with their addresses and manifests. |
| `community.json` | The addons of stremio-addons.net shown in **Discover addons**, saved for a day. |
| `searches.json` | The last search and the last 10 searches. |
| `sources.json` | The order of the sources chosen last. |
| `assistant-sources.json` | The sources listed for the AI assistant in the last hours, so it can download or play one of them. |
| `torrest/` | The torrent engine, its settings, log and saved downloads. |
| `subtitles/` | Subtitles downloaded from OpenSubtitles for the movie playing. |
| `repositories.json` | GitHub repositories, once the suggested one is changed. |

Easy Movie connects only to the addresses of your lists, streams and posters, to `api.github.com` and `raw.githubusercontent.com` when you search a repository, to `v3-cinemeta.strem.io` and `cinemeta-catalogs.strem.io` to look up the videos of folders, sending their titles, and to show the catalog and its searches, to `opensubtitles-v3.strem.io` and the `strem.io` servers of its files for subtitles, sending the IMDb id of the movie or episode, the name of its file and the OpenSubtitles hash of the file, which is computed from its size and its first and last 64 KB, to the addresses of the Stremio addons you add, which also receive the words of a search when they can search, to `stremio-addons.net` when **Discover addons** opens and its saved list is more than a day old, sending nothing but the request for the list, and to the servers of the logos of its addons, and, for torrent downloads, to the trackers and peers of the torrents you add. The Cinemeta lookups of folders and the automatic subtitles can be turned off in the settings. It sends no usage data. While the QR code of **Configure on the phone** is on the screen, Easy Movie answers on the home network on a free port, for the page of the phone, and stops when the QR code closes.

## Known limitations

- A check confirms that a stream server answers, not that the movie plays. Movies that pass a check can still fail, and are then offered for removal after playback.
- Series are recognized by episode codes in the names. Episodes without a code are shown as movies.
- Kodi's own dialogs, such as confirmations, selection lists and the keyboard, use the style of the current skin.
- Kodi opens no window while a dialog is on the screen. Easy Movie started then, as from its tile or by the AI assistant, opens once the dialog closes, or not at all when it stays open for 30 seconds. While a video of Easy Movie plays, its playback controls are such a dialog, and starting Easy Movie does nothing.
- The catalog shows catalogs of movies, series and anime. Catalogs of live TV and catalogs that need a search or a genre are left out of the groups. **Search** asks an addon with one search catalog of each type, and shows the first page of what each source finds.
- A title of the catalog that is also in your lists shows twice in a search, as the movie or series of your lists and as the title of the catalog, whose details offer **Play** from your lists.
- Direct links from addons play without saving progress, and their titles are not marked as watched.
- **Discover addons** reads the API of stremio-addons.net, which its makers call experimental. If it changes, Discover addons says it cannot read the list, and addons can still be added by their address. The other hosts of an addon that the site lists, its instances, are not shown. What an addon gives is what it gave when the site read it: **Install** reads its manifest again, and offers its configuration when it now asks for one.
- Online subtitles depend on the OpenSubtitles v3 service of Stremio, which may change. A subtitle of another release of the movie can be out of sync. Rare and very new titles may have none in Portuguese.
- While a movie is paused, the Kodi skin also shows its own time bar at the top of the screen. Subtitles are drawn behind the playback controls while these are shown.

## Disclaimer

Easy Movie does not provide any content. It plays the lists you add, and you are responsible for using only lists you are allowed to watch. The suggested repository lists public domain movies and is maintained by a third party, not by this project.

The catalog comes with Cinemeta only, which gives posters and details, not videos. Easy Movie includes no addon with sources. The Stremio addons you add, and what you download or play from them, are your choice and your responsibility.

## Development

Easy Movie shares its design and most of its code with Easy Channel. Each add-on keeps its own copy, as the repository conventions ask for self-contained add-ons. `m3u.py`, `probe.py`, `github.py` and `storage.py` are the same modules, with the defaults and the `#EXTINF` duration that movies need. `watcher.py` also records progress, and `series.py` is specific to Easy Movie. `series.py`, `folders.py`, `cinemeta.py`, `stremio.py`, `search.py`, `sourcelist.py`, `community.py`, `phonelink.py`, `subtitles.py`, `torrents.py`, `priority.py`, `direct.py` and `drives.py` do not import Kodi modules and can be tested with a regular Python 3 interpreter.

| Path | Purpose |
| --- | --- |
| `default.py` | Opens the main window, or one of its screens when called with `home`, `series`, `downloads`, `search`, `details` or `sources` and their arguments, as the AI assistant does, or answers the AI assistant of Easy AI when called with `mcp`. When Easy Movie is already open, the screen asked for opens in it. |
| `service.py` | Background service for the Movies and TV shows menus, the torrent engine, the files chosen from packs and the direct links. |
| `resources/lib/gui.py` | Main window with the groups of the lists and the catalogs, the search screen, movie and series details, the details of catalog titles, sources, addons, the Downloads screen, list manager and repository manager. |
| `resources/lib/search.py` | The search: the titles of the lists that match, the results of each source with the filters and their counts, and the recent searches. |
| `resources/lib/sourcelist.py` | The sources of a title: what each addon answered, the quality, kind and languages of each source, the filters with their counts, and the orders. |
| `resources/lib/downloads.py` | Adding, pausing, resuming, removing and moving downloads, shared by **Downloads** and the AI assistant. |
| `resources/lib/priority.py` | The queue of the downloads: their order, how many download at the same time, and what the background service pauses and resumes to follow it. |
| `resources/lib/direct.py` | The direct links: their files, and the service that downloads them one at a time, in the order of the queue. |
| `resources/lib/drives.py` | Whether a download folder can take files now, and its free space. |
| `resources/lib/assistant.py` | The tools of the AI assistant of Easy AI, declared in `resources/mcp.json`. |
| `resources/lib/series.py` | Episode recognition and grouping into series. |
| `resources/lib/folders.py` | Video folders: finds the videos and describes them as an M3U list. |
| `resources/lib/cinemeta.py` | Cinemeta catalogs, search, details and episodes. |
| `resources/lib/stremio.py` | Stremio addons: manifests, catalogs and their searches, details, and sources with their languages. |
| `resources/lib/community.py` | The addons of stremio-addons.net for **Discover addons**: the pages of its API, what each addon gives, and the saved list. |
| `resources/lib/phonelink.py` | The page of the phone for **Configure on the phone**, its server and its QR code. |
| `resources/lib/qrcodegen.py` | QR codes, by [Project Nayuki](https://www.nayuki.io/page/qr-code-generator-library) under the MIT License, the same copy as in Easy AI. |
| `resources/lib/torrents.py` | Torrent engine: starts Torrest and uses its API, and keeps the files chosen from packs downloading alone. |
| `resources/bin/` | Torrest executables for each platform, with their license and checksums. |
| `resources/lib/watcher.py` | Playback from the video playlist of Kodi, the next episode queued after each one, progress and failure detection, and the direct links of the catalog. |
| `resources/lib/controls.py` | Playback controls over the video, with the subtitle and audio tracks, the online subtitles, the speed and the next episode button. |
| `resources/lib/subtitles.py` | OpenSubtitles search, ranking, file hash and download. |
| `resources/lib/m3u.py` | M3U parsing and writing. |
| `resources/lib/probe.py` | Stream checks. |
| `resources/lib/github.py` | GitHub repository search. |
| `resources/lib/storage.py` | Lists, cache, favorites and the catalog titles of Favorites, removed movies, progress, Cinemeta details and addons. |
| `resources/lib/movies_menu.py` | Movies and TV shows menu service, which also runs the torrent engine and the direct links, follows the queue of the downloads, and turns off Sync playback to display when the speed button left it on. |
| `resources/skins/default/` | Window layouts and textures. |

Toolbar tools are declared in `TOOLS` in `resources/lib/gui.py`.

The window layouts are generated by `tools/generate_m3u_movies_skin.py` in the repository root, which reuses the palette, toolbar, genres and managers of `tools/generate_m3u_channels_skin.py`. A palette change in the Easy Channel generator applies to both add-ons after running both scripts.

The icon, fanart, header symbol and poster placeholder are drawn by `tools/generate_easy_movie_art.py`, with the colors and shapes of Easy Channel's artwork, which also copies the next episode icon of Easy Music. It needs Pillow and the [Inter](https://rsms.me/inter/) font, released under the SIL Open Font License. Pass the folder that holds `Inter-Bold.ttf` and `Inter-Medium.ttf` as its argument.

The flags of the languages of the sources, in `resources/skins/default/media/flag-*.png`, are drawn by `tools/generate_easy_movie_flags.py`, simplified so they read at the size of a row. It needs Pillow.

## License

MIT. See [LICENSE](LICENSE).

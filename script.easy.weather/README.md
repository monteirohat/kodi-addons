# Easy Weather

Easy Weather shows the weather in the design of Easy Channel, Easy Movie and the Monteiro skin, from [Open-Meteo](https://open-meteo.com), which is free and needs no account or key. The weather now stays on the left, and today, the next days and the location each have a section on the right. Each day of the week also has a screen of its own.

![Easy Weather](resources/screenshots/screenshot-01.jpg)

## Features

- **The weather now**, on the left: the place, the sky, the temperature, the highest and lowest of the day and the temperature it feels like, with the time of the last update.
- **Today**: the next 24 hours, each with its hour, sky, temperature and chance of rain, and the details of the day: humidity, wind and where it comes from, the chance and the amount of rain, the UV index, the sunrise and the sunset.
- **Next days**: the forecast of the week, a day on each row with its sky, chance of rain, wind and highest and lowest temperatures. **OK** on a day opens the screen of that day.
- **The screen of a day**: see [below](#the-screen-of-a-day).
- **Location**: the place of the forecast and where it comes from, **Search for a city**, **Use the location of Kodi** and **Update now**.
- The forecast updates by itself every 30 minutes. When it cannot, as when the internet is down, the last forecast stays on the screen and says from when it is, and Easy Weather tries again after 20 seconds, then after longer and longer waits, up to 10 minutes. The weather of the hour then comes from that forecast.
- The temperature, the wind and the rain are in the units of the regional settings of Kodi: Celsius or Fahrenheit, and km/h, m/s, mph or knots.
- The hours are the hours of the place of the forecast.
- Interface in English and Brazilian Portuguese.

![The next days](resources/screenshots/screenshot-02.jpg)

## The location

Easy Weather shows the weather of:

1. The city chosen in **Location > Search for a city**, when there is one. The search takes the name of a city, as `Curitiba`; `Paris, France` keeps the places whose state or country has `France`.
2. Otherwise, the location of the weather of Kodi: the location Kodi shows in **Settings > Services > Weather**, with its coordinates, from the settings of its weather add-on. Easy Weather reads the add-ons that keep their locations as [Open-Meteo](https://github.com/OpenHT/weather.openmeteo) does, with the coordinates of each location.
3. Without either, Easy Weather opens on **Location** and asks for a city.

**Use the location of Kodi** forgets the chosen city and follows the weather of Kodi again.

## Using Easy Weather

| Key | On the sections | On the right |
| --- | --- | --- |
| **Up / Down** | Move between Today, Next days and Location. | Move between days, or between the buttons of Location. |
| **Left / Right** | **Right** moves to the section. | Move between the hours of Today. **Left** from the first one returns to the sections. |
| **OK** | Move to the section. | Open the screen of a day of Next days, or press a button of Location. |
| **Back** | Close Easy Weather. | Return to the sections. |

## The screen of a day

**OK** on a day of **Next days**, today too, opens a screen with what Open-Meteo has for that day:

- At the top, the days of the week, with the selected one as the title of the screen.
- On the left, the place, the sky of the day, the highest temperature, the highest and lowest, and the sunrise and the sunset. For today, also the weather now: the temperature, the sky, the temperature it feels like, the humidity and the wind. At the bottom, when the forecast was updated, as on the main screen.
- On the right, the hours of the day, each with its hour, sky, temperature and chance of rain: today's from the current hour, and those of the other days from 6:00, with the hours of the night to the left. Under them, the details of the day: the chance and the amount of rain, the strongest wind and where it comes from most, the strongest gusts, the average humidity, the highest UV index, and the lowest and highest temperature it feels like.

A detail the forecast does not have shows as —. When the forecast has nothing for the day, the screen says so. While the screen is open, the forecast goes on updating, and the screen shows the new one.

| Key | On the days | On the hours |
| --- | --- | --- |
| **Left / Right** | Move to the day before or after. They stop at the first and the last day. | Move between the hours of the day. |
| **Down / Up** | **Down** moves to the hours. | **Up** returns to the days. |
| **OK** | Move to the hours. | |
| **Back** | Return to Next days, with the day of the screen selected. | Same. |

## AI assistant

With [Easy AI](../script.easy.ai/README.md) turned on, an AI assistant such as Claude or ChatGPT can use Easy Weather when you ask it to:

| Tool | What it does |
| --- | --- |
| `weather_now` | The weather now: the sky, the temperature and the temperature it feels like, the humidity, the wind and where it comes from, the UV index, today's highest and lowest, rain, sunrise and sunset, and the next hours. |
| `weather_forecast` | The forecast of the next 7 days, or of one day with its hours: today, tomorrow, a day of the week, as `saturday` or `sábado`, or a date. |
| `weather_open` | Shows Easy Weather on the TV: **Today**, **Next days**, **Location**, or the screen of a day. |

`weather_now` and `weather_forecast` answer from the last forecast, which the service updates every 30 minutes, so the assistant does not wait for the internet. They give the place and when the forecast was updated, and say when it is old. Only without a forecast of the place, as right after choosing a city, Easy Weather fetches one, once.

`weather_open` answers at once, before the screen shows. When Easy Weather is closed, it opens on that screen, and **Back** from the screen of a day returns to Next days, with that day selected. When Easy Weather is already open, the screen shows in it, and no second Easy Weather opens: the screen of a day on screen shows the other day asked for, and closes for another screen, as Kodi's keyboard of the search for a city does. Without a place, Easy Weather opens on **Location**.

The tools are declared in `resources/mcp.json`, and answered by `resources/lib/assistant.py`.

## With the Monteiro skin

**Weather**, after **Music** on the home screen of the Monteiro skin, opens Easy Weather, or offers to install it. While Easy Weather is installed, a service keeps the weather of the home screen up to date: the temperature next to the name of the tile, and the sky of now as its icon. With the Monteiro skin, the temperature of the window shows in a larger font.

The service sets these properties of the home window, which other skins can show too:

| Property | Example |
| --- | --- |
| `Window(Home).Property(EasyWeather.Temperature)` | `28°` |
| `Window(Home).Property(EasyWeather.Condition)` | `Partly cloudy` |
| `Window(Home).Property(EasyWeather.Icon)` | `partly-day`, for the image `weather-partly-day.png` of the media of Easy Weather |
| `Window(Home).Property(EasyWeather.Location)` | `São Paulo` |
| `Window(Home).Property(EasyWeather.High)`, `EasyWeather.Low` | `31°`, `22°` |

## Development

| Path | Purpose |
| --- | --- |
| `default.py` | Opens the main window, or answers the AI assistant of Easy AI when called with `mcp`. |
| `service.py` | Fetches the forecast every 30 minutes, tries again when it fails, and keeps the weather of the home screen. |
| `resources/lib/assistant.py` | The tools of the AI assistant of Easy AI, declared in `resources/mcp.json`. |
| `resources/lib/navigation.py` | Requests to show a screen, passed to the Easy Weather on screen, so it runs once. |
| `resources/lib/gui.py` | Main window, sections, search for a city, and the worker that updates the forecast while the window shows. |
| `resources/lib/day.py` | The screen of a day, which reads the forecast from the main window. |
| `resources/lib/kodi.py` | What the window and the service share in Kodi: the strings, the units and formats of the regional settings, the location of the weather of Kodi, and the properties of the home screen. |
| `resources/lib/weather.py` | Open-Meteo: the forecast, the search for places, the retries, and what Easy Weather shows of an answer. It does not import Kodi modules: `python3 resources/lib/weather.py "São Paulo"` prints the forecast of a city. |
| `resources/lib/store.py` | The files of the profile folder: the chosen city, `place.json`, and the last forecast, `forecast.json`. |
| `resources/skins/default/` | Window layouts, of the main screen and of the screen of a day, and icons. |

The forecast comes from the [forecast API](https://open-meteo.com/en/docs) of Open-Meteo, with `timezone=auto`, so its hours are the hours of the place, and the search from its [geocoding API](https://open-meteo.com/en/docs/geocoding-api). One request brings the weather now, the hours of eight days and the days, with what the screen of a day shows; a forecast kept by a version before 1.1.0, without those details, is fetched again at once. A request that fails is asked again after 2 and 5 seconds, as the DNS of a device that downloads a lot fails now and then for a few seconds. The weather data of Open-Meteo is under the [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) license; Easy Weather credits it under the time of the last update and in **Location**.

The arguments of `RunScript` open Easy Weather on a screen, or show it in the Easy Weather already open: `RunScript(script.easy.weather,screen=days)` (or `today`, `place`), or `day=2027-01-02` for the screen of a day.

The window layouts are generated by `tools/generate_easy_weather_skin.py`, with the palette and parts of the Easy Channel generator. The icon, fanart, header symbol and the icons are drawn by `tools/generate_easy_weather_art.py`, which needs Pillow and the [Inter](https://rsms.me/inter/) font. The icons of the weather are also copied to the Monteiro skin by its generator. The screenshots show a forecast of São Paulo.

## License

MIT. See [LICENSE](LICENSE).

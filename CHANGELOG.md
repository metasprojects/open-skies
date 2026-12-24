# Changelog

## 0.2.2 (release candidate, 2026-12-23)

- **NOCustomMaps 1.5.1.** Install mods puts in NOCustomMaps 1.5.1 and updates 1.5.0 where it is. 1.5.1 switches back
  on what 1.5.0 had to leave off on game 0.35: raised lakes are water again, AI aircraft follow the ground, AI road
  routes are fast on big maps, the HUD landing guide shows from far out, and custom maps show in the mission editor's
  New Mission panel. A newer loader is never replaced with an older one.

## 0.2.1 (release candidate, 2026-12-21)

- **Nuclear Option 0.35.** The game moved to Unity 6 and NOCustomMaps 1.4.2 loads no maps on it. Install mods now
  puts in NOCustomMaps 1.5.0 (the update for game 0.35), and **updates an older NOCustomMaps where it is** (no second
  copy). Setup shows the installed loader's version and says when it's too old.
- BepInEx 5.4.23.6 (5.4.23.5 and later write their log on Unity 6).
- Published maps list game 0.35.3 and need NOCustomMaps 1.5.0 or later.
- Maps made with earlier versions don't need rebuilding: they load on game 0.35 with the new loader.

## 0.2.0 (release candidate, 2026-12-13)

- **3D preview** before you build: the box's real terrain in 3D, a height slider, spin, and the chosen airbases as
  pins.
- **Smaller downloads:** every build also packs a `.nomapz` (NOCustomMaps 1.4 or later), about half the size of
  the `.nomap`; Install uses it. Both files of one build have the same name in the game, so missions work with either.
- **Detail:** Showcase, Balanced or Light, or sliders for trees and town buildings. A meter shows what a box can
  weigh (download, load time, memory to build) and warns about the loader's 200 km advisory and mod-manager
  downloads above about 1 GB. Boxes up to 399 km (the loader's limit is 400 km).
- **Publish kit:** one button makes a release zip with its SHA-256, a mod-manager listing file, a cover picture and
  the steps to publish.
- Map engine: a highway that runs past an airfield stays connected (US-95 at Creech was cut in two); a box with no sea
  never gets one (Death Valley, below sea level and running to the map's edge, was filled as an ocean inlet; the
  land is now lifted so it keeps its real depth); desert scrub and sparse grassland are painted as dry ground,
  with grass blades only on farmland and wetland (the Nevada desert came out green); road networks over the
  loader's 100,000-record limit leave out their shortest minor roads instead of every road.
- No sea in the box: the 500 MB ship-traffic download and ship lanes are skipped.

## 0.1.0 (2026-11-07)

- Island and coast maps keep their buildings. When part of the map was open sea, every building was lost
  (Oahu had none; it now has about 198,000).
- The map engine (`pipeline\` and the Unity builder) is now developed in Open Skies itself.
- `docs\TESTING.md`: what to check on a new map (ground, roads, airbases) and how to report a problem on GitHub.
  It replaces the closed-beta testers' guide.

## 0.1.0-beta.4

- More missions with every map: **Escalation** (PvP, or co-op against the AI: every airbase can be captured, each
  side has factories, SAMs and garrisons; take all the enemy's airbases and destroy their factories) and a
  **Strike** for each side (hit the radar, fuel and ammunition at the enemy's main airbase within 40 minutes). They
  are made from the map's own airbases. One that can't fit on a map is left out with a note; the build never fails
  because of them. The build's last step is now "Missions", and the map's README lists every mission.
- Map engine update: units are no longer placed on mission buildings, other vehicles or town blocks.
- Report a problem: one button saves a zip in the `logs` folder with the logs (newest first, about 20 MB at most),
  the setup check, the last build's status, the Open Skies and Windows versions, and free memory and disk. The
  Windows user name and home folder are taken out; no maps, downloads or setting values go in. Explorer opens with
  the zip selected.
- Update notice: at most once a day, in the background, Open Skies asks GitHub for its releases (test versions
  count) and shows a small notice that you can hide when a newer one is out. It sends nothing about you, and
  offline it stays quiet.
- `docs\TESTERS.md`: a short guide for closed-beta testers (what to try, how to report, known limits).

## 0.1.0-beta.3

- Runway markings: the real runway numbers (from OurAirports), threshold bars, touchdown-zone bars, aiming points,
  centre-line dashes, edge lines and yellow taxi lines, in the game's own marking paint.
- Rivers and lakes on land are painted as water instead of grass.
- Roads: they were drawing all along (checked in the game); from altitude they are thin, like the real ones.

## 0.1.0-beta.2

From the first flight in the game: maps had no buildings and no taxiways, and roads and runways did not show.
- Towns: the real buildings become the game's own houses and shops (up to 60,000 per map), big ones in their real
  place and size, the rest filling the built-up areas along the local streets.
- Forests from the land cover, at about the density of the game's own maps (up to 2.6 million trees).
- Airfields: a raised runway with its proper surface, a parallel taxiway, links and an apron on the flattest side,
  tyre marks, and a floor the aircraft roll on. The Free Flight hangars stand on that apron.

## 0.1.0-beta.1 (closed beta)

First version for testers.

- Unzip and double-click `OpenSkies.bat`: first-run setup makes a private Python, finds Nuclear Option, installs
  BepInEx and NOCustomMaps if they are missing, and installs Unity 2022.3.62f2 through Unity Hub once you have signed
  in to it.
- Choose an area on a world map (search, click, drag, resize; up to 261 km square), tick real airports and give
  each a side, name the map, press Build. Every step shows its progress; Stop and Build again carry on where they
  left off.
- Install puts the map and a Free Flight mission into the game: both sides, every aircraft, hangars at every
  airbase, a carrier group per side where there is open sea.
- Export OSM data writes the OpenStreetMap-derived data a map was made from (ODbL).
- Data: Copernicus GLO-30 elevation, ESA WorldCover, Overture Maps (OpenStreetMap), World Bank ship traffic,
  OurAirports, AWS Terrain Tiles. Credits travel inside every map.

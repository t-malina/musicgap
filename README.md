# musicgap
A python based script to check your music library for missing releases. 

## Installation
You'll need to have python3 and the [musicbrainzngs](https://python-musicbrainzngs.readthedocs.io/en/v0.7.1/installation/) package installed. Then just clone this repo and run it. 

## Usage

`python3 musicgap.py <LIBRARY-FOLDER>`

### Prerequisites

For this application to work, there is some hierarchy in your library required. It should be organized by artists that contain folders with the names of the releases (albums, EPs, ...)

Example structure:

```text
Music/
└── Iron Maiden/
    ├── The Book of Souls/
    ├── Senjutsu/
    ├── The Final Frontier/
    └── Brave New World/
```

### Command line arguments

- `-s / --studio-only`: only show studium albums. EPs, collections and live-albums will not be included. 
- `-r / --recent-only`: only show recent releases. This will only show releases that are **newer** than the latest release in your library. For example: If your library contains all Iron Maiden albums until the 2015 release "The Book of Souls", musicgap will only show all releases that came out after this one, including the 2021 album "Senjutsu". 
- `-rst / --reset`: This will trigger re-identification of the artists in your library. This might help if artists where wrongly identified, e.g. by owning releases from several artists with the same name. 

All commands can be used simultaneously. `python3 musicgap.py <LIBRARY-FOLDER> -a -r` will then show only recent studio albums. 

### Troubleshooting and Bug Reporting

You might run into some issues where musicgap is not able to identify your artists and show missing releases. It always produces output where you can track, what the issue is. Especially if you own niche music, please check your artists online on the [musicbrainz portal](https://musicbrainz.org/). Explicitely check how the albums or other releases are named on the site. As this is currently the only source of data, you might have to rename your local album folders. As musicbrainz is an open encyclopedia for music, it might not be up to date with recent albums of your artists. Feel free to contribute to that. 

If you still think that musicgap has a bug, feel free to report an issue. 

## Background

As the music library grows, one might loose track of new releases by all included artists. This tool aims to help identify missing releases in the library. 

This tool uses the [musicbrainz](https://musicbrainz.org/) API to identify the artists in your library and fetch mssing (recent) releases. 

## What this is NOT (and where to find that)

This application uses a simple search-and-match-like algorithm to look for missing music. While it might save some data about your library locally to identify artists more easy and to reduce requests, it will not edit your library in any way and specifically, not update the tags of your music files. 

If you'd rather like to use a tool that does that, I recommend taking a look at [beets](https://github.com/beetbox/beets).

musicgap will also not show any missing tracks from existing releases in your library. However, if this feature is heavily requested, I might think about including it. 

This tool is also not designed to add any missing music to a library, no matter from which source. 
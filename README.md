# musicgap
A python based script to check your music library for missing releases. 

## Details

## Background

## What this is NOT (and where to find that)

This application uses a simple search-and-match-like algorithm to look for missing music. While it might save some data about your library locally to identify artists more easy and to reduce requests, it will not edit your library in any way and specifically, not update the tags of your music files. 

If you'd rather like to use a tool that does that, I recommend taking a look at [beets](https://github.com/beetbox/beets).

## TODO
- rename "Details" to something more specific
- POC: setup basic API connection and try to get some data
- implement basic artist matching
- draft a nice way to save the obtained musicbrainz ids for the artist matching
    - this should preferably not be done in the library folder rather than in the application folder
    - maybe encrypt to avoid manipulation
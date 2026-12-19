# tidyfeed

tidyfeed is a small command-line tool that merges several RSS feeds into one, drops duplicates, and writes the result as a single feed you can subscribe to. I wrote it because my reader kept showing the same Hacker News story three times.

## Install

```
pip install tidyfeed
```

## Usage

Put your feed URLs in a text file, one per line, then run:

```
tidyfeed feeds.txt -o merged.xml
```

Duplicates are detected by URL first and by title second, so two posts with the same title on different sites are only merged if you pass `--loose`. It does not fetch full articles and never will; if you want that, use a reader that supports it.

Feeds that fail to load are skipped with a warning rather than aborting the whole run.

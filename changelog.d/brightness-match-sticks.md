### Matching the two screens' brightness lasts past the next key press

- after the bottom screen comes on, both screens are set to the same level
  and GNOME is then made to look at both screens again, so its brightness
  keys and slider move them together from that level; before, GNOME kept
  the old difference between them, or left the bottom screen out entirely,
  and the next key press brought the mismatch back
- the match now waits 2 s for the screens to settle and tries 4 times, so it
  no longer falls back to a direct backlight write GNOME never hears of
- a failed match now says why in the watch-displays journal

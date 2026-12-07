### The bottom screen keeps up with the top one after a resume

- the bottom panel's brightness slider is now checked again after every
  resume and monitor change, not only when the panel switches on: GNOME can
  tie it to the top panel's backlight then too, after which the brightness
  keys dimmed the top screen alone and the bottom one stayed bright
- when that check finds the slider tied to the wrong panel, it also sets the
  bottom panel to the top panel's level, since it missed every change made
  while it was tied

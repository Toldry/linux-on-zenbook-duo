### Fixes

- a remembered layout with a monitor to the left of or above the laptop
  (or the two panels side by side) now comes back as you arranged it.
  watch-displays rebuilt every remembered layout with the panels stacked at
  the left edge, so on each hotplug it moved such a monitor under the laptop
  right after GNOME had restored it correctly, and then remembered that.
  A restore that fails is retried instead of recording GNOME's fallback over
  the remembered layout. Tested against the layout maths; not yet run on the
  laptop

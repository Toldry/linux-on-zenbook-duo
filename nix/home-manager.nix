# home-manager module: the user half of linux-on-zenbook-duo, declaratively.
#
#   inputs.zenbook-duo.url = "github:Toldry/linux-on-zenbook-duo";
#   ...
#   imports = [ inputs.zenbook-duo.homeManagerModules.default ];
#   zenduo = { enable = true; batteryLimit = 80; speakerDsp = true; };
#
# The ROOT half (udev, sudoers, the helper, the touchpad quirk, GRUB) is not
# something home-manager can do: run `sudo ./install.sh --system` from a
# checkout once (see nix/examples/host.nix for how a dotfiles repo wires both).
#
# This generates the same duo-* user units ./install.sh installs, and writes
# ~/.config/zenduo/zenduo.conf so `duo` on the command line agrees with them.
{ config, lib, pkgs, ... }:

let
  cfg = config.zenduo;

  bool01 = b: if b then "1" else "0";

  # The daemons read their knobs from the environment; the unit sets exactly
  # the values the module was given, so systemd never has to guess from a file.
  # ZENDUO_APPLY_METHOD in particular must agree between daemon and shell — a
  # daemon writing monitors.xml while a hand-run `duo both` only applied
  # temporarily would have Mutter undo the manual choice on the next resume.
  daemonEnv = [
    "ZENDUO_APPLY_METHOD=${cfg.applyMethod}"
    "ZENDUO_DOCK_POLICY=${bool01 cfg.dockPolicy}"
    "ZENDUO_KB_BACKLIGHT_RESTORE=${bool01 cfg.kbBacklightRestore}"
    "ZENDUO_KB_BACKLIGHT_IDLE_OFF=${toString cfg.kbBacklightIdleOff}"
    "ZENDUO_KB_BACKLIGHT_BT_DARK=${bool01 cfg.kbBacklightBluetoothDark}"
    "ZENDUO_KB_BACKLIGHT_DIM_MINUTES=${toString cfg.kbBacklightDimMinutes}"
    "ZENDUO_REMEMBER_LAYOUT=${bool01 cfg.rememberLayout}"
    "ZENDUO_LOGIN_SCREEN_LAYOUT=${bool01 cfg.loginScreenLayout}"
    "ZENDUO_TOUCH_MAPPING=${bool01 cfg.touchMapping}"
    "ZENDUO_F8_DARK_MODE=${bool01 cfg.f8DarkMode}"
    "ZENDUO_F11_TOUCHPAD=${bool01 cfg.f11Touchpad}"
    "ZENDUO_F12_GUI=${bool01 cfg.f12Gui}"
  ];

  watcher = sub: description: {
    Unit = {
      Description = "zenduo: ${description}";
      PartOf = [ "graphical-session.target" ];
      After = [ "graphical-session.target" ];
    };
    Service = {
      ExecStart = "${cfg.duoBin} ${sub}";
      Environment = daemonEnv;
      # Everything zenduo logs is under one journal identifier, so `duo log`
      # shows the daemons' output too (checked by the flake's hm-units check).
      SyslogIdentifier = "zenduo";
      Restart = "on-failure";
      RestartSec = 3;
    };
    Install.WantedBy = [ "graphical-session.target" ];
  };

  confText = ''
    # Written by the zenduo home-manager module — change the zenduo.* options
    # there, not here (this file is a read-only symlink into the Nix store).
    APPLY_METHOD=${cfg.applyMethod}
    BATTERY_LIMIT=${lib.optionalString (cfg.batteryLimit != null) (toString cfg.batteryLimit)}
    BACKLIGHT_SOURCE=${cfg.backlightSource}
    BACKLIGHT_TARGET=${cfg.backlightTarget}
    KB_BACKLIGHT_RESTORE=${bool01 cfg.kbBacklightRestore}
    KB_BACKLIGHT_IDLE_OFF=${toString cfg.kbBacklightIdleOff}
    KB_BACKLIGHT_BT_DARK=${bool01 cfg.kbBacklightBluetoothDark}
    KB_BACKLIGHT_DIM_MINUTES=${toString cfg.kbBacklightDimMinutes}
    DOCK_POLICY=${bool01 cfg.dockPolicy}
    REMEMBER_LAYOUT=${bool01 cfg.rememberLayout}
    LOGIN_SCREEN_LAYOUT=${bool01 cfg.loginScreenLayout}
    TOUCH_MAPPING=${bool01 cfg.touchMapping}
    F7_TERMINAL=${bool01 cfg.f7Terminal}
    F8_DARK_MODE=${bool01 cfg.f8DarkMode}
    F11_TOUCHPAD=${bool01 cfg.f11Touchpad}
    F12_GUI=${bool01 cfg.f12Gui}
  '';
in
{
  imports = [ ./touchpad.nix ./audio.nix ./pipewire.nix ];

  options.zenduo = {
    enable = lib.mkEnableOption "the zenduo user daemons for the ASUS Zenbook Duo (2024) UX8406MA";

    package = lib.mkOption {
      type = lib.types.package;
      default = pkgs.callPackage ./package.nix { };
      defaultText = lib.literalExpression "pkgs.callPackage ./package.nix { }";
      description = "The zenduo package the units run, unless repoPath is set.";
    };

    repoPath = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      example = "/home/me/p/linux-on-zenbook-duo";
      description = ''
        Absolute path of a checkout to run the daemons FROM instead of the
        package — for developing the tooling: edits are live after a
        `systemctl --user restart duo-*`. The checkout must have python3-gi
        available to /usr/bin/python3 (or DUO_PYGI set), which is what
        `sudo ./install.sh --system` arranges.
      '';
    };

    duoBin = lib.mkOption {
      type = lib.types.str;
      internal = true;
      readOnly = true;
      default = if cfg.repoPath != null then "${cfg.repoPath}/bin/duo-cli" else "${cfg.package}/bin/duo-cli";
      description = "The duo-cli executable the units use (derived).";
    };

    writeConfig = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Write ~/.config/zenduo/zenduo.conf from these options, so `duo status`,
        `duo bat-limit` and friends on the command line use the same knobs as
        the units. Off if you would rather hand-edit that file.
      '';
    };

    watchDisplays = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Keep the bottom panel in step with the keyboard: off while docked (the
        keyboard is lying on it), back on when it comes off. The daemon
        re-checks after resume, monitor hotplug and any other Mutter
        reconfiguration, not just on dock/undock, so the bottom panel cannot
        stay lit under a docked keyboard. It governs that one panel only — the
        top panel, external monitors and their arrangement stay yours, so Win+P
        layouts like "External Only" survive; undocking on external-only leaves
        the bottom panel dark rather than lighting a screen you are not using.
        `duo apply-displays` enforces the policy once by hand.
      '';
    };

    dockPolicy = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Enforce the dock policy at all. Off keeps the daemon running but makes it watch without acting (DOCK_POLICY=0).";
    };

    applyMethod = lib.mkOption {
      type = lib.types.enum [ "temporary" "persistent" ];
      default = "temporary";
      description = ''
        How layout changes are handed to Mutter. Leave this at "temporary"
        unless you know exactly why you want otherwise.

        "temporary" never touches monitors.xml, so nothing zenduo does survives
        a session restart. The cost is that Mutter re-reads monitors.xml
        whenever it re-detects the connectors — notably on some resumes — which
        lights the bottom panel up under a docked keyboard until the daemon
        corrects it a fraction of a second later.

        "persistent" writes monitors.xml, so Mutter restores the docked layout
        itself and that flash never happens. VERIFIED ON HARDWARE 2026-07-23
        AND REJECTED: gnome-shell treats a persistent ApplyMonitorsConfig as a
        user-initiated change and pops its "Keep display settings?" countdown
        every single time, so a daemon that applies on every dock, undock and
        resume buries you in confirmation dialogs.
      '';
    };

    rememberLayout = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Remember the display layout per set of connected monitors, the way
        Windows does, and let GNOME restore it: whatever is on screen when
        things settle is recorded into GNOME's own database
        (~/.config/monitors.xml), which Mutter reads back at session start, on
        monitor hotplug, on lid open and after resume — before anything is
        drawn, so the lock screen comes up on the monitor you were using.

        Mutter only ever wrote that file for GNOME Settings' "Keep changes",
        so a layout picked with Super+P was forgotten as soon as the
        connectors were re-probed, and every lid-open landed on the fallback:
        every screen on, laptop panel primary. Recording needs no apply, so
        there is no flicker and no "Keep display settings?" countdown.

        `duo layout` shows and sets it; `duo layout forget` drops the entry
        for the monitors currently connected.
      '';
    };

    loginScreenLayout = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Give the login screen (GDM, which runs its own session with its own
        Mutter) the same remembered layouts, so the password prompt appears on
        the monitor you were last using instead of the laptop panel. Needs the
        root helper from `sudo ./install.sh --system`; the greeter's own file
        is kept as monitors.xml.zenduo-backup the first time, and uninstall
        puts it back. On a shared machine the last person to change layouts
        decides what the login screen uses.
      '';
    };

    touchMapping = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Pin each panel's touchscreen and pen to that panel. Left alone, GNOME
        46 puts both touchscreens on the top panel: it matches a touchscreen
        to a monitor of the same size, and the two panels are the same size.
        The EDIDs are identical too, so the fix is the connector name as a
        fourth value of GNOME's `output` setting, which Mutter 46 reads for
        twin monitors. watch-displays writes it once when it starts, from
        what Mutter reports, and leaves a touchscreen mapped by hand to
        another monitor alone. `duo set-tablet-mapping --show` says what is
        set; `--identify` checks which controller sits under the bottom panel.
      '';
    };

    watchFn = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Init the keyboard's hotkey mode on connect and act on its media keys (brightness, panel toggle, kb backlight). Mainline hid-asus lacks this device, so this daemon stands in for it.";
    };

    f7Terminal = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        F7 opens a terminal instead of GNOME's display switcher. F7 types
        Super+P, so this moves Super+P from Mutter's switch-monitor to a custom
        shortcut running `duo terminal`, at activation, as ./install.sh does.
        Turning it off later does not undo that: run `duo hotkeys remove`.
      '';
    };

    f8DarkMode = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "F8 toggles light/dark style. Off: F8 swaps the windows between the panels, as under Windows (needs swapScreens). Read by watchFn.";
    };

    f11Touchpad = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "F11 turns the touchpad on and off (GNOME's send-events setting), with a popup. Off: F11 opens the emoji picker, as under Windows. Read by watchFn.";
    };

    f12Gui = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "F12 (the MyASUS key) opens the duo window, and closes it when it is focused. Read by watchFn; the window's launcher comes with the package.";
    };

    swapScreens = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Install the GNOME Shell extension F8 needs to swap the windows between the panels, as under Windows (when F8 is not bound to dark mode), and that draws the Fn-key popups. It is enabled at activation and runs from the next login.";
    };

    kbBacklightRestore = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Put the keyboard backlight back to its remembered level after the keyboard re-enumerates (dock, undock, resume all blank it in hardware).";
    };

    kbBacklightIdleOff = lib.mkOption {
      type = lib.types.ints.between 0 3600;
      default = 30;
      description = "Seconds without a key press before the keyboard backlight goes dark while the keyboard is on Bluetooth; the next key brings it back. 0 = never.";
    };

    kbBacklightBluetoothDark = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "On Bluetooth, start with the keyboard backlight off after every connect; F4 lights it for that connection. Docked, the remembered level comes back as before.";
    };

    kbBacklightDimMinutes = lib.mkOption {
      type = lib.types.ints.between 0 1440;
      default = 10;
      description = "On Bluetooth, step the lit keyboard backlight one level dimmer every this many minutes, down to off; F4 starts the count again. 0 = never.";
    };

    watchBacklight = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Keep the bottom panel backlight synced to the top panel continuously. Off by default: the brightness keys already mirror the level through watchFn.";
    };

    backlightSource = lib.mkOption {
      type = lib.types.str;
      default = "intel_backlight";
      description = "Backlight device the brightness is copied FROM.";
    };

    backlightTarget = lib.mkOption {
      type = lib.types.str;
      default = "";
      description = "Backlight device the brightness is copied TO. Empty = the eDP-2 DRM backlight, auto-detected.";
    };

    watchRotation = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Experimental rotation watcher (logs only for now).";
    };

    batteryLimit = lib.mkOption {
      type = lib.types.nullOr (lib.types.ints.between 20 100);
      default = null;
      example = 80;
      description = "Battery charge-limit percentage re-applied at login (the sysfs threshold resets on reboot).";
    };
  };

  config = lib.mkIf cfg.enable {
    home.packages = lib.optional (cfg.repoPath == null) cfg.package;
    home.sessionPath = lib.optional (cfg.repoPath != null) "${cfg.repoPath}/bin";

    # So a hand-run `duo top/bottom/both/toggle` applies the same way the
    # daemons do (systemd user services do not see the shell's environment,
    # which is why the units carry it too).
    home.sessionVariables.ZENDUO_APPLY_METHOD = cfg.applyMethod;

    xdg.configFile."zenduo/zenduo.conf" = lib.mkIf cfg.writeConfig { text = confText; };

    # Linked from the package, then added to GNOME's enabled-extensions list
    # (appended, never replacing the user's own entries). Without a session
    # bus the enable is skipped; `duo swap-screens --enable` does it later.
    xdg.dataFile."gnome-shell/extensions/duo@zenduo.github.io" = lib.mkIf cfg.swapScreens {
      source = "${cfg.package}/lib/zenduo/gnome-shell/duo@zenduo.github.io";
    };
    home.activation.zenduoSwapScreens = lib.mkIf cfg.swapScreens
      (lib.hm.dag.entryAfter [ "linkGeneration" ] ''
        run ${cfg.package}/bin/duo-cli swap-screens --enable || true
      '');

    # GNOME's own keybinding settings, as ./install.sh writes them; without a
    # session bus gsettings fails and `duo hotkeys apply` does it later.
    home.activation.zenduoF7Terminal = lib.mkIf cfg.f7Terminal
      (lib.hm.dag.entryAfter [ "linkGeneration" ] ''
        run ${cfg.duoBin} hotkeys apply || true
      '');

    systemd.user.services =
      lib.optionalAttrs cfg.watchDisplays {
        duo-watch-displays = watcher "watch-displays" "keep the panel layout matching the keyboard dock state";
      }
      // lib.optionalAttrs cfg.watchBacklight {
        duo-watch-backlight = watcher "watch-backlight" "sync bottom panel backlight to top";
      }
      // lib.optionalAttrs cfg.watchRotation {
        duo-watch-rotation = watcher "watch-rotation" "follow accelerometer orientation (experimental)";
      }
      // lib.optionalAttrs cfg.watchFn {
        duo-watch-fn = watcher "watch-fn" "init keyboard hotkey mode + act on media keys";
      }
      // lib.optionalAttrs (cfg.batteryLimit != null) {
        duo-bat-limit = {
          Unit.Description = "zenduo: apply battery charge limit";
          Service = {
            Type = "oneshot";
            ExecStart = "${cfg.duoBin} bat-limit ${toString cfg.batteryLimit}";
            SyslogIdentifier = "zenduo";
          };
          Install.WantedBy = [ "default.target" ];
        };
      };
  };
}

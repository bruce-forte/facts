**Their words:**

I'm trying to use Ctrl+b Y in tmux and I'm getting the following error:
```
'tmux capture-pane -p -t '%56' | wl-copy' returned 1
```
what's the problem?

**What I did:**

- I checked the tmux `Y` binding, the tmux global and session environment, and the Wayland sockets in the runtime dir.
- I found the session environment had `-WAYLAND_DISPLAY` (removed) and `XDG_SESSION_TYPE=tty`. Running `wl-copy` from tmux failed because it couldn't connect to Wayland. With `WAYLAND_DISPLAY=wayland-1` set, it returned 0 and the copy worked.
- Cause: `update-environment` in the tmux config copies `WAYLAND_DISPLAY` from the attaching client, and the client that attached didn't have it set.
- I gave three fixes: `tmux set-environment WAYLAND_DISPLAY wayland-1`, re-attaching from a Hyprland terminal, or setting the variable inside the binding. I didn't change their config.

**Files changed:** none (only this log entry)

**Where it stands:** done. I explained the cause and the fixes; they choose which one to apply.

# Autonomous goal (verbatim, set 2026-12-24)

The user's mandate, in their own words:

> please go ahead and implement e2e until we have something i can test locally -- in fully unattended + autonomous + PIV loops.

The requirements it refers to, also verbatim from the same conversation:

> i like how helix "no maintainenace" way it just works... so no complex init.lua etc. essentially i want something like ext mode to pre-map shell command/scripts.
>
> for instance, if we delegate search/find+replace with fd/rg/sd tool, things are fast by default so we can really focus on editor rather than perf on indiviudal features.
> so we only need to focus on navigation/file tree browser, and delegate those with system tools
>
> as simplest as possible, with just colour/key mapping configs required that will be the best.
> for LSP, if we can simply like helix have default the most popular LSPs lookup in path that's it; unless user wants to override that.
>
> keybindings i'd like closer to helix but not totally, some keybindings look odd in fact, and should combine what's best from helix + neovim/vim.

> i'd like kite editor can be driven either by api/mcp etc.? so simulating the editor to do interaction is a perfect match.
> also could you create a nix flake so the tools pinned there are not affected by my host environment?

> by default it's private first, until it's really good before we will open source it

Earlier context: Kite is a terminal-first modal editor written in Sky, cross target
(terminal first; desktop window and browser later). Plugins are shell commands
(Kakoune style). A Judge agent with fresh context decides "done", not the
implementer.

{
  description = "Kite: a modal text editor written in Sky";

  # Every tool the project needs is pinned here, so the host's own
  # Homebrew / PATH versions never change a build or a test.
  #
  #   nix develop            # shell with sky, go, rg, fd, sd, jq, shfmt, tmux, python3 and the language servers
  #   nix develop -c make    # or any one command inside it
  #
  # Sky and Go come from their official release archives, pinned by SHA-256
  # (nixpkgs Go 1.27 is 1.27.4, below the Sky toolchain floor of 1.27.5).
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs }:
    let
      skyVersion = "0.35.1";
      goVersion = "1.27.5";

      # system -> release asset names and their SHA-256 (from the release
      # checksums.txt and go.dev/dl).
      platforms = {
        aarch64-darwin = {
          sky = "darwin-arm64";
          skySha = "40bd5285ed8e0682aaac7ef9555f9ad340729d9fd279da67df7d62c5831dd4d1";
          go = "darwin-arm64";
          goSha = "fc3e42ad253316ca380b8c79650e5949a2070035240bcba14020400eef19d2b0";
        };
        aarch64-linux = {
          sky = "linux-arm64";
          skySha = "d60ad7244f3fc7f9a3a30a90d3437bb0887b447fb0fdcb4f01ac7e6d286ccdc1";
          go = "linux-arm64";
          goSha = "6646f0fca41f88090aef3ebbfc2b93a80b33c329f16f8a140302809eea0ebbdb";
        };
        x86_64-linux = {
          sky = "linux-x64";
          skySha = "19f7376fc9df7db9ef2dc07661c649e45ce03db3a68f0146dcc9c33ce5b63c9a";
          go = "linux-amd64";
          goSha = "174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91";
        };
      };

      forAllSystems = f: nixpkgs.lib.genAttrs (builtins.attrNames platforms) f;

      tools =
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          p = platforms.${system};

          go = pkgs.stdenvNoCC.mkDerivation {
            pname = "go-bin";
            version = goVersion;
            src = pkgs.fetchurl {
              url = "https://go.dev/dl/go${goVersion}.${p.go}.tar.gz";
              sha256 = p.goSha;
            };
            dontConfigure = true;
            dontBuild = true;
            dontFixup = true; # keep Go's own signed binaries as shipped
            installPhase = ''
              mkdir -p $out/share
              cp -R . $out/share/go
              mkdir -p $out/bin
              ln -s $out/share/go/bin/go $out/bin/go
              ln -s $out/share/go/bin/gofmt $out/bin/gofmt
            '';
          };

          sky = pkgs.stdenvNoCC.mkDerivation {
            pname = "sky-bin";
            version = skyVersion;
            src = pkgs.fetchurl {
              url = "https://github.com/anzellai/sky/releases/download/v${skyVersion}/sky-${p.sky}.tar.gz";
              sha256 = p.skySha;
            };
            sourceRoot = ".";
            dontConfigure = true;
            dontBuild = true;
            dontFixup = true;
            nativeBuildInputs = [ pkgs.makeWrapper ];
            installPhase = ''
              install -Dm755 sky-${p.sky} $out/libexec/sky
              if [ -f sky-ffi-inspect-sky-${p.sky} ]; then
                install -Dm755 sky-ffi-inspect-sky-${p.sky} $out/libexec/sky-ffi-inspect-sky-${p.sky}
              fi
              makeWrapper $out/libexec/sky $out/bin/sky \
                --prefix PATH : ${go}/bin \
                --set GOTOOLCHAIN local
            '';
          };
        in
        {
          inherit pkgs go sky;
        };
    in
    {
      packages = forAllSystems (
        system:
        let
          t = tools system;
        in
        {
          inherit (t) sky go;
          default = t.sky;
        }
      );

      # `nix run . -- file.txt` (or `nix run github:...`): builds kite once
      # into ~/.cache/kite/<source hash>/ with the pinned tools, then runs it
      # with those tools first on PATH. The build is impure (the Sky build
      # fetches Go modules), so it runs here, not in a Nix sandbox.
      apps = forAllSystems (
        system:
        let
          t = tools system;
          pkgs = t.pkgs;
          binPath = pkgs.lib.makeBinPath [
            t.sky
            t.go
            pkgs.ripgrep
            pkgs.fd
            pkgs.sd
            pkgs.gopls
            pkgs.git
            pkgs.coreutils
          ];
          runner = pkgs.writeShellScriptBin "kite" ''
            set -eu
            export PATH="${binPath}:$PATH"
            export GOTOOLCHAIN=local
            cache="''${XDG_CACHE_HOME:-$HOME/.cache}/kite/${builtins.baseNameOf self.outPath}"
            if [ ! -x "$cache/kite-out/kite" ]; then
              echo "kite: first run, building into $cache (a minute or two)..." >&2
              rm -rf "$cache.tmp"
              mkdir -p "$cache.tmp"
              cp -R ${self}/. "$cache.tmp/"
              chmod -R u+w "$cache.tmp"
              "$cache.tmp/scripts/build.sh" >&2
              rm -rf "$cache"
              mv "$cache.tmp" "$cache"
            fi
            exec "$cache/kite-out/kite" "$@"
          '';
        in
        {
          default = {
            type = "app";
            program = "${runner}/bin/kite";
          };
        }
      );

      devShells = forAllSystems (
        system:
        let
          t = tools system;
          pkgs = t.pkgs;
        in
        {
          default = pkgs.mkShellNoCC {
            packages = [
              t.sky
              t.go
              pkgs.ripgrep
              pkgs.fd
              pkgs.sd
              pkgs.gopls
              pkgs.git
              # tests/tui/tmux.py runs kite inside tmux.
              pkgs.tmux
              # The tools of the plugin recipes (docs/recipes.md, tests/e2e/test_recipes.py).
              pkgs.jq
              pkgs.shfmt
              # python3 with pylsp (and pyflakes for its diagnostics), so the LSP tests use the pinned server,
              # never one from the host PATH.
              (pkgs.python3.withPackages (ps: [ ps.python-lsp-server ps.pyflakes ]))
              # The other servers with an end-to-end test (tests/e2e/test_lsp_servers.py),
              # and what each needs: cargo and rustc for rust-analyzer, the
              # typescript package (tsserver) for typescript-language-server.
              pkgs.pyright
              pkgs.rust-analyzer
              pkgs.cargo
              pkgs.rustc
              pkgs.typescript-language-server
              pkgs.typescript
              pkgs.clang-tools
            ]
            # tests/e2e/test_save_crash.py checks the fsync order of a save
            # with strace (Linux only).
            ++ pkgs.lib.optional pkgs.stdenv.isLinux pkgs.strace;
            # rust-analyzer reads the standard library source from here.
            RUST_SRC_PATH = "${pkgs.rustPlatform.rustLibSrc}";
            # The pinned Go only: never download another toolchain.
            GOTOOLCHAIN = "local";
            shellHook = ''
              echo "kite dev shell: $(sky --version), $(go version | cut -d' ' -f3)"
            '';
          };
        }
      );
    };
}

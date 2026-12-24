{
  description = "Kite: a modal text editor written in Sky";

  # Every tool the project needs is pinned here, so the host's own
  # Homebrew / PATH versions never change a build or a test.
  #
  #   nix develop            # shell with sky, go, rg, fd, sd, gopls, python3
  #   nix develop -c make    # or any one command inside it
  #
  # Sky and Go come from their official release archives, pinned by SHA-256
  # (nixpkgs Go 1.27 is 1.27.4, below the Sky toolchain floor of 1.27.5).
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.05";

  outputs =
    { self, nixpkgs }:
    let
      skyVersion = "0.34.3";
      goVersion = "1.27.5";

      # system -> release asset names and their SHA-256 (from the release
      # checksums.txt and go.dev/dl).
      platforms = {
        aarch64-darwin = {
          sky = "darwin-arm64";
          skySha = "1db6982f333702b422e95a6791c1f8aa25b578b1f2287de03f63ffb29c4a45b7";
          go = "darwin-arm64";
          goSha = "fc3e42ad253316ca380b8c79650e5949a2070035240bcba14020400eef19d2b0";
        };
        aarch64-linux = {
          sky = "linux-arm64";
          skySha = "f90a71b1315c65db93c4157a1883df06cec242b472ae9c2fd6cc3f82e3107ed6";
          go = "linux-arm64";
          goSha = "6646f0fca41f88090aef3ebbfc2b93a80b33c329f16f8a140302809eea0ebbdb";
        };
        x86_64-linux = {
          sky = "linux-x64";
          skySha = "cb007f1c68f55af161cc80f9cb9ca35352a39b5d49c8adf55a48c63f6118e461";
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
              pkgs.python3
            ];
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

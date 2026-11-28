# Homebrew Cask template — copy this into a `homebrew-tap` repo at `Casks/clippy.rb`
# after publishing a GitHub Release tag (e.g. v1.0.0) and replacing `sha256`.
cask "clippy" do
  version "1.0.0"
  sha256 :no_check # Replace with `shasum -a 256 Clippy-macOS.dmg` after releasing

  url "https://github.com/Akashhogetapal/clippy/releases/download/v#{version}/Clippy-macOS.dmg"
  name "Clippy"
  desc "Multi-slot numbered clipboard manager (1-9) for macOS and Windows"
  homepage "https://github.com/Akashhogetapal/clippy"

  app "Clippy.app"
end

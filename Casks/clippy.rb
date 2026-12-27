# Homebrew Cask template — copy this into a `homebrew-tap` repo at `Casks/clippy.rb`.
# sha256 values match the Clippy-macOS-*.dmg assets published in the v1.0.1 GitHub Release.
# When bumping the version, update the hashes from `shasum -a 256 Clippy-macOS-*.dmg`.
cask "clippy" do
  version "1.0.1"
  sha256 arm:   "46932f2a5ff80d9d86c0698cabde38ca0148418d04e129be0b0f428295702edd",
         intel: "df7e8938957e08b2cf87ca2aadb73cb3b235c510a8d66fedf35b0b01c3b9f34e"

  on_arm do
    url "https://github.com/Akashhogetapal/clippy/releases/download/v#{version}/Clippy-macOS-arm64.dmg"
  end
  on_intel do
    url "https://github.com/Akashhogetapal/clippy/releases/download/v#{version}/Clippy-macOS-x86_64.dmg"
  end

  name "Clippy"
  desc "Multi-slot numbered clipboard manager (1-9) for macOS and Windows"
  homepage "https://github.com/Akashhogetapal/clippy"

  app "Clippy.app"
end

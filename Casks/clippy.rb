# Homebrew Cask template — copy this into a `homebrew-tap` repo at `Casks/clippy.rb`
# after publishing a GitHub Release tag (e.g. v1.0.1) and replacing the sha256
# placeholders with the output of `shasum -a 256 Clippy-macOS-*.dmg`.
cask "clippy" do
  version "1.0.1"
  sha256 arm:   "REPLACE_WITH_ARM64_DMG_SHA256",
         intel: "REPLACE_WITH_X86_64_DMG_SHA256"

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

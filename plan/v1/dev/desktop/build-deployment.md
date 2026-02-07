# Desktop Client - Build & Deployment

**Purpose:** CI/CD, code signing, and release management

---

## Overview

The desktop client uses GitHub Actions for automated builds and releases. The build process includes code signing for macOS and Windows, and creates signed installers for distribution.

## Build Pipeline

```
GitHub Actions (desktop-cd.yaml)
├── Trigger: Manual dispatch (staging/nightly/stable)
├── Build macOS
│   ├── aarch64 (Apple Silicon)
│   ├── x86_64 (Intel)
│   └── Apple code signing
├── Build Windows
│   ├── MSVC toolchain
│   └── Windows signing
└── Release
    ├── Upload artifacts
    ├── Create GitHub release
    └── Tag repository
```

## Workflow Configuration

### desktop-cd.yaml

```yaml
# .github/workflows/desktop-cd.yaml
name: Desktop CD

on:
  workflow_dispatch:
    inputs:
      channel:
        description: 'Release channel'
        required: true
        default: 'staging'
        type: choice
        options:
          - staging
          - nightly
          - stable

jobs:
  build-macos:
    runs-on: macos-latest
    strategy:
      matrix:
        target: [aarch64-apple-darwin, x86_64-apple-darwin]
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Rust
        uses: dtolnay/rust-action@stable
        with:
          targets: ${{ matrix.target }}
      
      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
      
      - name: Install pnpm
        uses: pnpm/action-setup@v2
        with:
          version: 8
      
      - name: Install dependencies
        run: pnpm install
      
      - name: Setup Apple signing
        env:
          APPLE_CERTIFICATE: ${{ secrets.APPLE_CERTIFICATE }}
          APPLE_CERTIFICATE_PASSWORD: ${{ secrets.APPLE_CERTIFICATE_PASSWORD }}
          APPLE_SIGNING_IDENTITY: ${{ secrets.APPLE_SIGNING_IDENTITY }}
          APPLE_ID: ${{ secrets.APPLE_ID }}
          APPLE_PASSWORD: ${{ secrets.APPLE_PASSWORD }}
          APPLE_TEAM_ID: ${{ secrets.APPLE_TEAM_ID }}
        run: |
          # Import certificate to keychain
          echo $APPLE_CERTIFICATE | base64 --decode > certificate.p12
          security create-keychain -p "${{ secrets.KEYCHAIN_PASSWORD }}" build.keychain
          security import certificate.p12 -k build.keychain -P "$APPLE_CERTIFICATE_PASSWORD" -T /usr/bin/codesign
          security set-keychain-settings -lut 1200 build.keychain
          security unlock-keychain -p "${{ secrets.KEYCHAIN_PASSWORD }}" build.keychain
      
      - name: Build Tauri
        env:
          TAURI_SIGNING_PRIVATE_KEY: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY }}
          TAURI_SIGNING_PRIVATE_KEY_PASSWORD: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY_PASSWORD }}
          VITE_API_URL: ${{ vars.VITE_API_URL }}
          VITE_SUPABASE_URL: ${{ secrets.VITE_SUPABASE_URL }}
          VITE_SUPABASE_ANON_KEY: ${{ secrets.VITE_SUPABASE_ANON_KEY }}
          VITE_GOOGLE_CLIENT_ID: ${{ secrets.VITE_GOOGLE_CLIENT_ID }}
        run: |
          pnpm -F @prem-app/desktop tauri build \
            --target ${{ matrix.target }} \
            --config src-tauri/tauri.conf.${{ inputs.channel }}.json
      
      - name: Upload artifacts
        uses: actions/upload-artifact@v4
        with:
          name: macos-${{ matrix.target }}
          path: |
            apps/desktop/src-tauri/target/${{ matrix.target }}/release/bundle/**/*.dmg
            apps/desktop/src-tauri/target/${{ matrix.target }}/release/bundle/**/*.app.tar.gz

  build-windows:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Setup Rust
        uses: dtolnay/rust-action@stable
        with:
          targets: x86_64-pc-windows-msvc
      
      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version: '22'
      
      - name: Install pnpm
        uses: pnpm/action-setup@v2
        with:
          version: 8
      
      - name: Install dependencies
        run: pnpm install
      
      - name: Setup Windows signing
        env:
          WINDOWS_CERTIFICATE: ${{ secrets.WINDOWS_CERTIFICATE }}
          WINDOWS_CERTIFICATE_PASSWORD: ${{ secrets.WINDOWS_CERTIFICATE_PASSWORD }}
        run: |
          # Import certificate
          [System.Convert]::FromBase64String($env:WINDOWS_CERTIFICATE) | Set-Content -Path certificate.pfx -Encoding Byte
      
      - name: Build Tauri
        env:
          TAURI_SIGNING_PRIVATE_KEY: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY }}
          TAURI_SIGNING_PRIVATE_KEY_PASSWORD: ${{ secrets.TAURI_SIGNING_PRIVATE_KEY_PASSWORD }}
          VITE_API_URL: ${{ vars.VITE_API_URL }}
          VITE_SUPABASE_URL: ${{ secrets.VITE_SUPABASE_URL }}
          VITE_SUPABASE_ANON_KEY: ${{ secrets.VITE_SUPABASE_ANON_KEY }}
          VITE_GOOGLE_CLIENT_ID: ${{ secrets.VITE_GOOGLE_CLIENT_ID }}
          WINDOWS_CERTIFICATE_PATH: certificate.pfx
          WINDOWS_CERTIFICATE_PASSWORD: ${{ secrets.WINDOWS_CERTIFICATE_PASSWORD }}
        run: |
          pnpm -F @prem-app/desktop tauri build --config src-tauri/tauri.conf.${{ inputs.channel }}.json
      
      - name: Upload artifacts
        uses: actions/upload-artifact@v4
        with:
          name: windows-x86_64
          path: |
            apps/desktop/src-tauri/target/x86_64-pc-windows-msvc/release/bundle/**/*.msi
            apps/desktop/src-tauri/target/x86_64-pc-windows-msvc/release/bundle/**/*.exe

  release:
    needs: [build-macos, build-windows]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Download all artifacts
        uses: actions/download-artifact@v4
        with:
          path: artifacts
      
      - name: Create Release
        uses: softprops/action-gh-release@v1
        with:
          files: artifacts/**/*
          tag_name: ${{ inputs.channel }}-${{ github.run_number }}
          name: ${{ inputs.channel }} Release ${{ github.run_number }}
          draft: ${{ inputs.channel == 'staging' }}
          prerelease: ${{ inputs.channel != 'stable' }}
        env:
          GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}
```

## Tauri Configuration

### Per-Channel Configs

**tauri.conf.json** (base config):
```json
{
  "productName": "Prem App",
  "identifier": "com.prem-ai.prem-app",
  "build": {
    "frontendDist": "../dist",
    "devUrl": "http://localhost:5173"
  },
  "app": {
    "windows": [
      {
        "title": "Prem App",
        "width": 1200,
        "height": 800
      }
    ],
    "security": {
      "csp": null
    }
  },
  "bundle": {
    "active": true,
    "targets": ["dmg", "app", "msi"],
    "icon": ["icons/32x32.png", "icons/128x128.png", "icons/icon.icns"]
  }
}
```

**tauri.conf.staging.json**:
```json
{
  "identifier": "com.prem-ai.prem-app.staging",
  "app": {
    "windows": [
      {
        "title": "Prem App Staging"
      }
    ]
  },
  "plugins": {
    "deep-link": {
      "desktop": {
        "schemes": ["prem-staging"]
      }
    }
  }
}
```

**tauri.conf.stable.json**:
```json
{
  "identifier": "com.prem-ai.prem-app",
  "app": {
    "windows": [
      {
        "title": "Prem App"
      }
    ]
  },
  "plugins": {
    "deep-link": {
      "desktop": {
        "schemes": ["prem"]
      }
    }
  }
}
```

## Code Signing

### macOS

**Requirements:**
- Apple Developer account
- Developer ID Application certificate
- Notarization credentials

**Setup:**
1. Generate certificate signing request (CSR)
2. Request Developer ID certificate from Apple
3. Download and install certificate
4. Export certificate as .p12
5. Add to GitHub secrets:
   - `APPLE_CERTIFICATE` (base64 encoded .p12)
   - `APPLE_CERTIFICATE_PASSWORD`
   - `APPLE_SIGNING_IDENTITY`
   - `APPLE_ID`
   - `APPLE_PASSWORD`
   - `APPLE_TEAM_ID`

### Windows

**Requirements:**
- Code signing certificate from trusted CA

**Setup:**
1. Purchase code signing certificate
2. Export as .pfx
3. Add to GitHub secrets:
   - `WINDOWS_CERTIFICATE` (base64 encoded .pfx)
   - `WINDOWS_CERTIFICATE_PASSWORD`

## Release Channels

| Channel | Purpose | Distribution |
|---------|---------|--------------|
| **staging** | Internal testing | GitHub releases (draft) |
| **nightly** | Bleeding edge | GitHub releases (pre-release) |
| **stable** | Production | GitHub releases + website |

## Build-Time URL Injection

Environment variables are injected at build time:

```yaml
# In desktop-cd.yaml
- name: Build Tauri
  env:
    VITE_API_URL: "https://api.prem.app"           # Production server
    VITE_SUPABASE_URL: ${{ secrets.VITE_SUPABASE_URL }}
    VITE_SUPABASE_ANON_KEY: ${{ secrets.VITE_SUPABASE_ANON_KEY }}
    VITE_GOOGLE_CLIENT_ID: ${{ secrets.VITE_GOOGLE_CLIENT_ID }}
```

**Per-channel URLs:**
- Staging: `https://api-staging.prem.app`
- Nightly: `https://api-nightly.prem.app`
- Stable: `https://api.prem.app`

## Auto-Updater

Tauri includes built-in auto-updater:

```rust
// src-tauri/src/main.rs
use tauri_plugin_updater::UpdaterExt;

fn main() {
    tauri::Builder::default()
        .plugin(tauri_plugin_updater::Builder::new().build())
        .setup(|app| {
            let handle = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                update(handle).await;
            });
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}

async fn update(app: tauri::AppHandle) {
    if let Some(updater) = app.updater() {
        match updater.check().await {
            Ok(Some(update)) => {
                println!("Update available: {}", update.version);
                update.download_and_install().await.unwrap();
            }
            Ok(None) => println!("No updates available"),
            Err(e) => println!("Failed to check for updates: {}", e),
        }
    }
}
```

## Local Build

### Development Build

```bash
cd apps/desktop

# Install dependencies
pnpm install

# Run in dev mode (hot reload)
pnpm tauri dev

# Build for production
pnpm tauri build
```

### Production Build (Local)

```bash
# Set environment variables
export VITE_API_URL="https://api.prem.app"
export VITE_SUPABASE_URL="..."
export VITE_SUPABASE_ANON_KEY="..."
export VITE_GOOGLE_CLIENT_ID="..."

# Build
pnpm -F @prem-app/desktop tauri build

# Output:
# src-tauri/target/release/bundle/
# ├── dmg/
# │   └── Prem App_1.0.0_aarch64.dmg
# └── app/
#     └── Prem App.app.tar.gz
```

## Troubleshooting

### Build Fails: Code Signing

```bash
# Check certificates
security find-identity -v -p codesigning

# Reset keychain
security delete-keychain build.keychain

# Re-import certificate
security import certificate.p12 -k build.keychain -P "password" -T /usr/bin/codesign
```

### Build Fails: Rust Dependencies

```bash
# Clean and rebuild
cargo clean
pnpm install
pnpm tauri build
```

### App Won't Launch

```bash
# Check logs
# macOS: Console.app
# Windows: Event Viewer

# Run from terminal to see errors
/Applications/Prem\ App.app/Contents/MacOS/Prem\ App
```

---

*See [Desktop Overview](./README.md) for desktop architecture*  
*See [SDK Integration](./sdk-integration.md) for SDK usage*

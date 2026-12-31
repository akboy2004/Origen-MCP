# V64 setup and updates

## Windows 10 or 11 x64

Use the full ZIP in an empty private directory or use the optional unsigned Windows installer if your operating system and trusted publisher checks permit. Keep OS protections enabled. The installer uses a 32-bit NSIS bootstrap on x64 Windows, places the verified V64 files in the per-user Origen-Setup-V64 folder and creates Start Menu shortcuts. It does not silently register Codex. Use MCP Hub and ChatGPT Studio from the Start menu. Connect opens SETUP.cmd with separate ChatGPT and Codex options. The setup folder and installed runtime are separate. A native Windows test is pending.

SETUP.cmd checks for Node and offers the WinGet package OpenJS.NodeJS.LTS with explicit confirmation. Review publisher, system prompts and existing Node projects before installing. Use a patched Node.js 24 LTS runtime or a compatible newer version. For a manual install see [Node.js](https://nodejs.org/en/download). After installing reopen SETUP.cmd. The local desktop runtime needs no Python. Optional updates require a trusted Python 3.11+ interpreter. Keep owner dependencies in their own environment.

## Repair or remove

Use MAINTAIN.cmd or `node Core/launch61.mjs maintain` from a clean, matching extraction. PATH detection only reports executable names, without launching them. Shut down clients and Studio. Repair requires a matching receipt and an intact private queue. R and REPAIR stage and verify a replacement Core, pause jobs and keep the previous files in a private sibling backup. Verify settings again and use OPTIONS → 9 to resume. If an unexpected interruption leaves a maintenance lock or stage, keep all folders private and inspect them before continuing.

U and UNINSTALL remove the managed Codex entry and verified application files. The command refuses unknown or changed program files. It retains private data, retired directories, backups, export snippets and unrelated settings. Remove exported entries separately from other clients. For the optional installer use Windows Installed apps → Origen MCP V64 → Uninstall. It calls maintenance if needed, verifies the original installer ZIP, and removes matching setup files. Changed setup files are retained. Standard PowerShell policy can block cleanup. Do not weaken it.

## Verified ZIP updates

Use a trusted, independent SHA-256 and an empty private staging location. From the current extracted folder run the following after substituting your own paths and digest. On Windows use python instead of python3. Omit --install to stage only.

```text
python3 -B Core/update63.py /absolute/new-release.zip --sha256 TRUSTED_SHA256 --destination /absolute/private-folder --install
```

The installer verifies both manifests, file paths, ZIP integrity and minimum version. It refuses to overwrite an existing release directory. Keep your old build and review the new profile separately. No account grants, open requests or notes migrate automatically. For rollback see [migration](MIGRATION.md).

## Optional signed feed

No update service, background subscription or trusted publisher key is configured in this preview. An operator with their own reviewed HTTPS feed can check and stage a release with the following command. Append --install to also run the verified build's checks and registration. This is an explicit update action.

```text
node Core/updates63.mjs https://your-host.example/releases/release.json TRUSTED_PUBLIC_KEY_PIN /absolute/private-folder
```

An independent channel must supply the SHA-256 of the publisher's Ed25519 SPKI public key in DER format. The client verifies the signed product, version, expiry and package digest. It requests a newer ZIP from the feed directory over HTTPS with no redirects. The operator must keep the highest installed version in mind when using an old launcher. The development tests used temporary test keys and no live feed.

For publishers, tools/sign-feed.mjs in the source repository accepts a reviewed archive path and a dedicated Ed25519 PEM via standard input. It emits a 14-day JSON metadata file on stdout and the public fingerprint on stderr. Keep the private signing material offline and separate from source, clients and web hosting. A feed signature does not sign an executable for Windows.

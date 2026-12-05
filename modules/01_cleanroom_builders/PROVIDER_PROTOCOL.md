# Provider protocol

The builder is a pure function at its boundary: a JSON request is canonicalized,
hashed, and echoed by the provider result. A result is accepted only when the
request hash, status, and output digest match. Providers must not invoke shell
entrypoints; use an argv list and an allow-listed executable instead.

The on-device template follows this order:

1. Android's Storage Access Framework selects the owner-supplied archive.
2. A bounded streaming reader validates names, hashes, ratios, and Zip64 limits.
3. Recompiled outputs are assembled into a temporary package without retaining
   donor bytes after the build.
4. A locally generated signing key signs the package.
5. `PackageInstaller` receives the APK through a content URI and reports the
   install result to the activity.

The template intentionally contains no engine, game, donor, or platform binary.

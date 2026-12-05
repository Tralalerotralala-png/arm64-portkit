# Zero-PC Android builder template

`BootstrapPayloadActivity` is the integration point for a no-PC workflow. Keep
the implementation parameterized by the package profile and pass only a URI
returned by `ACTION_OPEN_DOCUMENT`. Read the URI through a buffered stream,
validate it with `inspect_archive`, write the result to an app-private cache,
sign locally, and hand the file to `PackageInstaller`. Never request broad
storage access and never copy a donor archive into a shared directory.

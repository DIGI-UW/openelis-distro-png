# PNG candidate image provenance

The default Compose files select immutable digests. The OpenELIS images are
upstream `develop` builds, not a tagged OpenELIS release.

| Component | Source evidence |
|---|---|
| OpenELIS backend, frontend, database and FHIR | `develop` commit `49e419777d7bc41b21fd6967cef44cad44fc52a2`; [publish run 45161913559](https://github.com/DIGI-UW/OpenELIS-Global-2/actions/runs/45161913559), which runs only after that commit's E2E checkpoint passes. Each digest matches the run's `published-image-*` artifacts. |
| Proxy | nginx with the merged analyzer baseline's configuration, `4b28fb46801fd7e76db87085aab765613e8c40a4`; [build 40164194759](https://github.com/DIGI-UW/OpenELIS-Global-2/actions/runs/40164194759). The proxy source is unchanged on `develop` since then. |
| Analyzer Bridge | Built by the same publish run from the Bridge commit OpenELIS `49e41977` pins, `9e755ea53bbdbeb3e5756fdabf601b52e626f311`: release 3.5.0 plus the setup-reception contract (OGC-1573) that this OpenELIS build requires to activate an analyzer. The standalone 3.5.0 release predates that contract, so OpenELIS refused every activation and every move to a new profile revision. `check-release-pins.sh` rejects a Bridge from any other build. PNG profile checks execute classes extracted from the pinned image. |
| certgen and autoheal | Registry digests captured on 2026-10-25. certgen supplies tools only; its bundled stores are never mounted or copied. PNG generates private material under the installation's data directory. |

The complete references are in `docker-compose.yml` and
`docker-compose.analyzers.yml`. Release publication preserves these references.
`check-release-pins.sh` rejects floating references and temporary CI-cache images.
No source checkout or local WAR is required for installation.

The AMR reference package versions and digests remain in
`configs/configuration-packages`. Installing metadata does not activate a
standards edition or establish clinical acceptance. Lab-approved mappings and
physical-instrument acceptance remain separate from synthetic software tests.

## Published images

Each Docker Hub tag `sha-49e419777d7bc41b21fd6967cef44cad44fc52a2-45161913559` resolves to the pinned digest:

- Backend: `itechuw/openelis-global-2@sha256:20fbf2ea897c5530314be5cd0eeaf5feb4e42cc04591133eb6779d9a84e14209`
- Frontend: `itechuw/openelis-global-2-frontend@sha256:efc143443013300833ab5b986fc7691778966f0351627144aa4bd0048cdcd528`
- Database: `itechuw/openelis-global-2-database@sha256:c965f6e975057460a97b436b6efec48ff30542bfa0a1d8a07de045cbf840e59c`
- FHIR: `itechuw/openelis-global-2-fhir@sha256:d702b80cf8dfb48097f77cbd7f855604da86b0f496b29f204f1732c4939cf2bf`
- Analyzer Bridge: `itechuw/openelis-global-2-analyzer-bridge@sha256:b6f3de261be37f21b6562425524682450ebc76514b52d2fe4b125220c14930d0`

## Reference package

The AMR pin is `amr-reference-clsi` 2026.4. It carries WHONET's organism,
antibiotic, breakpoint, expected resistance, expert rule, and QC range tables for
CLSI and EUCAST 2024 to 2026, as `.txt` files in the `microbiology-whonet-*`
domains. The pinned OpenELIS images include the handlers for these domains;
earlier images without them can't load the package. Breakpoint editions load
inactive, and `microbiology-settings/png-amr.csv` names the default edition.

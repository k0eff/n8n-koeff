# n8n-koeff
my custom n8n image

## Image Push Target

This repo builds a custom `n8n` image from the local `Dockerfile`.

The image is expected to be pushed to whatever container registry is wired into the deployment pipeline for this project. The exact image name and tag should be defined in the deploy config or CI workflow, not hardcoded here.

If you want a concrete target, use this pattern:

```text
<registry>/<namespace>/n8n-koeff:<tag>
```

Examples:

- `ghcr.io/<org>/n8n-koeff:latest`
- `docker.io/<user>/n8n-koeff:latest`
- `<private-registry>/<team>/n8n-koeff:latest`

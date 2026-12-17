---
paths:
  - "**/Dockerfile*"
  - "**/Containerfile*"
  - "**/*.dockerfile"
  - "**/.dockerignore"
  - "**/docker-compose*.{yml,yaml}"
  - "**/compose*.{yml,yaml}"
  - "**/{k8s,kubernetes,manifests,charts,deploy}/**"
---

# Containers and Kubernetes

- Pin base images to a specific version, and to a digest for production. Never use `:latest`.
- Use multi-stage builds so the runtime image holds only what it needs to run.
- Run as a non-root numeric user.
- Use exec-form `ENTRYPOINT`/`CMD` so signals reach the process.
- Never put secrets in a layer, a build argument or `ENV`. Use BuildKit secret mounts at build time and mounted secrets at runtime.
- Keep a `.dockerignore` that excludes `.git`, local environments, caches and secrets.
- Kubernetes workloads:
  - Set resource requests and limits.
  - Use a readiness probe for "can serve traffic" and a liveness probe only for "stuck and needs a restart". Keep the liveness probe off external dependencies: when a dependency goes down, restarting every pod doesn't help and can cascade. Use a startup probe for slow starts instead of a long `initialDelaySeconds`.
  - Use a restrictive `securityContext`: non-root, read-only root filesystem, all capabilities dropped.
  - Handle graceful shutdown.
- Validate manifests (server-side dry run or a schema check) before calling them done.
